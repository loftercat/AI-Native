# USAGE：后端线使用手册

本手册面向**后端线**的接入后使用者（研发 / QA / 流程管理员），覆盖：动手前要准备什么、从哪里开始、一个 Epic 怎么走、执行节奏（提速约定）与 AI 停下来时怎么办。

**相关文档**：前端线见 [frontend/USAGE.md](../frontend/USAGE.md)；模板结构与目录见 [README.md](../README.md)；接入替换见 [MIGRATION.md](MIGRATION.md)。

---

## 快速导航

| 我想… | 看 |
|--------|----|
| 确认开工前提 | [前置条件](#前置条件) |
| 按手上资产选环节 | [工作流环节选择](#工作流环节选择) |
| 走一个 Epic | [工作流 Epic 演示](#工作流-epic-演示) |
| 提速、减少空等 | [执行节奏](#执行节奏提速约定) |
| 处理 AI 的阻断、降级或覆盖提示 | [AI 停下来时怎么办](#ai-停下来时怎么办) |
| 找工件落点 | [工件落点](#工件落点) |

---

## 前置条件

开工前确认当前 Epic 进度与环境凭据。

> 一次性接入（入口、画像与两档 13 项选型、条件 Rule 与 Hook 配置、Golden 重写、分发与裁剪）见 [MIGRATION.md](MIGRATION.md)；公共基础库登记见 [指南](docs/methodology/common-foundation-migration.md)。

### Epic 编号与版本

- **工件主键 = Epic 编号** `E{nn}`：Epic 卡（`docs/requirements/epics/EPIC-E{nn}-{slug}.md`）表头的「编号 / 交付状态（规划中/进行中/已完成）/ 目标版本」是**唯一事实源**；**是否已发布直接以 `git tag v{目标版本}` 为准**（不设全局迭代指针，不回填 commit SHA）。
- **查看当前进度（新人入口）**：随时运行 `python AI-Native/backend/scripts/epic_registry.py --status`，直接输出当前进度与下一步命令。
- **新 Epic 编号** = 现有最大编号 + 1；下游 Skill 只从直接输入取编号（见 [rules/card-naming-conventions.md](rules/card-naming-conventions.md)）。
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
| 代码完成需验证本服务真实 DB 与下游契约 | `integration-test-design`（单服务 `*IT`，下游微服务模拟隔离） |
| 部署后需验证跨微服务完整主链路 | `api-blackbox-test`（测试环境真实多服务联调） |
| 契约定稿、前端要开工（或 operation 语义变了） | `api-handoff`（交接，前后端分离时） |
| 线上/联调缺陷 | `bugfix`（旁路，不走主线） |
| 存量项目无 Story 的老用例 | `legacy-test-migration`（旁路） |

QA 专员另有一条专线（同源 Story，非上下游）：Story + OpenAPI 齐备后 → `qa-acceptance-case-design` 产验收用例，其中 `execution=blackbox` 的行 → 部署后 `api-blackbox-test` 跑黑盒，需要环境数据时 → `test-data-design` 造数。**微服务架构下，即使没有独立 QA 团队也建议保留 `api-blackbox-test`**，用于部署后跨微服务主链路验证（单服务 `*IT` 仅守单服务边界）。

前后端分离时另有一条**交接线**：前端要开工、或 operation 语义变了（新增端点/改字段/改错误码）→ `api-handoff` 把契约冻结成 handoff 包（快照 + VERSION + Story↔operationId 索引），前端只读快照、不读后端仓。纯后端项目可整线裁掉。

---

## 工作流 Epic 演示

### Epic 开始

1. 起草 Epic 卡：`docs/requirements/epics/EPIC-E{nn}-{slug}.md`（编号 = 现有最大编号 + 1；交付状态「进行中」、前置 Epic、目标版本 `0.y.0` 且不得与已有 Epic 重复；同一时刻最多 1 个「进行中」Epic）。
   - 落盘后：运行 `python AI-Native/backend/scripts/epic_registry.py --write`；若项目使用 Maven `${revision}`，把 `<revision>` 推进到 `0.y.0-SNAPSHOT`；前置 Epic 尚未打 `v{目标版本}` tag 时校验器会提示。
   - **想先做后面的内容**：编号只代表身份、不代表执行顺序——先把中间的 Epic 建卡置「规划中」占位（编号必须连续），再建要做的 Epic 置「进行中」。
2. 手上是**原始需求**（PRD 草稿 / 口头 / 原型）→ 对 Agent 说：*「用 journey-scenario-design 把 <需求线索> 展开成 JSD」*；**Epic §4 旅程已详尽**（主路径完整且异常/备选场景已列）→ 跳过 JSD，直接下一步；仅有轻量文字描述 → 先跑 journey-scenario-design。
3. 对 Agent 说：*「用 high-level-design 基于 EPIC-xxx 出 HLD」*。
4. 对 Agent 说：*「用 story-splitting 按 HLD-EPIC-xxx 拆本迭代卡」* → **人工确认 Story 列表后**落盘，同时产出交付计划（依赖拓扑决定开发顺序，W0 基础卡最先）。
   - **送审（推荐）**：对另一个独立 Agent 会话说「用 [rules/story-review.md](rules/story-review.md) 的清单审查 STORY-xxx」→ 报告落 `docs/reviews/{Epic编号}/`，结论通过才把状态改「已确认」。不送审也能跑，但状态填了「已确认」校验器会强制要求报告——跳过必须显式。

### 每张 Story

5. 对 Agent 说：*「用 detail-design 做 STORY-E01-001」* → 产出 DD + OpenAPI + schema。
6. 对 Agent 说：*「用 test-spec-alignment 给 STORY-E01-001 出 TS」*。
7. 对 Agent 说：*「用 feature-coding 实现 STORY-E01-001」*（单仓库卡内迭代先上游 `install -DskipTests`，目标模块跑 `mvn test/verify -pl <service-module>` **不带 `-am`**，见 [java-project.md](rules/java-project.md)「构建命令约定」；DD 与 TS 可写完后并行送审）。
8. **代码审查**：独立审查人按 [rules/code-review.md](rules/code-review.md) 审本次 diff（各实现 Skill 验证通过后会提示触发；档位与闭环见规则）。
9. 涉及本服务持久化/事务/下游契约保真的卡，追加：*「用 integration-test-design 给这张卡补单服务集成测试」*；IT 合入前的审查由该 Skill 按 [rules/code-review.md](rules/code-review.md) 提示触发。
10. 单卡完成后，提测前 QA 线三件（均以 Story 编号为入口）：*「用 qa-acceptance-case-design 为 STORY-E01-001 出验收用例」* → 部署后 *「用 api-blackbox-test 为 STORY-E01-001 生成黑盒脚本」* → 需要环境数据时 *「用 test-data-design 为 STORY-E01-001 造数」*。
11. 前后端分离时，前端准备开工前（或 operation 语义变更后）：*「用 api-handoff 把 {service} 的契约发一版给前端，tag 用 v0.y.0」*（前端尚未开发时无需提前发 handoff）。发布前契约必须已提交——有未提交改动会阻断；无 tag 时 VERSION 标「未打 tag」，自检会给 WARN。

### 随时

- **出 bug**：*「用 bugfix 处理这个缺陷：现象 <…> / 预期 <…> / 实际 <…> / 复现步骤 <…> / 环境版本 <…>」*（输入不完整时 Skill 会先做五要素澄清，超 2 轮阻断）。
- **存量用例迁移**：*「用 legacy-test-migration 迁移 <用例导出文件>，目标模块 <module>」*。

> **触发格式**：*「用 <skill 名> <动作> <卡号或路径>」*——点名 skill 最稳，描述场景也能自动匹配（「给 STORY-xxx 写详设」）。关键是给出**卡号或路径**，Skill 会自己按「前置加载」清单去读上游工件；各 Skill 的触发示例见其 `SKILL.md` 文件头。

### Epic 收尾与发布（一次提交、无二次返工）

> 最后一张 Story 过审后，`validate-skills.sh` 会自动提醒可收尾；随时运行 `python AI-Native/backend/scripts/epic_registry.py --status` 也可查看精确命令。

1. 将 Epic 卡「交付状态」改为「已完成」，运行 `python AI-Native/backend/scripts/epic_registry.py --write` 刷新版本总览（归档摘要 `docs/archive/ARCHIVE-{Epic编号}-summary.md` 为**可选**，需要阶段复盘时再生成）。
2. 全量构建测试 + `bash AI-Native/backend/scripts/validate-skills.sh --quiet-tick` 全绿。
3. 人工确认后**一次性提交、打 tag 并推送**：`git commit` → `git tag v0.y.0` → `git push origin <branch> --tags`。**推完即结束，无需再回头改 Epic 卡或二次提交**；若前端已接入工作流且有契约变更，再按需重发 `api-handoff`（`VERSION` 填 `v0.y.0`）。

---

## 执行节奏（提速约定）

> 在不削减任何门禁的前提下，去掉空等与重复动作：

| # | 约定 | 要点 |
| --- | --- | --- |
| 1 | **不空等** | 审查人或后台构建运行期间，继续推进不依赖其结论的工作（写报告、下一张卡的 DD / TS，审查结论回来后再按需修订） |
| 2 | **构建分层** | 卡内 `-pl` 不带 `-am`；全量 `clean verify` 每张 Story 收尾 1 次、Epic 收尾 1 次（[java-project.md](rules/java-project.md)「构建命令约定」） |
| 3 | **复审按例外** | 文档审查修完写闭环记录即通过；L3 仅 P0 或触及核心逻辑的 P1 修复才复审且只看 diff（[artifact-review.md](rules/artifact-review.md) §四、[code-review.md](rules/code-review.md) §五） |
| 4 | **DD / TS 并行送审** | 同一 Story 的 DD 与 TS 写完后同时派两个审查人；同一波次多张卡的 Story / L3 审查可并行派发 |
| 5 | **每张 Story 用新上下文** | 主会话做调度与审查，每张 Story 派一个全新上下文子代理跑完「DD → TS → 编码 → L3 → 收尾」，避免长会话反复压缩后重读全部文档 |
| 6 | **校验器每卡 1 次** | `validate-skills.sh` 在 Story 收尾（落报告后）跑 1 次；静态守卫已覆盖的检查不手工重复 grep |
| 7 | **常规阶段不进计划模式** | 仅 Epic 级规划（JSD / HLD / 拆卡）或方案分歧时进入计划模式；单卡按 Skill 步骤直接执行 |
| 8 | **一次授权到底** | 启动 Epic 时可一次性授权「阻断与问题最后汇总」，避免每个阶段末尾停下等确认 |

---

## AI 停下来时怎么办

| AI 的行为 | 含义 | 你要做的 |
|-----------|------|---------|
| 标记**阻断**并提问 | 缺的信息不可推断（如模块归属不明、契约冲突） | 补充事实或拍板；回答后 AI 继续 |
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
