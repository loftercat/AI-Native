# AI-Native 工作流模板

让 AI 按固定流程把需求做成代码：从需求文档出发，依次产出设计、需求卡、代码和测试，每一步你审核后再进入下一步。

- 新项目、已有代码的项目都能接入。
- 后端支持单体和微服务两种结构，接入时按你的结构只装对应的一套内容。
- 接入只需要对 AI 说一句话；AI 只在拿不准的地方问你。

---

## 快速开始

一共三步，其余都由 AI 完成。

| 步骤 | 你要准备什么 | 你要做什么 |
|------|--------------|------------|
| 第一步：准备技术约定 | 项目技术约定（可选，一个项目做一次） | 按模板填答案 |
| 第二步：接入 | 项目路径、模板仓位置、技术约定的路径 | 说一句话；AI 有拿不准的才问你 |
| 第三步：开发需求 | 需求文档（PRD） | 在每个环节审核 AI 的产出，回答它停下来问的问题（每个需求重复一遍） |

### 第一步：准备技术约定

技术约定写清楚整个系统怎么写代码，一次写好，之后偶尔更新。复制 [templates/项目技术约定模板.md](templates/项目技术约定模板.md) 到你的项目里，按里面的问题填答案：

- **第一部分（必须）**：系统是单体还是微服务；代码仓怎么组织、怎么定版本号；模块或服务之间怎么调用；数据访问用什么、主键怎么生成、删除怎么做；接口返回什么格式、错误码怎么处理。
- **第二部分（可选）**：编码、数据库、测试等 9 份规范。不填就用模板自带的默认规范；已有现成规范文档的，填上文档路径即可。
- **第三部分（可选）**：消息队列、定时任务防重、链路追踪等几项选型，以及 Redis、Elasticsearch、对象存储这类模板没覆盖的技术，写清用途和用法要求。

已有代码的项目可以不准备：第一部分 AI 会先从代码和基座里读，读不出来再问你。

**不用写的**：每个需求的技术方案（模块划分、接口、表结构）。这部分由工作流从 PRD 产出，你只需审核。

### 第二步：接入

> 把 AI-Native 工作流接入 `<项目路径>`，模板仓在 `<地址或本地路径>`，技术约定在 `<文档路径>`

没有技术约定就去掉最后半句。基座不用给路径：项目只写基座坐标和版本（根 POM 的父 POM，或技术约定「基座」一行），本机没有基座仓时接入脚本会按坐标从私服拉基座发版时附带的文档包（SNAPSHOT 不拉）；拉不到（离线、基座还没发文档包）再加一句「基座在 `<基座仓路径>`」。AI 会读你的项目、基座和技术约定，用几行话告诉你它读到了什么。全部来自你写的或从代码、基座里读到的，接入直接完成；有它推断的、对不上的或找不到答案的，它只问那几件事。不需要自己看文档或跑命令。

完成时 AI 会给你一份验收清单，逐个技能写明现在能不能用、第一次用到时还会先问什么。不需要先写一张需求卡来验证。接入完成后**开一个新会话**再开始第三步：技能只在会话启动时加载，接入用的那个会话调不到。

### 第三步：开发需求

> 用 journey-scenario-design 把 `<PRD 路径>` 展开成 JSD

