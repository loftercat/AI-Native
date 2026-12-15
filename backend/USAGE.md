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

- **工件主键 = Epic 编号** `E{nn}`：Epic 卡（`docs/requirements/epics/EPIC-E{nn}-{slug}.md`）表头的「编号 / 交付状态（规划中/进行中/已完成）/ 目标版本」是**唯一事实源**；**是否已发布按画像 §5.4 P-1 的发布模式以 `git tag` 为准**（`unified` / `milestone-only` 为 `v{目标版本}`；多服务混仓 `per-service` 为逐服务 `{service}/v{x.y.z}`；不设全局迭代指针，不回填 commit SHA）。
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

1. 起草 Epic 卡：`docs/requirements/epics/EPIC-E{nn}-{slug}.md`（编号 = 现有最大编号 + 1；交付状态「进行中」、前置 Epic；`unified` / `milestone-only` 填目标版本 `0.y.0` 且不得重复，`per-service` 可填 `per-service` 并在「发布服务版本」列齐本 Epic 受影响服务的 `service@x.y.z`；`unified` 全仓最多 1 个「进行中」Epic，多服务混仓服务集合互不相交且不涉父 POM 升级时允许并行）。
   - 落盘后：运行 `python AI-Native/backend/scripts/epic_registry.py --write`；**仅在 `unified` 模式且使用 Maven `${revision}` 时**把根 `<revision>` 推进到 `0.y.0-SNAPSHOT`（**多服务混仓 `per-service` / `milestone-only` 严禁随业务 Epic 修改根/共享父 `pom.xml` 或 BOM 版本**，`per-service` 仅推进受影响服务自身 POM，`milestone-only` 不改任何 POM）；前置 Epic 尚未打齐对应 tag 时校验器会提示。
   - **想先做后面的内容**：编号只代表身份、不代表执行顺序——先把中间的 Epic 建卡置「规划中」占位（编号必须连续），再建要做的 Epic 置「进行中」。
2. 手上是**原始需求**（PRD 草稿 / 口头 / 原型）→ 对 Agent 说：*「用 journey-scenario-design 把 <需求线索> 展开成 JSD」*；**Epic §4 旅程已详尽**（主路径完整且异常/备选场景已列）→ 跳过 JSD，直接下一步；仅有轻量文字描述 → 先跑 journey-scenario-design。
3. 对 Agent 说：*「用 high-level-design 基于 EPIC-xxx 出 HLD」*。
4. 对 Agent 说：*「用 story-splitting 按 HLD-EPIC-xxx 拆本 Epic 卡」* → **人工确认 Story 列表后**落盘，同时产出交付计划（依赖拓扑决定开发顺序，W0 基础卡最先）。
   - **Story 门禁审查（对话闭环，不落盘）**：派独立只读审查子代理按 [rules/story-review.md](rules/story-review.md) 的 10 条清单审查（多卡可分批并行），在消息内返回结论，Blocker=0 后将 Story 表头状态改为「已确认」（**严禁落盘 `docs/reviews/` 报告文件**）。

### 每张 Story

5. 对 Agent 说：*「用 detail-design 做 STORY-E01-001」* → 产出精简 DD（目标 300–450 行）+ OpenAPI + schema。
6. 对 Agent 说：*「用 test-spec-alignment 给 STORY-E01-001 出 TS」* → 两份写完后并行派只读审查人审 DD/TS（对话闭环、不落盘）。
7. 对 Agent 说：*「用 feature-coding 实现 STORY-E01-001」*（单仓库卡内迭代：纯单测 `*-api` 模块 `install` 不跳单测，含容器 IT 上游 `install -DskipTests`；目标模块跑 `-pl <service-module>` + 定点 `-Dtest`/`-Dit.test` **不带 `-am`**，见 [java-project.md](rules/java-project.md)「构建命令约定」）。
8. **代码审查（对话闭环，不落盘）**：派独立只读审查人按 [rules/code-review.md](rules/code-review.md) 审本次 diff（首轮按分组清单批量并行读文件）→ 主会话用 `send_message` 转发给原实现代理修复 → **若本卡无后续 `integration-test-design` 阶段**，收尾跑唯一 1 次全仓 `mvn clean verify`（触发 L3 R2 差量复审时同步并行）并将 Story 表头置「已完成」；若需走步骤 9，则全仓 `clean verify` 推迟到步骤 9 收尾仅跑 1 次。
9. 涉及本服务持久化/事务/下游契约保真的卡，追加：*「用 integration-test-design 给这张卡补单服务集成测试」* → 独立只读审查（对话闭环、不落盘）→ 全量门禁通过后将 Story 表头状态改为「已完成」。
10. 单卡完成后，提测前 QA 线三件（均以 Story 编号为入口）：*「用 qa-acceptance-case-design 为 STORY-E01-001 出验收用例」* → 部署后 *「用 api-blackbox-test 为 STORY-E01-001 生成黑盒脚本」* → 需要环境数据时 *「用 test-data-design 为 STORY-E01-001 造数」*。
11. 前后端分离时，前端准备开工前（或 operation 语义变更后）：*「用 api-handoff 把 {service} 的契约发一版给前端，tag 用 v0.y.0」*（前端尚未开发时无需提前发 handoff）。发布前契约必须已提交——有未提交改动会阻断；无 tag 时 VERSION 标「未打 tag」，自检会给 WARN。

