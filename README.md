# AI-Native-template

AI 原生开发工作流模板：**后端线（13 Skill）+ 前端线（3 Skill）+ Rule + 项目画像 + Golden 样例 + 校验脚本**，把「需求 → 设计 → 代码 → 测试 → QA 验收」做成可重复、可审计的流程。

> 新项目 / 存量项目均可接入；AI 负责执行，人只在画像定稿、条件配置确认、分发裁剪等固定介入点决策。

---

## 快速导航

| 我想… | 读这份 |
|--------|--------|
| 把工作流接入项目 | [快速开始](#快速开始) |
| 了解整体流水线 | [工作流全景](#工作流全景) |
| 查某个 Skill 的触发/产出 | [Skill 体系](#skill-体系) |
| 查 EPIC / JSD / DD / TS 等工件 | [工件速查](#工件速查) |
| 看目录结构 | [目录职责](#目录职责) |
| 准备或登记公共基础库 | [公共基础库登记与适配指南](backend/docs/methodology/common-foundation-migration.md) |
| 日常使用（后端） | [backend/USAGE.md](backend/USAGE.md) |
| 日常使用（前端） | [frontend/USAGE.md](frontend/USAGE.md) |

---

## 快速开始

接入分两种方式，选一种即可；两种方式最终都会走完下面的「手动接入」步骤。

### 方式一：AI 辅助接入

- 在模板仓内启动 AI：*「读取 AGENTS.md，按「接入引导」引导我接入，目标项目：`<项目路径>`」*
- 在目标项目内启动 AI：*「从 `<模板仓路径>` 按 AGENTS.md「接入引导」把工作流接入到本项目」*

AI 会读取模板仓的接入引导，带你走完手动步骤；你只在画像定稿、条件配置确认、分发裁剪等介入点做决策。

### 方式二：手动接入

新项目与存量项目同法：

1. **引入**：把 AI-Native 工程放到项目的根目录下、**不带 `.git`**，放入后目录名保持为 `AI-Native/`。存量项目原有代码与目录不动，用 [templates/AGENTS.template.md](templates/AGENTS.template.md) 生成项目根 `AGENTS.md`（填完占位符）；存量项目已有 `AGENTS.md` 时进行整合。
2. **接入（零全局替换，只填配置层）**：通用 `skills/` 与通用 `rules/` 均已抽象化，**无需对工作流正文做全局字符串替换**。后端按 [backend/MIGRATION.md](backend/MIGRATION.md) §一（立项 Epic 编号 → 填画像与 13 项选型 → 适配条件 Rule 与 Hook 路径 → 重写 Golden → 分发与接入审查）；前端按 [frontend/MIGRATION.md](frontend/MIGRATION.md)。

> 模板仓根 [AGENTS.md](AGENTS.md) 是模板仓入口，**不要直接复制**到目标项目；目标项目用 `templates/AGENTS.template.md` 生成自己的入口。

---

## 详细使用说明

| 线 | 手册 | 包含 |
|----|------|------|
| 后端 | [backend/USAGE.md](backend/USAGE.md) | 前置条件、工作流环节选择、工作流 Epic 演示、执行节奏、AI 停下时怎么办 |
| 前端 | [frontend/USAGE.md](frontend/USAGE.md) | 三段流水线、执行节奏与子代理调度、提示词 Demo、端到端示例、反模式 |

建议接入完成后阅读，作为日常开发的操作手册。

---

## 工作流全景

把「需求 → 设计 → 代码 → 测试 → 验收」拆成一组按序衔接的 Skill 流水线：每个环节的产出落盘为文档契约（Story / DD / TS / OpenAPI），作为下一环节的输入；流程由 AI 执行，人在 Story、阶段工件与代码三道独立审查把关。后端线与前端线各一套完整流水线，经 handoff 契约衔接。

```text
── backend/（后端线，消费业务需求）──────────────────────────
业务原始需求 / PRD
  → journey-scenario-design   → JSD（用户旅程 + 场景矩阵，AC 完备性源头）
  → EPIC 卡                   → 来源：PRD 提炼，或由 JSD 起草（人确认）；两条入口见下
  → high-level-design         → HLD（微服务边界/通信矩阵/数据归属/建议 Story）
  → story-splitting           → STORY 卡（AC/BR + 跨服务依赖拓扑 + 迭代计划）
  → detail-design             → DD + 对外/内部接口契约 + schema/DDL + 代码骨架 + 测试策略
  → test-spec-alignment       → TS（用例级测试规格，编码前）
  → feature-coding            → 目标微服务代码 + 测试（TDD，全绿）
  → 独立代码审查（rules/code-review.md）→ 对话内闭环，不落盘报告（commit/IT 前）
  → integration-test-design   → 单服务 *IT / *ScenarioIT（独立容器 DB，下游微服务模拟隔离）
  QA / 跨服务验证专线：qa-acceptance-case-design → api-blackbox-test（跨服务主链路） → test-data-design
  旁路：bugfix（七步闭环） / legacy-test-migration（存量用例改造）

        │  detail-design 定稿 OpenAPI → api-handoff 发布 handoff 包
        ▼
── frontend/（前端线，消费后端契约）────────────────────────
后端 OpenAPI handoff（docs/handoff/，超大 YAML 按 operationId 局部读）
  → frontend-story-splitting  → STORY-FE-*.md（AC + 本卡 operationId 范围）→ [按需] 轻量只读核对（对话闭环，不落盘）
  → frontend-detail-design    → DD-FE-*.md（200–350 行：状态机、组件树、AC→operationId 映射；主会话薄调度派执行子代理）→ [按需] 轻量只读核对
  → frontend-feature-coding   → pages/components/services + 分层测试（TDD，主会话薄调度硬红线 + 前端 3 档子代理）
  → 独立代码审查（rules/code-review.md）→ 对话内闭环，不落盘报告 → 收尾全量回归（与 L3 R2 并行）→ Story 置「已完成」
```

### 两个入口

后端线开始时，按手上已有资产选入口：

- **JSD 先行**：手上只有想法（口头需求 / PRD 草稿 / 原型链接），还没整理成 Epic 卡 → 先用 `journey-scenario-design` 把「用户会怎么用、每一步正常和出错时分别怎样」写清楚（这就是 JSD），缺的 Epic 卡也由它一并补出（范围由你确认）。
- **EPIC 先行**：手上已有 PRD 定稿或 Epic 卡，需求已经比较清楚 → 直接用 `high-level-design` 出概要设计；如果 Epic 卡里用户怎么用的描述只有一两句话，先让 `journey-scenario-design` 补全，再出概要设计。

两线可独立接入（只用前端线时，handoff 包直接向你的后端团队索取）。方法论见 [backend/docs/methodology/](backend/docs/methodology/) 与 [frontend/docs/methodology/](frontend/docs/methodology/)。

---

## Skill 体系

### 四类入口

| 类别 | Skill | 什么时候进 |
|------|-------|-----------|
| 主线 7 环 | JSD → HLD → Story → DD → TS → feature-coding → IT | 新需求、改需求 |
| QA 专线 3 环 | qa-acceptance-case-design → api-blackbox-test → test-data-design | 提测 / 发版验收 |
| 交接 1 环 | api-handoff | 前端要开工 / operation 语义变更后 |
| 旁路 2 环 | bugfix / legacy-test-migration | 缺陷 / 存量用例 |
| 前端 3 环 | frontend-story-splitting → frontend-detail-design → frontend-feature-coding | 前端页面 |

主线是菜单不是必经路：入口由手上已有资产决定。

### 完整清单

- **后端线（13 个）**：见 [backend/Skill清单与栈依赖.md](backend/Skill清单与栈依赖.md)（触发时机、输入/产出、栈依赖、裁剪建议）。
- **前端线（3 个）**：见 [frontend/README.md](frontend/README.md)（三段流水线）。

> Golden 约定见 [backend/docs/methodology/golden.md](backend/docs/methodology/golden.md)。

---

## 工件速查

读到不懂的缩写查这张表（后端工件相对**项目根** `docs/`；前端工件相对**前端工程根** `docs/`）：

| 缩写 | 全称 | 干什么用的 | 存在哪 | 谁产出 |
|------|------|-----------|--------|--------|
| EPIC | Epic 卡 | 这次要做的业务能力：为什么做、包含哪些功能、涉及哪些概念、用户怎么走一遍、不做什么 | `docs/requirements/epics/` | 人从 PRD 提炼，或 JSD 完成后由 AI 补齐 |
| JSD | 旅程与场景设计 | 用户从进入到完成的每一步，以及每步顺利 / 出错时分别怎样 | `docs/requirements/epics/` | journey-scenario-design |
| HLD | 概要设计 | 这件事拆进哪些模块、模块之间怎么配合、对外大体有哪些接口 | `docs/design/epics/` | high-level-design |
| STORY | 需求卡 | 一张卡要交付什么、怎样算做完、卡与卡之间谁先谁后 | `docs/requirements/{Epic编号}/` | story-splitting |
| DD | 详细设计 | 接口字段级定义、表结构和建表语句、类方法骨架、调用顺序 | `docs/design/{Epic编号}/` | detail-design |
| SUMMARY | 实现汇总（可选） | Story 落地文件、AC 追溯与测试结果（默认对话输出，按需落盘） | `docs/design/summaries/` | feature-coding（可选） |
| TS | 测试规格 | 每条验收条件由哪个测试覆盖、在哪一层测、哪些外部依赖要模拟 | `docs/test-spec/{Epic编号}/` | test-spec-alignment |
| AC-STORY | 验收用例 | 给人照着操作的清单：点哪里、应该看到什么 | `docs/qa/{Epic编号}/` | qa-acceptance-case-design |
| DP | 数据画像 | 测试前环境里要准备哪些数据，附造数和清理脚本 | `docs/qa/data-profiles/` | test-data-design |
| FIX | 修复报告 | 这个 bug 为什么出现、改了什么、影响哪些地方 | `docs/qa/{Epic编号}/` | bugfix |
| ARCHIVE | 阶段归档摘要（可选） | 这个 Epic 交付了什么、关键决策、遗留项 | `docs/archive/ARCHIVE-{Epic编号}-summary.md` | Epic 收尾（可选） |
| STORY-FE / DD-FE | 前端需求卡 / 前端详设 | 页面要做什么、调用哪些后端接口；页面有哪些状态、组件怎么拆 | 前端工程根 `docs/{requirements,design}/` | frontend-story-splitting / frontend-detail-design |

> 每类工件的「标准长什么样」见各 `_golden/` 目录中的样例；独立只读审查全程在对话 / 子代理消息内闭环，**不落盘 `docs/reviews/` 报告文件**。

---

## 目录职责

模板仓按「根 / 后端线 / 前端线」组织；目标项目接入后，业务代码留在项目根，工作流资产在 `AI-Native/`。

| 目录 | 职责 |
|------|------|
| `templates/` | 目标项目根 `AGENTS.md` 模板（`AGENTS.template.md`） |
| `backend/skills/`（13）+ `frontend/skills/`（3） | Skill（自包含：SKILL.md + templates/ + references/） |
| `backend/rules/`（16）+ `frontend/rules/`（5） | 编码与文档规范（纯 markdown；「规范听 Rule，流程听 Skill」） |
| `{backend,frontend}/architecture/system-landscape.md` | 各线**项目画像（接入必填）**：项目层事实唯一定义处 |
| `backend/reference/` | 后端通用工程指南（幂等、内存安全 IO、定时任务、统一响应） |
| `{backend,frontend}/glossary/` | 领域词表（前端与后端对齐的子集） |
| `frontend/docs/handoff/` | 前后端契约交接区（openapi 快照 + VERSION pin + stories-index） |
| `{backend,frontend}/docs/methodology/` | 方法论与 Skill 设计说明（含测试线总设计） |
| `backend/docs/training/` | 培训课件（黑盒选例、白盒分层、存量迁移） |
| `backend/docs/**/` | 模板内仅 `_golden/` 样例与方法论文档（`methodology/`、`agile/`、`training/`）；其余空目录为结构占位，**接入后工件落项目根 `docs/`**（requirements/design/test-spec/qa/api/schema/archive，不再创建 `docs/reviews/`），不要写进线根（`AI-Native/{线}/`）空目录；前端同理（前端工程根 `docs/`） |
| `backend/templates/` | 可选 Epic 归档摘要模板（Epic 交付计划模板随 `story-splitting` 自包含；审查在对话内闭环，不再维护审查报告模板） |
| `backend/hooks/` | 机制化强制 Hook（公共代码保护 / diff 超限 / 漏测提醒） |
| `{backend,frontend}/scripts/validate-skills.sh` | 各线资产完整性校验（frontmatter + 引用可达 + 坏链检测） |
| `backend/scripts/epic_registry.py` | Epic 编号门禁、版本总览生成（`--write`）与进度指引（`--status`）；不设 `config/current-sprint` |
| `backend/scripts/gen_code_map.py` | 轻量代码地图扫描脚本（纯标准库，多服务通用）：1 秒输出路由/模块/表/DDL/枚举/契约签名与样板，支持 `--stdout [--service]` 即时直查（推荐）与 `--write`/`--check` 可选本地派生索引 |
| `backend/scripts/merge_openapi_delta.py` + `openapi_ops.py` | OpenAPI 3.0.3 确定性增量合并与共享校验底库（支持同 path 追加新 method、2/4 空格自适应、零 Tab、全量 `$ref` 零悬空与 `operationId` 唯一） |

> 系统画像与词表模板不在 `templates/`：分别是 `backend/architecture/system-landscape.md`、`backend/glossary/domain-glossary.md`；Skill 直接读这两个路径，`templates/` 只放需要生成到目标项目根的文件。

---

## 设计原则

- **单点维护**：项目事实只在各线 `system-landscape.md` 定义，Skill 与 Rule 引用不复制。
- **缺口三分法**：阻断（问用户）/ 可补充（`[AI推断]` 标注）/ 提醒（记录），AI 不静默猜。
- **契约单向流**：后端定契约 → handoff → 前端消费；前端永远不直接改 OpenAPI。
- **机械与语义分工**：确定性检查交给脚本（validate-skills、hooks、构建测试）；语义与风险交给 Skill 流程与独立只读审查（Story 门禁见 [backend/rules/story-review.md](backend/rules/story-review.md)；代码审查见 [backend/rules/code-review.md](backend/rules/code-review.md)，均在对话 / 子代理消息内闭环，严禁落盘 `docs/reviews/` 报告）。
- **同场景只写一遍**：Java 白盒守代码逻辑（PR 门禁），Python 黑盒守部署环境（发版门禁），见 [backend/docs/methodology/test-line.md](backend/docs/methodology/test-line.md)。
- **Golden 教学**：每类工件带标准样例（`_golden/`），「写一个 Golden，不是拷一个 Golden」——接入项目时应重写为本项目真实样例。
