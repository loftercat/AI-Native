# 集成测试规范

> 规范槽位 `integration-testing`（见 [README.md](README.md)）：集成测试的分层定位、测试库、入口形态、模拟边界。项目有自己的集成测试规范时由它接管本文件。

> 完整方法论与决策记录见 [docs/methodology/integration-test-design.md](../docs/methodology/integration-test-design.md)。
> 本规范管可执行的集成测试硬约束；流程与质量见 [feature-coding/SKILL.md](../skills/feature-coding/SKILL.md)、[test-quality.md](../skills/feature-coding/references/test-quality.md)。

<!-- arch:microservices -->
## 定位与测试分层

| 测试 | 位置 | 说明 |
|------|------|------|
| 单元测试 | 各服务 `*-impl/src/test/java/` | Mock 持久化层、下游远程客户端、外部 Client；**无 DB** |
| 入口 API 测试 | 各 BFF 或领域服务的 `src/test/java/` | `@SpringBootTest(MOCK)` / `@WebMvcTest` + MockMvc；Mock 下游远程客户端或 Service；**无 DB** |
| **单服务集成测试** | **各服务自己的 `*-impl/src/test/java/`（或 BFF `src/test/java/`）** | `@SpringBootTest` 跑**本服务完整链路**（真实入口 → Service → 真实 DB）；**进程外下游微服务与第三方系统一律模拟隔离** |
| **跨服务主链路验证** | 部署后测试环境 `tests/blackbox/` | 由 `api-blackbox-test`（及可选画像 §5.4 E-5 契约测试）承担多服务联调验证 |

**边界**：MockMvc 不是集成测试。HTTP 服务的单服务集成测试必须 `RANDOM_PORT` + 真实 HTTP；RPC 服务（按画像 §5.4 P-2）按所选框架走真实服务上下文 + 真实 DB。

## 必守

### 1. 每服务独立测试 DB 与迁移事实源（决策 A）

- **无 DB 层**（单元 / 入口 MockMvc 测试）：禁止引入 H2 或 Testcontainers；持久化访问层一律 Mock。
- **持久化层测试**（按画像 §5.4 **P-3** ORM 选型，如 MyBatis 的 `@MybatisTest` 或 JPA 的 `@DataJpaTest`）：使用 Testcontainers（与生产同类型数据库容器，继承本服务容器基类，与本服务迁移脚本同构）。
- **单服务集成测试（`*IT`）**：**每个有库的微服务各自维护独立的** `AbstractIntegrationTest`（Testcontainers）与独立的迁移目录 `{service}-impl/src/main/resources/db/migration/`；种子数据放本服务 `src/test/resources/db/test-data/*.sql`。
- **共享判定**：本服务内持久化测试与集成测试共用同一数据库引擎，**禁止**在项目内混用 H2 与目标数据库，**禁止**跨服务共享同一份 Flyway 迁移目录。
- **禁止修改已发布迁移脚本**；增量改表只能追加新版本号 `V{n}__*.sql`。

**弃用 H2 的判定依据**：
```text
① SQL 含目标数据库特有语法（FOR UPDATE / ON DUPLICATE KEY UPDATE / 地理函数 / 日期函数等）
② 为绕过 H2 而改写 SQL 或加 @Disabled（测试失真信号）
③ 需验证事务隔离 / 自动更新时间戳 / 唯一约束冲突行为
④ 表结构演进后，维护双份 DDL 的成本反超容器成本
```

### 2. 测试入口形态与服务发现隔离（决策 B）

| 层 | 形态 | 位置 |
|----|------|------|
| BFF 入口 API 测试 | `@SpringBootTest(webEnvironment = MOCK)` + `@AutoConfigureMockMvc` + Mock 下游远程客户端 | `{project}-bff-*/src/test/java/` |
| 单服务集成测试（HTTP 入口） | `@SpringBootTest(webEnvironment = RANDOM_PORT)` + `TestRestTemplate`（或 `WebTestClient`） | 各微服务 `src/test/java/` |
| 单服务集成测试（RPC 入口，若 P-2 选 Dubbo/gRPC） | 启动本服务真实 Spring 上下文 + 真实 DB，调用本服务真实 Provider 入口（见画像 §5.4 P-2） | 各微服务 `src/test/java/` |

