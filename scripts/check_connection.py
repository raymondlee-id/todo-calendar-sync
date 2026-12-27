"""验证个人 Microsoft 账号能否读取任务列表和日历列表。"""

import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import msal


def iter_items(path: str, token: str):
    url = f"https://graph.microsoft.com/v1.0/{path}"
    while url:
        # 分页链接必须仍指向 Graph，避免把令牌发往其他主机。
        target = urlsplit(url)
        if target.scheme != "https" or target.netloc != "graph.microsoft.com":
            raise ValueError("分页链接无效")
        request = Request(url, headers={"Authorization": f"Bearer {token}"})
        with urlopen(request, timeout=20) as response:
            page = json.load(response)
        yield from page["value"]
        url = page.get("@odata.nextLink")


def count_items(path: str, token: str) -> int:
    return sum(1 for _ in iter_items(path, token))


def report_graph_error(response: HTTPError, token: str) -> None:
    try:
        with response:
            payload = json.load(response)
    except (ValueError, OSError):
        payload = {}

    error = payload.get("error") if isinstance(payload, dict) else None
    error = error if isinstance(error, dict) else {}
    inner_error = error.get("innerError")
    inner_error = inner_error if isinstance(inner_error, dict) else {}

    print(f"Graph 请求失败（HTTP {response.code}）。", file=sys.stderr)
    details = {"error.code": error.get("code"), "error.message": error.get("message")}
    for name in ("request-id", "client-request-id", "date"):
        details[name] = response.headers.get(name) or inner_error.get(name)
    for name, value in details.items():
        if isinstance(value, str) and value:
            safe_value = value.replace(token, "[已隐藏]")
            print(f"  {name}: {json.dumps(safe_value, ensure_ascii=False)}", file=sys.stderr)


def main() -> int:
    client_id = os.environ.get("MS_CLIENT_ID", "").strip()
    if not client_id:
        print("请先设置环境变量 MS_CLIENT_ID。", file=sys.stderr)
        return 1

    try:
        app = msal.PublicClientApplication(
            client_id, authority="https://login.microsoftonline.com/consumers",
            timeout=20,
        )
        result = app.acquire_token_interactive(
            scopes=["Tasks.Read", "Calendars.ReadBasic"], timeout=180,
        )
    except Exception as exc:
        print(f"登录未完成（{type(exc).__name__}）。", file=sys.stderr)
        return 1

    token = result.get("access_token")
    if not token:
        print(f"登录失败（{result.get('error', 'unknown_error')}）。", file=sys.stderr)
        return 1

    try:
        print(f"To Do 列表数量：{count_items('me/todo/lists', token)}")
        print(f"Outlook 日历数量：{count_items('me/calendars', token)}")
    except HTTPError as exc:
        report_graph_error(exc, token)
        return 1
    except (URLError, TimeoutError, ValueError, KeyError, TypeError) as exc:
        print(f"Graph 读取失败（{type(exc).__name__}）。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
