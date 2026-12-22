# USAGE：后端线使用手册

本手册面向**后端线**的接入后使用者（研发 / QA / 流程管理员），覆盖：动手前要准备什么、从哪里开始、一个 Epic 怎么走、执行节奏（提速约定）与 AI 停下来时怎么办。

**相关文档**：前端线见 [frontend/USAGE.md](../frontend/USAGE.md)；模板结构与目录见 [README.md](../README.md)；接入见 [ONBOARDING.md](../ONBOARDING.md)。

---

## 快速导航

| 我想… | 看 |
|--------|----|
| 确认开工前提 | [前置条件](#前置条件) |
| 按手上资产选环节 | [工作流环节选择](#工作流环节选择) |
| 走一个 Epic | [工作流 Epic 演示](#工作流-epic-演示) |
| PRD 改了、给已有 Epic 追加需求 | [需求变更](#需求变更prd-改了给已有-epic-追加需求) |
| 提速、减少空等 | [执行节奏](#执行节奏提速约定) |
| 处理 AI 的阻断、降级或覆盖提示 | [AI 停下来时怎么办](#ai-停下来时怎么办) |
| 找工件落点 | [工件落点](#工件落点) |

---

## 前置条件

开工前确认当前 Epic 进度与环境凭据。

> 接入（安装、最小画像、自检）与可推迟的事项（第二档选型、Hook、Golden、裁剪）见 [ONBOARDING.md](../ONBOARDING.md)；公共基础库登记见 [指南](docs/methodology/common-foundation-migration.md)。

### Epic 编号与版本

- **Epic 卡是唯一事实源**：编号 `E{nn}`、交付状态（规划中 / 进行中 / 已完成）、目标版本都写在 Epic 卡表头；是否已发布以 git tag 为准，tag 怎么打按画像 §5.4 P-1 的发布模式，见 [rules/card-naming-conventions.md](rules/card-naming-conventions.md)。
- **查看当前进度（新人入口）**：随时运行 `python AI-Native/backend/scripts/epic_registry.py --status`，直接输出当前进度与下一步命令。
- **新 Epic 编号** = 现有最大编号 + 1；下游 Skill 只从直接输入取编号（见 [rules/card-naming-conventions.md](rules/card-naming-conventions.md)）。
- **需求变更**：PRD 改了或要给已有 Epic（含已完成的）追加需求时，先按 [rules/change-intake.md](rules/change-intake.md)：脚本比对 PRD 两版 → 分大小 → 影响分析，一次请用户确认。小变更一张增量卡直接编码，大变更回完整流程。怎么跟 AI 说、你审什么见下面[需求变更](#需求变更prd-改了给已有-epic-追加需求)。
- **卡片杂活**：`python AI-Native/backend/scripts/card_ops.py` 的 `confirm`（审查闭环后翻状态）、`finish`（代码审查闭环后标「已完成」，先检查详设和测试规格已确认、回写候选已关）、`reserve-bf`（并行详设前预留基座事实编号）、`files`（按卡号归集未提交的改动，默认只打印）。状态一律用脚本翻，不手改。
- **机械检查**：`python AI-Native/backend/scripts/workflow_checks.py all` 一次跑完链接、需求卡依赖拓扑、AC 覆盖、handoff 快照、回写候选、ADR 过期、不变量负向用例等检查，并给运行台账输出一行计数；链接、依赖拓扑、AC 覆盖、不变量负向用例不通过会直接报失败；`all` 里回写候选只对已过关口的报失败，没到关口的只提示，严格检查在各关口单独跑（详设开工前、`card_ops.py finish` 前、Epic 收尾）。输出 `[SKIP]` 的项是没找到检查对象，不算检查过。
- **版本总览**：`docs/requirements/epics/README.md`，改完 Epic 卡后运行 `python AI-Native/backend/scripts/epic_registry.py --write` 重新生成（禁止手改）。

### 环境与凭据

| 线 | 前置 |
|----|------|
| 集成测试（integration-test-design） | 本地 Docker（Testcontainers 拉起真实数据库） |
| API 黑盒（api-blackbox-test） | 已部署测试环境；`BLACKBOX_BASE_URL`；管理员/用户 Token（变量清单见画像 §4.3.4，由运维/CI 注入，**不进 Git**）；Python + pytest/requests |
| 环境造数（test-data-design） | `SEED_DB_URL`（由运维/CI 注入） |
| 前端交接（api-handoff） | 在 git 仓内且契约已提交；跨仓/多前端线时设 `HANDOFF_DIR`（默认按标准布局自动找） |

> 详设、编码、验收用例的前置由各自 `SKILL.md` 的「前置加载」检查；缺 TS、§9 或 Story/OpenAPI 时 Skill 会阻断，不再在 USAGE 重复。

---

## 工作流环节选择

不需要从头走完整流水线——**从哪个环节开始，由手上已有的资产决定**：

| 你手上有什么 | 从这里开始 |
|--------------|-----------|
| 原始需求（口头 / PRD 草稿 / 原型链接） | `journey-scenario-design` |
| Epic 卡（+ PRD，+ JSD 可选） | `high-level-design` |
| HLD（或 Epic + JSD） | `story-splitting` |
| Story 卡 | `detail-design` |
| DD（含 §9 测试策略） | `test-spec-alignment` |
| Story + DD + TS | `feature-coding` |
<!-- arch:microservices -->
| 一个 Epic 的卡都编码完成，复核集成测试缺口和跨卡链路 | `integration-test-design`（本卡定点 `*IT` 已随 feature-coding 写） |
| 部署后需验证跨微服务完整主链路 | `api-blackbox-test`（测试环境真实多服务联调） |
<!-- arch:monolith -->
| 一个 Epic 的卡都编码完成，复核集成测试缺口和跨卡链路 | `integration-test-design`（本卡定点 `*IT` 已随 feature-coding 写） |
| 部署后需验证连真实外部环境的主链路 | `api-blackbox-test` |
<!-- arch:end -->
| 契约定稿、前端要开工（或 operation 语义变了） | `api-handoff`（交接，前后端分离时） |
| 线上/联调缺陷 | `bugfix`（旁路，不走主线） |
| 存量项目无 Story 的老用例 | `legacy-test-migration`（旁路） |

<!-- arch:microservices -->
QA 专员另有一条专线（同源 Story，非上下游）：本卡编码完成后 → `qa-acceptance-case-design` 只产部署态增量的验收用例（已被自动化覆盖的由 `workflow_checks.py covered` 汇总；只收需求卡状态为「已完成」的卡，按波次复核时还没 `finish` 的卡不出现；汇总表头为「AC / INV」，不变量的负向用例也列在里面），其中 `execution=blackbox` 的行 → 部署后 `api-blackbox-test` 跑黑盒，需要环境数据时 → `test-data-design` 造数。**微服务架构下，即使没有独立 QA 团队也建议保留 `api-blackbox-test`**，用于部署后跨微服务主链路验证（单服务 `*IT` 仅守单服务边界）。
<!-- arch:monolith -->
QA 专员另有一条专线（同源 Story，非上下游）：本卡编码完成后 → `qa-acceptance-case-design` 只产部署态增量的验收用例（已被自动化覆盖的由 `workflow_checks.py covered` 汇总；只收需求卡状态为「已完成」的卡，按波次复核时还没 `finish` 的卡不出现；汇总表头为「AC / INV」，不变量的负向用例也列在里面），其中 `execution=blackbox` 的行 → 部署后 `api-blackbox-test` 跑黑盒，需要环境数据时 → `test-data-design` 造数。**有外部系统对接时，即使没有独立 QA 团队也建议保留 `api-blackbox-test`**，用于部署后连真实外部环境的主链路验证（`*IT` 把外部系统隔离掉了）。
<!-- arch:end -->

前后端分离时另有一条**交接线**：前端要开工、或 operation 语义变了（新增端点/改字段/改错误码）→ `api-handoff` 把契约冻结成 handoff 包（快照 + VERSION + Story↔operationId 索引），前端只读快照、不读后端仓。纯后端项目可整线裁掉。

---

## 工作流 Epic 演示

### Epic 开始

> 每个设计环节做完，AI 会列出「请重点看」的几节（JSD 旅程与推断、Epic 卡交付状态与目标版本、HLD 建议 Story 与风险、需求卡 BR/AC/推断项、详设风险与推断），其余可略读，见 [rules/review-focus.md](rules/review-focus.md)。


1. 起草 Epic 卡 `docs/requirements/epics/EPIC-E{nn}-{slug}.md`（`journey-scenario-design` 或 `high-level-design` 会顺带起草），落盘后运行 `python AI-Native/backend/scripts/epic_registry.py --write` 刷新版本总览。编号、交付状态、目标版本怎么填，能不能有两个「进行中」Epic，Maven 版本号要不要跟着推进，都按 [docs/agile/card-naming-conventions.md](docs/agile/card-naming-conventions.md)「版本与发布」；填错时校验器会提示。
   - **想先做后面的内容**：中间的 Epic 先建卡置「规划中」占位（编号必须连续），再建要做的 Epic 置「进行中」。
2. 手上是**原始需求**（PRD 草稿 / 口头 / 原型）→ 对 Agent 说：*「用 journey-scenario-design 把 <需求线索> 展开成 JSD」*；**Epic §4 旅程已详尽**（主路径完整且异常/备选场景已列）→ 跳过 JSD，直接下一步；仅有轻量文字描述 → 先跑 journey-scenario-design。
3. 对 Agent 说：*「用 high-level-design 基于 EPIC-xxx 出 HLD」*。
4. 对 Agent 说：*「用 story-splitting 按 HLD-EPIC-xxx 拆本 Epic 卡」* → **人工确认 Story 列表后**落盘，同时产出交付计划（依赖拓扑决定开发顺序，W0 基础卡最先）。
   - **滚动展开**：只把第一波（W0 加 W1）写成需求卡，后面波次在交付计划里留一行；一张卡的阻塞上游都编码完成后对 Agent 说 *「用 story-splitting 展开 E01 的 STORY-E01-0xx」*（或「展开下一波」），它读上游的实际产出和回写候选再写详卡、审查。只有一波或总共不超过 4 张卡的 Epic 一次展开。
   - **Story 门禁审查（对话闭环，不落盘）**：先跑 `workflow_checks.py topology`；高风险卡和抽检卡派独立只读审查子代理按 [rules/story-review.md](rules/story-review.md) 的 10 条清单审查（多卡可分批并行），低风险卡由主会话按 [rules/artifact-review.md](rules/artifact-review.md) §七 轻审，在消息内返回结论，Blocker=0 后将 Story 表头状态改为「已确认」（**严禁落盘 `docs/reviews/` 报告文件**）。

### 每张 Story

5. 对 Agent 说：*「用 detail-design 做 STORY-E01-001」* → 产出精简 DD（目标 300–450 行）+ OpenAPI + schema。
6. 对 Agent 说：*「用 test-spec-alignment 给 STORY-E01-001 出 TS」* → 两份写完后按卡的风险级别审：高风险和抽检卡并行派只读审查人审 DD/TS，低风险卡由主会话轻审（对话闭环、不落盘）。
7. 对 Agent 说：*「用 feature-coding 实现 STORY-E01-001」*。卡内只跑受影响模块的定点测试，命令见 [coding.md](standards/coding.md)「构建命令约定」。
8. **代码审查（对话闭环，不落盘）**：派独立只读审查人按 [rules/code-review.md](rules/code-review.md) 审本次提交 → 原实现代理修复 → 收尾跑 1 次全量构建，用 `card_ops.py finish` 把 Story 标「已完成」。测试规格里的定点集成测试在步骤 7 随卡写，不另起环节。
9. 一个 Epic 的卡都编码完成后，做一次集成测试收尾复核：*「用 integration-test-design 复核 E01 的集成测试缺口」* → 只补缺口和跨卡链路 → 独立只读审查（对话闭环、不落盘）。
10. 单卡完成（Story「已完成」）后，提测前 QA 线三件（均以 Story 编号为入口）：*「用 qa-acceptance-case-design 为 STORY-E01-001 出验收用例」* → 部署后 *「用 api-blackbox-test 为 STORY-E01-001 生成黑盒脚本」* → 需要环境数据时 *「用 test-data-design 为 STORY-E01-001 造数」*。
<!-- arch:microservices -->
11. 前后端分离时，前端准备开工前（或 operation 语义变更后）：*「用 api-handoff 把 {service} 的契约发一版给前端，tag 用 v0.y.0」*（前端尚未开发时无需提前发 handoff）。发布前契约必须已提交——有未提交改动会阻断；无 tag 时 VERSION 标「未打 tag」，自检会给 WARN。
<!-- arch:monolith -->
11. 前后端分离时，前端准备开工前（或 operation 语义变更后）：*「用 api-handoff 把 {制品标识} 的契约发一版给前端，tag 用 v0.y.0」*（前端尚未开发时无需提前发 handoff）。发布前契约必须已提交——有未提交改动会阻断；无 tag 时 VERSION 标「未打 tag」，自检会给 WARN。
<!-- arch:end -->

### 随时

- **出 bug**：*「用 bugfix 处理这个缺陷：现象 <…> / 预期 <…> / 实际 <…> / 复现步骤 <…> / 环境版本 <…>」*（含独立只读代码审查，对话闭环不落盘；输入不完整时 Skill 会先做五要素澄清，超 2 轮阻断）。
- **存量用例迁移**：*「用 legacy-test-migration 迁移 <用例导出文件>，目标模块 <module>」*。

> **触发格式**：*「用 <skill 名> <动作> <卡号或路径>」*——点名 skill 最稳，描述场景也能自动匹配（「给 STORY-xxx 写详设」）。关键是给出**卡号或路径**，Skill 会自己按「前置加载」清单去读上游工件；各 Skill 的触发示例见其 `SKILL.md` 文件头。

### Epic 收尾与发布（一次提交、无二次返工）

> 最后一张 Story 标为「已完成」后，`validate-skills.sh` 会自动提醒可收尾；随时运行 `python AI-Native/backend/scripts/epic_registry.py --status` 可按画像 `§5.4 P-1` 的**发布模式**自动输出精确命令。
>
> **收尾前先清运行台账**：运行 `python AI-Native/backend/scripts/workflow_checks.py ledger --epic E{nn}`，「排队待修」必须为空，「要你定的」每一项都要有用户答复。这是一次授权到底时的人工复核关口。
>
> **收尾前先清回写候选**：运行 `python AI-Native/backend/scripts/workflow_checks.py writebacks --epic E{nn}` 和 `stale --epic E{nn}`。回写候选有未关的先处理（改目标工件，并在它的变更记录里写上 WB 编号）；目标是已完成卡的走 [change-intake](rules/change-intake.md) 或 bugfix。

1. 将 Epic 卡「交付状态」改为「已完成」（混仓 `per-service` 模式先填实表头「发布服务版本」），运行 `python AI-Native/backend/scripts/epic_registry.py --write` 刷新版本总览。归档摘要 `docs/archive/ARCHIVE-{Epic编号}-summary.md` 可选，需要阶段复盘时再生成。
2. **按发布模式提交和打 tag**：`epic_registry.py --status` 会按画像 §5.4 P-1 给出本项目对应的命令。全量构建测试和 `bash AI-Native/backend/scripts/validate-skills.sh --quiet-tick` 全绿、你确认后一次性提交、打 tag、推送。各模式能改哪些 POM 版本、tag 怎么打见 [docs/agile/card-naming-conventions.md](docs/agile/card-naming-conventions.md)「版本与发布」；改了不该改的父 POM，`epic_registry.py` 会直接报 `[FAIL]`。
3. **推完即结束**，不用回头改 Epic 卡或二次提交；前端已接入且契约有变更时，再按需重发 `api-handoff`（`VERSION` 填本次实际打的 tag）。

### 需求变更（PRD 改了、给已有 Epic 追加需求）

`change-intake` 是一条**规则**，不是技能，所以 `skills/` 目录下没有它，正文在 [rules/change-intake.md](rules/change-intake.md)。触发方式：项目根 `AGENTS.md`「审查与门禁」里有一条「需求变更」，AI 每次会话都会读入口，你一说「PRD 改了」「给 E01 加一个…」，它就先按这条规则分流；`story-splitting`、`journey-scenario-design` 技能里也有同样的指向。点名说「按 change-intake 处理」最稳。进行中和已完成的 Epic 都按它走；线上缺陷不走这里，走 `bugfix`。

1. **先改 PRD、留旧版**：产品改好 PRD 正文，在修订记录里写一行变更摘要。PRD 在 git 里时记下改之前的提交号；不在 git 里就留一份旧版文件。
   对 AI 说：*「PRD 改了，按 change-intake 处理：旧版 <旧提交或旧文件>，新版 <PRD 路径>」*。
2. **确认一张表**：AI 用脚本比对两版 PRD，判断是小变更还是大变更，再查出受影响的已有需求卡、接口和表，一次交给你。
   你审什么：分级是否对（命中任一条大变更条件就是大变更，拿不准按大变更）；影响清单每一行都有证据，写「未找到」的地方你知不知道有影响；脚本列出的改动和修订记录对不上时，AI 会停下来问你哪边对。
3. **小变更：一张增量卡走完**：确认后 AI 在原 Epic 目录下写一张增量卡（已完成的 Epic 也放回原目录，不新开 Epic），直接编码，不再单独写详设、测试规格，也不做需求卡和文档审查（你刚才那次确认代替需求卡审查）。
   对 AI 说：*「用 feature-coding 实现 STORY-E{nn}-{序号}」*。你审什么：只有代码审查这一轮，增量卡是高风险时至少按 L2 审。
   **大变更**：原 Epic 还在进行中，就在原 JSD 追加场景、给原 Epic 追加需求卡，之后照常走；原 Epic 已完成，就开新 Epic（「前置 Epic」写原 Epic），从 `journey-scenario-design` 或 `high-level-design` 开始。
4. **收尾**：AI 在原 JSD 和 Epic 卡的变更记录里各加一行指向增量卡，原 JSD 不重写；契约有变化且前端已在用的，重发 `api-handoff`。
   你决定什么：原 Epic 已经发布过的，AI 会按最近的 tag 记补丁版本号，要不要打补丁 tag、要不要改 POM 版本由你定。

---

## 执行节奏（提速约定）

规则正文（条目编号不变）在 [rules/execution-cadence.md](rules/execution-cadence.md)，AI 按它安排会话和子代理。你会看到的是：

- 主会话只调度，详设、编码、测试交给子代理写；审查另派只读子代理，结论在对话里闭环，不落盘报告。
- 审查期间下一张卡可以同时开工；卡内只跑受影响的测试，全量构建每张卡收尾跑一次。
- 启动 Epic 时可以一次授权「问题最后汇总（阻断照停）」，AI 自己定的决定记进运行台账 `docs/requirements/E{nn}/RUN-E{nn}.md`；遇到阻断照样停下问你，跑完给你一份复核清单（[rules/review-focus.md](rules/review-focus.md) §三）。
- 被额度或会话中断打断后，开新会话让 AI 接着做，它先读运行台账和最近提交再继续。
- **几条容易踩的命令约定**（AI 按这些跑，你看日志时也照这个核对）：
  - 跨模块跑定点集成测试时用 `-pl <目标模块>` 且不带 `-am`，所以要先把被依赖模块装进本地仓库：`mvn -B -o install -pl <被依赖模块> -DskipTests`。这一步是「严禁 `-DskipTests`」的唯一例外，只用于安装被依赖模块，跑目标模块的测试时照样不跳。
  - failsafe 一次跑多个定点类用逗号分隔：`-Dit.test=AIT,BIT`（PowerShell 下整个参数加双引号），不要写多个 `-Dit.test`，后一个会覆盖前一个。
  - 主会话提交一律按路径暂存（`git add <路径>`），不用 `git add -A` / `git add .`，以免把并行子代理没写完的文件带进本卡提交。
  - 几张卡并行时，代码审查的 diff 基线取**本卡第一个提交的父提交**，不取 `HEAD~1` 或主干（规则见 [rules/code-review.md](rules/code-review.md) §三第 6 项）。

---

## AI 停下来时怎么办

| AI 的行为 | 含义 | 你要做的 |
|-----------|------|---------|
| 标记**阻断**并提问 | 缺的信息不可推断（如模块归属不明、契约冲突） | 补充事实或拍板；回答后 AI 继续 |
| 说画像某项是 `[TBD]` / `[待确认]` | 这项选型或事实接入时没定（属于「用到再定」），现在命中了 | 当场拍板，AI 回写画像后继续；以后不再问 |
| 内容带 `[AI推断]` 标注 | 缺但可合理推断，AI 先干起来留了标记 | 审查时逐条确认，错了让它改并去标记 |
| 只给**提醒** | 记录在案的风险/待办，不挡流程 | 迭代回顾时看一眼 |
| 编码中发现要改 OpenAPI/schema 语义 | 对外契约变更 | 暂停并回 detail-design，人确认是否改契约 |
| 降级运行（如无词表、无方法论文档） | 前置资产缺失但流程可走 | 质量预期下调；补齐资产后恢复 |
| 产出工件前说「已存在，是否覆盖」 | 防静默覆盖约定 | 确认是否真的要重写 |

---

## 工件落点

| 内容 | 位置 |
|------|------|
| 工件缩写与落点 | 根 [README.md](../README.md) 的「工件速查」节 |
| 命名规则 | [docs/agile/card-naming-conventions.md](docs/agile/card-naming-conventions.md) |