### 随时

- **出 bug**：*「用 bugfix 处理这个缺陷：现象 <…> / 预期 <…> / 实际 <…> / 复现步骤 <…> / 环境版本 <…>」*（含独立只读代码审查，对话闭环不落盘；输入不完整时 Skill 会先做五要素澄清，超 2 轮阻断）。
- **存量用例迁移**：*「用 legacy-test-migration 迁移 <用例导出文件>，目标模块 <module>」*。

> **触发格式**：*「用 <skill 名> <动作> <卡号或路径>」*——点名 skill 最稳，描述场景也能自动匹配（「给 STORY-xxx 写详设」）。关键是给出**卡号或路径**，Skill 会自己按「前置加载」清单去读上游工件；各 Skill 的触发示例见其 `SKILL.md` 文件头。

### Epic 收尾与发布（一次提交、无二次返工）

> 最后一张 Story 标为「已完成」后，`validate-skills.sh` 会自动提醒可收尾；随时运行 `python AI-Native/backend/scripts/epic_registry.py --status` 可按画像 `§5.4 P-1` 的**发布模式**自动输出精确命令。

1. 将 Epic 卡「交付状态」改为「已完成」（`per-service` 模式须确保表头 `发布服务版本` 已填实，如 `order-service@1.2.0, bff-admin@0.5.0`），运行 `python AI-Native/backend/scripts/epic_registry.py --write` 刷新版本总览（归档摘要 `docs/archive/ARCHIVE-{Epic编号}-summary.md` 为**可选**，需要阶段复盘时再生成）。
2. **严守发布模式与父 POM 边界**（由 `epic_registry.py` 自动校验）：
   - **`unified`（全仓统一版本，默认）**：全量构建测试 + `bash AI-Native/backend/scripts/validate-skills.sh --quiet-tick` 全绿；人工确认后一次性提交并打全局 tag：`git commit` → `git tag v0.y.0` → `git push origin <branch> --tags`。
   - **`per-service`（多服务混仓独立版本）**：**严禁随业务 Epic 修改根 `pom.xml` 或共享父 POM / BOM（`*-parent`/`*-bom`/`*-dependencies`）的 `<version>` / `<revision>`**（一旦改动将被 `epic_registry.py` 直接 `[FAIL]` 阻断并提示交人决策——须回滚，或确属全仓基线升级时在当前 Epic 卡表头显式补 `| 允许升级父POM | 是 |`）；仅升本 Epic 受影响服务自身 POM 版本；未改父 POM/公共库/跨服务 `*-api` 时可跑受影响服务闭环 `mvn -B -o -pl "<涉及服务模块>" -am -amd clean verify`（改公共基建仍须全仓 `clean verify`）+ `validate-skills.sh --quiet-tick` 全绿；人工确认后一次性提交并**按服务逐个打 tag**：`git commit` → `git tag {service-a}/v1.2.0 ; git tag {service-b}/v0.5.0` → `git push origin <branch> --tags`。
   - **`milestone-only`（多服务混仓固定 POM · 纯镜像发布）**：**严禁修改共享父 POM/BOM 及业务服务 POM 版本**（误改共享父 POM/BOM 同样直接 `[FAIL]` 阻断）；验证受影响服务闭环（改公共基建全仓）+ `validate-skills.sh --quiet-tick` 全绿；人工确认后一次性提交并打里程碑 tag `v0.y.0`（纯快照标记，不触发全仓 Maven 升版）。
3. **推完即结束，无需再回头改 Epic 卡或二次提交**；若前端已接入工作流且有契约变更，再按需重发 `api-handoff`（`VERSION` 填本次实际 tag：`v0.y.0` 或 `{service}/v{x.y.z}`）。

---

## 执行节奏（提速约定）

> 在不削减独立审查深度的前提下，去掉审查报告落盘、串行空等、过度构建与重复读文件：

