---
name: feature-coding
description: >-
  将 Story + 详设 + OpenAPI 落地为可运行 Java 代码：按 TDD 分层编写各层测试与实现，
  支持全新实现、增量补全、需求变更后同步。用于功能编码、Story 实现、TDD 开发、
  按详设编码、按 AC 写测试与实现、增量补全模块等场景。
---

# 功能编码（Story + 详设 → Java + mvn test）

以 Story + 详设 + OpenAPI 为输入，在 Story 范围内**一体化 TDD**（先写/补测试，再写/修 Java），
产出分层架构代码与 `*/src/test/java/` 单元/API 测试，Story 范围 `mvn test` 全绿后交付。

<!-- arch:microservices -->
本 Skill 继承**公司级通用流程**（九步、缺口三分法、契约偏差），按本仓库 **Java 21 + Spring Boot / Spring Cloud 微服务架构**特化（仓库模式、调用协议、ORM、响应格式与内部鉴权见画像 §5.4）。见 [README.md](../../../README.md)、[coding.md](../../standards/coding.md)。
<!-- arch:monolith -->
本 Skill 继承**公司级通用流程**（九步、缺口三分法、契约偏差），按本仓库 **Java 21 + Spring Boot 单体架构**特化（仓库模式、调用方式、ORM、响应格式与入站鉴别见画像 §5.4）。见 [README.md](../../../README.md)、[coding.md](../../standards/coding.md)、[architecture-boundary.md](../../standards/architecture-boundary.md)。
<!-- arch:end -->

## 定位与边界

<!-- arch:microservices -->
- **做什么**：Story 范围内目标微服务 `*-api`/`*-impl`/BFF + 测试一体化 TDD；URL 整改时同步**当前 Story** 详设/OpenAPI
<!-- arch:monolith -->
- **做什么**：Story 范围内目标模块（Controller / `api/` / Service / 持久层）+ 测试一体化 TDD；URL 整改时同步**当前 Story** 详设/OpenAPI
<!-- arch:end -->
- **不做**：需求拆解（`story-splitting`）、详设/契约从零编写（`detail-design`）
- **不做**：发布前端 handoff 包（归 `api-handoff`）；本 Skill 只保证代码与契约一致
- **不做**：全库存量测试审计（本仓库无 `test-quality-audit` Skill）、禅道 Bug 单（走 `bugfix` Skill，见下文区分）
<!-- arch:microservices -->
- **本卡的定点集成测试随卡写**：测试规格 §2 里层为「集成」的用例（`*IT`），按 [standards/integration-testing.md](../../standards/integration-testing.md) 在本 Skill 里和单测一起写、送审前跑绿，写之前先读该规范「本项目既成做法」一节，照已有做法写；本 Epic 第一张写集成测试的卡收尾时负责填这张表，后续卡改了机制在同一提交里更新；按测试规格 §2.1 反证表逐行做反证（改坏那一处应当变红），把结果填进表的「结果」一栏
- **不做**：跨卡链路的集成测试和 Epic 收尾的集成测试缺口复核（归 `integration-test-design` Skill）
<!-- arch:monolith -->
- **本卡的定点集成测试随卡写**：测试规格 §2 里层为「集成」的用例（`*IT`），按 [standards/integration-testing.md](../../standards/integration-testing.md) 在本 Skill 里和单测一起写、送审前跑绿，写之前先读该规范「本项目既成做法」一节，照已有做法写；本 Epic 第一张写集成测试的卡收尾时负责填这张表，后续卡改了机制在同一提交里更新；按测试规格 §2.1 反证表逐行做反证（改坏那一处应当变红），把结果填进表的「结果」一栏
- **不做**：跨卡链路的集成测试和 Epic 收尾的集成测试缺口复核（归 `integration-test-design` Skill）
<!-- arch:end -->
- **不做**：独立「需求变更」Skill；不改变 Story 需求含义（只允许按「偏差清单」同步含义不变的表述；表头 `状态` 仅在最终代码审查通过、收尾全仓 `clean verify` 与 `validate-skills.sh --quiet-tick` 全绿后更新为「已完成」）
- **不做**：改 Rule、`docs/*/_golden/`；改**非当前 Story** 的详设/OpenAPI operation 业务定义
- **条件允许**：**当前 Story** 详设/OpenAPI 的 URL/路径同步

**与存量测试治理**：本仓库无独立 `test-quality-audit` Skill；本 Skill 负责新 Story TDD，存量治理按需人工或后续 Skill。

## 输入方式

- **必备**：Story 需求卡（用户 `@` 或按编号自动查找）
- **必备**：测试规格 TS（`docs/test-spec/{Epic编号}/TS-{Story编号}-*.md`；缺失则阻断，提示先跑 `test-spec-alignment`）
- **必备**：详设 `DD-STORY-{Epic编号}-{序号}-*.md`（§9 测试策略是 TS 的输入；缺失则阻断，见降级策略表）
- **增量卡例外**：表头「来源」以「变更：」开头的增量卡（[rules/change-intake.md](../../rules/change-intake.md) 小变更路径），以卡内「实现要点」代替详设、卡内「测试用例」表代替测试规格，没有 DD、TS 不阻断；契约有变化时仍要先改 OpenAPI
<!-- arch:microservices -->
- **必备（含 HTTP 层时）**：OpenAPI（`docs/api/{服务标识}/openapi.yaml`）
<!-- arch:monolith -->
- **必备（含 HTTP 层时）**：OpenAPI（`docs/api/{制品标识}/openapi.yaml`）
<!-- arch:end -->
- **可选**：实现范围（全 Story / 指定层 / 指定 AC）；`@` schema、词表

### 触发示例

```text
/feature-coding 实现 STORY-E{nn}-001
@docs/requirements/E{nn}/STORY-E{nn}-001-{slug}.md
@docs/design/_golden/DD-STORY-GOLDEN-001-*.md

按变更记录重新实现 STORY-{Epic编号}-{序号}
<!-- arch:microservices -->
只实现 {domain-a}-impl 的 Service 层
<!-- arch:monolith -->
只实现 {module-a} 的 Service 层
<!-- arch:end -->
```