- HTTP 入口集成测试**必须** `RANDOM_PORT` + 真实 HTTP 走完整 Filter/拦截器栈；**禁止**用 MockMvc 冒充集成测试。
- **禁止 `DEFINED_PORT`**（固定端口并发冲突）。
- **测试期隔离注册与配置中心**：测试 profile（`application-test.yml`）必须关闭服务注册发现与远程配置拉取（具体开关按画像 §5.4 **E-1**），确保单服务 `*IT` 离线可跑、不依赖外部注册中心。外部冒烟用例例外：类名以 `SmokeIT` 结尾，用 `@EnabledIfSystemProperty(named = "smoke.<系统>", matches = "true")` 守住，默认构建自动跳过，编码时加 `-Dsmoke.<系统>=true` 单独跑一次；它关掉本系统的替身（见「测试基类与替身开关」），连接参数从环境变量或本机配置读，不进仓。

### 3. 下游微服务与外部系统 Mock 边界（决策 C — 微服务核心原则）

在单服务集成测试中，**本服务边界之内一律真实，本服务边界之外一律隔离**：

| 依赖类别 | 单服务集成测试处理 |
|----------|--------------------|
| **本服务内部**（入口 Filter/Controller → Facade → Service → 持久化 → 本服务容器 DB） | **一律真实，禁止 Mock** |
| **进程外下游微服务**（见画像 §3.6 通信矩阵） | **必须模拟隔离**（不拉起真实下游服务）：<br>• 画像 P-2 为 HTTP → 优先 **WireMock** 起动态端口 HTTP 桩（验证请求路径、头透传、反序列化、错误码处理）；仅简单链路可 `@MockBean` 客户端<br>• 画像 P-2 为 RPC（Dubbo/gRPC）→ 使用对应 RPC 测试 Stub 或 `@MockBean` 远程客户端 |
| **第三方外部系统**（见画像 §四） | 链路通过性 → `@MockBean`；HTTP 契约/签名/回调保真 → **WireMock**。例外：装配卡「对真实测试环境跑通一次最小调用」那条 AC 用默认不跑、按开关启用的外部冒烟用例，不进默认 IT |
| **异步消息（若已启用画像 E-2）** | 本服务发件箱/落库真实验证；MQ Broker 可用内嵌/Testcontainers 或 Mock Producer，按画像 E-2 决定 |

- 同一测试方法内，`@MockBean` 与 WireMock 不可对同一依赖混用；`mock-strategy.md` 为权威细则。
- **契约漂移防护**：若画像 §5.4 **E-5** 选定了 Spring Cloud Contract / Pact，按对应工具生成与校验契约桩；未选定时须确保模拟桩响应体严格对齐下游服务的 `docs/api/{下游服务标识}/` 契约文档。

### 4. 数据隔离

- 每个用例独立数据；**禁止共享可变 DB 状态**。
- 优先 `@Sql(scripts=...)` 或 `TestDataFactory` 构造种子；**RANDOM_PORT 下 `@Transactional` 回滚失效，须显式清理**（`@Sql(AFTER_TEST_METHOD)` 或 `@AfterEach`），不得依赖自动回滚。
- 集成测试不依赖用例执行顺序（除明确 `@Order` 场景）。

### 5. 运行时长

| 红线 | 值 |
|------|-----|
| 单条集成用例 | < 10s |
| 单服务全量集成测试 | < 3min |
| 上下文复用 | 同一配置多用例复用单 Spring Context；`@DirtiesContext` 仅必要时使用 |

### 6. 命名与追溯

- 集成测试类：`{Scenario}IT` / `{Scenario}ScenarioIT`，位于**归属微服务**的 `src/test/java/`。
- `@DisplayName` 或注释标明 `STORY-xxx AC-n`；断言对齐 AC 可见结果（响应状态/业务码、关键返回字段、本服务真实落库结果）。

## 反模式

```java
// ❌ 用 MockMvc 冒充集成测试（绕 Filter/Servlet 容器）
@SpringBootTest(classes = {Service}Application.class)
@AutoConfigureMockMvc
class FakeIntegrationTest { MockMvc mockMvc; }

// ❌ 固定端口
@SpringBootTest(webEnvironment = DEFINED_PORT)

// ❌ 单服务集成测试 Mock 本服务内部的 Service / 持久化层
@MockBean {Entity}Mapper

// ❌ 单服务集成测试强依赖真实下游微服务进程或真实注册中心

// ❌ 多个微服务共用同一份 Flyway 迁移目录或直连对方数据库验证
```

