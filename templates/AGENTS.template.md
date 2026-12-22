# {项目名} — 系统画像与 AI 协作者入口

> 完整系统边界、服务 / 模块清单、调用矩阵、技术选型（含两档 13 项占位）见 **`AI-Native/backend/architecture/system-landscape.md`**（项目事实唯一来源）。
> 领域术语见 **`AI-Native/backend/glossary/domain-glossary.md`**；工程方法论见 **`AI-Native/backend/docs/methodology/readme.md`**。
> **不确定当前进度或下一步操作（新人 / 续做 / Epic 收尾 / 开新 Epic）**：先运行 `python AI-Native/backend/scripts/epic_registry.py --status`。被额度或中断打断后续跑，按 `AI-Native/backend/rules/execution-cadence.md`「执行节奏」第 9 条：先读本 Epic 运行台账，再看进度和最近提交，检查子代理落盘未提交的文件，从上一个提交接着做，不从头重来。
> 本文件是目标项目的 AI 入口，不是模板仓自身的 `AGENTS.md`。

---

## 项目事实在哪

**{项目名}** 的业务形态、服务 / 模块清单与数据归属、调用矩阵、外部集成、技术选型**只写在画像**（`AI-Native/backend/architecture/system-landscape.md`），本文件不复制，避免两处漂移。

| 想知道… | 读画像的 |
|---------|----------|
| 产品做什么、不做什么、系统边界 | §一 |
<!-- arch:microservices -->
| 有哪些服务、各自管哪些表 | §二 |
| 服务之间怎么调用 | §3.6 |
<!-- arch:monolith -->
| 有哪些制品与模块、各自管哪些表 | §二 |
| 模块之间、与外部系统怎么调用 | §3.6 |
<!-- arch:end -->
| 响应格式、公共库 API、错误码号段 | §3.7 |
| 外部系统 | §四 |
| 技术选型（第一档 P-1~P-4 必选，其余用到再定） | §5.4 |

> 画像里标 `[TBD]` / `[待确认]` 的项尚未定稿：命中时停下来问人，不要猜。

## 技术规范在哪

写代码要守的规范放在 **`AI-Native/backend/standards/`**（槽位说明见该目录 `README.md`）：架构边界、工程结构、编码、数据库与持久化、响应与错误码、依赖、单元测试、集成测试、基座接入。文件开头写着「项目规范接管」的，以它指向的项目文档为准。画像回答「选了什么」，规范回答「选了之后怎么写」。

## 常用指令

用户这么说时按下表做。只说「升级」没说升什么的，先问一句：是升级工作流（`AI-Native/` 换新版），还是升级基座（换基座版本）。两件事互不包含。

| 用户说 | 是哪件事 | 怎么做 |
|--------|----------|--------|
| 「升级工作流」「升级模板」「更新 AI-Native」 | 模板仓出了新版，把项目里的 `AI-Native/` 换成新版 | 按 `AI-Native/ONBOARDING.md`「升级」一节的「升级工作流」：拉新版模板仓，在**模板仓内**运行 `python3 scripts/onboard.py upgrade --target <项目根>` 预演；项目工作区提交干净后加 `--apply`；按输出手工合并列出的文件、照打印的升级说明补在途文档；跑 `validate-skills.sh` 和 `onboard.py check` 后提交 |
| 「升级基座」「基座升版本了」「基座发新版」 | 项目依赖的基座换成新版本 | 按 `AI-Native/ONBOARDING.md`「升级」一节的「升级基座」：先改根 `pom.xml` 父 POM 的版本（项目没继承基座父 POM 的，改技术约定「基座」一行的版本），再在项目根运行 `python3 AI-Native/scripts/onboard.py draft`，脚本按新版本重新找基座、拉基座文档包，并把基座事实表里旧版本的行标「待复核（基座升至 x.y.z）」；把这些行列给用户，**不要自己改结论**；最后跑 `onboard.py check` |

---

## 编码约束