| # | 约定 | 要点 |
| --- | --- | --- |
| 1 | **不空等（安全重叠）** | ① 审查 R1 期间严禁改本卡源码，可并行起草下一张无依赖卡的 DD/TS 或跑只读验证；② **L3 R2 差量复审与收尾全仓 `mvn clean verify` 强制同步并行**（只读复审与编译构建零冲突，直接吞掉全量构建等待） |
| 2 | **构建分层（保 Cache TTL + 防全仓返工）** | 卡内 `-pl` 不带 `-am`，纯单测 `*-api` 模块 `install` 不跳单测；**纯单测走 `mvn test`，编码与 L3 修复期含 IT 均必须用 `-Dit.test` 精准过滤（单次 30–90s）**，严禁无过滤重跑全量存量 IT 或整套端到端 E2E（省时且防超 5 分钟 Prompt Cache 失效）；改动共享框架自动装配、可选依赖或全局缓存/锁键前缀时，编码期须先做 1 个未引入该可选依赖下游模块的烟雾验证并排查测试清理逻辑；全量 `clean verify` 每张 Story 收尾 1 次、Epic 收尾 1 次（[java-project.md](rules/java-project.md)「构建命令约定」） |
| 3 | **复审按例外** | 文档审查修完在对话回复闭环记录即通过；L3 仅 P0 或触及核心逻辑的 P1 修复才复审且只看 diff（[artifact-review.md](rules/artifact-review.md) §四、[code-review.md](rules/code-review.md) §五） |
| 4 | **DD / TS 并行送审 + 批量读** | 两份写完同时派只读审查人；送审附精确分组文件清单，要求审查代理首 2–3 轮每批并行 6–10 个 `read_file`（大文件按行号局部读），把审查压缩至 4–6 min（均在消息内闭环，不落盘报告） |
| 5 | **主会话薄调度（硬红线）+ 动态 1/2 段 + 坐标直达** | 承担 **≥ 1 张 Story 详设（DD/TS）或编码/测试**时，**主会话严禁直接写详设/源码/测试**（仅豁免 L0 极小改、1–2 文件纯单点 `bugfix` 且上下文 `<30%`、或无子代理环境），须派执行子代理按 2 档落地：**默认 1 代理全程**（吃满 95% 缓存）、**仅高侵入大卡拆 2 段**（设计段 `DD+TS` 定稿即销毁 → 实现段全新上下文编码/IT）；派发前优先用 `python AI-Native/backend/scripts/gen_code_map.py --stdout [--service <服务>]` 1 秒取精确坐标与样板（大 OpenAPI 增量合并用 `merge_openapi_delta.py`），禁止子代理全仓 `glob` 漫游；审查意见经 `send_message` **复用原执行子代理**修复；**写串读并**（详见下方「子代理调度规范」） |
| 6 | **校验器每卡 1 次** | `validate-skills.sh` 在 Story 收尾跑 1 次；静态守卫已覆盖的检查不手工重复 grep |
| 7 | **常规阶段不进计划模式** | 仅 Epic 级规划（JSD / HLD / 拆卡）或方案分歧时进入计划模式；单卡 DD / TS / 编码按 Skill 步骤直接执行 |
| 8 | **一次授权到底** | 启动 Epic 时可一次性授权「阻断与问题最后汇总」，避免每个阶段末尾停下等确认 |

### 子代理调度规范（防上下文爆炸、写冲突与缓存失效）

1. **主会话执行边界（硬红线与 3 类豁免）**：
   - **硬红线**：只要当前会话承担 **≥ 1 张 Story 的 `DD`/`TS` 详设或功能编码/测试（含 `*IT`）**，或连续推进多卡 / 多 Epic，**主会话严禁直接调用 `write_file` / `edit_file`（或等价文件写入工具）编写详设、业务源码或测试代码**，必须通过 `invoke_subagent`（或等价子代理工具；无子代理环境按豁免 ③ 执行）派发独立执行子代理完成。主会话仅负责：Epic 级编排与拆卡、标准化派发简报、调度独立只读审查、用 `send_message`（或等价消息工具）转发 findings 复用原执行子代理修复、更新 Story/Epic 状态与最终汇总提交。
   - **仅允许 3 类豁免**：① **L0 极小改动**（单处文档错别字、单行配置/路径/Story 状态表头更新）；② **极简独立 `bugfix`**（仅 1–2 个文件的单点缺陷修复且当前主会话上下文 `< 30%`）；③ **当前运行环境不支持子代理工具**（此时按单卡推进，跨 Epic 强制新开会话）。
