"""验证 MSAL 缓存能否在独立进程中获取新令牌。"""

import os
import sys

import msal

from check_connection import count_items


def main() -> int:
    try:
        cache = msal.SerializableTokenCache()
        cache.deserialize(os.environ.pop("MSAL_TOKEN_CACHE"))
        app = msal.PublicClientApplication(
            os.environ["MS_CLIENT_ID"],
            authority="https://login.microsoftonline.com/consumers",
            token_cache=cache,
            timeout=20,
        )
        accounts = app.get_accounts()
        if len(accounts) != 1:
            print("授权缓存必须包含一个账号。", file=sys.stderr)
            return 1

        # 跳过缓存中的访问令牌，确保本次运行实际执行续期。
        result = app.acquire_token_silent_with_error(
            ["Tasks.Read", "Calendars.ReadWrite"], accounts[0], force_refresh=True
        )
        if not result or not result.get("access_token"):
            print("静默续期失败。", file=sys.stderr)
            return 1

        count_items("me/todo/lists", result["access_token"])
        count_items("me/calendars", result["access_token"])
    except Exception as exc:
        print(f"云端续期验证失败（{type(exc).__name__}）。", file=sys.stderr)
        return 1

    print("已静默获取访问令牌，任务和日历读取成功。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