之后按下面的 [工作流全景](#工作流全景) 一步步往下走。不知道下一步时说「看一下现在的进度和下一步」。

走的过程中 AI 会不时停下来问一两个问题，比如某个模块负责什么、缓存怎么用。这是正常的：接入时只定了开工必需的内容，其余用到时再问，答案会写回项目画像，下次不再问。

---

## 工作流全景

> 每一步在哪触发、为什么停、用哪个检查脚本：见 [工作流地图 WORKFLOW-MAP.md](WORKFLOW-MAP.md)。

```text
PRD → 旅程与场景 → Epic → 概要设计 → 拆需求卡 → 详细设计 → 测试规格 → 编码 → Epic 收尾复核
```

| 环节 | 技能 | 做什么 | 产出 |
|------|------|--------|------|
| 旅程与场景 | journey-scenario-design | 把 PRD 展开成用户每一步怎么走、顺利和出错时分别怎样 | JSD；缺 Epic 卡时一并起草 |
| 概要设计 | high-level-design | 这个 Epic 落在哪些模块或服务、彼此怎么配合 | HLD 与建议的需求卡清单 |
| 拆需求卡 | story-splitting | 拆成一张张可交付的卡，写清怎样算做完、先后顺序 | STORY 卡 |
| 详细设计 | detail-design | 接口字段、表结构、类与方法骨架 | DD、接口文档、建表脚本 |
| 测试规格 | test-spec-alignment | 每条验收条件由哪个测试覆盖 | TS |
| 编码 | feature-coding | 先写测试再写实现，测试规格里的定点集成测试一起写，全部通过 | 代码、单元测试和本卡集成测试 |
| Epic 收尾复核 | integration-test-design | 一个 Epic 的卡都做完后，补集成测试缺口和跨卡链路 | 缺口清单与补充的集成测试 |

**从哪一步开始**：手上只有想法或 PRD 草稿，从旅程与场景开始；已经有写清楚的 Epic 卡，直接从概要设计开始。手上已经有 HLD、需求卡、详设等其他资产时，对照 [backend/USAGE.md](backend/USAGE.md)「工作流环节选择」。

**其他技能**：

| 什么时候 | 技能 |
|----------|------|
| 编码完成后、提测或发版前验收 | qa-acceptance-case-design（只写部署态增量的验收用例）→ api-blackbox-test（部署后接口测试）→ test-data-design（测试造数） |
| 前端要开工 | api-handoff（把后端接口文档交给前端） |
| PRD 改了、给已有 Epic 追加需求 | 先按 `backend/rules/change-intake.md` 分大小：小变更一张增量卡直接编码，大变更回完整流程 |
| 修缺陷 | bugfix |
| 改造存量测试 | legacy-test-migration |
| 前端页面（微信小程序） | frontend-story-splitting → frontend-detail-design → frontend-feature-coding |

每个技能的触发时机、输入与产出见 [backend/Skill清单与栈依赖.md](backend/Skill清单与栈依赖.md)，前端见 [frontend/README.md](frontend/README.md)。

---

## 工件速查

读到不懂的缩写查这张表。后端工件放在项目根 `docs/` 下，前端工件放在前端工程根 `docs/` 下。

| 缩写 | 是什么 | 放在哪 |
|------|--------|--------|
| EPIC | 一项业务能力：为什么做、做哪些、不做什么 | `docs/requirements/epics/` |
| JSD | 旅程与场景：用户每一步怎么走，顺利和出错时分别怎样 | `docs/requirements/epics/` |
| HLD | 概要设计：拆进哪些模块、模块之间怎么配合 | `docs/design/hld/` |
| STORY | 需求卡：交付什么、怎样算做完、和其他卡的先后 | `docs/requirements/{Epic编号}/` |
| DD | 详细设计：接口字段、表结构、类方法骨架 | `docs/design/{Epic编号}/` |
| TS | 测试规格：每条验收条件由哪个测试覆盖 | `docs/test-spec/{Epic编号}/` |
| AC-STORY | 验收用例：给人照着点的操作清单 | `docs/qa/{Epic编号}/` |
| DP | 测试数据：环境里要准备哪些数据，附造数和清理脚本 | `docs/qa/data-profiles/` |
| FIX | 修复报告：为什么出错、改了什么、影响哪些地方 | `docs/qa/{Epic编号}/` |
| STORY-FE / DD-FE | 前端需求卡 / 前端详细设计 | 前端工程根 `docs/` |

可选工件：SUMMARY（实现汇总，`docs/design/summaries/`）、ARCHIVE（Epic 收尾摘要，`docs/archive/`）。

---

## 适用范围

| 方面 | 支持 |
|------|------|
| 后端 | Java + Spring，HTTP 接口，关系型数据库；单体或微服务 |
| 前端 | 微信小程序原生 |
| 工作方式 | 按需求卡迭代 |

其他语言的项目能装上，但代码探测和默认规范按 Java 写，编码、测试类技能要先换成你们自己的规范。

---

## 想了解更多

| 我想… | 看这里 |
|-------|--------|
| 日常怎么用后端线 | [backend/USAGE.md](backend/USAGE.md) |
| 日常怎么用前端线 | [frontend/USAGE.md](frontend/USAGE.md) |
| 看 9 份技术规范各管什么、怎么换成自己的 | [backend/standards/README.md](backend/standards/README.md) |
| 准备或登记公司基座、公共库 | [公共基础库登记与适配指南](backend/docs/methodology/common-foundation-migration.md) |
| 看方法论 | [backend/docs/methodology/](backend/docs/methodology/)、[frontend/docs/methodology/](frontend/docs/methodology/) |

---

## 给维护者

本节写给维护模板的人，使用者不用读。

### 三层分工

| 层 | 位置 | 放什么 | 接入时怎么处理 |
|----|------|--------|----------------|
| 流程规则 | `backend/rules/`、`frontend/rules/` | 怎么写卡、怎么审查、怎么修缺陷 | 不改 |
| 技术规范 | `backend/standards/` | 9 个固定槽位：架构边界、工程结构、编码、数据库与持久化、响应与错误码、依赖管理、单元测试、集成测试、基座接入 | 有项目规范就接管，没有用默认 |
| 项目画像 | `{backend,frontend}/architecture/system-landscape.md` | 项目事实与选型结论 | 脚本起草，用户确认，用到时补全 |

### 目录

| 目录或文件 | 用途 |
|------------|------|
| `ONBOARDING.md` + `scripts/onboard.py` | 执行接入的 AI 照着做的手册和它调用的脚本 |
| `templates/` | 前后端共用的模板：项目根 `AGENTS.md` 模板（接入脚本填充）、项目技术约定模板（由 `onboard.py template` 从问题清单生成，不要手改） |
| `backend/skills/`、`frontend/skills/` | 技能本体（SKILL.md + 模板 + 参考资料） |
| `backend/presets/` | 新项目的默认选型（微服务 3 套、单体 1 套） |
| `backend/reference/` | 通用工程指南（幂等、定时任务、统一响应等） |
| `{backend,frontend}/glossary/` | 领域词表 |
| `frontend/docs/handoff/` | 前后端接口交接区 |
| `backend/docs/` | 只放样例（`_golden/`）和方法论；接入后的工件写到项目根 `docs/` |
| `backend/hooks/` | 可选的强制 Hook（保护公共代码、改动过大提醒、漏测提醒） |
| `backend/scripts/` | 校验器、Epic 编号与进度、代码地图、OpenAPI 增量合并 |

模板仓根的 [AGENTS.md](AGENTS.md) 是模板仓自己的入口，不会进入目标项目；目标项目的 `AGENTS.md` 由脚本从 `templates/AGENTS.template.md` 生成。

随结构变化的内容用 `<!-- arch:microservices -->`、`<!-- arch:monolith -->`、`<!-- arch:end -->` 标出两套，安装时只落一套；只接一条线时，指向另一条线目录的 Markdown 链接会在安装时换成「文字（接了某线才有）」，写文档时照常写链接即可；校验器会检查标记是否配对。改完运行 `bash backend/scripts/validate-skills.sh` 和 `bash frontend/scripts/validate-skills.sh`。

### 设计原则

- **事实只写一处**：项目事实只在画像里，技能、规则、`AGENTS.md` 都引用不复制。
- **用到再问**：接入只定开工必需的内容，其余由技能第一次用到时停下来问，并写回画像。
- **不确定就问**：会导致实质缺陷的缺口一律停下问人；能合理补充的标 `[AI推断]`；其余记为提醒。
- **接口只从后端流向前端**：后端定接口文档，交给前端使用，前端不改。
- **脚本查格式，人和审查查语义**：能机械检查的交给脚本，设计和风险交给流程与独立审查，审查结论不落盘成文件。
- **同一场景只测一遍**：Java 白盒测试守代码逻辑，Python 黑盒测试守部署环境，见 [test-line.md](backend/docs/methodology/test-line.md)。
- **样例要重写**：每类工件带一份标准样例（`_golden/`），接入后应换成本项目的真实样例。
