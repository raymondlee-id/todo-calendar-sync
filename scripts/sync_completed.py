"""将已完成任务同步到配置的 Outlook 日历。"""

import json
from collections import Counter
from datetime import date, datetime, timedelta
from hashlib import sha256
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from uuid import NAMESPACE_URL, uuid5

from check_connection import iter_items
from preview_sync import LIST_MAPPING, SHANGHAI, completed_day, resolve_names


PROPERTY_ID = "String {b74cd490-b2e0-4f44-9138-dbe5b6f9a04b} Name TodoCompletion"
TEST_LISTS = {"🔧 工作待办", "☕ 生活日常"}
TEST_PREFIXES = ("[同步测试]", "同步测试 ")


def task_digest(key):
    return sha256(json.dumps(key, separators=(",", ":")).encode("utf-8")).hexdigest()


def write_event(token, method, path, body=None):
    request = Request(
        f"https://graph.microsoft.com/v1.0/{path}",
        data=json.dumps(body).encode("utf-8") if body is not None else None,
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method=method,
    )
    with urlopen(request, timeout=20):
        pass


def event_body(task, list_name, key, day):
    end = day + timedelta(days=1)
    body = {
        "subject": f"✓ {task['title']}",
        "body": {
            "contentType": "text",
            "content": f"来源：Microsoft To Do\n列表：{list_name}\n完成时间："
            f"{task['completedDateTime']['dateTime']} ({task['completedDateTime']['timeZone']})",
        },
        "start": {"dateTime": f"{day}T00:00:00", "timeZone": "China Standard Time"},
        "end": {"dateTime": f"{end}T00:00:00", "timeZone": "China Standard Time"},
        "isAllDay": True,
        "showAs": "free",
        "isReminderOn": False,
    }
    fingerprint = sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()
    marker = {"task": task_digest(key), "day": day.isoformat(), "fingerprint": fingerprint}
    body["singleValueExtendedProperties"] = [
        {"id": PROPERTY_ID, "value": json.dumps(marker, separators=(",", ":"))}
    ]
    return body, marker


def plan_sync(token, mode):
    days = 30 if mode == "backfill" else 7
    today = datetime.now(SHANGHAI).date()
    start = today - timedelta(days=days - 1)
    lists = resolve_names(iter_items("me/todo/lists", token), LIST_MAPPING.keys())
    calendars = resolve_names(iter_items("me/calendars", token), set(LIST_MAPPING.values()))
    tasks = {}
    for name, list_id in lists.items():
        path = f"me/todo/lists/{quote(list_id, safe='')}/tasks"
        for task in iter_items(path, token):
            key = (list_id, task["id"])
            day = completed_day(task["completedDateTime"]) if task["status"] == "completed" else None
            tasks[key] = (name, task, day)

    existing = {}
    legacy = []
    query = urlencode({
        "$select": "id",
        "$filter": (
            f"singleValueExtendedProperties/any(ep: ep/id eq '{PROPERTY_ID}' "
            """and startswith(ep/value,'{"task":'))"""
        ),
        "$expand": f"singleValueExtendedProperties($filter=id eq '{PROPERTY_ID}')",
    }, quote_via=quote)
    for name, calendar_id in calendars.items():
        path = f"me/calendars/{quote(calendar_id, safe='')}/events"
        for event in iter_items(f"{path}?{query}", token):
            value = event["singleValueExtendedProperties"][0]["value"]
            event_path = f"{path}/{quote(event['id'], safe='')}"
            try:
                marker = json.loads(value)
            except json.JSONDecodeError:
                if mode != "repair-test" or len(value) != 255:
                    raise
                legacy.append((name, event_path, value))
                continue
            key = marker["task"]
            if not isinstance(key, str):
                raise ValueError("同步标识格式不受支持")
            if key in existing:
                raise ValueError("同步标识重复")
            existing[key] = (name, event_path, marker)

    if mode == "repair-test":
        return plan_test_marker_repair(tasks, legacy, existing)

    # 所有列表和日历都读完才生成写入动作，避免遗漏数据时误删。
    operations = []
    for key, (name, task, day) in tasks.items():
        if mode == "test" and (
            name not in TEST_LISTS or not task["title"].startswith(TEST_PREFIXES)
        ):
            continue
        current = existing.get(task_digest(key))
        calendar = LIST_MAPPING[name]
        if current and current[0] != calendar:
            raise ValueError("现有同步事件与目标日历不一致")
        if day is None:
            if current and start <= date.fromisoformat(current[2]["day"]) <= today:
                operations.append((calendar, "DELETE", current[1], None))
        elif start <= day <= today:
            body, marker = event_body(task, name, key, day)
            if current is None:
                path = f"me/calendars/{quote(calendars[calendar], safe='')}/events"
                # 请求超时后重试时，Graph 可识别同一次完成记录。
                body["transactionId"] = str(uuid5(NAMESPACE_URL, json.dumps([key, day.isoformat()])))
                operations.append((calendar, "POST", path, body))
            elif current[2] != marker:
                operations.append((calendar, "PATCH", current[1], body))
    if mode == "backfill":
        # 首次补录只允许已确认范围内的新增，避免预览后数据变化扩大写入。
        if len(operations) > 8 or any(
            calendar != "生活" or method != "POST"
            for calendar, method, _, _ in operations
        ):
            raise ValueError("补录范围超出确认")
    return operations


def plan_test_marker_repair(tasks, legacy, existing):
    operations = []
    for calendar in sorted(set(LIST_MAPPING.values())):
        matches = []
        for key, (name, task, day) in tasks.items():
            if (
                name not in TEST_LISTS
                or LIST_MAPPING[name] != calendar
                or day is None
                or not task["title"].startswith(TEST_PREFIXES)
                or task_digest(key) in existing
            ):
                continue
            body, marker = event_body(task, name, key, day)
            old = {**marker, "task": list(key)}
            prefix = json.dumps(old, separators=(",", ":"))[:255]
            for event_calendar, path, value in legacy:
                if event_calendar == calendar and value == prefix:
                    matches.append((calendar, "PATCH", path, {
                        "singleValueExtendedProperties": body["singleValueExtendedProperties"]
                    }))
        if len(matches) != 1:
            raise ValueError("未能唯一确认测试事件的旧标记")
        operations.extend(matches)
    return operations


def apply_sync(token, operations):
    counts = Counter()
    try:
        for calendar, method, path, body in operations:
            write_event(token, method, path, body)
            counts[calendar, method] += 1
    finally:
        for calendar in sorted(set(LIST_MAPPING.values())):
            print(
                f"{calendar}：创建 {counts[calendar, 'POST']}，"
                f"更新 {counts[calendar, 'PATCH']}，删除 {counts[calendar, 'DELETE']}"
            )
