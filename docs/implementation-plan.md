# **Microsoft To Do → Outlook 日历自动同步实施计划**

> 本文保存原始实施计划。技术选型、示例和阶段清单描述目标，实际进度以 [当前状态](current-status.md) 为准。

## **1. 项目目标**

建立一个类似 Garmin Connect 日历同步机制的个人行动记录系统。

日常只需要正常使用 Microsoft To Do，完成任务后勾选，系统就会自动将任务记录到 Outlook 日历中。

实现以下目标：

- 无需手动创建日历事件。
- 无需每天撰写总结。
- 无需设置任务截止日期。
- 无需电脑持续开机。
- 支持工作、生活任务自动分类。
- 支持每周、每月、每年回顾。
- 尽量实现零运行成本。
- 不在 GitHub 仓库中保存个人任务数据。

## **2. 最终技术选型**

| 项目   | 技术选型                          |
| ---- | ----------------------------- |
| 项目名称 | todo-calendar-sync            |
| 开发语言 | Python 3.12                   |
| 接口服务 | Microsoft Graph API v1.0      |
| 身份认证 | OAuth 2.0 + MSAL              |
| 代码管理 | GitHub Private Repository     |
| 运行平台 | GitHub Actions                |
| 定时调度 | Cron                          |
| 同步频率 | 每小时一次                         |
| 数据来源 | Microsoft To Do               |
| 数据目标 | Outlook Calendar              |
| 同步方向 | 单向同步                          |
| 数据库  | 不使用独立数据库                      |
| 去重机制 | Outlook 事件扩展属性                |
| 时区   | Asia/Shanghai（UTC+8）          |
| 日志   | Python Logging + Actions Logs |
| 运行成本 | 免费额度内 0 元/月                   |

## **3. 系统架构**

**Microsoft To Do**

工作任务

生活任务

正常使用，完成后勾选

**Microsoft Graph API**

读取任务状态、完成时间、所属列表

**GitHub Actions**

每小时启动一次 Python 同步程序

01

OAuth 身份认证

02

获取已完成任务

03

筛选与分类

04

时区转换

05

检查重复事件

06

创建或更新日历事件

07

记录运行结果

**Outlook 日历**

工作日历

生活日历

现有 Garmin Connect 日历独立运行，不受影响

## **4. 核心功能设计**

### **4.1 任务同步规则**

| Microsoft To Do 操作 | Outlook 日历行为 |
| ------------------ | ------------ |
| 创建任务               | 不同步          |
| 修改未完成任务            | 不同步          |
| 加入我的一天             | 不同步          |
| 设置截止日期             | 不同步          |
| 完成任务               | 创建日历事件       |
| 完成没有日期的任务          | 正常创建日历事件     |
| 修改已完成任务标题          | 更新对应事件       |
| 取消任务完成状态           | 删除对应完成记录     |
| 再次完成任务             | 按新的完成日期同步    |
| 删除原始任务             | 保留历史日历记录     |
| 重复执行同步程序           | 不重复创建事件      |

其中，删除任务后保留日历记录，是为了避免以后清理 To Do 时丢失历史生活记录。

### **4.2 日历分类映射**

直接复用你现有的 Outlook 工作、生活日历，不需要重新创建一套日历。

| To Do 任务分类  | Outlook 目标日历 |
| ----------- | ------------ |
| 工作相关列表      | 工作           |
| 生活中需要做的事    | 生活           |
| 生活中想做的事     | 生活           |
| 其他未配置列表     | 默认不同步        |
| Garmin 运动记录 | 保持现有同步方式     |

采用配置文件管理映射关系，后续新增列表不需要修改 Python 代码。

```
timezone: Asia/Shanghai

sync:
  interval_minutes: 60
  initial_history_days: 30
  lookback_days: 7
  preserve_deleted_tasks: true

calendar:
  all_day: true
  show_as: free
  reminder_enabled: false
  title_prefix: "✓ "

list_mapping:
  工作: 工作
  需要做的事: 生活
  想做的事: 生活
```

列表名称是暂定示例，部署时替换成你实际使用的 To Do 列表名称。

### **4.3 日历事件设计**

每个已完成任务对应一个独立的全天日历事件。

| 事件属性 | 内容                  |
| ---- | ------------------- |
| 标题   | ✓ 原始任务名称            |
| 日期   | 实际完成日期              |
| 类型   | 全天事件                |
| 日历   | 工作或生活               |
| 显示状态 | 空闲                  |
| 提醒   | 关闭                  |
| 备注   | 来源、所属列表、完成时间        |
| 唯一标识 | To Do 任务 ID + 列表 ID |

不使用任务截止日期作为日历日期，也不虚构任务的实际开始时间和持续时间。

### **4.4 最终展示效果**

## **2026 年 12 月**

一

二

三

四

五

六

日

14

跑步

接口调试

15

源码阅读

16

购买用品

17

跑步

学习 Go

18

