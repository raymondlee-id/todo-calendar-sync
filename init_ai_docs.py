#!/usr/bin/env python3
"""
init_ai_docs.py —— 在任意项目里一键生成 AI 协作文档体系(Codex / Claude Code 通用)

项目层生成:
    AGENTS.md                 编码规则、环境、分层测试命令、禁止事项、任务完成与阶段收工流程
    CLAUDE.md                 仅含 @AGENTS.md,让 Claude Code 复用同一份规则
    docs/architecture.md      稳定的结构说明
    docs/current-status.md    当前状态、进度清单(可选)、待办与想法(最常更新)
    docs/decisions.md         设计决策与放弃的方案
    docs/archive/             旧阶段状态归档
    pytest.ini                仅 Python 项目且尚无 pytest 配置时生成(注册 integration/slow)
    tests/README.md           测试入口、命令及三种任务指令
    tests/conftest.py         按路径补标记的兜底钩子(已有文件不覆盖)
    tests/templates/          十四个按需读取的测试模板及索引

全局层(--global-only 仅全局;--global 同时生成项目文件):
    ~/.codex/AGENTS.md        通用工作习惯(唯一真实内容)
    ~/.claude/CLAUDE.md       仅含 @~/.codex/AGENTS.md,与 Codex 共用同一份

用法:
    python init_ai_docs.py                    # 在当前目录生成项目文档
    python init_ai_docs.py path/to/project    # 在指定目录生成
    python init_ai_docs.py -n "项目名"        # 指定项目名(默认取目录名)
    python init_ai_docs.py --global           # 额外生成全局配置(已存在则跳过)
    python init_ai_docs.py --global-only --dry-run  # 只预览全局配置
    python init_ai_docs.py --global-only --force    # 只更新全局配置,不触碰项目
    # 警告:--global --force 同时覆盖项目和全局生成文件
    python init_ai_docs.py --dry-run          # 只预览,不写入
    python init_ai_docs.py --python           # 空项目明确指定 Python 类型
    python init_ai_docs.py --test-templates none  # 沿用已有测试体系

只依赖 Python 3.8+ 标准库,Windows / macOS / Linux 通用。
"""

import argparse
import datetime
import json
import sys
from pathlib import Path

# --------------------------------------------------------------------------
# 全局模板(跨项目不变的习惯,保持精简)
# --------------------------------------------------------------------------

GLOBAL_MD = """\
# 通用工作习惯

## 沟通与决策
- 用中文回复，代码注释用中文，变量和函数名用英文。
- 回复简洁，优先说明结论、必要理由和下一步，不重复已知背景。
- 复杂改动先给简短计划，等我确认后实施；已确认范围内不反复请求确认。
- 影响需求、公开接口、数据、依赖或改动范围的设计取舍先问我；
  其余实现细节沿用项目惯例。

## 改动范围
- 不擅自重构、不引入新依赖、不改无关文件。
- 优先复用现有代码、测试和模板。

## 阅读与输出
- 先定位相关文件，再按需读取；避免无目的扫描全仓库或全部模板。
- 当前上下文中已读取且未变化的内容，优先复用；修改前确认文件仍适用。
- 命令使用简洁输出；大量日志保存到临时文件，按需读取失败片段。

## 验证与测试
- 按项目规则验证；只跑相关测试，不反复跑全量。
- 改完代码后不自行运行测试：先汇报改动文件和建议的测试范围，等我指示（我会让你在本会话运行，或在别处测试后把结果告诉你）。
- 已有测试优先运行；按实际风险补测试，不机械填满模板清单。
- 失败先判断属于代码、测试还是环境问题，再决定动作。
- 只汇报运行范围、结果和失败关键信息。
- 未运行、未收集到测试或全部跳过，不能报告验证通过。
- 真实外部调用或付费测试须经我明确允许。
- 未验证时明确说明，不能声称完成。

## 文档
- 仅在我发出“阶段收工”后集中检查并更新 docs/；任务完成时只确认测试并给改动摘要。
- 不为每个小改动或每个任务重复询问文档更新。
"""