---

## 流程

### 步骤 1：加载上下文资产

按顺序读取（Selection：只加载与当前 Story 相关的内容）：

1. `references/implementation-checklist.md`（**缺失则阻断**）
<!-- arch:microservices -->
1b. `../detail-design/references/guard-domain-boundary-guide.md`（详设含 BFF + 域时 **必读**）
<!-- arch:monolith -->
1b. `../detail-design/references/guard-domain-boundary-guide.md`（详设含对外接口时 **必读**）
<!-- arch:end -->
1c. `{company-common}` 公共库（含 `{Result<T>}`、`{BizException}` 等）核心 API 约定已内联进 `standards/response-and-errors.md`（下方第 2 步自动注入，**无需额外 Read**）；完整说明见 [standards/response-and-errors.md](../../standards/response-and-errors.md)（按需延伸阅读）
2. **显式读取**技术规范（文件标注「项目规范接管」时以其对照表与来源文档为准）：
   - `standards/coding.md`
<!-- arch:microservices -->
   - `standards/architecture-boundary.md`（改 BFF 或 `*-impl` 时）
   - `standards/base-integration.md`（状态为「适用」时）
<!-- arch:monolith -->
   - `standards/architecture-boundary.md`
   - `standards/base-integration.md`（状态为「适用」时）
<!-- arch:end -->
   - `standards/unit-testing.md`
   - `standards/response-and-errors.md`（含 HTTP 或域错误码时）
   - `standards/persistence.md`（含持久化且画像 §5.4 P-3 选定 MyBatis 时）。选定 JPA / jOOQ 等时改为读取替换后的持久化 Rule；主键与删除结论一律读画像 P-3，未定则阻断
   - `rules/memory-safe-io.md`（详设命中上传/导出/ZIP 时）；[memory-safe-io-guide.md](../../reference/memory-safe-io-guide.md)
3. `references/test-quality.md`（单元测试质量，对应公司级 `unit-test-quality`）
4. `docs/design/_golden/DD-STORY-GOLDEN-001-*.md` §9 测试策略（缺失则读同服务已有 `*Test.java`，汇总注明）
<!-- arch:microservices -->
5. [README.md](../../../README.md)、`architecture/system-landscape.md`：微服务清单、URL、**§5.4 两档技术选型**（第一档 P-1~P-4 任一项仍为 `[TBD]`、或本 Story 命中的第二档项仍为 `[TBD]` 时，步骤 4 **阻断**）
<!-- arch:monolith -->
5. [README.md](../../../README.md)、`architecture/system-landscape.md`：制品与模块清单、URL、**§5.4 两档技术选型**（第一档 P-1~P-4 任一项仍为 `[TBD]`、或本 Story 命中的第二档项仍为 `[TBD]` 时，步骤 4 **阻断**）
<!-- arch:end -->
6. `glossary/domain-glossary.md`（按需；缺失则跳过）
7. Epic 编号：取自 Story 所在目录名（无全局指针）
8. 详设 §9 测试策略、§8 代码骨架（**编码权威来源**）
9. **测试规格 TS（必备）**：按路径模式 `docs/test-spec/{Epic编号}/TS-{Story编号}-*.md` 查找（无迭代则 按路径模式 `docs/test-spec/**/TS-{Story编号}-*.md` 查找）。TS 为**用例来源与 Mock 边界权威**（步骤 4 缺口清单、步骤 6 测试写法直接消费；见 [test-spec-alignment SKILL](../test-spec-alignment/SKILL.md)）；**缺失则阻断**，提示先跑 `test-spec-alignment`

进入步骤 6 前还须阅读：同模块已有 `*Test.java`、详设 §8 列出的类（增量场景）。

<!-- arch:microservices -->
**进入对应编码层前**按需读取 [layer-guides.md](references/layer-guides.md) 对应章节（Mapper / Service / BFF / Client）及 [guard-domain-boundary-guide.md](../detail-design/references/guard-domain-boundary-guide.md)。
<!-- arch:monolith -->
**进入对应编码层前**按需读取 [layer-guides.md](references/layer-guides.md) 对应章节（Mapper / Service / Controller / Client）及 [guard-domain-boundary-guide.md](../detail-design/references/guard-domain-boundary-guide.md)。
<!-- arch:end -->

### 步骤 2：加载 Story + 初步解析

**Story 自动查找**（用户 `@` 优先）：

```text
1. 用户 @ 的 Story 路径 → 直接使用
2. 指令含 STORY-E{nn}-{序号} → 按路径模式查找 docs/requirements/**/STORY-{Epic编号}-{序号}*.md
3. 仅关键词 → docs/requirements/ 标题模糊匹配（多命中则问用户）
4. 均未命中 → 阻断，请用户 @ Story 或给出编号
```

> 本卡详设若是和上游并行写的（上游当时还没编码，见 detail-design「详设不超前」）：开工前对照上游的实际代码核一遍详设，有出入先改详设（走 detail-design）再编码。

**Epic 编号**（与 detail-design 对齐）：`用户指令 > Story 所在目录名 > 询问用户`

从 Story 提取：Story 编号、AC/BR 列表、变更记录、**服务/模块**字段、前端-only AC 线索、跨 Story BR 引用（`STORY-{Epic编号}-{序号}`、`STORY-{Epic编号}-{序号}.BRn`）。

**模块预判**（终判在步骤 4）：用 Story「服务/模块」字段；不臆测。

**执行模式判定**（可组合，汇总须全部列出）：

