---
name: feature-coding
description: >-
  将 Story + 详设 + OpenAPI 落地为可运行 Java 代码：按 TDD 分层编写 *-impl/BFF 测试与实现，
  支持全新实现、增量补全、需求变更后同步。用于功能编码、Story 实现、TDD 开发、
  按详设编码、按 AC 写测试与实现、增量补全模块等场景。
---

# 功能编码（Story + 详设 → Java + mvn test）

以 Story + 详设 + OpenAPI 为输入，在 Story 范围内**一体化 TDD**（先写/补测试，再写/修 Java），
产出分层架构代码与 `*/src/test/java/` 单元/API 测试，Story 范围 `mvn test` 全绿后交付。

本 Skill 继承**公司级通用流程**（九步、缺口三分法、契约偏差），按本仓库 **Java 21 + Spring Boot / Spring Cloud 微服务架构**特化（仓库模式、调用协议、ORM、响应格式与内部鉴权见画像 §5.4）。见 [README.md](../../../README.md)、[java-project.md](../../rules/java-project.md)。

## 定位与边界

- **做什么**：Story 范围内目标微服务 `*-api`/`*-impl`/BFF + 测试一体化 TDD；URL 整改时同步**当前 Story** 详设/OpenAPI
- **不做**：需求拆解（`story-splitting`）、详设/契约从零编写（`detail-design`）
- **不做**：发布前端 handoff 包（归 `api-handoff`）；本 Skill 只保证代码与契约一致
- **不做**：全库存量测试审计（本仓库无 `test-quality-audit` Skill）、禅道 Bug 单（走 `bugfix` Skill，见下文区分）
- **不做**：各微服务关键链路白盒集成/场景测试（`*IT`/`*ScenarioIT`，归 `integration-test-design` Skill）；本 Skill 仅写单元 / 入口 API / 持久化单测
- **不做**：独立「需求变更」Skill；禁止修改 Story 需求正文（仅在最终代码审查通过、收尾全仓 `clean verify` 与 `validate-skills.sh --quiet-tick` 全绿且无后续 `integration-test-design` 阶段时，将当前 Story 表头 `状态` 更新为「已完成」）
- **不做**：改 Rule、`docs/*/_golden/`；改**非当前 Story** 的详设/OpenAPI operation 业务定义
- **条件允许**：**当前 Story** 详设/OpenAPI 的 URL/路径同步

**与存量测试治理**：本仓库无独立 `test-quality-audit` Skill；本 Skill 负责新 Story TDD，存量治理按需人工或后续 Skill。

## 输入方式

- **必备**：Story 需求卡（用户 `@` 或按编号自动查找）
- **必备**：测试规格 TS（`docs/test-spec/{Epic编号}/TS-{Story编号}-*.md`；缺失则阻断，提示先跑 `test-spec-alignment`）
- **必备**：详设 `DD-STORY-{Epic编号}-{序号}-*.md`（§9 测试策略是 TS 的输入；缺失则阻断，见降级策略表）
- **必备（含 HTTP 层时）**：OpenAPI（`docs/api/{服务标识}/openapi.yaml`）
- **可选**：实现范围（全 Story / 指定层 / 指定 AC）；`@` schema、词表

### 触发示例

```text
/feature-coding 实现 STORY-E{nn}-001
@docs/requirements/E{nn}/STORY-E{nn}-001-{slug}.md
@docs/design/_golden/DD-STORY-GOLDEN-001-*.md

按变更记录重新实现 STORY-{Epic编号}-{序号}
只实现 {domain-a}-impl 的 Service 层
```

---

## 流程

### 步骤 1：加载上下文资产

按顺序读取（Selection：只加载与当前 Story 相关的内容）：