GLOBAL_CLAUDE_MD = "@~/.codex/AGENTS.md\n"

# --------------------------------------------------------------------------
# 项目模板
# --------------------------------------------------------------------------

AGENTS_MD = """\
# {name}:<一句话说明项目做什么>

## 开工必读
新会话开始任务前,先读 `docs/current-status.md`;同一会话内已读且未变化的文件不重读,
我说明文档或代码在会话外改过时再重读。
涉及结构改动时,再读 `docs/architecture.md` 和 `docs/decisions.md`。

## 环境与命令
- 环境:{env}
- 安装依赖:{install}
- 启动:<命令>
{test_block}
- 代码检查:<命令>

## 编码规则
- 语言/框架版本:<...>
- 风格:<命名、类型注解、格式化工具>
- 注释:只注释"为什么",不注释"是什么";注释语言:<中文/英文>
- 目录约定:<新文件放哪里>

## 禁止事项
- <不要改的文件/目录>
- <不要引入的依赖>

## 完成的定义
1. 已验证:我手动运行测试并告知结果,或你用简洁模式运行(没验证不能说"完成")
2. 没有无关改动
3. 改变了结构或做了设计取舍 → 在摘要里用一句话标出"待记录",阶段收工时同步更新 `docs/`

## 任务范围
- 任务过大或需要扩大范围时先停下告诉我,不擅自扩范围;可行时建议拆成几个可独立提交的小任务
- 中途冒出、当前任务不处理的想法,记入待办(阶段收工时写入 current-status.md),不在当前任务里顺手做

## 测试时机
- 改完代码后不自行运行测试:先汇报改动文件,并列出建议的测试范围和命令,然后等我指令
- 我会选择:让你在本会话用简洁模式运行、在独立测试会话中验证、或我在 IDE(如 PyCharm)手动运行后把结果贴给你;
  以我告知的结果为准;收到失败结果,先判断是代码、测试还是环境问题,再动手

## 任务完成流程
当我说"任务完成"时:
1. 确认测试结果:以我告知的结果为准;我没有提供结果、也没有指令你运行时,先问我,不自行运行;有失败或未验证范围先说明
2. 给改动摘要,末尾单列"待记录"(新的设计取舍、结构变化、新想法),没有则写"无"
3. 等我确认后再 commit(原则上只提交本任务的代码;能独立回退的任务单独提交,紧密依赖的小改动可合并提交)
4. 不更新 `docs/`,不询问文档更新;等我说"阶段收工"再统一处理

## 阶段收工流程
当我说"阶段收工"时(通常覆盖自上次收工以来完成的一个或多个任务),按顺序执行:
1. 确认测试范围和结果:默认常规回归;以我告知的结果为准,若我要你来跑,用简洁模式。
   有失败或未验证范围先说明,不要宣称全部通过。真实调用或付费测试须经我明确允许
2. 更新 `docs/current-status.md`:已完成、进行中、已知问题、下一步、进度清单(如有,打勾)、待办与想法都要更新;
   已完成的旧内容压缩成一两行;过长且有保留价值的详情移入 `docs/archive/`,当前状态保留摘要
3. 有新的设计取舍 → 追加 `docs/decisions.md`(含放弃的方案);结构变了 → 更新 `docs/architecture.md`
4. 把改动摘要给我看,等我确认后再 commit(本批尚未提交的代码和 docs 放同一个 commit;
   此前已逐个提交的任务不重复提交,提交信息写清楚本阶段做了什么)

我说"阶段收工(未完成)"时:不提交半成品,只在 `current-status.md` 的"进行中"写明做到哪一步、
已改文件、下一步,其他文档不动。
"""