| 模式 | 判定 |
|------|------|
<!-- arch:microservices -->
| 全新 | 目标 `*-impl`/BFF 目录几乎为空 |
<!-- arch:monolith -->
| 全新 | 目标模块目录几乎为空 |
<!-- arch:end -->
| 增量 | 详设 §8 类已存在或同模块已有测试 |
| 变更后 | Story 含「变更记录」 |
| 单层限定 | 用户指定只实现某层（下层须已存在且满足 AC） |

### 步骤 3：自动查找详设 / OpenAPI / schema

<!-- arch:microservices -->
1. 读系统画像 → 微服务清单（§二）与 §5.4 选型（仓库模式 P-1、调用协议 P-2、ORM P-3、响应/错误码 P-4、内部鉴权 P-5）；**服务标识**：详设「服务/模块」> Story 服务/模块 > 画像
<!-- arch:monolith -->
1. 读系统画像 → 制品与模块清单（§二）与 §5.4 选型（仓库模式 P-1、调用方式 P-2、ORM P-3、响应/错误码 P-4）；**模块标识**：详设「服务/模块」> Story 服务/模块 > 画像
<!-- arch:end -->
2. **详设**（用户 `@` 优先）：
   - `docs/design/{Epic编号}/DD-{Story编号}-*.md`
   - 无迭代：按路径模式 `docs/design/**/DD-{Story编号}-*.md` 查找（多命中则问用户）
<!-- arch:microservices -->
3. **OpenAPI**（实现范围**含 BFF HTTP** 时必备；仅域 Service 可跳过并注明）：
<!-- arch:monolith -->
3. **OpenAPI**（实现范围**含对外 HTTP 接口**时必备；仅 Service 可跳过并注明）：
<!-- arch:end -->
<!-- arch:microservices -->
   - `docs/api/{服务标识}/openapi.yaml`（C 端）
   - `docs/api/{服务标识}/openapi.yaml`（B 端）
   - 从详设 §5 AC→API 映射定位**当前 Story** 的 operation
4. **schema**：`docs/schema/{服务标识}/schema.md`（推荐，缺失可降级）

**跨 Story BR**：按编号查找并加载被引用 Story 的 BR 段落。

### 步骤 4：确认模块 + 扫描存量 + 缺口评估

#### 模块终判（两阶段：步骤 2 预判 → 此处终判）

| 优先级 | 来源 |
|--------|------|
| 1 | 详设 §8 代码骨架 / AC→追溯表 |
| 2 | Story「服务/模块」 |
| 3 | 当前 Story OpenAPI operation + 画像 |
| 4 | 用户指令 |

无法终判 → **阻断类提问**。预判与终判不一致时以终判为准，汇总说明。

<!-- arch:monolith -->
   - `docs/api/{制品标识}/openapi.yaml`（C 端、B 端接口在同一份里按 tag 区分）

<!-- arch:end -->
#### 路径映射（本仓库）

| 类型 | 路径 |
|------|------|
<!-- arch:microservices -->
| 服务契约 | `{project}-{domain-a}/{domain-a}-api/src/main/java/` — 远程客户端/接口（按画像 P-2）、DTO、域错误码枚举 `{Domain}ErrorCode` |
| 领域微服务实现 | `{project}-{domain-a}/{domain-a}-impl/` — 独立启动类、内部远程入口（内部 Controller 或 RPC Provider）、`facade`、`service`、`client` |
| 持久化与迁移 | `*-impl/infrastructure/`（DO、持久化访问层，按画像 P-3）+ `*-impl/src/main/resources/db/migration/` |
| App BFF | `{project}-bff-app/` — 独立启动；对外 Controller、鉴权 Filter、下游远程客户端封装 |
| Admin BFF | `{project}-bff-admin/` — 独立启动；对外 Controller、鉴权、下游远程客户端封装 |
| 网关（可选） | `{project}-gateway/` — 路由转发、清理外部伪造请求头、拦截内部路径（按画像 P-5） |
| 单元测试 | 各服务 `*-impl/src/test/java/` |
| 入口 API 测试 | 各 BFF 或领域服务 `src/test/java/` — `@WebMvcTest` / MockMvc |
| 单服务集成测试 | 各微服务 `src/test/java/`（`{Scenario}IT`/`*ScenarioIT`；本卡的随卡写，跨卡链路归 `integration-test-design` 收尾复核） |

<!-- arch:monolith -->
| 模块对外接口 | `{module}/api/` — 给其他模块用的进程内接口、DTO、错误码枚举 `{Domain}ErrorCode` |
| 对外入口 | `{module}/controller/{end}/` — 对外 Controller、Request / VO |
| 业务实现 | `{module}/service/` — 业务逻辑、状态机、事务；`{Domain}Api` 的实现类 |
| 持久化与迁移 | `{module}/dal/`（DO、持久化访问层，按画像 P-3）+ 迁移目录（位置见画像 §二） |
| 外部系统适配 | 适配模块或 `{module}/client/` |
| 单元测试 / 入口 API 测试 | 归属模块 `src/test/java/` — JUnit + Mockito / `@WebMvcTest` |
| 集成测试 | 制品 `src/test/java/`（`{Scenario}IT`/`*ScenarioIT`；本卡的随卡写，跨卡链路归 `integration-test-design` 收尾复核） |

<!-- arch:end -->
扫描现有 Java 与测试，对照 AC 产出**缺口清单**（若派发简报未附代码坐标，优先运行 `python scripts/gen_code_map.py --stdout --service <涉及服务>` 1 秒速查既有路由、表/XML、领域枚举常量、跨模块接口签名与推荐样板，避免全仓按文件名漫游搜索）。

#### 缺口三分法

