"""预览已完成的 To Do 任务将进入哪些日历。"""

from collections import Counter
from datetime import date, datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo

from check_connection import iter_items


LIST_MAPPING = {
    "🔧 工作待办": "工作",
    "🗂 工作跟进": "工作",
    "☕ 生活日常": "生活",
    "📷 生活愿望": "生活",
    "📕生活提升": "生活",
}
SHANGHAI = ZoneInfo("Asia/Shanghai")


class PreviewError(ValueError):
    pass


def resolve_names(items, names):
    resolved = {}
    for item in items:
        name = item["displayName"] if "displayName" in item else item["name"]
        if name in names:
            if name in resolved:
                raise PreviewError(f"名称重复：{name}")
            resolved[name] = item["id"]
    missing = names - resolved.keys()
    if missing:
        raise PreviewError(f"未找到：{', '.join(sorted(missing))}")
    return resolved


def completed_day(value: dict) -> date:
    timestamp = datetime.fromisoformat(value["dateTime"])
    if timestamp.tzinfo is None:
        zone = value["timeZone"]
        timestamp = timestamp.replace(
            tzinfo=SHANGHAI if zone == "China Standard Time" else ZoneInfo(zone)
        )
    return timestamp.astimezone(SHANGHAI).date()


def preview(token: str, days: int) -> None:
    today = datetime.now(SHANGHAI).date()
    start = today - timedelta(days=days - 1)
    lists = resolve_names(iter_items("me/todo/lists", token), LIST_MAPPING.keys())
    resolve_names(iter_items("me/calendars", token), set(LIST_MAPPING.values()))
    counts = Counter()
    for name, list_id in lists.items():
        path = f"me/todo/lists/{quote(list_id, safe='')}/tasks"
        for task in iter_items(path, token):
            if task["status"] != "completed":
                continue
            try:
                day = completed_day(task["completedDateTime"])
            except (KeyError, TypeError, ValueError) as exc:
                raise PreviewError(f"{name} 中存在无法解析完成时间的任务。") from exc
            if start <= day <= today:
                counts[name] += 1

    # 工作流日志公开，预览仅输出每个列表的汇总数量。
    print(f"完成日期范围：{start} 至 {today}")
    for name, calendar in LIST_MAPPING.items():
        print(f"{name} → {calendar}：{counts[name]} 条")