# Python 项目的分层测试块
TEST_BLOCK_PY = """\
- 测试(分层,均用简洁模式):
  - 入口:`tests/README.md`;只读本次需要的一个模板,已有测试优先运行
  - 开发中:指定相关文件并保留筛选条件,如 `pytest -q --tb=short tests/unit/pure/test_xxx.py -m "not integration and not slow"`
  - 快速测试:`pytest -q --tb=short -m "not integration and not slow"`
  - 常规回归(默认收工,含本地设施):`pytest -q --tb=short -m "not slow"`
  - 完整测试(含 slow):`pytest -q --tb=short`;真实调用或付费测试须经我明确允许
  - 本地设施缺失时报告未验证范围,不要把快速测试通过说成常规回归通过"""

# 其他语言的分层测试块({cmd} 为探测到的测试命令)
TEST_BLOCK_GENERIC = """\
- 测试(分层,均用简洁模式):
  - 开发中:只跑与本次改动相关的测试,命令:<命令>
  - 阶段收工:常规回归命令待按实际测试工具确认,现有入口:{cmd}
  - 慢测试(真实调用模型/外部服务):仅在我明确要求时运行,不放进收工流程"""

PYTEST_INI = """\
[pytest]
addopts = --strict-markers
markers =
    integration: 需要本地数据库、容器或基础设施的测试
    slow: 真实模型或外部服务调用、付费或明显耗时的测试
"""

CLAUDE_MD = "@AGENTS.md\n"

TEST_CONFTEST = '''\
"""按标准目录补标记，避免漏标的真实调用进入常规回归。"""
from pathlib import Path

import pytest


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items):
    # 在 -m 筛选前补标记；模块导入已发生，禁止在模块顶层执行外部调用。
    tests_root = Path(__file__).resolve().parent
    for item in items:
        try:
            item_path = getattr(item, "path", None) or item.fspath
            relative = Path(item_path).resolve().relative_to(tests_root)
        except ValueError:
            continue
        layer = relative.parts[0]
        marker = "slow" if layer == "e2e" else "integration" if layer == "integration" else None
        if marker and item.get_closest_marker(marker) is None:
            item.add_marker(getattr(pytest.mark, marker))
'''

ARCHITECTURE_MD = """\
# 架构

> 只写稳定的、从代码里读不出来的内容。经常变的东西放 current-status.md。

## 项目结构
<目录树 + 每个目录一句话职责>

## 核心流程
<主要数据流 / 调用链,可用文字或 mermaid>

## 关键模块
- <模块名>:职责、输入输出、依赖谁

## 外部依赖
<数据库、第三方 API、模型服务及用途>
"""

STATUS_MD = """\
# 当前状态

最后更新:{today}  |  当前阶段:<名称>

> 只保留"现在"的状态,不写流水账。旧阶段内容压缩成几行,或移到 docs/archive/。

## 已完成
- <功能>:<一句话 + 关键文件路径>

## 进行中
- <任务>:<做到哪一步>

## 进度清单(可选)
> 有接口手册或路线图时保留,完成一项打勾一项;没有就删除本节。
- [ ] <手册章节 / 路线图项>

## 待办与想法
> 中途冒出、当前任务不处理的事项;做完或放弃后删除。
- <待办或想法>

## 已知问题
- <问题>:<现象、已尝试的方案>

## 下一步
1. <最优先>
2. <其次>

## 关键文件
- <路径>:<作用>
"""

DECISIONS_MD = """\
# 设计决策

> 每条记录:背景 → 选择 → 放弃的方案及原因 → 影响。
> "放弃的方案"最重要,避免 AI 反复提议已被否决的做法。

## D001 <决策标题>({today})
- 背景:<遇到什么问题>
- 选择:<选了什么>
- 放弃:<方案 B,因为…;方案 C,因为…>
- 影响:<后续要注意什么>
"""

# --------------------------------------------------------------------------
# 提示词(运行结束时打印)
# --------------------------------------------------------------------------

BOOTSTRAP_PROMPT = """\
请定位必要的代码和配置,把 AGENTS.md、docs/architecture.md、docs/current-status.md
中的 <...> 占位符填写完整;若生成了 tests/README.md,同时填写环境和已有测试入口。
无法确定的内容写"待确认"并列给我。
AGENTS.md 控制在 150 行内,只写代码里读不出来的信息。"""