```java
// ✅ 单服务集成测试（HTTP 协议示意）：真实端口 + 本服务真实 DB + 下游微服务 WireMock 桩
@SpringBootTest(webEnvironment = RANDOM_PORT)
class {Action}IT extends AbstractIntegrationTest {
    @Autowired TestRestTemplate restTemplate;
    @Autowired {Entity}Repository repository; // 验证本服务真实落库

    @Test
    void execute_success() {
        // 下游微服务用 WireMock 桩模拟（响应体对齐 docs/api/{downstream-service}/openapi.yaml）
        wireMockServer.stubFor(post("{internalPath}")
            .willReturn(okJson("{expectedDownstreamBody}")));
        // 调用本服务接口并断言响应（按画像 §3.7）+ 本服务 DB 状态
    }
}
```

## 与 Rule 的协作

- 覆盖 `standards/unit-testing.md`「单服务集成」行：本 Rule 为集成测试**唯一权威**；两者冲突时听本 Rule。
- 覆盖 `test-quality.md`「集成测试」行：Mock 边界细则以本 Rule 决策 C 为准。
- 各服务构建文件引入 Testcontainers / WireMock / 契约测试依赖前须经本 Rule 与画像 §5.4 判定，禁止盲目添加。
<!-- arch:monolith -->
## 定位与测试分层

| 测试 | 位置 | 说明 |
|------|------|------|
| 单元测试 | 各业务模块 `src/test/java/` | Mock 持久化层、其他模块的 `api/` 接口、外部 Client；**无 DB** |
| 入口 API 测试 | Controller 所在模块 `src/test/java/` | `@SpringBootTest(MOCK)` / `@WebMvcTest` + MockMvc；Mock 本模块 Service；**无 DB** |
| **集成测试** | **制品（启动模块）的 `src/test/java/`，按业务模块分包** | `@SpringBootTest` 启动制品完整上下文（真实入口 → Service → 真实 DB）；**同制品内的其他模块走真实实现，外部系统一律模拟隔离** |
| **部署后主链路验证** | 部署后测试环境 `tests/blackbox/` | 由 `api-blackbox-test` 承担真实环境主流程验收 |

**边界**：MockMvc 不是集成测试。集成测试必须 `RANDOM_PORT` + 真实 HTTP。

## 必守

### 1. 测试 DB 与迁移事实源（决策 A）

- **无 DB 层**（单元 / 入口 MockMvc 测试）：禁止引入 H2 或 Testcontainers；持久化访问层一律 Mock。
- **持久化层测试**（按画像 §5.4 **P-3** ORM 选型，如 MyBatis 的 `@MybatisTest` 或 JPA 的 `@DataJpaTest`）：使用 Testcontainers（与生产同类型数据库容器，与制品迁移脚本同构）。
- **集成测试（`*IT`）**：**一个制品维护一套** `AbstractIntegrationTest`（Testcontainers）与一套迁移目录（位置见画像 §二）；种子数据放 `src/test/resources/db/test-data/*.sql`，文件按业务模块分目录。
- **共享判定**：持久化测试与集成测试共用同一数据库引擎，**禁止**在项目内混用 H2 与目标数据库。
- **禁止修改已发布迁移脚本**；增量改表只能追加新版本号 `V{n}__*.sql`。

**弃用 H2 的判定依据**：
```text
① SQL 含目标数据库特有语法（FOR UPDATE / ON DUPLICATE KEY UPDATE / 地理函数 / 日期函数等）
② 为绕过 H2 而改写 SQL 或加 @Disabled（测试失真信号）
③ 需验证事务隔离 / 自动更新时间戳 / 唯一约束冲突行为
④ 表结构演进后，维护双份 DDL 的成本反超容器成本
```

### 2. 测试入口形态（决策 B）

| 层 | 形态 | 位置 |
|----|------|------|
| 入口 API 测试 | `@SpringBootTest(webEnvironment = MOCK)` + `@AutoConfigureMockMvc` + Mock 本模块 Service | Controller 所在模块 `src/test/java/` |
| 集成测试 | `@SpringBootTest(webEnvironment = RANDOM_PORT)` + `TestRestTemplate`（或 `WebTestClient`） | 制品 `src/test/java/` |

- 集成测试**必须** `RANDOM_PORT` + 真实 HTTP 走完整 Filter/拦截器栈；**禁止**用 MockMvc 冒充集成测试。
- **禁止 `DEFINED_PORT`**（固定端口并发冲突）。
- **测试期不依赖外部环境**：测试 profile（`application-test.yml`）关闭远程配置拉取与对外部系统的真实连接，确保 `*IT` 离线可跑。外部冒烟用例是唯一例外：类名以 `SmokeIT` 结尾，用 JUnit `@EnabledIfSystemProperty(named = "smoke.<系统>", matches = "true")` 守住，默认构建自动跳过，编码时加 `-Dsmoke.<系统>=true` 单独跑一次；它关掉本系统的替身（见「测试基类与替身开关」），连接参数从环境变量或本机配置读，不写进仓里的配置文件。