<!-- arch:microservices -->
1. **对外 HTTP 只在 BFF**：业务入口经网关路由到 BFF；禁止在 BFF 写核心领域状态机或跨服务复杂写编排。
2. **契约与实现分离（`*-api` / `*-impl`）**：`*-api` 只放远程契约接口、DTO 与域错误码；严禁跨服务依赖对方 `*-impl`。
3. **跨服务调用协议**：严格按画像 §5.4 P-2（如 OpenFeign / Dubbo / gRPC 等）落地；禁止假设服务同进程直调。
4. **每服务独立数据库**：严禁跨服务 SQL JOIN、跨服务外键、把跨服务调用包进本地 `@Transactional`；跨服务写一致性按画像 §5.4 E-3 执行（画像为 `[TBD]` 时先阻断拍板）。
5. **内部接口防外泄**：严禁直信来自公网客户端的身份/内部请求头；隔离与鉴权细则按画像 §5.4 P-5 执行。
6. **响应格式与错误码**：按画像 §3.7（§5.4 P-4）与 `standards/response-and-errors.md` 执行；错误码按微服务号段归口定义，禁止硬编码 magic number 或重复造公共库轮子。
7. **数据访问（ORM）**：按画像 §5.4 P-3 选型与 `standards/persistence.md` 执行。
8. **公共库与基座边界**：严格遵守画像 §5.4 P-6，禁止向公共库（`*-common`）塞入业务 DTO/DO 或业务代码。项目依赖基座时先读 `standards/base-integration.md`，基座有的能力直接用，不复制、不绕过。
<!-- arch:monolith -->
1. **架构形态是单体**：一个制品，业务按模块划分，模块、制品与各自的表见画像 §二，边界细则见 `standards/architecture-boundary.md`。不要新建网关、独立的入口服务或远程接口，也不要把模块拆成独立进程；结构要变先改画像 §二 并经用户确认。
2. **模块边界**：模块之间只经对方模块的对外接口（`api/`）调用；严禁引用对方的内部实现、持久层对象与 Mapper。
3. **调用方式**：模块间在进程内直接调用，不引入 HTTP / RPC；调用外部系统按画像 §5.4 P-2「跨系统」一项执行。
4. **数据归属**：每张表只归一个模块读写；严禁跨模块 SQL JOIN 与跨模块外键。同一制品内的多模块写入用本地事务；跨制品或跨外部系统的写一致性按画像 §5.4 E-3 执行（画像为 `[TBD]` 时先阻断拍板）。
5. **身份与入站鉴别**：严禁直信来自客户端的身份头；出现内部远程接口或回调入站时按画像 §5.4 P-5 执行（未定先阻断拍板）。
6. **响应格式与错误码**：按画像 §3.7（§5.4 P-4）与 `standards/response-and-errors.md` 执行；错误码按画像 §3.7 号段表归口定义，禁止硬编码 magic number 或重复造公共库轮子。
7. **数据访问（ORM）**：按画像 §5.4 P-3 选型与 `standards/persistence.md` 执行。
8. **共享代码与基座边界**：严格遵守画像 §5.4 P-6；禁止为了跨模块复用把业务 DTO/DO、业务枚举或业务逻辑放进共享模块或公共库。项目依赖基座时先读 `standards/base-integration.md`，基座有的能力直接用，不复制、不绕过。
<!-- arch:end -->
9. **文档与 Git 提交说明中文，代码标识符英文**；保持 diff 小。
<!-- arch:microservices -->
10. **工件编号 = Epic 编号 `E{nn}`**（`rules/card-naming-conventions.md`）：Epic 卡表头「编号 / 交付状态（规划中/进行中/已完成）/ 目标版本」是唯一事实源，是否已发布按画像 §5.4 P-1 发布模式（`unified` 打 `v{目标版本}` / `per-service` 打 `{service}/v{x.y.z}` / `milestone-only` 打里程碑 tag `v{目标版本}`）以 `git tag` 为准（不设全局迭代指针）；**多服务混仓（`per-service` / `milestone-only`）严禁随业务 Epic 修改根/共享父 `pom.xml` 或 BOM 版本**（误改将被 `epic_registry.py` 直接阻断交人决策）。
<!-- arch:monolith -->
10. **工件编号 = Epic 编号 `E{nn}`**（`rules/card-naming-conventions.md`）：Epic 卡表头「编号 / 交付状态（规划中/进行中/已完成）/ 目标版本」是唯一事实源，是否已发布按画像 §5.4 P-1 发布模式（`unified` 打 `v{目标版本}` / `per-service` 打 `{service}/v{x.y.z}` / `milestone-only` 打里程碑 tag `v{目标版本}`）以 `git tag` 为准（不设全局迭代指针）。
<!-- arch:end -->
<!-- arch:microservices -->
11. **执行节奏与薄调度红线**（`AI-Native/backend/rules/execution-cadence.md`）：不空等（L3 差量复审与全量 `clean verify` 并行）、卡内 `-pl` 不带 `-am` 且纯单测走 `mvn test`、编码与 L3 修复期含 IT 仅跑定点 `-Dit.test` 保 Cache TTL（纯单测 `*-api` 不跳单测；改共享装配/可选依赖须做下游烟雾验证）、全量验证每张 Story 收尾 1 次、复审按例外、审查首轮批量并行读文件；派发前可用 `python AI-Native/backend/scripts/gen_code_map.py --stdout [--service <服务>]` 1 秒取精确坐标与样板（防子代理全仓漫游），大 OpenAPI 增量合并优先用 `merge_openapi_delta.py`；**主会话薄调度硬红线**：承担 ≥ 1 张 Story 详设（DD/TS）或编码/测试时，**严禁在主会话直接写详设/源码/测试**（仅豁免 L0 极小改、1–2 文件纯单点 `bugfix` 且上下文 `<30%`、或无子代理环境），须派执行子代理落地（默认 1 代理 / 仅高侵入大卡拆 2 段 + 发消息复用修 L3 + 写串读并）。

