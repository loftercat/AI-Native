---
name: integration-test-design
description: >-
  每波或 Epic 收尾时复核集成测试缺口、补跨卡链路的集成测试（本卡的定点集成测试随 feature-coding 写）。
  把制品内的关键链路写成可重复的白盒集成/场景测试（*IT/*ScenarioIT，独立容器 DB，
  进程外依赖与外部系统一律模拟隔离）。用于集成测试设计、真实 SQL/事务/落库验证、
  外部接口契约保真守护等场景。
---

## 0. 什么时候用、复核做什么（两种架构通用）

每张卡测试规格里列出的定点集成测试，由 `feature-coding` 随卡写、随卡审，不归本 Skill。本 Skill 只在两种时候用：

1. **集成缺口复核**：每一波（交付计划里的一个实现波次）编码完成后可以复核一次，Epic 全部编码完成后必须复核一次。先跑 `python3 AI-Native/backend/scripts/workflow_checks.py covered --epic E{nn}` 列出测试规格、增量卡和跨卡测试清单里已写成「测试类#方法」的用例（`covered` 只收需求卡状态为「已完成」的卡，汇总表头为「AC / INV」；按波次复核时本波还没 `finish` 的卡不会出现，这些卡直接读它们的测试规格 §2 对照），对照代码里实际存在的 `*IT`，找五类缺口：
   - **测试规格标了集成但没写的**。
   - **跨卡链路没有集成测试的**（一张卡的产出被另一张卡消费）。
   - **测试基类和替身不符合项目 [integration-testing.md](../../standards/integration-testing.md)「测试基类与替身开关」「本项目既成做法」的**。
   - **反证没做或没填的**：测试规格 §2.1 反证表「结果」一栏空着或是「未红」的。
   - **下游卡 IT 用直写库夹具、绕过上游卡写入路径的**：下游卡的测试夹具直接往别的卡负责的表里插数据，绕过了上游卡的写路径，两张卡各自的测试都绿，链路本身没人测。这一类最常见，也最容易机械找出来。查法：在测试资源（种子 SQL、`TestDataFactory`、`@Sql` 脚本）里搜 `INSERT INTO <表>`，对照详设和画像里这张表归哪张卡写，归别的卡的就是候选链路；补法是至少加一条经上游卡入口写入、再由下游卡读取的跨卡用例。

   **只补缺口，不重写已有测试**。本轮补上的跨卡测试登记进本 Epic 的跨卡测试清单 `docs/test-spec/E{nn}/IT-CROSS-E{nn}.md`（表头：`| 链路 | 用例（测试类#方法） | 层 | 涉及卡 | 补于 |`），`covered` 会一并读取，QA 看到的自动化覆盖才完整。本轮来不及补、延后处理的缺口，记进运行台账「排队待修」（卡号写「跨卡」或涉及的卡），Epic 收尾的 `ledger` 检查会拦住；不记进「只是告知的」。
2. **专门的跨卡链路测试**：用户点名要验证某条跨卡链路时。

两种情况下，§6 第 2 步的输入都是「上面找到的缺口」，不是某一张卡的测试规格。**入口形态、端口、数据清理方式、测试基类以项目的 `standards/integration-testing.md` 为准**，本 Skill 不另定；下文提到的 `RANDOM_PORT`、`AbstractIntegrationTest` 等是该规范的默认内容，项目规范另有约定时照项目的来。

<!-- arch:microservices -->
# integration-test-design（微服务单服务集成测试）

## 1. 定位

把**单个微服务内**的关键链路写成可重复的白盒集成/场景测试——真实请求经本服务完整入口栈进入业务逻辑、落到本服务真实持久化层与独立容器数据库，**本服务边界之外的下游微服务与第三方系统一律模拟隔离**。

- **输入**：已实现业务 Story + 详设（含时序图或 §9）+ 可选 TS（含或不含集成段）
- **输出**：归属微服务 `*-impl/src/test/java/`（或 BFF `src/test/java/`）下 `*IT` / `*ScenarioIT`（继承本服务 `AbstractIntegrationTest`（项目 `standards/integration-testing.md` 有项目例外时以项目为准））
- **不做**：单元测试 / `@WebMvcTest` MockMvc 测试（归 `feature-coding`）；多微服务真实联调主链路验证（部署后归 `api-blackbox-test`）；存量测试审计（`test-quality-audit`）；Bug 修复（`bugfix`）；改业务实现代码；改 Story/详设正文和状态（Story 在编码收尾时已标「已完成」）
- **触发时机**：需验证「本服务真实入口 + SQL + 本地事务 + 落库 + 下游远程调用契约」时

**与 `feature-coding`、`api-blackbox-test` 的边界**：
- `feature-coding` 管单服务的单元测试 / 入口 MockMvc 测试 / 持久化单测；
- 本 Skill 专管**单服务**白盒集成测试 `*IT`（真实 DB + 模拟下游微服务）；
- **跨微服务完整主链路**在测试环境部署后由 `api-blackbox-test`（及可选画像 §5.4 E-5 契约测试）验证。

## 2. 何时触发

- 已实现业务 Story + 详设时序/§9，需验证本服务内真实落库、本地事务、状态机与下游远程调用契约
- TS 含单服务集成层用例需消费
- 接入真实下游服务或外部第三方前需守住契约边界

**不触发**：单 Service/Facade 逻辑（单元测试）；纯参数守卫/VO 转换（BFF MockMvc 测试）；仅验证「启动不报错」（冒烟，归 `feature-coding`）。

## 3. 前置加载（按序点名）

| # | 资产 | 路径 | 缺失时 |
|---|------|------|--------|
| 1 | 集成测试规范 | `standards/integration-testing.md` | **阻断** |
| 2 | 三个决策记录 | `docs/methodology/integration-test-design.md` §2 | **阻断** |
| 3 | 集成测试编写指南 | `references/integration-test-guide.md` | **阻断** |
| 4 | Mock 策略指南 | `references/mock-strategy.md` | **阻断** |
| 5 | 种子数据指南 | `references/seeding-guide.md` | **阻断** |
| 6 | 系统画像（通信矩阵、外部系统与 §5.4 选型） | `architecture/system-landscape.md` §3.6 / §四 / §5.4 | 第一档（P-1~P-4）或本阶段命中的 P-5 / E-1 / E-5 仍为 `[TBD]` 时 **阻断** |
| 7 | 当前 Story 详设时序/§9 | `docs/design/{Epic编号}/DD-STORY-*.md` | **阻断**（AC-09） |
| 8 | 测试规格 TS（若存在） | `docs/test-spec/{Epic编号}/TS-STORY-*.md` | 不存在则跳过 |

> **缺失阻断提示**：Rule 或任一配套指南（1~5）缺失 → **阻断**，输出「缺集成测试 Rule/指南，无法确定入口形态与 Mock 边界」，不写 `*IT`。
> **无详设阻断**：第 7 项缺失（无详设时序图且无 §9）→ **阻断**，输出「缺详设时序图/§9，无法确定集成链路与服务归属」，不输出空 `*IT`。

## 4. 输入

- **必备**：已实现业务 Story（AC/BR）+ 详设（含时序图或 §9）
- **可选**：TS（含或不含集成段）；对外/内部接口契约（`docs/api/{服务标识}/`）；schema

## 5. 输出

- 归属微服务 `src/test/java/` 下 `*IT` / `*ScenarioIT`（继承本服务 `AbstractIntegrationTest`（项目 `standards/integration-testing.md` 有项目例外时以项目为准））
- 必要时增量补本服务 `TestDataFactory` 方法、本服务共享种子 SQL（`src/test/resources/db/test-data/`）
- **不产生业务功能代码；不改 Story/详设正文**，也不改 Story 状态

## 6. 标准流程

```text
1. 加载资产清单（§3）；Rule 或任一指南缺失 → 阻断；无详设时序/§9 → 阻断；画像 §5.4 第一档（P-1~P-4）或本阶段命中的 P-5（内部鉴权头）/ E-1（服务注册配置隔离）/ E-5（契约测试）为 `[TBD]` → 阻断
2. 输入是 §0 找到的缺口；涉及某张卡时读它的 TS 集成段（AC-03）：
   - TS 含已展开单服务集成层用例（写明主路径/断言/Mock 边界，非「可选」占位）→ 消费该段
   - TS 无集成层用例（或仅标「可选/归 integration-test-design」未展开）→ 按详设时序图 + 系统画像自行设计，或明确跳过（须给理由）
   - 不得新建/改写 TS 冒充 test-spec-alignment
3. 定 Mock 与下游模拟边界（mock-strategy.md）：
   - 本服务内部链路（入口 → Facade → Service → 持久化 → 本服务容器 DB）一律真实，不得 Mock
   - 进程外下游微服务（见画像 §3.6 通信矩阵）必须模拟隔离：
     · 画像 P-2 为 HTTP/OpenFeign → 优先 WireMock 起动态端口 HTTP 桩（对齐下游 docs/api/{下游服务}/openapi.yaml）
     · 画像 P-2 为 Dubbo/gRPC → 使用对应 RPC 测试 Stub 或 @MockBean 远程客户端
   - 第三方外部系统（支付/外部平台/外部认证）→ 链路通过性用 @MockBean，HTTP 契约保真用 WireMock
   - 同一测试方法内对同一依赖不可混用 @MockBean 与 WireMock
   - 若画像 §5.4 E-5 选定了自动化契约测试（Spring Cloud Contract / Pact），按所选工具生成/校验契约桩
4. 定数据与环境隔离（seeding-guide.md）：
   - 建表：本服务 `@SpringBootTest` 由本服务 Flyway 自动迁移 `{service}-impl/src/main/resources/db/migration/`
   - 环境隔离：测试 profile 关闭服务注册发现与远程配置（按画像 E-1），确保离线可跑
   - 共享主数据放本服务 `src/test/resources/db/test-data/*.sql`；用例数据用本服务 `TestDataFactory` 构造
   - 每用例独立数据，清理方式按 integration-testing.md「数据隔离」和「本项目既成做法」（模板默认的 `@AfterEach` 清理、`RANDOM_PORT` 入口，项目 `standards/integration-testing.md` 有项目例外时以项目为准）
5. 写断言（对齐 AC）：
   - 响应：状态码、业务码与关键返回字段（对齐画像 §3.7）
   - DB：查本服务真实容器库断言落库结果（状态、金额，以及画像 §5.4 P-3 删除分支规定的列；仅软删支断言 `deleted`）
   - 下游交互：必要时断言 WireMock/Stub 收到符合契约的请求路径、透传头（P-5）与入参
   - 禁止只 assert 未抛异常
6. 命名：{Scenario}IT / {链路}ScenarioIT；@DisplayName 标 STORY-{Epic编号}-{序号} AC-n
7. 运行本服务集成测试（对齐 `standards/coding.md`「构建命令约定」，注意 `mvn test` 不跑 `*IT`）：
   - 单仓库多服务：上游纯单测 `*-api` 改后先 `mvn -B -o install -pl {api-module}`（不跳单测），目标服务编码与 L3 修复期均须用 `mvn -B -o verify -pl {service-module} "-Dit.test={本卡新增/受影响IT}"`（**不带 `-am`**，严禁修完局部问题无过滤反复全跑重容器模块；若仅重跑单个 IT 跳过单测，加 `"-Dtest=__none__" "-Dsurefire.failIfNoSpecifiedTests=false"`，严禁加 `-DskipTests`（只有跨模块时先 `install -pl <被依赖模块> -DskipTests` 这一步例外，见 USAGE「执行节奏」）；单模块默认不加 `-Dfailsafe.failIfNoSpecifiedTests=false` 并核对 `Tests run > 0`）；多仓去掉 `-pl`（首次拉仓或增改 POM 依赖时去 `-o`）
   - 若本卡新增 HTTP 路由 / DDL / 基础种子数据，须检索并同步更新仓库已有全量路由或种子数据断言 IT 并纳入 `-Dit.test`；核对单条 < 10s、单服务全量 < 3min
8. 代码审查（合入前）：按 [code-review.md](../../rules/code-review.md) §二 定档（通常 L1/L2；核心链路/契约 → L3），派独立只读审查人（首轮批量并行读文件）在对话 / 子代理消息内闭环，**严禁创建或落盘 `docs/reviews/` 报告文件**；审查通过（若触发 L3 R2 差量复审，与收尾全仓 `mvn -B -o clean verify` 同步并行）且 `bash scripts/validate-skills.sh --quiet-tick` 全绿即完成复核；Story 状态不动
```

## 7. 边界

- **不写**单元测试 / `*ControllerTest`（归 `feature-coding`）
- **不改**业务实现代码
- **入口形态和端口**按 integration-testing.md「测试入口形态」：MockMvc 不是集成测试，被要求用 MockMvc 写集成测试时拒绝并指向该规范
- **禁止** Mock 本服务内部的 Service / 持久化层 / 本服务 DB
- **禁止**单服务集成测试强依赖真实下游微服务进程、真实注册中心（Nacos/Consul）或真实第三方外部环境
- **数据清理**按 integration-testing.md「数据隔离」，不依赖会失效的回滚

## 8. 延伸阅读

- [docs/methodology/integration-test-design.md](../../docs/methodology/integration-test-design.md)（三决策）
- [integration-test-guide.md](references/integration-test-guide.md)
- [mock-strategy.md](references/mock-strategy.md)
- [seeding-guide.md](references/seeding-guide.md)
- [test-line.md](../../docs/methodology/test-line.md)
<!-- arch:monolith -->
# integration-test-design（制品内集成测试）

## 1. 定位

把**制品内**的关键链路写成可重复的白盒集成/场景测试——真实请求经完整入口栈进入业务逻辑、落到真实持久化层与独立容器数据库；**同制品内的其他模块走真实实现，外部系统一律模拟隔离**。

- **输入**：已实现业务 Story + 详设（含时序图或 §9）+ 可选 TS（含或不含集成段）
- **输出**：制品 `src/test/java/` 下归属模块分包里的 `*IT` / `*ScenarioIT`（继承制品的 `AbstractIntegrationTest`（项目 `standards/integration-testing.md` 有项目例外时以项目为准））
- **不做**：单元测试 / `@WebMvcTest` MockMvc 测试（归 `feature-coding`）；部署后真实环境主链路验证（归 `api-blackbox-test`）；存量测试审计（`test-quality-audit`）；Bug 修复（`bugfix`）；改业务实现代码；改 Story/详设正文和状态（Story 在编码收尾时已标「已完成」）
- **触发时机**：需验证「真实入口 + SQL + 本地事务（含跨模块写入）+ 落库 + 外部调用契约」时

**与 `feature-coding`、`api-blackbox-test` 的边界**：
- `feature-coding` 管单元测试 / 入口 MockMvc 测试 / 持久化单测；
- 本 Skill 专管白盒集成测试 `*IT`（真实 DB + 真实模块协作 + 模拟外部系统）；
- **部署后的完整主链路**在测试环境由 `api-blackbox-test` 验证。

## 2. 何时触发

- 已实现业务 Story + 详设时序/§9，需验证真实落库、本地事务、状态机、跨模块协作与外部调用契约
- TS 含集成层用例需消费
- 接入外部第三方前需守住契约边界

**不触发**：单 Service 逻辑（单元测试）；纯参数守卫/VO 转换（Controller MockMvc 测试）；仅验证「启动不报错」（冒烟，归 `feature-coding`）。

## 3. 前置加载（按序点名）

| # | 资产 | 路径 | 缺失时 |
|---|------|------|--------|
| 1 | 集成测试规范 | `standards/integration-testing.md` | **阻断** |
| 2 | 三个决策记录 | `docs/methodology/integration-test-design.md` §2 | **阻断** |
| 3 | 集成测试编写指南 | `references/integration-test-guide.md` | **阻断** |
| 4 | Mock 策略指南 | `references/mock-strategy.md` | **阻断** |
| 5 | 种子数据指南 | `references/seeding-guide.md` | **阻断** |
| 6 | 系统画像（调用矩阵、外部系统与 §5.4 选型） | `architecture/system-landscape.md` §二 / §3.6 / §四 / §5.4 | 第一档（P-1~P-4）或本阶段命中的 P-5 / E-5 仍为 `[TBD]` 时 **阻断** |
| 7 | 当前 Story 详设时序/§9 | `docs/design/{Epic编号}/DD-STORY-*.md` | **阻断**（AC-09） |
| 8 | 测试规格 TS（若存在） | `docs/test-spec/{Epic编号}/TS-STORY-*.md` | 不存在则跳过 |

> **缺失阻断提示**：Rule 或任一配套指南（1~5）缺失 → **阻断**，输出「缺集成测试 Rule/指南，无法确定入口形态与 Mock 边界」，不写 `*IT`。
> **无详设阻断**：第 7 项缺失（无详设时序图且无 §9）→ **阻断**，输出「缺详设时序图/§9，无法确定集成链路与模块归属」，不输出空 `*IT`。

## 4. 输入

- **必备**：已实现业务 Story（AC/BR）+ 详设（含时序图或 §9）
- **可选**：TS（含或不含集成段）；对外接口契约（`docs/api/{制品标识}/`）；schema

## 5. 输出

- 制品 `src/test/java/` 下归属模块分包里的 `*IT` / `*ScenarioIT`（继承制品的 `AbstractIntegrationTest`（项目 `standards/integration-testing.md` 有项目例外时以项目为准））
- 必要时增量补 `TestDataFactory` 方法、共享种子 SQL（`src/test/resources/db/test-data/`，按模块分目录）
- **不产生业务功能代码；不改 Story/详设正文**，也不改 Story 状态

## 6. 标准流程

```text
1. 加载资产清单（§3）；Rule 或任一指南缺失 → 阻断；无详设时序/§9 → 阻断；画像 §5.4 第一档（P-1~P-4）或本阶段命中的 P-5（鉴权头）/ E-5（契约测试）为 `[TBD]` → 阻断
2. 输入是 §0 找到的缺口；涉及某张卡时读它的 TS 集成段（AC-03）：
   - TS 含已展开集成层用例（写明主路径/断言/Mock 边界，非「可选」占位）→ 消费该段
   - TS 无集成层用例（或仅标「可选/归 integration-test-design」未展开）→ 按详设时序图 + 系统画像自行设计，或明确跳过（须给理由）
   - 不得新建/改写 TS 冒充 test-spec-alignment
3. 定模拟边界（mock-strategy.md）：
   - 被测模块内部链路（入口 → Service → 持久化 → 容器 DB）一律真实，不得 Mock
   - 同制品内的其他模块（见画像 §3.6）默认走真实实现；仅当对方模块本迭代尚未实现时，才对其 api/ 接口用 @MockBean 临时替身，并在 TS 标明
   - 第三方外部系统（支付/外部平台/外部认证）→ 链路通过性用 @MockBean，HTTP 契约保真用 WireMock
   - 同一测试方法内对同一依赖不可混用 @MockBean 与 WireMock
   - 外部系统的桩响应体对齐对方接口文档（出处见画像 §四）
4. 定数据与环境隔离（seeding-guide.md）：
   - 建表：`@SpringBootTest` 启动制品时由迁移工具自动执行迁移目录（位置见画像 §二）
   - 环境隔离：测试 profile 关闭远程配置与对外部系统的真实连接，确保离线可跑
   - 共享主数据放 `src/test/resources/db/test-data/*.sql`（按模块分目录）；用例数据用 `TestDataFactory` 构造；需要其他模块的数据时用对方的种子脚本或调对方 api/ 造数，不直接写对方的表
   - 每用例独立数据，清理方式按 integration-testing.md「数据隔离」和「本项目既成做法」（模板默认的 `@AfterEach` 清理、`RANDOM_PORT` 入口，项目 `standards/integration-testing.md` 有项目例外时以项目为准）
5. 写断言（对齐 AC）：
   - 响应：状态码、业务码与关键返回字段（对齐画像 §3.7）
   - DB：查真实容器库断言落库结果（跨模块写入的 AC 须同时断言各模块的落库与回滚）（状态、金额，以及画像 §5.4 P-3 删除分支规定的列；仅软删支断言 `deleted`）
   - 外部交互：必要时断言 WireMock 收到符合契约的请求路径、签名头与入参
   - 禁止只 assert 未抛异常
6. 命名：{Scenario}IT / {链路}ScenarioIT；@DisplayName 标 STORY-{Epic编号}-{序号} AC-n
7. 运行集成测试（对齐 `standards/coding.md`「构建命令约定」，注意 `mvn test` 不跑 `*IT`）：
   - 上游模块改后先 `mvn -B -o install -pl {upstream-module}`（不跳单测），编码与 L3 修复期均须用 `mvn -B -o verify -pl {制品模块} "-Dit.test={本卡新增/受影响IT}"`（**不带 `-am`**，严禁修完局部问题无过滤反复全跑重容器模块；若仅重跑单个 IT 跳过单测，加 `"-Dtest=__none__" "-Dsurefire.failIfNoSpecifiedTests=false"`，严禁加 `-DskipTests`（只有跨模块时先 `install -pl <被依赖模块> -DskipTests` 这一步例外，见 USAGE「执行节奏」）；单模块默认不加 `-Dfailsafe.failIfNoSpecifiedTests=false` 并核对 `Tests run > 0`）；单模块工程去掉 `-pl`（首次拉仓或增改 POM 依赖时去 `-o`）
   - 若本卡新增 HTTP 路由 / DDL / 基础种子数据，须检索并同步更新仓库已有全量路由或种子数据断言 IT 并纳入 `-Dit.test`；核对单条 < 10s、单个业务模块的集成测试 < 3min
8. 代码审查（合入前）：按 [code-review.md](../../rules/code-review.md) §二 定档（通常 L1/L2；核心链路/契约 → L3），派独立只读审查人（首轮批量并行读文件）在对话 / 子代理消息内闭环，**严禁创建或落盘 `docs/reviews/` 报告文件**；审查通过（若触发 L3 R2 差量复审，与收尾全仓 `mvn -B -o clean verify` 同步并行）且 `bash scripts/validate-skills.sh --quiet-tick` 全绿即完成复核；Story 状态不动
```

## 7. 边界

- **不写**单元测试 / `*ControllerTest`（归 `feature-coding`）
- **不改**业务实现代码
- **入口形态和端口**按 integration-testing.md「测试入口形态」：MockMvc 不是集成测试，被要求用 MockMvc 写集成测试时拒绝并指向该规范
- **禁止** Mock 被测模块内部的 Service / 持久化层 / DB
- **禁止**为了省事把同制品内已实现的其他模块整体 Mock 掉
- **禁止**集成测试强依赖真实第三方外部环境
- **数据清理**按 integration-testing.md「数据隔离」，不依赖会失效的回滚

## 8. 延伸阅读

- [docs/methodology/integration-test-design.md](../../docs/methodology/integration-test-design.md)（三决策）
- [integration-test-guide.md](references/integration-test-guide.md)
- [mock-strategy.md](references/mock-strategy.md)
- [seeding-guide.md](references/seeding-guide.md)
- [test-line.md](../../docs/methodology/test-line.md)
<!-- arch:end -->