NEW_SESSION_PROMPT = """\
请先阅读 AGENTS.md 和 docs/current-status.md。
本次任务:<一两句话>
要求:先给计划(含涉及文件和测试范围),我确认后再改代码。"""

# 同一会话内继续下一个任务(上下文还轻时,不必新开会话)
CONTINUE_PROMPT = """\
上一任务已提交/收工。
下一个任务:<任务描述>
沿用本会话已读的 AGENTS.md 和 docs/;如我在会话外改过文件,会另行说明。
要求:先给计划,我确认后再改代码。"""

# 验证:改完代码后 AI 不自行测试,由我选择方式
TEST_RUN_MAIN = "请在本会话用简洁模式运行 <测试文件/筛选条件>,只报结果和失败关键行。"
TEST_RESULT = "测试结果(来源:<主会话/测试会话/PyCharm>):<范围>。通过 <N>,失败 <N>,跳过 <N>。失败关键几行:<...>"

# 任务完成(轻量):测试已通过后提交代码,不更新 docs/
TASK_DONE = "任务完成。测试已通过(来源:<主会话/测试会话/PyCharm>)。请给改动摘要,我确认后 commit;不更新 docs/。"

WRAPUP_MANUAL = "阶段收工。我已跑过常规回归(unit + integration,不含 slow):通过"
WRAPUP_AI = "阶段收工。请用简洁模式运行常规回归(不含 slow),缺环境则说明未验证范围"
WRAPUP_SLOW = "阶段收工。我已运行完整测试(含 slow):通过;真实调用范围:<服务/样例数>"
WRAPUP_BATCH = "阶段收工。本批完成的任务:<任务1>、<任务2>。相关测试已由我运行:通过。请一次性更新 docs/,给摘要,我确认后 commit。"
WRAPUP_PARTIAL = "阶段收工(未完成)。今天先到这里:不提交半成品,请把进行中状态、已改文件、下一步写入 current-status.md。"


# --------------------------------------------------------------------------
# 环境探测(只用来预填命令,探测不到就留占位符)
# --------------------------------------------------------------------------

# 模板只提供必要结构；真实断言由项目行为决定，不生成空测试用例。
TEST_TEMPLATES = [
    ("unit", "pure", "A1/A2", "pure", "正常、边界、异常；无副作用；校验和序列化往返"),
    ("unit", "service", "B1/B4", "service", "业务规则成立与不成立；状态流转；权限与资源归属矩阵；副作用次数和幂等"),
    ("unit", "api", "B2", "api", "状态码、请求校验、鉴权、响应结构；按需检查分页和流式；替换外部依赖"),
    ("unit", "adapter", "C1a", "external", "请求参数、响应解析、超时/限流/错误映射；有界重试；mock 外部调用"),
    ("unit", "llm_node", "D1a", "llm", "假模型返回；路由分支、兜底、状态更新；格式错误、缺字段、空输出"),
    ("unit", "tool", "D3", "tool", "参数 schema、校验、返回结构、可读错误；按需检查截断、幂等和超时"),
    ("unit", "graph", "D2", "graph", "分支路由、状态更新、终止条件、异常降级；多会话隔离；使用假节点"),
    ("unit", "rag_fast", "D4a", "rag", "固定假向量；分块、去重、更新删除、权限过滤、空召回兜底和引用定位"),
    ("unit", "async", "E1", "runtime", "超时、取消、异常和资源释放；按需检查并发、幂等重试和流式顺序；不盲目 sleep"),
    ("unit", "config_cli", "E2/E3", "runtime", "临时环境和目录；配置缺失/非法/默认值；输入输出、退出码、重复运行"),
    ("integration", "repo", "B3", "db", "独立测试库；CRUD、约束、事务提交/回滚；按需验证迁移；禁止生产数据"),
    ("integration", "infra", "C2", "infra", "本地独立命名空间；读写往返；按需检查 TTL、队列语义、排序过滤和断连"),
    ("e2e", "live", "C1b/D1b/D4b/F3", "external、llm 或 rag", "先确认真实调用授权、样例数和预算；连通性或评测指标；记录模型/配置版本和基线"),
    ("e2e", "e2e_smoke", "F4", "smoke", "隔离环境真实主路径；准备、执行、断言、清理；确认调用范围、样例数和预算"),
]