<!-- arch:monolith -->
11. **执行节奏与薄调度红线**（`AI-Native/backend/rules/execution-cadence.md`）：不空等（L3 差量复审与全量 `clean verify` 并行）、卡内 `-pl` 不带 `-am` 且纯单测走 `mvn test`、编码与 L3 修复期含 IT 仅跑定点 `-Dit.test` 保 Cache TTL（改共享装配/可选依赖须做下游烟雾验证）、全量验证每张 Story 收尾 1 次、复审按例外、审查首轮批量并行读文件；派发前可用 `python AI-Native/backend/scripts/gen_code_map.py --stdout [--service <模块>]` 1 秒取精确坐标与样板（防子代理全仓漫游），大 OpenAPI 增量合并优先用 `merge_openapi_delta.py`；**主会话薄调度硬红线**：承担 ≥ 1 张 Story 详设（DD/TS）或编码/测试时，**严禁在主会话直接写详设/源码/测试**（仅豁免 L0 极小改、1–2 文件纯单点 `bugfix` 且上下文 `<30%`、或无子代理环境），须派执行子代理落地（默认 1 代理 / 仅高侵入大卡拆 2 段 + 发消息复用修 L3 + 写串读并）。

<!-- arch:end -->
---

## AI Native 流水线

```text
<!-- arch:microservices -->
业务原始需求 → JSD → Epic/PRD → HLD → Story → DD + 接口契约 + schema → TS → feature-coding
                                                        ↓
                                          （定点 *IT 随卡写）→ 代码审查 → Epic 收尾：integration-test-design 复核缺口
                                                        ↓
                              QA（编码后，只写部署态增量）：AC-STORY → api-blackbox-test（跨服务主链路）/ test-data-design
                                                        ↓
                     交付：api-handoff（前端 handoff 包）→ frontend 3 环（若接前端）
<!-- arch:monolith -->
业务原始需求 → JSD → Epic/PRD → HLD → Story → DD + 接口契约 + schema → TS → feature-coding
                                                        ↓
                                          （定点 *IT 随卡写）→ 代码审查 → Epic 收尾：integration-test-design 复核缺口
                                                        ↓
                              QA（编码后，只写部署态增量）：AC-STORY → api-blackbox-test（主链路）/ test-data-design
                                                        ↓
                     交付：api-handoff（前端 handoff 包）→ frontend 3 环（若接前端）
<!-- arch:end -->
```