1. `references/implementation-checklist.md`（**缺失则阻断**）
1b. `../detail-design/references/bff-domain-boundary-guide.md`（详设含 BFF + 域时 **必读**）
1c. `{company-common}` 公共库（含 `{Result<T>}`、`{BizException}` 等）核心 API 约定已内联进 `rules/exception-and-result.md`（下方第 2 步自动注入，**无需额外 Read**）；完整说明见 [rules/exception-and-result.md](../../rules/exception-and-result.md)（按需延伸阅读）
2. **显式读取** Rule：
   - `rules/java-project.md`
   - `rules/bff-domain-boundary.md`（改 BFF 或 `*-impl` 时）
   - `rules/tdd-project-conventions.md`
   - `rules/exception-and-result.md`（含 HTTP 或域错误码时）
   - `rules/mybatis-conventions.md`（含持久化且画像 §5.4 P-3 选定 MyBatis 时；文首「项目实现」仍为 `[TBD]` 则阻断）。选定 JPA / jOOQ 等时改为读取替换后的持久化 Rule，文首未写明主键或删除则阻断
   - `rules/memory-safe-io.md`（详设命中上传/导出/ZIP 时）；[memory-safe-io-guide.md](../../reference/memory-safe-io-guide.md)
3. `references/test-quality.md`（单元测试质量，对应公司级 `unit-test-quality`）
4. `docs/design/_golden/DD-STORY-GOLDEN-001-*.md` §9 测试策略（缺失则读同服务已有 `*Test.java`，汇总注明）
5. [README.md](../../../README.md)、`architecture/system-landscape.md`：微服务清单、URL、**§5.4 两档技术选型**（P-1~P-6 任一项仍为 `[TBD]` 时，步骤 4 **阻断**）
6. `glossary/domain-glossary.md`（按需；缺失则跳过）
7. Epic 编号：取自 Story 所在目录名（无全局指针）
8. 详设 §9 测试策略、§8 代码骨架（**编码权威来源**）
9. **测试规格 TS（必备）**：`glob docs/test-spec/{Epic编号}/TS-{Story编号}-*.md`（无迭代则 `glob docs/test-spec/**/TS-{Story编号}-*.md`）。TS 为**用例来源与 Mock 边界权威**（步骤 4 缺口清单、步骤 6 测试写法直接消费；见 [test-spec-alignment SKILL](../test-spec-alignment/SKILL.md)）；**缺失则阻断**，提示先跑 `test-spec-alignment`

进入步骤 6 前还须阅读：同模块已有 `*Test.java`、详设 §8 列出的类（增量场景）。

**进入对应编码层前**按需读取 [layer-guides.md](references/layer-guides.md) 对应章节（Mapper / Service / BFF / Client）及 [bff-domain-boundary-guide.md](../detail-design/references/bff-domain-boundary-guide.md)。

### 步骤 2：加载 Story + 初步解析

**Story 自动查找**（用户 `@` 优先）：

```text
1. 用户 @ 的 Story 路径 → 直接使用
2. 指令含 STORY-E{nn}-{序号} → glob docs/requirements/**/STORY-{Epic编号}-{序号}*.md
3. 仅关键词 → docs/requirements/ 标题模糊匹配（多命中则 AskQuestion）
4. 均未命中 → 阻断，请用户 @ Story 或给出编号
```

**Epic 编号**（与 detail-design 对齐）：`用户指令 > Story 所在目录名 > 询问用户`

从 Story 提取：Story 编号、AC/BR 列表、变更记录、**服务/模块**字段、前端-only AC 线索、跨 Story BR 引用（`STORY-{Epic编号}-{序号}`、`STORY-{Epic编号}-{序号}.BRn`）。

**模块预判**（终判在步骤 4）：用 Story「服务/模块」字段；不臆测。

**执行模式判定**（可组合，汇总须全部列出）：

| 模式 | 判定 |
|------|------|
| 全新 | 目标 `*-impl`/BFF 目录几乎为空 |
| 增量 | 详设 §8 类已存在或同模块已有测试 |
| 变更后 | Story 含「变更记录」 |
| 单层限定 | 用户指定只实现某层（下层须已存在且满足 AC） |

### 步骤 3：自动查找详设 / OpenAPI / schema

1. 读系统画像 → 微服务清单（§二）与 §5.4 选型（仓库模式 P-1、调用协议 P-2、ORM P-3、响应/错误码 P-4、内部鉴权 P-5）；**服务标识**：详设「服务/模块」> Story 服务/模块 > 画像
2. **详设**（用户 `@` 优先）：
   - `docs/design/{Epic编号}/DD-{Story编号}-*.md`
   - 无迭代：`glob docs/design/**/DD-{Story编号}-*.md`（多命中则 AskQuestion）