TEMPLATE_PURPOSES = {
    "pure": "纯函数与数据校验",
    "service": "业务服务与权限",
    "api": "接口行为",
    "adapter": "外部服务适配",
    "llm_node": "LLM 节点快测",
    "tool": "智能体工具",
    "graph": "工作流编排",
    "rag_fast": "RAG 管线快测",
    "async": "异步与流式",
    "config_cli": "配置与命令行",
    "repo": "数据库持久层",
    "infra": "本地基础设施",
    "live": "真实调用与效果评测",
    "e2e_smoke": "端到端冒烟",
}

TESTS_README = """\
# 测试入口

- 环境：<填写解释器/环境及测试依赖安装命令；初始化脚本不会安装依赖>
- 从项目根目录运行；默认不允许真实外部调用或付费测试。
- 快速测试：`pytest -q --tb=short -m "not integration and not slow"`
- 常规回归：`pytest -q --tb=short -m "not slow"`（默认收工，需要本地设施）
- 完整测试：`pytest -q --tb=short`（先明确授权真实调用范围、样例数及预算）
- 手写 pytestmark 仍须保留；tests/conftest.py 在筛选前按路径兜底：e2e 补 slow，integration 补 integration。
- 其他路径不受兜底保护，真实调用仍须标 slow；新配置启用 --strict-markers 检查拼错的标记，不能检查漏标。
- 已有配置/钩子须手动合并后才能依赖这些保护，见初始化输出；不要覆盖已有 conftest.py。
- 标记筛选仍会收集测试：外部连接、密钥读取和可选依赖导入放在 fixture/用例内，不在模块顶层执行。
- 无测试、全部跳过和环境缺失都不能报告验证通过。

## 模块与现有测试入口
| 模块 | 测试文件/命令 | 环境要求 |
|---|---|---|
| <首次补测试后填写入口，不维护函数级清单> | <待确认> | <待确认> |

## 三种任务指令
已有测试优先运行；只读取本次相关代码及必要文件。

- 验证现有测试：验证 <对象>，运行 <测试文件及筛选条件>，只报结果和失败关键行。
- 补充测试：用 tests/templates/<层>/<模板>.py.tmpl 补充 <对象> 的 <覆盖缺口>，保存到 tests/<层>/<类别>/test_<名>.py，然后运行相关测试。
- 复现缺陷：用对象类别模板复现 <现象及预期>，确认因该缺陷失败后停下；主会话修复后重跑并检查相邻场景。

## 结果与排查
- 结果包含命令、通过/失败/跳过数量、未验证范围。失败先定性为代码、测试、环境或疑似 flaky。
- 大日志保存到 tmp/，只读取失败片段；同一失败无新证据时不反复重跑。
- 若使用独立测试会话，在 tmp/test-progress.md 追加：对象｜命令｜结果｜代码状态（提交号及未提交改动）｜一句话结论。
- 首次使用 tmp/ 前，在项目 .gitignore 手动加一行 `tmp/`；初始化不会改写已有 .gitignore。
- 只清理自己创建的资源，失败也要清理；输出和测试数据不得包含密钥或个人敏感信息。

## 样例与模板
- 模板索引：tests/templates/README.md；只读取选中的模板，不扫描全部模板。
- 复制时才创建真实目录；沿用现有布局，不自动添加 __init__.py。
- 默认导入模式下，无包目录的测试文件名保持全仓库唯一，如 test_order_service.py、test_order_checkout_smoke.py；已有 importlib/包导入方案沿用其约定。
- fixtures/<领域>/<对象>_cases.json 按需创建；样例带稳定 id、预期结果及版本说明，不含密钥/个人信息。
- 修改提示词、模型或检索逻辑时检查样例有效性；失效样例说明原因，不为通过测试随意改期望。
"""