| Skill | 用途 |
|-------|------|
| `journey-scenario-design` | 原始需求 → JSD |
<!-- arch:microservices -->
| `high-level-design` | Epic/PRD → HLD（含微服务边界、通信矩阵、数据归属） |
<!-- arch:monolith -->
| `high-level-design` | Epic/PRD → HLD（含模块边界、调用关系、数据归属） |
<!-- arch:end -->
<!-- arch:microservices -->
| `story-splitting` | HLD/Epic → Story（AC/BR + 跨服务依赖波次） |
<!-- arch:monolith -->
| `story-splitting` | HLD/Epic → Story（AC/BR + 模块依赖波次） |
<!-- arch:end -->
<!-- arch:microservices -->
| `detail-design` | Story → DD + 对外/内部接口契约 + schema + 骨架 |
<!-- arch:monolith -->
| `detail-design` | Story → DD + 对外接口契约 + 模块接口 + schema + 骨架 |
<!-- arch:end -->
| `test-spec-alignment` | Story + DD §9 → TS |
<!-- arch:microservices -->
| `feature-coding` | TDD 实现（单服务范围） |
<!-- arch:monolith -->
| `feature-coding` | TDD 实现（按模块） |
<!-- arch:end -->
<!-- arch:microservices -->
| `integration-test-design` | Epic 收尾复核集成测试缺口、补跨卡链路（本卡定点 `*IT` 随 feature-coding 写） |
<!-- arch:monolith -->
| `integration-test-design` | Epic 收尾复核集成测试缺口、补跨卡链路（本卡定点 `*IT` 随 feature-coding 写） |
<!-- arch:end -->
<!-- arch:microservices -->
| `qa-acceptance-case-design` / `api-blackbox-test` / `test-data-design` | QA 验收与部署后跨服务主链路验证 |
<!-- arch:monolith -->
| `qa-acceptance-case-design` / `api-blackbox-test` / `test-data-design` | QA 验收与部署后主链路验证 |
<!-- arch:end -->
| `api-handoff` | OpenAPI 契约 → 前端 handoff 包（快照 + VERSION + 索引；前端开工前、operation 语义变更后） |
| `legacy-test-migration` / `bugfix` | 按需触发 |

> 完整 Skill 清单与栈依赖见 `AI-Native/backend/Skill清单与栈依赖.md`；本表只做入口摘要，不维护完整清单。

---

## 什么时候必须停下来问人

平时按工作流自主推进。遇到下面四类决定时**当场停下来问用户**，只停涉及的那一张卡，其余照常推进：

1. **架构级变更**：多一个库、多一个部署单元、换调用方式或数据归属。
2. **越过基座或安全约束**：绕开基座的鉴权、请求头清洗、表归属等。
3. **和 PRD 口径冲突**。
4. **需要外部团队配合**：基座团队、对接方、运维。

其余决定由 AI 自己定并记进本 Epic 的运行台账 `docs/requirements/E{nn}/RUN-E{nn}.md`（模板 `AI-Native/backend/skills/story-splitting/templates/run-ledger-template.md`，只由主会话写，跟阶段提交一起提交），记录分两栏：「要你定的」（四类之外、但用户可能想改的选择，写清可选方案和推荐理由）和「只是告知的」。不要把几十项决定一次堆给用户。