| 类型 | 动作 |
|------|------|
<!-- arch:microservices -->
| **阻断** | 错误码未定义；AC 与接口契约业务语义冲突；详设与契约字段/错误码不一致；权限不明；无 schema 且无 §8 持久化设计；含对外/内部 HTTP 但 OpenAPI 缺失 → 提问或建议 detail-design；**详设 §8 在 BFF 与领域服务重复同职责工具类** → 回溯 detail-design；**画像 §5.4 第一档（P-1~P-4）或本 Story 命中的第二档（P-5、P-6、E-1~E-7）仍为 `[TBD]`** → 阻断请用户拍板回写画像；**画像 §5.4 P-3 的主键或删除结论仍为 `[TBD]`** → 阻断；**重复造公共库已有的响应/异常/工具类**（对齐画像 §3.7）→ 阻断；**要用的中间件在画像 §3.10 登记为 `[TBD]` 或没有登记** → 阻断问人并回写 §3.10，不凭经验加依赖或另写封装；**不写实现代码** |
<!-- arch:monolith -->
| **阻断** | 错误码未定义；AC 与接口契约业务语义冲突；详设与契约字段/错误码不一致；权限不明；无 schema 且无 §8 持久化设计；含对外 HTTP 但 OpenAPI 缺失 → 提问或建议 detail-design；**详设 §8 在 Controller 层与 Service 层、或两个模块里重复同职责工具类，或引用其他模块的内部实现** → 回溯 detail-design；**画像 §5.4 第一档（P-1~P-4）或本 Story 命中的第二档（P-5、P-6、E-1~E-7）仍为 `[TBD]`** → 阻断请用户拍板回写画像；**画像 §5.4 P-3 的主键或删除结论仍为 `[TBD]`** → 阻断；**重复造公共库或基座已有的响应/异常/工具类与通用能力**（对齐画像 §3.7 与 `standards/base-integration.md`）→ 阻断；**要用的中间件在画像 §3.10 登记为 `[TBD]` 或没有登记** → 阻断问人并回写 §3.10，不凭经验加依赖或另写封装；**不写实现代码** |
<!-- arch:end -->
| **整改** | URL 不合规 → 列入增量计划，不阻断，步骤 6 同步改 |
| **可补充** | Demo 鉴权、测试 Fixture → `[AI推断]` 并实现 |

**阻断未解除前不得写实现**；对已明确 AC **允许**先写失败测试（红）。

**TS 为权威时**（步骤 1 命中 TS）：缺口清单以 TS §6「缺口与阻断项」为准，AC 覆盖对照 TS §2 追溯表；TS §2 未覆盖的 AC 补用例到 TS 或标 N/A（先经用户确认，勿静默改 TS）。

缺口清单模板：

```markdown
## 缺口清单 — STORY-{Epic编号}-{序号}
| 类别 | 项 | 动作 |
|------|-----|------|
| AC 覆盖 | AC-03 无测试 | 新增 {Entity}QueryServiceTest + {Resource}ControllerTest |
| URL | path 与 OpenAPI 不一致 | 整改 Controller @RequestMapping |
| 阻断 | OpenAPI 缺 {Domain}ErrorCode 错误示例 | 须先 detail-design |
```

### 步骤 5：增量计划

输出将**新建 / 修改 / 跳过**的文件列表（以详设 §8.4 为底稿）。

**默认策略**：展示计划后**继续执行**步骤 6，不等待用户逐条批准；用户明确反对或叫停时再停。

大范围改动（多模块、删大量测试）须在计划中突出标注。

### 步骤 6：分层 TDD 实现

> **基座事实**：详设 §1.3 里列为「留到编码」的基座事实（依赖宿主代码、详设阶段跑不了的），先写一个最小试验跑一遍再动手实现，试验经设计实际使用的入口走；列为「留到部署」的，按事实表写的替身实现，不在本机硬验；其余事实详设阶段已经跑过，不重复；结果（包括推翻原结论的）写回 `standards/base-integration.md` 的「基座事实表」，验证方式改成「已运行」。推翻了详设依据的，停下来回 `detail-design` 改，不在代码里将错就错。

**实现顺序**（自下而上；用户限定单层时只执行对应层）：

```text
<!-- arch:microservices -->
1. DO/Entity + 持久化访问层（详设 §6 要求新表/查询时，按画像 §5.4 P-3）
   - 新/改表：Flyway 落盘到**本服务** `{service}-impl/src/main/resources/db/migration/V{n}__{Story}.sql`（严禁修改已合并脚本）；
     若本服务持久化单测另维护 `src/test/resources/schema.sql`，确保与本服务 Flyway 结果逐表同构（见 schema-conventions §1.4）
2. *-api：DTO、远程契约客户端/接口（按画像 P-2）、域错误码枚举
3. Service（域规则、状态机；本地 `@Transactional` 仅限本服务单库）
4. Facade + 领域服务内部远程入口（内部 Controller 或 RPC Provider，按 P-2 / P-5）
5. BFF Controller + Request/Response VO + 下游远程客户端封装
6. 网关路由 / 本服务配置（仅 Story 明确要求时；单服务测试 profile 须关闭服务发现，按 E-1）
<!-- arch:monolith -->
1. DO/Entity + 持久化访问层（详设 §6 要求新表/查询时，按画像 §5.4 P-3）
   - 新/改表：迁移脚本落盘到迁移目录（位置见画像 §二）`V{n}__{Story}.sql`（严禁修改已合并脚本；全制品共用序号时先查当前最大序号）；
     若持久化单测另维护 `src/test/resources/schema.sql`，确保与迁移结果逐表同构（见 schema-conventions §1.4）
2. api/：本 Story 要提供给其他模块的接口、DTO、错误码枚举（没有跨模块需求就不建）
3. Service（域规则、状态机、`{Domain}Api` 实现；本地 `@Transactional` 可覆盖经 api/ 调用的其他模块写操作，不得包进外部系统调用）
4. Controller + Request/Response VO
5. 制品装配 / 配置（仅 Story 明确要求时）
<!-- arch:end -->
```