3. **OpenAPI**（实现范围**含 BFF HTTP** 时必备；仅域 Service 可跳过并注明）：
   - `docs/api/{服务标识}/openapi.yaml`（C 端）
   - `docs/api/{服务标识}/openapi.yaml`（B 端）
   - 从详设 §5 AC→API 映射定位**当前 Story** 的 operation
4. **schema**：`docs/schema/{服务标识}/schema.md`（推荐，缺失可降级）

**跨 Story BR**：按编号 glob 加载被引用 Story 的 BR 段落。

### 步骤 4：确认模块 + 扫描存量 + 缺口评估

#### 模块终判（两阶段：步骤 2 预判 → 此处终判）

| 优先级 | 来源 |
|--------|------|
| 1 | 详设 §8 代码骨架 / AC→追溯表 |
| 2 | Story「服务/模块」 |
| 3 | 当前 Story OpenAPI operation + 画像 |
| 4 | 用户指令 |

无法终判 → **阻断类提问**。预判与终判不一致时以终判为准，汇总说明。

#### 路径映射（本仓库）

| 类型 | 路径 |
|------|------|
| 服务契约 | `{project}-{domain-a}/{domain-a}-api/src/main/java/` — 远程客户端/接口（按画像 P-2）、DTO、域错误码枚举 `{Domain}ErrorCode` |
| 领域微服务实现 | `{project}-{domain-a}/{domain-a}-impl/` — 独立启动类、内部远程入口（内部 Controller 或 RPC Provider）、`facade`、`service`、`client` |
| 持久化与迁移 | `*-impl/infrastructure/`（DO、持久化访问层，按画像 P-3）+ `*-impl/src/main/resources/db/migration/` |
| App BFF | `{project}-bff-app/` — 独立启动；对外 Controller、鉴权 Filter、下游远程客户端封装 |
| Admin BFF | `{project}-bff-admin/` — 独立启动；对外 Controller、鉴权、下游远程客户端封装 |
| 网关（可选） | `{project}-gateway/` — 路由转发、清理外部伪造请求头、拦截内部路径（按画像 P-5） |
| 单元测试 | 各服务 `*-impl/src/test/java/` |
| 入口 API 测试 | 各 BFF 或领域服务 `src/test/java/` — `@WebMvcTest` / MockMvc |
| 单服务集成测试 | 各微服务 `src/test/java/`（`{Scenario}IT`/`*ScenarioIT`，归 `integration-test-design` Skill） |

扫描现有 Java 与测试，对照 AC 产出**缺口清单**（若派发简报未附代码坐标，优先运行 `python scripts/gen_code_map.py --stdout --service <涉及服务>` 1 秒速查既有路由、表/XML、领域枚举常量、跨模块接口签名与推荐样板，避免全仓 `glob` 漫游）。

#### 缺口三分法

| 类型 | 动作 |
|------|------|
| **阻断** | 错误码未定义；AC 与接口契约业务语义冲突；详设与契约字段/错误码不一致；权限不明；无 schema 且无 §8 持久化设计；含对外/内部 HTTP 但 OpenAPI 缺失 → 提问或建议 detail-design；**详设 §8 在 BFF 与领域服务重复同职责工具类** → 回溯 detail-design；**画像 §5.4 第一档（P-1~P-6）或本 Story 命中的第二档（E-1~E-7）仍为 `[TBD]`** → 阻断请用户拍板回写画像；**已选 MyBatis 但 `rules/mybatis-conventions.md`「项目实现」的主键或删除仍为 `[TBD]`，或已选其他 ORM 但替换规则文首未写明主键或删除** → 阻断；**重复造公共库已有的响应/异常/工具类**（对齐画像 §3.7）→ 阻断；**不写实现代码** |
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

**实现顺序**（自下而上；用户限定单层时只执行对应层）：

```text
1. DO/Entity + 持久化访问层（详设 §6 要求新表/查询时，按画像 §5.4 P-3）
   - 新/改表：Flyway 落盘到**本服务** `{service}-impl/src/main/resources/db/migration/V{n}__{Story}.sql`（严禁修改已合并脚本）；
     若本服务持久化单测另维护 `src/test/resources/schema.sql`，确保与本服务 Flyway 结果逐表同构（见 schema-conventions §1.4）
2. *-api：DTO、远程契约客户端/接口（按画像 P-2）、域错误码枚举
3. Service（域规则、状态机；本地 `@Transactional` 仅限本服务单库）
4. Facade + 领域服务内部远程入口（内部 Controller 或 RPC Provider，按 P-2 / P-5）
5. BFF Controller + Request/Response VO + 下游远程客户端封装
6. 网关路由 / 本服务配置（仅 Story 明确要求时；单服务测试 profile 须关闭服务发现，按 E-1）
```

