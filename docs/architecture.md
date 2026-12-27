# 架构

> 只写稳定的、从代码里读不出来的内容。经常变的东西放 current-status.md。

## 项目结构
- [实施计划](implementation-plan.md) 记录完整目标架构、同步规则和验收标准。
- 根目录存放协作入口和初始化脚本 `init_ai_docs.py`。
- `docs/` 存放架构、当前状态和设计决策。
- `docs/archive/` 用于归档阶段详情。

## 核心流程
GitHub Actions 手动触发 Python 3.12 程序，经 MSAL 静默续期，通过 Microsoft Graph v1.0 单向读取 To Do。工作待办、工作跟进映射到「工作」，生活日常、生活愿望、生活提升映射到「生活」。配置采用 Graph 返回的完整列表名，含图标和空格。

预览只读 Graph，汇总候选任务。同步先完成读取和写入计划，再通过 GitHub CLI 写回缓存，最后执行日历变更。事件按上海时区的实际完成日期生成全天记录，使用 Outlook 事件扩展属性中的任务摘要和内容指纹去重，无独立数据库。手动测试、首次补录和缓存验证共用工作流及并发组。

## 关键模块
- `init_ai_docs.py` 接收目标目录与生成选项，使用 Python 标准库生成 Markdown 和可选的 pytest 配置及模板。`--dry-run` 可预览变更。
- `scripts/check_connection.py` 提供本地连接检查、Graph 分页读取和请求诊断。
- `scripts/check_cloud_refresh.py` 读取仓库缓存 Secret，静默续期并按模式执行检查、预览或同步。
- `scripts/preview_sync.py` 管理列表映射、名称匹配、时区转换和预览汇总。
- `scripts/sync_completed.py` 读取同步标记，生成并执行事件创建、更新或删除计划。
- `.github/workflows/check-cloud-refresh.yml` 提供手动入口，写回 PAT 来自仅允许 `main` 的 `cache-writeback` Environment。

## 外部依赖
初始化脚本使用 Python 标准库，生成的 Python 测试模板可使用 pytest。同步依赖 MSAL 和 Microsoft Graph。云端缓存写回使用 GitHub CLI 和 Actions Secrets，无独立数据库或 Azure 存储。