<!-- arch:microservices -->
每层：**先测试（按缺口）→ 实现 → 按 `standards/coding.md`「构建命令约定」跑局部快测**（单仓库多服务：上游纯单测 `*-api` 模块改后先 `mvn -B -o install -pl {api-module}` 不跳单测，含容器 IT 上游用 `mvn -B -o -q install -DskipTests -pl {upstream} -am`；目标服务跑 `mvn -B -o test -pl {service-module} -Dtest={受影响单测}` **不带 `-am`**；一服务一仓直接 `mvn -B -o test -Dtest={受影响单测}`）。
<!-- arch:monolith -->
每层：**先测试（按缺口）→ 实现 → 按 `standards/coding.md`「构建命令约定」跑局部快测**（上游模块改后先 `mvn -B -o install -pl {upstream-module}` 不跳单测；目标模块跑 `mvn -B -o test -pl {module} -Dtest={受影响单测}` **不带 `-am`**；单模块工程直接 `mvn -B -o test -Dtest={受影响单测}`）。
<!-- arch:end -->

<!-- arch:microservices -->
**持久化未就绪快捷路径**：可先写 Service 测试（Mock 持久化层与下游远程客户端），不得 Service 测直连 DB。
<!-- arch:monolith -->
**持久化未就绪快捷路径**：可先写 Service 测试（Mock 持久化层与其他模块的 `api/` 接口），不得 Service 测直连 DB。
<!-- arch:end -->

**各层要点**：

| 层 | 测试位置 | 禁止 |
|----|----------|------|
<!-- arch:microservices -->
| Service / Facade | 各服务 `*-impl/src/test/java/*ServiceTest` | 真实 HTTP/RPC、真实 DB |
| 内部远程入口 | 本服务 `*-impl/src/test/java/`（HTTP 入口可用 `@WebMvcTest` Mock Service） | 暴露到公网网关、吞异常 |
| BFF API | `{project}-bff-*/src/test/java/*ControllerTest` — `@WebMvcTest` + Mock 下游远程客户端 | 依赖 `*-impl` 或断言下游库 |
| 单服务集成 | 各微服务 `src/test/java/`（`{Scenario}IT`/`*ScenarioIT`） | 依赖真实下游微服务或真实注册中心；本卡测试规格列出的随卡写；跨卡链路归 `integration-test-design` 收尾复核 |

<!-- arch:monolith -->
| Service | 归属模块 `src/test/java/*ServiceTest` | 真实 HTTP、真实 DB、直接 new 其他模块的内部类 |
| Controller | 归属模块 `src/test/java/*ControllerTest` — `@WebMvcTest` + Mock 本模块 Service | 吞异常、断言数据库 |
| 集成测试 | 制品 `src/test/java/`（`{Scenario}IT`/`*ScenarioIT`） | 依赖真实外部系统；本卡测试规格列出的随卡写；跨卡链路归 `integration-test-design` 收尾复核 |

<!-- arch:end -->
**增量 TDD 分支**——对每条后端 AC：

1. 已有测试且绿、符合当前 AC → 保留（可补 `@DisplayName` 或注释 `STORY-{Epic编号}-{序号} AC-n`）
2. 已有测试失败 + AC 未变 → 修实现（测不动）；仅 URL 不合规 → 改路由与 MockMvc path
3. 已有测试失败 + AC 已变 → 确认 Story 已更新 → 改测 → 改实现
4. 无测试覆盖 → 先写失败测试 → 再实现
5. 有实现无追溯 → 补 DisplayName/注释，不重写逻辑
6. 变更记录废弃的 AC → 删/改用例，**禁止长期 `@Disabled`**

**前端-only AC**：后端不测不写；测试类文件头注释 N/A 及 AC 编号。

**新增错误码**：域模块 `{Domain}ErrorCode` 枚举 + OpenAPI `BusinessErrorBody` examples；OpenAPI 未声明则先补当前 Story operation 或标阻断。

按 `implementation-checklist.md` 每层完成后自检。

### 步骤 7：Story 范围局部验收（对齐 `standards/coding.md`「构建命令约定」）

<!-- arch:microservices -->
工作目录：仓库根（含根 `{project}/pom.xml`；一服务一独立仓库/单模块仓直接去掉 `-pl`，首次拉仓或增改 POM 依赖时去掉 `-o`）。卡内迭代 `-pl` **严禁带 `-am`**，编码与 L3 修复期严禁无过滤跑全量存量 IT 或整套 E2E（控在 30–90s 内保上下文缓存时效）：
<!-- arch:monolith -->
工作目录：仓库根（含根 `{project}/pom.xml`；单模块工程直接去掉 `-pl`，首次拉仓或增改 POM 依赖时去掉 `-o`）。卡内迭代 `-pl` **严禁带 `-am`**，编码与 L3 修复期严禁无过滤跑全量存量 IT 或整套 E2E（控在 30–90s 内保上下文缓存时效）：
<!-- arch:end -->

```bash
# 1. 上游模块有改动时先安装到本地仓库：
<!-- arch:microservices -->
#    - 纯单测/契约模块（如 *-api、*-common）：不加 -DskipTests，数秒拦下枚举/契约计数回归
mvn -B -o install -pl {project}-{domain-a}/{domain-a}-api
<!-- arch:monolith -->
#    - 纯单测模块（共享模块、被依赖的业务模块）：不加 -DskipTests，数秒拦下枚举/接口计数回归
mvn -B -o install -pl {upstream-module}
<!-- arch:end -->
#    - 含容器 IT 的上游模块：跳过测试快速安装
mvn -B -o -q install -DskipTests -pl {upstream-module} -am

# 2. 送审前局部验收（受影响模块全量单测 + 本卡新增/受影响定点 IT；不带 -am；PowerShell 下含 . / , / * 参数须加双引号）：
#    - 纯单测改动（无 IT）：走 mvn test（严禁无 -Dit.test 跑 mvn verify 导致静默全跑存量 *IT）
<!-- arch:microservices -->
mvn -B -o test -pl {project}-{domain-a}/{domain-a}-impl
mvn -B -o test -pl {project}-bff-app
<!-- arch:monolith -->
mvn -B -o test -pl {project}-module-{domain-a}
<!-- arch:end -->
#    - 含受影响定点 IT（不传 -Dtest 自动覆盖该模块全量单测；新增路由/DDL/基础种子数据须同步更新全量断言 IT 一并纳入；单模块默认不加 failIfNoSpecifiedTests=false 并核对 Tests run > 0）：
mvn -B -o verify -pl {target-module} "-Dit.test={本卡新增/受影响IT}"
```