每层：**先测试（按缺口）→ 实现 → 按 `rules/java-project.md`「构建命令约定」跑局部快测**（单仓库多服务：上游纯单测 `*-api` 模块改后先 `mvn -B -o install -pl {api-module}` 不跳单测，含容器 IT 上游用 `mvn -B -o -q install -DskipTests -pl {upstream} -am`；目标服务跑 `mvn -B -o test -pl {service-module} -Dtest={受影响单测}` **不带 `-am`**；一服务一仓直接 `mvn -B -o test -Dtest={受影响单测}`）。

**持久化未就绪快捷路径**：可先写 Service 测试（Mock 持久化层与下游远程客户端），不得 Service 测直连 DB。

**各层要点**：

| 层 | 测试位置 | 禁止 |
|----|----------|------|
| Service / Facade | 各服务 `*-impl/src/test/java/*ServiceTest` | 真实 HTTP/RPC、真实 DB |
| 内部远程入口 | 本服务 `*-impl/src/test/java/`（HTTP 入口可用 `@WebMvcTest` Mock Service） | 暴露到公网网关、吞异常 |
| BFF API | `{project}-bff-*/src/test/java/*ControllerTest` — `@WebMvcTest` + Mock 下游远程客户端 | 依赖 `*-impl` 或断言下游库 |
| 单服务集成 | 各微服务 `src/test/java/`（`{Scenario}IT`/`*ScenarioIT`） | 依赖真实下游微服务或真实注册中心；**归 `integration-test-design` Skill，不在本 Skill 编写** |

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

### 步骤 7：Story 范围局部验收（对齐 `rules/java-project.md`「构建命令约定」）

工作目录：仓库根（含根 `{project}/pom.xml`；一服务一独立仓库/单模块仓直接去掉 `-pl`，首次拉仓或增改 POM 依赖时去掉 `-o`）。卡内迭代 `-pl` **严禁带 `-am`**，编码与 L3 修复期严禁无过滤跑全量存量 IT 或整套 E2E（控在 30–90s 内保 Prompt Cache TTL）：

```bash
# 1. 上游模块有改动时先安装到本地仓库：
#    - 纯单测/契约模块（如 *-api、*-common）：不加 -DskipTests，数秒拦下枚举/契约计数回归
mvn -B -o install -pl {project}-{domain-a}/{domain-a}-api
#    - 含容器 IT 的上游模块：跳过测试快速安装
mvn -B -o -q install -DskipTests -pl {upstream-module} -am

# 2. 送审前局部验收（受影响模块全量单测 + 本卡新增/受影响定点 IT；不带 -am；PowerShell 下含 . / , / * 参数须加双引号）：
#    - 纯单测改动（无 IT）：走 mvn test（严禁无 -Dit.test 跑 mvn verify 导致静默全跑存量 *IT）
mvn -B -o test -pl {project}-{domain-a}/{domain-a}-impl
mvn -B -o test -pl {project}-bff-app
#    - 含受影响定点 IT（不传 -Dtest 自动覆盖该模块全量单测；新增路由/DDL/基础种子数据须同步更新全量断言 IT 一并纳入；单模块默认不加 failIfNoSpecifiedTests=false 并核对 Tests run > 0）：
mvn -B -o verify -pl {target-module} "-Dit.test={本卡新增/受影响IT}"
```

**验收标准**：受影响模块全量单测与本卡新增/受影响定点 IT **全部通过**（严禁编码/修复/送审前无过滤跑全量存量 IT 或整套 E2E）。全量构建验证 `mvn -B -o clean verify` 每张 Story 仅跑 1 次：若本卡**无后续 `integration-test-design` 阶段**，在步骤 8 收尾触发（触发 L3 R2 差量复审时同步并行）；若需走 `integration-test-design`，统一推迟到该阶段收尾仅跑 1 次。

**禁止** `@Disabled` / 删测 / 注释断言使 Story 范围变绿。

失败处理：