def build_test_files(root: Path):
    """生成完整索引和十四个按需读取的模板。"""
    files = {
        root / "tests" / "README.md": TESTS_README,
        root / "tests" / "conftest.py": TEST_CONFTEST,
    }
    rows = []
    for layer, name, category, target, coverage in TEST_TEMPLATES:
        marker = "integration" if layer == "integration" else "slow" if layer == "e2e" else "无"
        relative = f"{layer}/test_{name}.py.tmpl"
        content = (
            f"# 类别：{category}\n# 层次：{layer}\n# 目标目录：tests/{layer}/{target}/\n"
            f"# 标记：{marker}\n# 核心覆盖：{coverage}\n"
            "# 只选择与本对象相关的覆盖项；优先追加到现有测试文件。\n"
            "# 替换真实 import 并写具体断言；不要保留占位测试或无断言用例。\n"
            "# 默认导入模式且无包目录时，测试文件名保持全仓库唯一；沿用已有导入方案。\n"
            "# 有副作用时用 fixture 的 yield/finally 清理自己创建的资源，失败也清理。\n"
            "# 检查日志、错误和数据不含敏感信息；连接与可选依赖放 fixture 内。\n"
            "import pytest\n"
        )
        if marker != "无":
            content += f"\npytestmark = pytest.mark.{marker}\n"
        if name == "async":
            content += "\n# 按项目现有方案：IsolatedAsyncioTestCase 或已安装的异步测试插件；不自动新增依赖。\n"
        if name == "live":
            content += "\n# 连通性验证与效果评测分别写断言；F3 使用相同样例及指标比较改前/改后结果。\n"
        files[root / "tests" / "templates" / relative] = content
        rows.append(f"| {category} | {TEMPLATE_PURPOSES[name]} | {relative} | tests/{layer}/{target}/ | {marker} |")
    files[root / "tests" / "templates" / "README.md"] = (
        "# 测试模板索引\n\n先查 tests/README.md 中的已有测试，只读取本次需要的一个模板。\n\n"
        "| 类别 | 用途 | 模板（相对此目录） | 目标目录 | 标记 |\n|---|---|---|---|---|\n"
        + "\n".join(rows)
        + "\n\nF1 缺陷复现：使用对象模板，先确认失败，再修复并转绿。\n"
        "F2 特征测试：使用对象模板，固定当前可观察行为；疑似缺陷单独记录，避免当成正确需求。\n"
        "F3 依赖升级按受影响对象选模板；模型/提示词/检索效果变更复用 live 做前后对比。\n"
        "\n复制到目标 test_*.py 后填写断言再运行；.py.tmpl 不被 pytest 默认收集。\n"
        "模板语法检查用 compile；pytest --collect-only 不能验证 .tmpl 文件语法。\n"
        "不要为占位内容生成 skip 测试；模板存在不代表已有测试覆盖。\n"
    )
    return files

def has_pytest_config(root: Path) -> bool:
    """项目里是否已有 pytest 配置。"""
    if (root / "pytest.ini").exists():
        return True
    if (root / ".pytest.ini").exists():
        return True
    for name, marker in (("pyproject.toml", "[tool.pytest"),
                         ("setup.cfg", "[tool:pytest"),
                         ("tox.ini", "[pytest]")):
        f = root / name
        if f.exists():
            try:
                if marker in f.read_text(encoding="utf-8", errors="ignore"):
                    return True
            except Exception:
                pass
    return False