项目汇报

19

骑行

20

整理房间

21

环境配置

22

跑步

接口测试

23

购买衣服

24

开发笔记

25

跑步

聚餐

26

高铁出行

27

骑行

整理房间

● Garmin● 工作● 生活● 普通日历

模拟展示效果

## **5. 项目目录结构**

保持轻量化，不引入 Web 服务、Docker、Redis 或独立数据库。

```
todo-calendar-sync/
├── .github/
│   └── workflows/
│       └── sync.yml
├── src/
│   ├── __init__.py
│   ├── auth.py
│   ├── graph_client.py
│   ├── todo_service.py
│   ├── calendar_service.py
│   ├── sync_service.py
│   ├── config.py
│   └── utils.py
├── scripts/
│   ├── init_auth.py
│   └── check_connection.py
├── tests/
│   ├── test_sync.py
│   └── test_calendar.py
├── config.yaml
├── main.py
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

| 模块                  | 职责                  |
| ------------------- | ------------------- |
| auth.py             | 微软账号授权、令牌续期         |
| graph_client.py     | HTTP 请求、分页、重试       |
| todo_service.py     | 获取任务列表及任务状态         |
| calendar_service.py | 查询、创建、更新日历事件        |
| sync_service.py     | 分类、同步、去重            |
| config.py           | 加载配置                |
| utils.py            | 时区转换等工具             |
| init_auth.py        | 首次交互式授权             |
| check_connection.py | 检查 API 连接及权限        |
| sync.yml            | GitHub Actions 定时调度 |

## **6. Microsoft Graph API 设计**

统一使用以下 API 地址：

```
https://graph.microsoft.com/v1.0
```

| 方法     | 接口                          | 用途     |
| ------ | --------------------------- | ------ |
| GET    | `/me/todo/lists`            | 获取任务列表 |
| GET    | `/me/todo/lists/{id}/tasks` | 获取任务   |
| GET    | `/me/calendars`             | 获取日历列表 |
| GET    | `/me/calendars/{id}/events` | 查询已有事件 |
| POST   | `/me/calendars/{id}/events` | 创建事件   |
| PATCH  | `/me/events/{id}`           | 更新事件   |
| DELETE | `/me/events/{id}`           | 删除同步事件 |

主要读取 To Do 任务的以下字段：

```
{
  "id": "task-id",
  "title": "完成接口调试",
  "status": "completed",
  "completedDateTime": {
    "dateTime": "2026-12-27T03:30:00",
    "timeZone": "UTC"
  }
}
```

创建 Outlook 事件的数据示例：

```
{
  "subject": "✓ 完成接口调试",
  "isAllDay": true,
  "start": {
    "dateTime": "2026-12-27T00:00:00",
    "timeZone": "China Standard Time"
  },
  "end": {
    "dateTime": "2026-12-28T00:00:00",
    "timeZone": "China Standard Time"
  },
  "showAs": "free",
  "isReminderOn": false
}
```

以上为核心字段示例，实际开发还需要加入事件唯一标识、来源备注及幂等处理。

官方参考：

- [Microsoft Graph To Do API](https://learn.microsoft.com/en-us/graph/api/resources/todo-overview?utm_source=chatgpt.com)
- [Microsoft Graph 日历 API](https://learn.microsoft.com/en-us/graph/api/resources/calendar?utm_source=chatgpt.com)
- [Microsoft Graph Event 数据结构](https://learn.microsoft.com/en-us/graph/api/resources/event?utm_source=chatgpt.com)

## **7. 微软账号授权方案**

这是整个项目最重要、也最需要优先验证的环节。

### **7.1 应用注册**

进入 [Microsoft Entra 管理中心](https://entra.microsoft.com/?utm_source=chatgpt.com)。

需要完成：

- 注册应用程序。
- 配置支持个人 Microsoft 账号。
- 获取 Application Client ID。
- 配置 OAuth 授权方式。
- 添加 Microsoft Graph 委托权限。

### **7.2 最小权限原则**

| 权限                    | 用途            |
| --------------------- | ------------- |
| `Tasks.Read`          | 读取 To Do 任务   |
| `Calendars.ReadWrite` | 操作 Outlook 日历 |
| `offline_access`      | 获取后台续期能力      |

不申请 `Tasks.ReadWrite`，因为同步程序不需要修改你的 To Do 任务。

也不需要读取邮件、联系人、网盘文件等其他数据。

### **7.3 令牌管理**

首次授权在本地完成，之后 GitHub Actions 使用安全保存的授权信息获取 Access Token。

需要重点解决：

- Access Token 自动续期。
- Refresh Token 轮换。
- 令牌安全持久化。
- 授权失效后的重新登录。
- 禁止令牌出现在运行日志中。

**不能简单地把 Refresh Token 写入 GitHub Secrets，就认为可以永久运行。** GitHub Actions 每次使用临时运行环境，因此更新后的授权缓存需要有可靠、安全的持久化机制。

这一部分必须先完成可行性验证，再继续开发完整项目。

## **8. GitHub Actions 部署方案**

创建一个私有仓库：

```
todo-calendar-sync
```

定时工作流示例：

```
name: Sync To Do to Outlook