| 情形 | 动作 |
|------|------|
| 新测红、实现未写 | TDD 预期，继续实现 |
| AC 未变、原绿测变红 | 修实现 |
| AC 已变、测未更新 | 先改测试 |
| 环境问题 | 汇总注明 |

### 步骤 8：独立代码审查（commit 前）

**触发**：Step 7 受影响模块全量单测与定点 IT 全部通过后、实现汇总/commit 前。规则见 [code-review.md](../../rules/code-review.md)。

**动作**：

1. **定档**：按规则 §二（L0 文档/路径/机械改动不派 agent；L1 ≤3 文件；L2 一般功能；L3 核心链路/DDL/跨模块契约；机械改动不因文件数升档）。
2. **提交审查**：独立只读审查人（新开的 AI 会话 / 只读审查子代理 / 人），按规则 §三给全输入——档位、改动背景（Story/AC）、分组变更文件清单（核心生产类 / 配置与 SQL / 测试类）、上游工件路径、自动门禁结果、关注点；要求审查代理首 2–3 轮每批并行 6–10 个 `read_file`。
3. **对话内闭环（严禁落盘）**：审查人只读并在消息中直接返回 findings 与结论；**严禁创建或落盘 `docs/reviews/` 下的任何 `REVIEW-CODE-*.md` 文件**。主会话将 findings 通过 `send_message` 交由原实现代理定向修复。
4. **闭环与复审**：L1=P0/P1；L2=P0/P1 + 正确性/安全 P2；L3=P0–P2；P3 记录；不默认复审，仅 L3 且第 1 轮有 P0 或触及核心逻辑的 P1 修复时差量复审一次（与收尾全仓 `clean verify` 并行）；连续 2 轮不通过交还人工。
5. **放行与 Story 状态收尾**：结论「通过」且该档位闭环门槛满足，才允许进入 `integration-test-design` / commit / 提测。若本卡**无后续 `integration-test-design` 阶段**，在收尾全仓 `mvn -B -o clean verify`（若触发 L3 R2 差量复审则同步并行）与 `bash scripts/validate-skills.sh --quiet-tick` 全绿后，**必须将当前 Story 表头 `状态` 更新为「已完成」**（仅改表头不改需求正文）。

**约束**：

- 审查通过前禁止 commit/push。
- L0 改动（纯注释/格式化/重命名/日志文案）不送审，在汇总中注明跳过原因。
- 不把代码审查塞进 Story 审查；两者对象与时机不同。
- 审查人只读，不修代码；修复由本 Skill/实现者完成。

### 步骤 9：实现汇总（仅对话输出）

**默认**：在对话末尾输出结构化汇总，**不自动落盘**；用户明确要求时可写入 `docs/design/summaries/SUMMARY-STORY-{Epic编号}-{序号}-{slug}.md`（命名由 `epic_registry.py` 校验）。

```markdown
## 实现汇总 — STORY-{Epic编号}-{序号}

### 1. 元信息
- 模块：{{project}-bff-app / {domain-a}-impl / ...}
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
- Story 状态收尾：{若无后续 integration-test-design 且全仓 clean verify + validate-skills 全绿，已更新当前 Story 表头状态为「已完成」}

### 10. 建议后续
- detail-design 补 {缺口}
```

---

## URL 合规规则

对外完整路径（经 API 网关路由至 BFF）：

```text
/api/v1/{project}/app/{resource}     # C 端 {project}-bff-app
/api/v1/{project}/admin/{resource}   # B 端 {project}-bff-admin
```

内部服务间路径（若画像 §5.4 P-2 选 HTTP 协议）：遵循画像 §5.4 **P-5** 内部前缀（如 `/internal/v1/{service}/{resource}`），并确认 API 网关禁止对外转发。

| 段 | 来源 |
|----|------|
| 前缀 | `rules/java-project.md` / system-landscape §六 |
| resource | OpenAPI paths 末段（与详设 §5 一致） |

**整改须同步**：BFF `*Controller`、`@WebMvcTest` 请求 path、**当前 Story** 详设与 OpenAPI。

**共享 OpenAPI**：仅改当前 Story 的 paths 及**仅服务当前 operation** 的 components；`servers`/`security` 全局变更须在汇总列同文件未整改 path；共享 components 影响其他 operation → **阻断**，须 detail-design 或用户确认。

---

## 契约偏差