**验收标准**：受影响模块全量单测与本卡新增/受影响定点 IT **全部通过**（严禁编码/修复/送审前无过滤跑全量存量 IT 或整套 E2E）。全量构建验证 `mvn -B -o clean verify` 每张 Story 仅跑 1 次：若本卡**无后续 `integration-test-design` 阶段**，在步骤 8 收尾触发（触发 L3 R2 差量复审时同步并行）；若需走 `integration-test-design`，统一推迟到该阶段收尾仅跑 1 次。

**禁止** `@Disabled` / 删测 / 注释断言使 Story 范围变绿。

失败处理：

| 情形 | 动作 |
|------|------|
| 新测红、实现未写 | TDD 预期，继续实现 |
| 新测只红到编译失败（新增参数、字段、方法签名类改动，实现没写时测试编译不过） | 可以接受，不必为见红先写空实现；在偏差清单或送审说明里写一句「AC-xx 见红只到编译失败」 |
| AC 未变、原绿测变红 | 修实现 |
| AC 已变、测未更新 | 先改测试 |
| 环境问题 | 汇总注明 |

> **定点验证命令速查**：多个测试类用逗号分隔，`-Dtest=ATest,BTest`、`-Dit.test=AIT,BIT`（PowerShell 下整个参数加双引号）。被依赖模块有改动先 `install`；纯单测模块不跳单测，只有含容器测试的上游模块安装时才加 `-DskipTests`。完整约定见 `standards/coding.md`「构建命令约定」。

#### 偏差清单（送审前，和代码同一个提交）

逐项对照需求卡、详设、测试规格、基座事实表、接口契约（OpenAPI），列出实现和它们不一致的地方。编码中途一发现就记下，不等到送审前再回忆。每一项二选一：改代码让它和文档一致；或者**在同一个提交里**改文档（需求卡也要回写，不只详设和测试规格），并在那份文档的变更记录里写一行原因。不留「代码已改、文档下次再说」的项。回写了哪些文档、各改了什么，在送审说明里逐条列出。

- 只是把表述改准确、含义不变的（比如 AC 里的字段名写错、错误码文案措辞），可以直接改需求卡正文，变更记录写「编码同步表述，含义不变」。
- **改变了 AC 含义的**（放宽或收紧了条件、换了错误码、改了成功或失败的判定），属于和 PRD 口径冲突，按「契约偏差」停下来问人，不自己改。
- 测试规格 §2 的用例名、断言随实现调整的，同步改测试规格；§2.1 反证表的「结果」一栏在这里填。

清单写进步骤 8 的送审输入（`code-review.md` §三第 7 项），没有偏差写「无」。`card_ops.py finish` 会机械检查测试规格里写的每个「测试类#方法」在代码里存在。

### 步骤 8：独立代码审查（本地提交后、标「已完成」前）

**触发**：Step 7 受影响模块全量单测与定点 IT 全部通过、偏差清单写好，本卡改动已**本地提交**（提交说明带卡号）后。审查人只读这个提交（`code-review.md` §三第 6 项）。规则见 [code-review.md](../../rules/code-review.md)。

**动作**：

1. **定档**：按规则 §二（L0 文档/路径/机械改动不派 agent；L1 ≤3 文件；L2 一般功能；L3 核心链路/DDL/部署或迁移任务/跨模块契约；机械改动不因文件数升档）。
2. **提交审查**：独立只读审查人（新开的 AI 会话 / 只读审查子代理 / 人），按规则 §三给全输入——档位、改动背景（Story/AC）、分组变更文件清单（核心生产类 / 配置与 SQL / 测试类）、上游工件路径、自动门禁结果、关注点；要求审查代理首 2–3 轮并行读 6–10 个文件。
3. **对话内闭环（严禁落盘）**：审查人只读并在消息中直接返回 findings 与结论；**严禁创建或落盘 `docs/reviews/` 下的任何 `REVIEW-CODE-*.md` 文件**。主会话将 findings 通过消息交由原实现代理定向修复。
4. **闭环与复审**：L1=P0/P1；L2=P0/P1 + 正确性/安全 P2；L3=P0–P2；P3 记录；不默认复审，仅 L3 且第 1 轮有 P0 或触及核心逻辑的 P1 修复时差量复审一次（与收尾全仓 `clean verify` 并行）；连续 2 轮不通过交还人工（用户一次性授权了「问题最后汇总（阻断照停）」时按 [execution-cadence.md](../../rules/execution-cadence.md) 第 8 条由主会话收口）。
5. **回写候选与画像 [TBD]（标「已完成」前）**：先运行 `python AI-Native/backend/scripts/workflow_checks.py writebacks --source STORY-{Epic编号}-{序号}`，本卡发往概设、画像、词表、JSD 等全局工件的回写候选必须全部关掉（这些是后续每张卡都要读的；脚本报「永远关不掉」的改写目标）；发往别的卡的可以留着，由目标卡开工时处理；目标卡**已完成**的除外，由本卡按 detail-design「改动已确认的卡」关掉。然后运行 `python AI-Native/backend/scripts/workflow_checks.py tbd` 列出画像和规范里仍是 `[TBD]` 的行，逐行看本卡代码是否已经事实上定下了（比如引入了缓存封装类、选了依赖、用了某个错误码号段）。定下了的按 [rules/system-landscape-change.md](../../rules/system-landscape-change.md) 回写，出处写类名或文件路径，并在收尾汇报里列出「本卡代码定下并回写了画像的几项」；没定下的不动。
6. **放行与 Story 状态收尾**：结论「通过」且该档位闭环门槛满足，才允许推送 / 提测。在收尾全仓 `mvn -B -o clean verify`（若触发 L3 R2 差量复审则同步并行）与 `bash scripts/validate-skills.sh --quiet-tick` 全绿后，**必须将当前 Story 表头 `状态` 更新为「已完成」**（仅改表头不改需求正文）：用 `python AI-Native/backend/scripts/card_ops.py finish STORY-{Epic编号}-{序号} --note "<审查闭环摘要>"`，它会先检查详设、测试规格已确认、本卡发往概设、画像、词表、JSD 等全局工件的回写候选已关，再翻状态并记变更记录。提交前可用 `card_ops.py files STORY-…` 看哪些改动属于本卡，归属不明的（代码、共享契约、事实表）自己判断。