2. **按「存量侵入度」动态分两档，最多拆 2 段**：
   - **默认首选：1 个子代理全程**（适用于新建独立模块/组件为主、改动存量代码少、无大型 OpenAPI/多表 DDL 改造的 Story）：由单个子代理跑完 `DD → TS → 编码 → 定点验证 → L3 续修 → 收尾`，吃满 ~95% Prompt Cache 且少交接。
   - **高侵入大卡：拆 2 个子代理**（适用于强侵入既有核心业务模块 + 改 OpenAPI/DDL + 改多套既有 IT 夹具，或设计段定稿上下文已超 ~60% 水位的 Story）：**设计子代理**（`DD + TS` 起草，接评审意见定稿后销毁）→ **实现子代理**（空白上下文，只读定稿 `Story + DD + TS`，跑完编码、定点单测/IT 与 L3 续修）。**禁止机械拆成 3~4 段**（冷启动与缓存失效代价大于收益；单卡内偶尔触发 1 次自动压缩可接受）。
   - **DD 精简去冗余（目标 300–450 行）**：聚焦改动文件清单、精确类/方法签名、错误码、关键分支、轻量 ADR、SQL/OpenAPI 增量片段与 §9 测试映射；**严禁删减关键签名与契约**，只去掉大段样板方法体实现与重复抄录的 Story/既有源码。
3. **审查修复复用原子代理（`send_message`），不换新人**：
   - DD/TS 审查期间保留设计子代理，L3 审查期间保留实现子代理；只读审查代理在消息中返回 findings 后（**不写文件**），主会话用 `send_message` 直接转发给**同一个子代理**定向修复，保留完整代码与排障记忆、防止引入回归。
4. **写串读并 + 写调度单层化**：
   - **可并行**：所有只读审查子代理（Story / DD / TS / 代码 / IT）、互不修改共享文件的独立文档起草、以及 **L3 R2 差量复审与收尾全仓 `mvn clean verify`**。
   - **必须串行**：同一时刻只允许运行 **1 个**修改代码/共享契约（`openapi.yaml`/`pom.xml`/DDL）或运行构建/容器测试的实现子代理，防止共享工作区互踩与多套容器打爆本机内存。
   - **写子代理严禁套娃**：执行子代理不得再派生任何写操作子代理；单代理全程模式允许内部派只读审查子代理，两段式大卡由主会话在设计/实现交界处派独立审查子代理。
5. **标准化派发简报（执行与审查双规范）**：
   - **可选提速前置（坐标直达 & 确定性契约合并，不强制老项目启用）**：派发执行子代理前，主会话优先运行 `python AI-Native/backend/scripts/gen_code_map.py --stdout --service <涉及服务>`（单服务/小仓可省 `--service`，超大仓可先跑 `--summary`；若项目选择本地落盘 `docs/code-map.md`，直接读已刷新文件并在 Story/Epic 收尾用 `--write` 刷新——建议将 `docs/code-map.md` 加 `.gitignore`，若入 Git 推荐搭配 `--no-line-numbers` 消除行号漂移冲突），直接把目标路由/表/DDL 下一版本/枚举常量/跨模块接口签名与 **1 套标准样板** 填入简报，禁止子代理全仓 `glob` 漫游；详设合并大 OpenAPI 契约时，优先用 `python AI-Native/backend/scripts/merge_openapi_delta.py` 做增量合并与全量 `$ref` / `operationId` 校验，替代手抄大 YAML。
   - **派发执行子代理（4 项必填）**：① 目标 Story / DD / TS 与护栏文档路径；② 前序 Story 刚落地的关联接口/公共类/约定摘要（可直接摘自 `gen_code_map.py` 坐标 + 1 套推荐样板）；③ 允许修改范围与禁止触碰边界（及编码与 L3 修复期定点 `-Dit.test`、新增路由/种子数据同步查全量断言 IT、改动共享装配/可选依赖做下游烟雾验证约束）；④ 固定回传摘要（按 3 组列出的精确变更文件清单、测试计数、自检结论、遗留/阻塞点）。
   - **派发只读审查子代理（防几十轮串行 I/O）**：必须附精确变更文件分组清单（核心生产类 / 配置与 SQL / 测试类），明确要求**首 2–3 轮每批并行 6–10 个 `read_file`**，大文件（如 `openapi.yaml`、基础 DDL）按行号局部读取，严禁全仓漫游或单文件串行读取。
6. **跨 Epic 开新主会话与连续推进兜底**：一个 Epic 收尾提交后，下一个 Epic 优先开启全新主对话，首步运行 `python AI-Native/backend/scripts/epic_registry.py --status` 重建现场；若用户在当前对话一次性授权连续推进多个 Epic，**每切入下一个 Epic 必须派发全新执行子代理**，严禁主会话直接下场写码。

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