def detect_env(root: Path):
    """返回 (env, install, test_block, is_python)。"""
    env, install = "<conda activate xxx / venv / node 版本>", "<命令>"
    test_block = TEST_BLOCK_GENERIC.format(cmd="`<命令>`")
    is_python = False

    if (root / "environment.yml").exists() or (root / "environment.yaml").exists():
        env = "Conda(见 environment.yml);激活:`conda activate <env名>`"
        install = "`conda env update -f environment.yml`"
        test_block, is_python = TEST_BLOCK_PY, True
    elif (root / "pyproject.toml").exists():
        env = "Python(见 pyproject.toml)"
        install = "`pip install -e .`"
        test_block, is_python = TEST_BLOCK_PY, True
    elif (root / "requirements.txt").exists():
        env = "Python(见 requirements.txt)"
        install = "`pip install -r requirements.txt`"
        test_block, is_python = TEST_BLOCK_PY, True
    elif (root / "package.json").exists():
        env = "Node.js(见 package.json)"
        install = "`npm install`"
        cmd = "`npm test --silent`"
        try:
            scripts = json.loads((root / "package.json").read_text(encoding="utf-8")).get("scripts", {})
            if "test" not in scripts:
                cmd = "`<命令>`"
        except Exception:
            pass
        test_block = TEST_BLOCK_GENERIC.format(cmd=cmd)
    elif (root / "go.mod").exists():
        env, install = "Go(见 go.mod)", "`go mod download`"
        test_block = TEST_BLOCK_GENERIC.format(cmd="`go test ./...`")
    elif (root / "Cargo.toml").exists():
        env, install = "Rust(见 Cargo.toml)", "`cargo fetch`"
        test_block = TEST_BLOCK_GENERIC.format(cmd="`cargo test -q`")
    elif any(path.resolve() != Path(__file__).resolve() for path in root.glob("*.py")):
        env, install = "Python(版本待确认)", "<按项目依赖配置确认>"
        test_block, is_python = TEST_BLOCK_PY, True

    return env, install, test_block, is_python


# --------------------------------------------------------------------------
# 写文件
# --------------------------------------------------------------------------

def write_file(path: Path, content: str, force: bool, dry_run: bool, root: Path = None):
    shown = path.relative_to(root) if root and root in path.parents else path
    if path.exists() and not force:
        print(f"  跳过(已存在)  {shown}")
        return
    action = "覆盖" if path.exists() else "创建"
    print(f"  {action}          {shown}")
    if dry_run:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        stream.write(content)


def write_global_files(force: bool, dry_run: bool):
    """全局输出与项目生成分离，供独立模式和组合模式复用。"""
    print("\n全局配置:" + ("(--force:将覆盖已有全局文件)" if force else "(已有文件不会被覆盖)"))
    home = Path.home()
    write_file(home / ".codex" / "AGENTS.md", GLOBAL_MD, force, dry_run)
    write_file(home / ".claude" / "CLAUDE.md", GLOBAL_CLAUDE_MD, force, dry_run)


