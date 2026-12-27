# 当前状态

最后更新：2026-12-27 | 当前阶段：手动写入与去重已验证，待历史补录和定时部署

## 已完成

- [x] 个人微软账号授权。日历列表在 `Calendars.ReadBasic` 下复现 403 `ErrorAccessDenied`，`Calendars.Read` 对照成功。现用 `Tasks.Read` 和 `Calendars.ReadWrite`，已验证「工作」「生活」日历可创建和删除测试事件。
- [x] GitHub Actions 跨运行续期。后续独立运行读取上一轮写回的缓存并静默取得新令牌。仓库保留公开，使用 `cache-writeback` Environment 和仓库级缓存 Secret。
- [x] 首次只读预览。五个 To Do 列表及两个日历均唯一匹配。上海时区 2026-11-28 至 2026-12-27 预览为「工作」0 条、「生活」8 条，其中生活日常 7 条、生活愿望 1 条。用户已确认这 8 条可补录。
- [x] 手动同步验证。「工作」「生活」各创建一条测试记录。旧去重标记被截断后，已仅修复两条事件的扩展属性。独立复验两边均为新增 0、更新 0、删除 0，同时完成缓存续期和写回。
- 验证记录：[跨运行续期](https://github.com/raymondlee-id/todo-calendar-sync/actions/runs/52069050285)、[30 天预览](https://github.com/raymondlee-id/todo-calendar-sync/actions/runs/52070312843)、[手动写入](https://github.com/raymondlee-id/todo-calendar-sync/actions/runs/52071822716)、[标记修复](https://github.com/raymondlee-id/todo-calendar-sync/actions/runs/52072301174)、[独立零变更复验](https://github.com/raymondlee-id/todo-calendar-sync/actions/runs/52072355745)。本阶段相关脚本语法检查通过，未跑全量回归。

## 进行中

- [ ] 真实任务的 30 天补录尚未执行。执行前重新核对补录范围，区分已批准的生活记录和本阶段产生的测试记录。
- [ ] 改名、取消完成、删除原任务后保留历史、跨午夜和限流等场景尚未做真实回归。
- [ ] 每小时调度尚未实现或启用。现有工作流仅手动触发。

## 已知问题

- 缓存写回依赖有期限的细粒度 PAT。到期前替换 `MSAL_CACHE_WRITE_PAT` 并手动验证写回。写回失败会停止当轮日历变更；若微软授权本身失效，需要重新进行交互授权。
- Outlook 扩展属性在本次测试中将旧标记截断为 255 字符。现用固定长度摘要保存关联，已通过两条测试事件复验。
- 两条手动同步测试事件仍在各自目标日历，保留了原事件内容。

## 下一步

1. 验证改名、取消完成和历史保留，并处理测试记录。
2. 更新 30 天预览并核对已授权的补录范围，然后手动补录，检查写入结果。
3. 确认开跑后，实现每小时第 17 分钟调度与 7 天回看，验收首次定时运行和跨运行缓存写回。

## 待办与想法

- 定时运行前明确 PAT 轮换的操作安排。
- 将来若再考虑私有化，先确认当前 GitHub 套餐支持私有仓库的 Environment Secret 和分支规则。

## 关键文件

- [实施计划](implementation-plan.md) 记录目标与验收标准，本页记录实际进度。
- `scripts/check_connection.py` 是本地 Graph 连接检查入口。
- `scripts/check_cloud_refresh.py`、`scripts/preview_sync.py`、`scripts/sync_completed.py` 分别负责云端续期、预览和同步。
- `.github/workflows/check-cloud-refresh.yml` 是手动运行入口。