**约束**：

- 提交与送审的先后、审查通过前能做什么，只以 [code-review.md](../../rules/code-review.md) §三第 6 项为准，这里不另写。
- L0 改动（纯注释/格式化/重命名/日志文案）不送审，在汇总中注明跳过原因。
- 不把代码审查塞进 Story 审查；两者对象与时机不同。
- 审查人只读，不修代码；修复由本 Skill/实现者完成。

### 步骤 9：实现汇总（仅对话输出）

**默认**：在对话末尾输出结构化汇总，**不自动落盘**；用户明确要求时可写入 `docs/design/summaries/SUMMARY-STORY-{Epic编号}-{序号}-{slug}.md`（命名由 `epic_registry.py` 校验）。

```markdown
## 实现汇总 — STORY-{Epic编号}-{序号}

### 1. 元信息
<!-- arch:microservices -->
- 模块：{{project}-bff-app / {domain-a}-impl / ...}
<!-- arch:monolith -->
- 模块：{{project}-module-{domain-a} / ...}
<!-- arch:end -->
- 模式：全新 / 增量 / 变更后（可组合）
- 输入：Story、详设、OpenAPI 路径

### 2. 修改文件清单

### 3. AC → 测试 → 实现 追溯表
| AC | 测试类/方法 | 实现位置 | 备注 |

### 4. 前端-only / N/A
### 5. [AI推断] 清单
### 6. URL 变更对照（若有）
### 7. mvn test 结果
- Story 范围：passed/failed
- 全库（可选）：...

### 8. 共享 OpenAPI 遗留项（若有）
### 9. 代码审查（对话内闭环，不落盘）
- 档位/结论：{L1/L2/L3} / {通过/不通过}
- 未闭环项：{无 / P0-P3 清单 / L0 跳过}
- Story 状态收尾：{全仓 clean verify + validate-skills 全绿，已更新当前 Story 表头状态为「已完成」}

### 10. 建议后续
- detail-design 补 {缺口}
```

---

## URL 合规规则

<!-- arch:microservices -->
对外完整路径（经 API 网关路由至 BFF；前缀以画像 §六 为准，下面是模板示例）：

```text
/api/v1/{project}/app/{resource}     # C 端 {project}-bff-app
/api/v1/{project}/admin/{resource}   # B 端 {project}-bff-admin
```

内部服务间路径（若画像 §5.4 P-2 选 HTTP 协议）：遵循画像 §5.4 **P-5** 内部前缀（如 `/internal/v1/{service}/{resource}`），并确认 API 网关禁止对外转发。

<!-- arch:monolith -->
对外完整路径（前缀以画像 §六 为准，下面是模板示例）：

```text
/api/v1/{project}/app/{resource}     # C 端：归属模块 controller/app/
/api/v1/{project}/admin/{resource}   # B 端：归属模块 controller/admin/
```

模块之间不设 HTTP 路径；发现详设里出现 `/internal/...` 之类的模块间路径 → 回溯 detail-design。

<!-- arch:end -->
| 段 | 来源 |
|----|------|
| 前缀 | `standards/coding.md` / system-landscape §六 |
| resource | OpenAPI paths 末段（与详设 §5 一致） |

<!-- arch:microservices -->
**整改须同步**：BFF `*Controller`、`@WebMvcTest` 请求 path、**当前 Story** 详设与 OpenAPI。
<!-- arch:monolith -->
**整改须同步**：`*Controller`、`@WebMvcTest` 请求 path、**当前 Story** 详设与 OpenAPI。
<!-- arch:end -->

**共享 OpenAPI**：仅改当前 Story 的 paths 及**仅服务当前 operation** 的 components；`servers`/`security` 全局变更须在汇总列同文件未整改 path；共享 components 影响其他 operation → **阻断**，须 detail-design 或用户确认。

---

## 契约偏差

| 情形 | 处理 |
|------|------|
| 详设 vs OpenAPI 业务字段/错误码不一致 | **以 OpenAPI 为准**；暂停 API 实现，提示统一或回溯 detail-design |
| AC 技术无法满足 | 列偏差，建议更新 Story/详设，不静默改需求；改变 AC 含义的停下来问人 |
| 仅 URL 不合规 | 整改类，步骤 6 同步 |

授权中「契约同步」**仅指 URL/路径**；业务语义变更须先 detail-design。

---

## 需求变更

不单独建需求变更 Skill。上游须先完成：

| 变更 | 上游 |
|------|------|
| AC/BR/范围 | story-splitting 或人工改 Story + 变更记录 |
| 接口/字段/错误码 | detail-design 增量详设 + OpenAPI |
| 仅 URL | 可在本 Skill 内同步详设/OpenAPI |

执行顺序：读变更记录 → 废弃 AC 删/改测 → 新 AC 改/增测（红）→ 改实现（绿）→ mvn test。

Story 未更新但用户要求改实现 → **拒绝**，提示先更新 Story。

**与 bugfix 区分**：AC 未变、生产/联调行为与 AC 不符 → 走 `bugfix` Skill 修实现（**不改 AC**）；AC 或变更记录已更新 → 本 Skill 需求变更流程。