### 3. 模拟边界（决策 C）

在集成测试中，**制品边界之内一律真实，制品边界之外一律隔离**：

| 依赖类别 | 集成测试处理 |
|----------|--------------|
| **被测模块内部**（入口 Filter/Controller → Service → 持久化 → 容器 DB） | **一律真实，禁止 Mock** |
| **同制品内的其他模块**（经对方 `api/` 进程内调用，见画像 §3.6） | **默认真实**。仅当对方模块本迭代尚未实现时，可对其 `api/` 接口用 `@MockBean` 临时替身，须在 TS 里标明，对方实现后改回真实 |
| **外部系统**（见画像 §四，协议见 §5.4 P-2「跨系统」） | 链路通过性 → `@MockBean`；HTTP 契约/签名/回调保真 → **WireMock**。例外：装配卡「对真实测试环境跑通一次最小调用」那条 AC 用默认不跑、按开关启用的外部冒烟用例，不进默认 IT |
| **异步消息（若已启用画像 E-2）** | 发件箱/落库真实验证；MQ Broker 可用内嵌/Testcontainers 或 Mock Producer，按画像 E-2 决定 |

- 同一测试方法内，`@MockBean` 与 WireMock 不可对同一依赖混用；`mock-strategy.md` 为权威细则。
- **契约漂移防护**：外部系统的模拟桩响应体须对齐对方接口文档（画像 §四 登记的出处）。

### 4. 数据隔离

- 每个用例独立数据；**禁止共享可变 DB 状态**。
- 优先 `@Sql(scripts=...)` 或 `TestDataFactory` 构造种子；**RANDOM_PORT 下 `@Transactional` 回滚失效，须显式清理**（`@Sql(AFTER_TEST_METHOD)` 或 `@AfterEach`），不得依赖自动回滚。
- 集成测试不依赖用例执行顺序（除明确 `@Order` 场景）。

### 5. 运行时长

| 红线 | 值 |
|------|-----|
| 单条集成用例 | < 10s |
| 单个业务模块的集成测试 | < 3min |
| 上下文复用 | 同一配置多用例复用单 Spring Context；`@DirtiesContext` 仅必要时使用 |

### 6. 命名与追溯

- 集成测试类：`{Scenario}IT` / `{Scenario}ScenarioIT`，位于制品 `src/test/java/` 下**归属模块的分包**。
- `@DisplayName` 或注释标明 `STORY-xxx AC-n`；断言对齐 AC 可见结果（响应状态/业务码、关键返回字段、真实落库结果）。

## 反模式

```java
// ❌ 用 MockMvc 冒充集成测试（绕 Filter/Servlet 容器）
@SpringBootTest(classes = {Project}Application.class)
@AutoConfigureMockMvc
class FakeIntegrationTest { MockMvc mockMvc; }

// ❌ 固定端口
@SpringBootTest(webEnvironment = DEFINED_PORT)

// ❌ 集成测试 Mock 被测模块内部的 Service / 持久化层
@MockBean {Entity}Mapper

// ❌ 集成测试强依赖真实外部系统

// ❌ 在一个模块的测试里直接读写其他模块的表来造数或断言（应调对方 api/ 或用对方的种子脚本）
```

```java
// ✅ 集成测试：真实端口 + 真实 DB + 外部系统 WireMock 桩
@SpringBootTest(webEnvironment = RANDOM_PORT)
class {Action}IT extends AbstractIntegrationTest {
    @Autowired TestRestTemplate restTemplate;
    @Autowired {Entity}Repository repository; // 验证真实落库

    @Test
    void execute_success() {
        // 外部系统用 WireMock 桩模拟（响应体对齐对方接口文档）
        wireMockServer.stubFor(post("{externalPath}")
            .willReturn(okJson("{expectedExternalBody}")));
        // 调用对外接口并断言响应（按画像 §3.7）+ DB 状态
    }
}
```

## 与其他规范的协作

- 覆盖 `standards/unit-testing.md`「集成测试」行：本规范为集成测试**唯一权威**；两者冲突时听本规范。
- 覆盖 `test-quality.md`「集成测试」行：模拟边界细则以本规范决策 C 为准。
- 构建文件引入 Testcontainers / WireMock 依赖前须经本规范与画像 §5.4 判定，禁止盲目添加。
<!-- arch:end -->

