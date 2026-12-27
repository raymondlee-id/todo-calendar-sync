"""验证 MSAL 缓存能否在独立进程中获取新令牌。"""

import json
import os
import subprocess
import sys

import msal

from check_connection import count_items
from preview_sync import PreviewError, preview


def main() -> int:
    try:
        payload = json.loads(os.environ.pop("MSAL_TOKEN_CACHE"))
        preview_only = os.environ.get("PREVIEW_ONLY") == "true"
        expected_run = os.environ["EXPECTED_SOURCE_RUN"].strip()
        source_run = payload.get("source_run")
        if not preview_only and source_run != (expected_run or None):
            print("缓存来源与预期运行不符。", file=sys.stderr)
            return 1
        if not preview_only:
            print(f"缓存来源：{expected_run or '初始缓存'}")
        cache = msal.SerializableTokenCache()
        cache.deserialize(json.dumps(payload["cache"] if source_run else payload))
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

        if preview_only:
            preview(result["access_token"], days=30)
            return 0

        count_items("me/todo/lists", result["access_token"])
        count_items("me/calendars", result["access_token"])
        updated = json.loads(cache.serialize())
        updated.pop("AccessToken", None)
        updated.pop("IdToken", None)
        run_id = os.environ["GITHUB_RUN_ID"]
        value = json.dumps({"source_run": run_id, "cache": updated}, separators=(",", ":"))
        if len(value.encode("utf-8")) > 48 * 1024:
            print("续期缓存超出 Secret 大小限制。", file=sys.stderr)
            return 1
        # 通过标准输入交给 gh 加密，避免缓存出现在命令行或日志中。
        subprocess.run(
            ["gh", "secret", "set", "MSAL_TOKEN_CACHE", "--repo", os.environ["GITHUB_REPOSITORY"]],
            input=value.encode("utf-8"),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=True,
        )
    except PreviewError as exc:
        print(f"预览失败：{exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"云端续期验证失败（{type(exc).__name__}）。", file=sys.stderr)
        return 1

    print(f"已静默续期，任务和日历读取成功，缓存已写回（运行 {run_id}）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