---

## 授权边界

| 路径 | 默认 |
|------|------|
<!-- arch:microservices -->
| `{project}-{domain-a}/{domain-a}-api/`、`*-impl/`、`{project}-bff-*/`、`{project}-common/` | ✅ |
| `*/src/test/java/` | ✅ |
| `{project}-gateway/`（路由/安全配置） | ✅（Story 需要时） |
| 当前 Story `DD-*.md`、`docs/api/**/openapi.yaml`（URL/路径同步） | ✅ |
| 当前 Story 表头 `状态`（仅收尾放行改为「已完成」） | ✅（放行后） |
| 当前 Story 正文里含义不变的表述同步、当前 Story 的测试规格、基座事实表的事实行（按「偏差清单」，和代码同一个提交）；`standards/integration-testing.md`「本项目既成做法」段落（本 Epic 第一张写集成测试的卡填，后续卡改了机制时同步） | ✅ |
| `docs/requirements/**` 里改变含义的改动、`_golden/`、`rules/`、`standards/`（事实表的事实行和「本项目既成做法」段落除外） | ❌ |
| 其他模块实现、非当前 Story 详设/OpenAPI 业务定义 | ❌（须用户显式授权） |
<!-- arch:monolith -->
| Story 标注的归属模块与协同模块目录、共享模块 | ✅ |
| `*/src/test/java/` | ✅ |
| 制品（启动模块）的装配与配置 | ✅（Story 需要时） |
| 当前 Story `DD-*.md`、`docs/api/**/openapi.yaml`（URL/路径同步） | ✅ |
| 当前 Story 表头 `状态`（仅收尾放行改为「已完成」） | ✅（放行后） |
| 当前 Story 正文里含义不变的表述同步、当前 Story 的测试规格、基座事实表的事实行（按「偏差清单」，和代码同一个提交）；`standards/integration-testing.md`「本项目既成做法」段落（本 Epic 第一张写集成测试的卡填，后续卡改了机制时同步） | ✅ |
| `docs/requirements/**` 里改变含义的改动、`_golden/`、`rules/`、`standards/`（事实表的事实行和「本项目既成做法」段落除外） | ❌ |
| 其他模块实现、非当前 Story 详设/OpenAPI 业务定义 | ❌（须用户显式授权） |
| 基座 / 公司公共库的源码 | ❌（缺能力时登记需求，不在本仓绕过） |
<!-- arch:end -->

---

## 降级策略

| 缺失资产 | 处理 |
|----------|------|
| `implementation-checklist.md` | **阻断** |
| TS（测试规格） | **阻断**，提示先跑 `test-spec-alignment` |
| 详设 | **阻断**——先补详设 §9，或由 `test-spec-alignment` 显式解除 TS §6 阻断 |
| OpenAPI | 含对外 HTTP → 阻断；仅 Service → 跳过 API 层 |
| schema | 从详设 §6 / OpenAPI 推断 |
| 测试样板 | 读同模块已有 `*Test.java` |
| 系统画像 URL | 用 `standards/coding.md` 默认前缀并标注 |

---

## 与 Rule 的协作

本 Skill 管流程与 TDD 顺序；Rule 与配套文档管质量标准。步骤 1 显式读取 Rule；可执行项见 `implementation-checklist.md`。

| 步骤 | 引导 |
|------|------|
| 步骤 6 分层/依赖 | `standards/coding.md`、`standards/architecture-boundary.md`、[layer-guides.md](references/layer-guides.md) |
| 步骤 6 测试 | `standards/unit-testing.md`、[test-quality.md](references/test-quality.md) |
| 步骤 6 响应/异常 | `standards/response-and-errors.md` |
| 步骤 6 持久化 | `standards/persistence.md`、[schema-conventions.md](../detail-design/references/schema-conventions.md) §1.4（Flyway 与测试 schema 同构约束） |
| 步骤 6 大文件 IO | `rules/memory-safe-io.md`、[memory-safe-io-guide.md](../../reference/memory-safe-io-guide.md) |
| 步骤 6 对外 API | layer-guides §5 / **§5.1**（中文 JavaDoc + `@Tag`/`@Operation`/`@Schema`）、[openapi-conventions.md](../detail-design/references/openapi-conventions.md) §6 |
| 步骤 6 Client | layer-guides §6、详设时序图 |
| 步骤 8 代码审查 | [code-review.md](../../rules/code-review.md)（独立只读，对话闭环不落盘） |

冲突时：**规范听 Rule，流程听 Skill**。

---

## 依赖的项目资产

| 资产 | 路径 |
|------|------|
| `{company-common}` 公共库 API 约定 | `standards/response-and-errors.md` |
| 实现检查清单 | `references/implementation-checklist.md` |
| 分层编码指引 | `references/layer-guides.md` |
| 测试质量 | `references/test-quality.md` |
| 内存安全 IO | `reference/memory-safe-io-guide.md` |
| Golden 测试参考 | `docs/design/_golden/DD-STORY-GOLDEN-001-*.md` §9 |
| Story | `docs/requirements/{Epic编号}/STORY-*.md` |
| 详设 | `docs/design/{Epic编号}/DD-*.md` |
<!-- arch:microservices -->
| OpenAPI | `docs/api/{服务标识}/` |
| schema | `docs/schema/{服务标识}/schema.md` |
<!-- arch:monolith -->
| OpenAPI | `docs/api/{制品标识}/` |
| schema | `docs/schema/{模块标识}/schema.md` |
<!-- arch:end -->
| 系统画像 | `architecture/system-landscape.md` |
| Epic 编号 | Story 所在目录 / Epic 卡「编号」 |
| 实现汇总（可选落盘） | `docs/design/summaries/` |

---

## 延伸阅读

- [docs/methodology/feature-coding.md](../../docs/methodology/feature-coding.md)
- [README.md](README.md)