## 什么时候写

- **本卡的定点集成测试随卡写**：测试规格 §2 里层为「集成」的用例，由 `feature-coding` 在编码时一起写，和单测一样在送审前跑绿。不再等单独的集成测试环节。
- **跨卡链路和缺口复核**：每一波编码完成后可以复核一次，Epic 全部编码完成后必须复核一次，用 `integration-test-design`（做法见该技能 §0）。只补缺口，不重写已有测试；补上的跨卡测试登记进 `docs/test-spec/E{nn}/IT-CROSS-E{nn}.md`，延后处理的缺口记进运行台账「排队待修」。

## 本项目既成做法

> 由本 Epic **第一张写集成测试的卡**（通常是 R7 样板卡）在收尾时填；后续卡改了其中的机制，在同一个提交里同步更新这张表。写测试规格和编码前先读这张表，照着已有做法写，不另起一套。没有集成测试时写「尚无」。表格在 `<!-- project:practice -->` 两行标记之间，模板升级时原样保留，不要删标记。

<!-- project:practice -->
| 项 | 本项目的做法 | 出处（类名 / 文件） |
|----|--------------|---------------------|
| 共享环境类或测试基类 | 尚无 | |
| 外部替身怎么注入、怎么按测试类关闭 | | |
| 测试数据怎么造、怎么清 | | |
| 端口、容器、并行的限制 | | |
| 鉴权令牌或测试账号怎么拿 | | |
| 定点跑某几个集成测试的命令 | | |
<!-- /project:practice -->

## 测试基类与替身开关

多张卡会共用同一个测试基类，基类写死的东西会被后面每张卡继承。

- **外部替身可以按测试类关闭**：基类提供开关（注解、属性或可覆盖的方法），某个测试类要连真实的网关或基座服务时，只关自己这一个替身，不用另起一套容器。不要把替身做成整个进程共享、无法关闭的静态单例。
- **首装和初始化可以重复执行**：建表、种子、基座首装这类初始化要能在同一个容器里重复跑（先判断再建，或每次清理后重建），不依赖「只在第一个测试类里跑一次」的顺序。
- **新卡要改基类时**：先看已有测试类会不会受影响；改动写进本卡的测试规格「备注」，代码审查时一起看。

## 证明的是谁的逻辑

集成测试经常同时跑到本项目的代码和基座、框架、数据库自带的行为，测试通过不等于本项目的逻辑是对的。

- 测试规格 §2 每条集成用例填「证明」一栏：**本项目**（断言的结果由本项目代码决定）、**基座**（验证基座行为在本项目里生效，如鉴权过滤器、租户隔离）或**两者**。
- **关键用例做一次反证**：标「本项目」的鉴权、权限、钱、幂等相关用例，编码时临时去掉或改坏被测逻辑（注释掉过滤条件、跳过校验），确认测试会变红，再恢复。改坏的必须是生产代码、改完能编译；改的是依赖模块时，恢复后重新 install 一次，免得本地仓库里留下改坏的包。**计划写在测试规格 §2.1 反证表**：用例、改坏哪一处、为什么改坏后这条会红（它和其他用例不同的那个断言）；结果由编码时填进同一张表的「结果」一栏（红 / 未红），不写在提交说明里。改坏后仍然通过的，说明结果其实由别处（数据库排序、框架默认值、基座、另一条校验）决定，要改断言或改测试数据，直到会红为止。代码审查核对「结果」一栏已填且都是「红」。

## 依赖基座时

项目依赖公司基座（[base-integration.md](base-integration.md) 状态为「适用」）时，集成测试里的基座能力按下面处理：

- **基座随制品一起运行的能力**（鉴权、权限校验、操作日志、租户等）：和被测代码一样走真实实现，不要 Mock 掉，否则 AC 里的权限与留痕验证不到。
- **基座自己的表**：用基座提供的建表脚本或测试依赖准备，不要把基座的表复制进本项目的迁移目录；基座怎么给测试准备表，以 `base-integration.md`「基座给测试提供了什么」一行为准，那一行是 `[TBD]` 时先读基座文档，读不到就问人并回写。
- **基座要连的远程服务**（如统一认证、配置中心）：按外部系统处理，在测试 profile 里关掉或用模拟桩。
- **测试账号与令牌**：按画像 §4.3.4 准备，权限码用基座登记的真实编码。