def main():
    parser = argparse.ArgumentParser(description="在项目中生成 AI 协作文档体系(AGENTS.md + docs/)")
    parser.add_argument("path", nargs="?", default=".", help="项目目录,默认当前目录")
    parser.add_argument("-n", "--name", help="项目名,默认取目录名")
    parser.add_argument("--force", action="store_true", help="覆盖已存在的文件(含全局文件)")
    global_modes = parser.add_mutually_exclusive_group()
    global_modes.add_argument("--global", dest="glob", action="store_true",
                        help="额外生成全局配置:~/.codex/AGENTS.md(真实内容)+ ~/.claude/CLAUDE.md(引用它)")
    global_modes.add_argument("--global-only", action="store_true",
                              help="只生成全局配置;--force 仅覆盖全局文件,不生成项目文件")
    parser.add_argument("--dry-run", action="store_true", help="只预览,不写入")
    parser.add_argument("--test-templates", choices=("full", "none"), default="full",
                        help="Python 项目默认生成十四个模板;none 跳过测试入口和模板")
    parser.add_argument("--python", action="store_true", help="将空项目明确指定为 Python 项目")
    args = parser.parse_args()

    if args.global_only:
        write_global_files(args.force, args.dry_run)
        print("\n全局配置处理结束;未生成或修改项目文件。")
        return

    root = Path(args.path).expanduser().resolve()
    if not root.is_dir():
        sys.exit(f"错误:目录不存在:{root}")

    name = args.name or root.name
    today = datetime.date.today().isoformat()
    env, install, test_block, is_python = detect_env(root)
    if args.python:
        if not is_python:
            env, install = "Python(版本待确认)", "<按项目依赖配置确认>"
        test_block, is_python = TEST_BLOCK_PY, True

    print(f"项目目录:{root}")
    print(f"项目名:  {name}")
    if args.dry_run:
        print("(预览模式,不会写入任何文件)")
    print()

    files = {
        root / "AGENTS.md": AGENTS_MD.format(name=name, env=env, install=install, test_block=test_block),
        root / "CLAUDE.md": CLAUDE_MD,
        root / "docs" / "architecture.md": ARCHITECTURE_MD,
        root / "docs" / "current-status.md": STATUS_MD.format(today=today),
        root / "docs" / "decisions.md": DECISIONS_MD.format(today=today),
        root / "docs" / "archive" / ".gitkeep": "",
    }
    # 即使使用 --force，也不改已有 pytest 配置和 conftest.py。
    if is_python and not has_pytest_config(root):
        files[root / "pytest.ini"] = PYTEST_INI
    if is_python and args.test_templates == "full":
        files.update(build_test_files(root))

    for path, content in files.items():
        if path == root / "tests" / "conftest.py":
            if path.exists():
                print("  请检查并手动合并 tests/conftest.py 的路径补标记钩子(已有文件不覆盖)")
            write_file(path, content, False, args.dry_run, root)
        else:
            write_file(path, content, args.force, args.dry_run, root)

    if is_python:
        print("\n请确认 pytest 配置注册 integration/slow,且 addopts 含 --strict-markers;已有配置不修改。")
        print("旧项目需手动合并 AGENTS.md 的测试命令/收工流程及已有测试入口,不要用 --force 升级。")
        print("模板与占位符不代表测试覆盖;未安装 pytest 时需按项目约定自行安装。")
    if is_python and args.test_templates == "none":
        print("已跳过测试入口和模板;AGENTS.md 中的测试入口请按已有布局填写。")

    if args.glob:
        write_global_files(args.force, args.dry_run)

    print("\n完成。使用顺序:")
    print("  1. 第一次会话(只此一次),让 AI 填写占位符:\n")
    print("     " + BOOTSTRAP_PROMPT.replace("\n", "\n     "))
    print("\n  2. 每个任务的开场(新会话的第一条消息):\n")
    print("     " + NEW_SESSION_PROMPT.replace("\n", "\n     "))
    print("\n  3. 验证:AI 改完代码后会停下汇报,不自行测试;你选一种方式(大测试用独立测试会话或 IDE 手动):\n")
    print("     让主会话测试: " + TEST_RUN_MAIN)
    print("     结果带回主会话: " + TEST_RESULT)
    print("\n  3b. 任务完成(每个任务一次,测试通过后只提交代码,不更新 docs/):\n")
    print("     " + TASK_DONE)
    print("\n  4. 阶段收工(一批任务做完或需要收尾时,更新 docs/,按情况选):\n")
    print("     手动测试:  " + WRAPUP_MANUAL)
    print("     AI 简洁测: " + WRAPUP_AI)
    print("     含慢测试:  " + WRAPUP_SLOW)
    print("     批量收工:  " + WRAPUP_BATCH)
    print("     中途收尾:  " + WRAPUP_PARTIAL)
    print("\n     测试有失败时,把失败用例的关键几行贴在后面。")
    print("     AI 会按 AGENTS.md 里的『阶段收工流程』更新文档,给你摘要,确认后再 commit。")
    print("\n  5. 收工后上下文还轻,在同一会话继续下一个任务(不必新开会话):\n")
    print("     " + CONTINUE_PROMPT.replace("\n", "\n     "))
    print("\n  收工与换会话是两件事:只有上下文变重或 AI 开始忘约定时才新开会话。")
    print("  完整任务模板见配套手册 ai-workflow-guide.md 第四节;初始化器不会把完整手册复制到目标项目。")

if __name__ == "__main__":
    main()