| 情形 | 处理 |
|------|------|
| 详设 vs OpenAPI 业务字段/错误码不一致 | **以 OpenAPI 为准**；暂停 API 实现，提示统一或回溯 detail-design |
| AC 技术无法满足 | 列偏差，建议更新 Story/详设，不静默改需求 |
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
| `{project}-{domain-a}/{domain-a}-api/`、`*-impl/`、`{project}-bff-*/`、`{project}-common/` | ✅ |
| `*/src/test/java/` | ✅ |
| `{project}-gateway/`（路由/安全配置） | ✅（Story 需要时） |
| 当前 Story `DD-*.md`、`docs/api/**/openapi.yaml`（URL/路径同步） | ✅ |
| 当前 Story 表头 `状态`（仅收尾放行改为「已完成」，禁止修改需求正文） | ✅（放行后） |
| `docs/requirements/**` 正文、`_golden/`、`rules/` | ❌ |
| 其他模块实现、非当前 Story 详设/OpenAPI 业务定义 | ❌（须用户显式授权） |

---

## 降级策略

| 缺失资产 | 处理 |
|----------|------|
| `implementation-checklist.md` | **阻断** |
| TS（测试规格） | **阻断**，提示先跑 `test-spec-alignment` |
| 详设 | **阻断**——先补详设 §9，或由 `test-spec-alignment` 显式解除 TS §6 阻断 |
| OpenAPI | 含 BFF HTTP → 阻断；仅域 Service → 跳过 API 层 |
| schema | 从详设 §6 / OpenAPI 推断 |
| 测试样板 | 读同模块已有 `*Test.java` |
| 系统画像 URL | 用 `rules/java-project.md` 默认前缀并标注 |

---

## 与 Rule 的协作

本 Skill 管流程与 TDD 顺序；Rule 与配套文档管质量标准。步骤 1 显式读取 Rule；可执行项见 `implementation-checklist.md`。

| 步骤 | 引导 |
|------|------|
| 步骤 6 分层/依赖 | `rules/java-project.md`、`rules/bff-domain-boundary.md`、[layer-guides.md](references/layer-guides.md) |
| 步骤 6 测试 | `rules/tdd-project-conventions.md`、[test-quality.md](references/test-quality.md) |
| 步骤 6 响应/异常 | `rules/exception-and-result.md` |
| 步骤 6 持久化 | `rules/mybatis-conventions.md`、[schema-conventions.md](../detail-design/references/schema-conventions.md) §1.4（Flyway 与测试 schema 同构约束） |
| 步骤 6 大文件 IO | `rules/memory-safe-io.md`、[memory-safe-io-guide.md](../../reference/memory-safe-io-guide.md) |
| 步骤 6 BFF API | layer-guides §5 / **§5.1**（中文 JavaDoc + `@Tag`/`@Operation`/`@Schema`）、[openapi-conventions.md](../detail-design/references/openapi-conventions.md) §6 |
| 步骤 6 Client | layer-guides §6、详设时序图 |
| 步骤 8 代码审查 | [code-review.md](../../rules/code-review.md)（独立只读，对话闭环不落盘） |

冲突时：**规范听 Rule，流程听 Skill**。

---

## 依赖的项目资产

| 资产 | 路径 |
|------|------|
| `{company-common}` 公共库 API 约定 | `rules/exception-and-result.md` |
| 实现检查清单 | `references/implementation-checklist.md` |
| 分层编码指引 | `references/layer-guides.md` |
| 测试质量 | `references/test-quality.md` |
| 内存安全 IO | `reference/memory-safe-io-guide.md` |
| Golden 测试参考 | `docs/design/_golden/DD-STORY-GOLDEN-001-*.md` §9 |
| Story | `docs/requirements/{Epic编号}/STORY-*.md` |
| 详设 | `docs/design/{Epic编号}/DD-*.md` |
| OpenAPI | `docs/api/{服务标识}/` |
| schema | `docs/schema/{服务标识}/schema.md` |
| 系统画像 | `architecture/system-landscape.md` |
| Epic 编号 | Story 所在目录 / Epic 卡「编号」 |
| 实现汇总（可选落盘） | `docs/design/summaries/` |

---

## 延伸阅读

- [docs/methodology/feature-coding.md](../../docs/methodology/feature-coding.md)
- [README.md](README.md)