**技能没有被加载时**（比如接入后还在同一个会话里，Agent 没扫到刚装好的技能目录）：**停下来**，告诉用户技能没有加载、请开一个新会话再说一遍同样的话，不要手动读 SKILL.md 悄悄照做。这一条**只约束主会话**：子代理（主会话用 Agent 派发的执行代理、审查代理）可以直接读对应的 `SKILL.md` 照做，按派发简报给的路径去读技能文件是正常做法，不算违规，不用报；主会话仍按上面的规则停下来。

**子代理不能直接问用户**：子代理遇到要用户定的事，按推荐方案先定下来继续做，在回传摘要里写明「先按推荐定了什么、可选方案有哪些」；主会话把它记进运行台账「要你定的」，由用户事后答复。

---

## 审查与门禁（3 道独立只读审查，对话内闭环、不落盘报告）

> **无文件落盘约定**：以下独立只读审查**过程全部保留、不可跳过**，但**严禁创建或落盘 `docs/reviews/` 下的任何 `REVIEW-*.md` 文件**；审查结论与修复均在对话 / 子代理消息内完成闭环，Story 交付进度以 Story 表头「已完成」为准。

- **代码审查**：`AI-Native/backend/rules/code-review.md`（L0–L3；P0–P3 按档位闭环；提交与送审的先后以该文件 §三第 6 项为准；仅消息内闭环不落盘）。
- **需求变更**：PRD 改了、或要给已有 Epic 追加需求时，先按 `AI-Native/backend/rules/change-intake.md` 分流（小变更一张增量卡直接编码，大变更回完整流程），不要直接开新 Epic 或直接改代码。
- **风险分级**：需求卡、详设、测试规格按 `AI-Native/backend/rules/artifact-review.md` §七 分高低两级（拆卡概览里请用户确认）。高风险和每个 Epic 抽检的一张走完整审查；低风险由主会话轻审（脚本 + 短清单）。
- **Story 审查**：`AI-Native/backend/rules/story-review.md`（高风险和抽检卡；拆卡后、进详设前；Blocker=0 后将 Story 状态改「已确认」，仅消息内闭环不落盘）。
- **阶段工件审查**：`AI-Native/backend/rules/artifact-review.md`（JSD / HLD / DD / TS 进入下一环前；P0/P1 必修，修完回复闭环记录即通过，仅例外情形复审，不落盘）。
- **自动门禁**：`mvn verify`（或等价）、`bash AI-Native/backend/scripts/validate-skills.sh --quiet-tick`（含 §4 Epic 编号门禁、§5 handoff 一致性与 `$ref` 零悬空、§6 Lombok 白名单扫描）、相对链接 0 断链；`python AI-Native/backend/scripts/workflow_checks.py all`（项目内链接、需求卡依赖拓扑、AC 到测试规格覆盖、handoff 快照、回写候选、不变量负向用例；输出 SKIP 的项没检查过）。

---

## 文档地图

| 想了解… | 读这份 |
|---------|--------|
| 系统边界、服务 / 模块清单与 13 项选型 | `AI-Native/backend/architecture/system-landscape.md` |
| 技术规范（可由项目规范接管） | `AI-Native/backend/standards/README.md` |
| 领域术语 | `AI-Native/backend/glossary/domain-glossary.md` |
| 开发环境 | `docs/dev-setup.md`（项目自建） |
| 方法论 | `AI-Native/backend/docs/methodology/readme.md` |
| Golden 约定 | `AI-Native/backend/docs/methodology/golden.md` |
| 接入与按需补全 | `AI-Native/ONBOARDING.md` |
| Skill 治理 | `AI-Native/backend/docs/methodology/skill-governance.md` |
| 前端线 | `AI-Native/frontend/README.md`（消费 `AI-Native/frontend/docs/handoff/`） |

---

## 变更记录

| 日期 | 变更 |
|------|------|
<!-- arch:microservices -->
| {YYYY-MM-DD} | 初版（由 AI-Native 微服务模板生成） |
<!-- arch:monolith -->
| {YYYY-MM-DD} | 初版（由 AI-Native 模板生成，架构形态：单体） |
<!-- arch:end -->