on:
  schedule:
    - cron: "17 * * * *"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: todo-calendar-sync
  cancel-in-progress: false

jobs:
  sync:
    runs-on: ubuntu-latest
    timeout-minutes: 5

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install dependencies
        run: pip install -r requirements.txt

      - name: Run synchronization
        env:
          MS_CLIENT_ID: ${{ secrets.MS_CLIENT_ID }}
        run: python main.py
```

这里选择每小时第 17 分钟运行，尽量避开整点调度高峰。

这是调度框架示例，尚未包含最终的安全令牌持久化实现，因此不能直接作为完整生产配置使用。

### **运行成本估算**

每月执行次数

# **720**

预计运行费用

# **¥0**

按每次计费 1 分钟估算

**720 / 2,000 分钟**

预计占用免费额度 36%，未计入其他仓库的消耗，实际额度及计费以 GitHub 为准。

## **9. 开发实施计划**

项目实施进度

# **0%**

0/35 项

阶段一：账号授权与可行性验证

0/6

预计耗时：30～60 分钟

确认个人微软账号可以注册应用

获取 Client ID

完成首次 OAuth 授权

成功读取 To Do 任务列表

成功读取 Outlook 日历列表

验证后台令牌续期与安全持久化方案

阶段二：核心功能开发

0/6

预计耗时：1～2 小时

封装 Microsoft Graph API

实现任务读取与分页

实现完成时间转换

实现工作、生活分类映射

实现日历事件创建与更新

实现事件唯一标识及去重

阶段三：可靠性与安全

0/6

预计耗时：1～2 小时

实现取消完成状态处理

实现历史任务保留

实现网络异常与限流重试

实现敏感信息日志脱敏

编写单元测试

验证重复执行的幂等性

阶段四：本地联调

0/6

预计耗时：30～60 分钟

创建测试任务

完成没有截止日期的任务

验证 Outlook 日历显示

验证任务分类

验证跨午夜日期转换

测试历史任务补录

阶段五：云端部署

0/6

预计耗时：30～60 分钟

创建 GitHub 私有仓库

上传项目代码

配置安全授权凭据

配置 GitHub Actions

手动执行首次同步

开启每小时自动运行

阶段六：稳定性观察

0/5

预计耗时：7 天

检查令牌自动续期

检查任务是否遗漏或重复

检查 GitHub Actions 免费额度

验证手机操作后自动同步

确认长期运行稳定


## **10. 功能验收标准**

| 测试场景               | 预期结果          |
| ------------------ | ------------- |
| 手机完成一个工作任务         | 自动进入工作日历      |
| 手机完成一个生活任务         | 自动进入生活日历      |
| 完成没有截止日期的任务        | 正常同步          |
| 连续运行同步程序三次         | 仅生成一条事件       |
| 修改已完成任务名称          | 对应事件自动更新      |
| 取消任务完成状态           | 对应事件移除        |
| 删除已同步任务            | 历史日历记录保留      |
| 北京时间凌晨完成任务         | 日期正确          |
| 电脑关机               | 云端继续运行        |
| Access Token 过期    | 自动续期或明确报告授权异常 |
| Microsoft API 临时异常 | 自动重试          |
| Garmin 日历          | 不受任何影响        |

## **11. 安全与维护要求**

- GitHub 仓库必须为 Private。
- 不提交 `.env`、令牌缓存或个人任务数据。
- 不在日志中输出任务标题、授权令牌等敏感信息。
- 同步程序只操作配置指定的目标日历及自己创建的事件。
- 首次同步默认补录最近 30 天，验证无误后再考虑更早的历史记录。
- 企业内部敏感任务不得同步到个人日历。

## **12. 最终使用体验**

**平时**

正常使用 Microsoft To Do、Garmin 和其他应用。

**完成事情**

在 To Do 中打勾，运动结束后在手表保存。

**后台自动运行**

GitHub Actions 定期同步任务，无需人工干预。

**每周、每月、每年**

打开 Outlook 日历，回顾自己的工作与生活轨迹。

## **13. 下一步**

建议先不要急着开发全部功能，而是优先完成一个最小可行性验证（PoC）：

1. 个人微软账号授权。
2. 读取一个已完成的 To Do 任务。
3. 在 Outlook 创建对应日历事件。
4. 验证 GitHub Actions 后台授权续期。

尤其是你之前遇到的 Microsoft Entra 应用注册权限问题，需要先解决，否则后续代码写得再完整也无法部署。

本方案暂定了每小时同步、首次补录 30 天、全天事件、删除任务后保留历史等规则，这些都可以调整。实际注册、授权和部署进度见 [当前状态](current-status.md)。
