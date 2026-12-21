# 集成测试编写指南

<!-- arch:microservices -->
适用架构：微服务（按单个服务写）。
<!-- arch:monolith -->
适用架构：单体。
<!-- arch:end -->

> 决策记录：`docs/methodology/integration-test-design.md` §2
> 权威 Rule：[`standards/integration-testing.md`](../../../standards/integration-testing.md)（硬约束，冲突听 Rule）
> 配套：[mock-strategy.md](./mock-strategy.md)（Mock 边界）、[seeding-guide.md](./seeding-guide.md)（数据）

<!-- arch:microservices -->
本指南管微服务架构下**单服务集成测试**怎么编：何时写、写前加载什么、数据准备与隔离、超时控制、断言对齐。
<!-- arch:monolith -->
本指南管单体架构下**集成测试**怎么编：何时写、写前加载什么、数据准备与隔离、超时控制、断言对齐。
<!-- arch:end -->

---

<!-- arch:microservices -->
## 1. 什么时候写单服务集成测试

| 场景 | 写 | 说明 |
|------|----|------|
| 关键链路含「本服务真实入口 → Filter/拦截器 → Facade/Service → 真实持久化/DB」全路径 | ✅ | 验证本服务内本地事务、真实 SQL、状态机与落库 |
| 下游微服务 / 外部系统远程契约保真（请求路径、透传头、签名、响应解析、错误码处理） | ✅（WireMock / RPC Stub） | 见 [mock-strategy.md](./mock-strategy.md) |
| 单 Service / 单 Facade 纯逻辑 | ❌ | 本服务 `*-impl/src/test/java/` 单元测试（Mock 持久化层与 Client） |
| 纯参数守卫、格式校验、VO 转换 | ❌ | 入口 `@WebMvcTest` + MockMvc 测试（无 DB） |
| 仅验证「启动不报错」 | ❌ | 属冒烟，不属于集成用例（这里的冒烟指只看能不能跑；基座规范里的「基座接入冒烟」不同，每个测试都要断言事实表里写的具体值，见 `standards/base-integration.md`） |
| 跨多个真实微服务的完整业务主链路 | ❌（不写进单服务 `*IT`） | 归部署后 `api-blackbox-test`（测试环境真实多服务联调） |

**判定口诀**：本服务测试里有没有**本服务真实入口 + 本服务真实容器 DB**，且**所有进程外下游服务都已隔离**？MockMvc 内部派发测不到完整容器/拦截器行为，**禁止冒充 HTTP 集成测试**。
<!-- arch:monolith -->
## 1. 什么时候写集成测试

| 场景 | 写 | 说明 |
|------|----|------|
| 关键链路含「真实入口 → Filter/拦截器 → Facade/Service → 真实持久化/DB」全路径 | ✅ | 验证本地事务、真实 SQL、状态机与落库 |
| 一次操作跨多个模块（经对方 `api/`）且要求一起成功或一起回滚 | ✅ | 同制品内其他模块走真实实现，这正是单体 `*IT` 该测的 |
| 外部系统远程契约保真（请求路径、签名、响应解析、错误码处理） | ✅（WireMock / Stub） | 见 [mock-strategy.md](./mock-strategy.md) |
| 单 Service / 单 Facade 纯逻辑 | ❌ | 归属模块 `src/test/java/` 单元测试（Mock 持久化层、其他模块的 `api/`、外部 Client） |
| 纯参数守卫、格式校验、VO 转换 | ❌ | 入口 `@WebMvcTest` + MockMvc 测试（无 DB） |
| 仅验证「启动不报错」 | ❌ | 属冒烟，不属于集成用例（这里的冒烟指只看能不能跑；基座规范里的「基座接入冒烟」不同，每个测试都要断言事实表里写的具体值，见 `standards/base-integration.md`） |
| 依赖真实外部系统的完整业务主链路 | ❌（不写进 `*IT`） | 归部署后 `api-blackbox-test` |

**判定口诀**：测试里有没有**制品的真实入口 + 真实容器 DB**，且**所有外部系统都已隔离**？MockMvc 内部派发测不到完整容器/拦截器行为，**禁止冒充 HTTP 集成测试**。
<!-- arch:end -->

---

## 2. 上下文复用（写之前加载）

| # | 资产 | 路径 | 为什么读 |
|---|------|------|---------|
<!-- arch:microservices -->
| 1 | 集成测试 Rule | [`standards/integration-testing.md`](../../../standards/integration-testing.md) | 硬约束：位置、入口形态、服务发现隔离、Mock 边界、红线 |
<!-- arch:monolith -->
| 1 | 集成测试规范 | [`standards/integration-testing.md`](../../../standards/integration-testing.md) | 硬约束：位置、入口形态、外部隔离、Mock 边界、红线 |
<!-- arch:end -->
| 2 | 三个决策记录 | [integration-test-design.md](../../../docs/methodology/integration-test-design.md) §2 | 决策 A/B/C 的完整推理与反例 |
<!-- arch:microservices -->
| 3 | 系统画像通信矩阵与选型 | [system-landscape.md](../../../architecture/system-landscape.md) §3.6 / §四 / §5.4 | 确认下游微服务清单、同步调用协议（P-2）、ORM（P-3）、注册中心关闭方式（E-1） |
| 4 | 下游契约文档 | `docs/api/{下游服务标识}/` 或下游 `*-api` | 确保模拟桩（WireMock/Stub）返回体与真实下游契约一致 |
<!-- arch:monolith -->
| 3 | 系统画像通信矩阵与选型 | [system-landscape.md](../../../architecture/system-landscape.md) §3.6 / §四 / §5.4 | 确认模块清单、要对接的外部系统与协议（P-2「跨系统」）、ORM（P-3） |
| 4 | 外部系统契约文档 | 对方接口文档或本仓 `{External}Client` | 确保模拟桩（WireMock/Stub）返回体与真实外部契约一致 |
<!-- arch:end -->
| 5 | 详设时序图 + §9 测试策略 | `docs/design/{Epic编号}/DD-STORY-*.md` | 被测链路的真实调用序列与覆盖目标 |
| 6 | Mock 边界细则 | [mock-strategy.md](./mock-strategy.md) | 哪些真实跑、哪些必须模拟隔离 |
<!-- arch:microservices -->
| 7 | 数据规则 | [seeding-guide.md](./seeding-guide.md) | 本服务独立 Flyway 迁移、种子数据归属与清理 |
| 8 | 本服务现有集成测试范本 | `{service}-impl/src/test/java/` | 复用本服务基类/工厂/种子，禁止另起炉灶 |
<!-- arch:monolith -->
| 7 | 数据规则 | [seeding-guide.md](./seeding-guide.md) | 制品的 Flyway 迁移、种子数据归属与清理 |
| 8 | 制品现有集成测试范本 | 制品 `src/test/java/` | 复用基类/工厂/种子，禁止另起炉灶 |
<!-- arch:end -->

---

<!-- arch:microservices -->
## 3. 每服务独立的基建三件套

每个有持久化或需要跑集成测试的微服务各自维护一套（互不共享）：

| 资产 | 位置（按服务） | 用法 |
|------|----------------|------|
| `AbstractIntegrationTest` | `{service}-impl/src/test/java/.../AbstractIntegrationTest.java` | 本服务集成测试基类：继承本服务容器基类（Testcontainers MySQL），加载 `application-test.yml`（关闭外部注册发现），提供 `RANDOM_PORT` + `TestRestTemplate`（HTTP 服务）或入口 Bean + `JdbcTemplate` + 测试鉴权/透传头构造工具 |
| `TestDataFactory` | `{service}-impl/src/test/java/.../TestDataFactory.java` | 代码构造本服务请求体/DO/DTO；只放**本服务跨用例复用**的构造方法 |
| 种子 SQL | `{service}-impl/src/test/resources/db/test-data/*.sql` | 本服务静态主数据；见 seeding-guide |

本服务所有集成测试类**必须继承本服务 `AbstractIntegrationTest`**；禁止每类自建一套启动配置。下游微服务与外部系统的 WireMock / Stub / `@MockBean` 按各 `*IT` 实际依赖声明。
<!-- arch:monolith -->
## 3. 一个制品一套基建三件套

集成测试放在制品（启动模块）里，一个制品只维护一套，各业务模块不再各建：

| 资产 | 位置（在制品里） | 用法 |
|------|------------------|------|
| `AbstractIntegrationTest` | 制品 `src/test/java/.../AbstractIntegrationTest.java` | 集成测试基类：Testcontainers MySQL，加载 `application-test.yml`（关闭远程配置与对外部系统的真实连接），提供 `RANDOM_PORT` + `TestRestTemplate` + `JdbcTemplate` + 测试登录态构造工具 |
| `TestDataFactory` | 制品 `src/test/java/.../{模块分包}/TestDataFactory.java` | 代码构造请求体/DO/DTO；按业务模块分类或分包，只放**跨用例复用**的构造方法 |
| 种子 SQL | 制品 `src/test/resources/db/test-data/*.sql` | 静态主数据，文件按业务模块命名；见 seeding-guide |

所有集成测试类**必须继承这个 `AbstractIntegrationTest`**；禁止每类自建一套启动配置。外部系统的 WireMock / Stub / `@MockBean` 按各 `*IT` 实际依赖声明；同制品内的其他模块不做模拟。
<!-- arch:end -->

---

## 4. 编写步骤

```text
<!-- arch:microservices -->
1. 选链路：从详设时序图选「含本服务真实 DB 落库或下游契约验证」的关键路径，命名 `{Scenario}IT`
2. 加载资产（§2），确认触发场景（§1）与画像 §5.4 选型（P-2 / P-3 / E-1）
3. 定模拟边界：本服务内部全部真实；进程外下游微服务按 P-2 用 WireMock/Stub 隔离；第三方按 mock-strategy 处理
4. 定数据：本服务 Flyway 自动建表 + @Sql 前置 / TestDataFactory / 本服务共享种子
5. 写断言：对齐 AC 可见结果（响应码/字段对齐画像 §3.7 + 查本服务库断言 + 校验发往下游的请求契约）
6. 运行本服务集成测试（对齐 `standards/coding.md`「构建命令约定」，`mvn test` 不跑 `*IT`）：上游纯单测 `*-api` 先 `mvn -B -o install -pl {api-module}`（不跳单测），单仓库目标服务编码与 L3 修复期跑 `mvn -B -o verify -pl {service-module} "-Dit.test={本卡新增/受影响IT}"`（**不带 `-am`**；仅重跑单个 IT 跳过单测时加 `"-Dtest=__none__" "-Dsurefire.failIfNoSpecifiedTests=false"`，严禁用 `-DskipTests`；单模块默认不加 `-Dfailsafe.failIfNoSpecifiedTests=false` 并核对 `Tests run > 0`；多仓去掉 `-pl`）；新增路由/DDL/基础种子数据须同步更新全量断言 IT 并纳入 `-Dit.test`；核对单条 < 10s、单服务全量 < 3min
<!-- arch:monolith -->
1. 选链路：从详设时序图选「含真实 DB 落库、跨模块写、或外部契约验证」的关键路径，命名 `{Scenario}IT`，放制品 `src/test/java/` 下归属模块的分包
2. 加载资产（§2），确认触发场景（§1）与画像 §5.4 选型（P-2「跨系统」/ P-3）
3. 定模拟边界：制品内部全部真实（含其他模块）；外部系统用 WireMock/Stub 隔离，细则见 mock-strategy
4. 定数据：Flyway 自动建表 + @Sql 前置 / TestDataFactory / 共享种子；别的模块的前置数据用对方的种子文件或工厂准备
5. 写断言：对齐 AC 可见结果（响应码/字段对齐画像 §3.7 + 查库断言，跨模块写要断言每个模块的表 + 校验发往外部系统的请求契约）
6. 运行集成测试（对齐 `standards/coding.md`「构建命令约定」，`mvn test` 不跑 `*IT`）：业务模块有改动先 `mvn -B -o install -pl {改动的模块}`（纯单测模块不跳单测），编码与 L3 修复期跑 `mvn -B -o verify -pl {制品路径} "-Dit.test={本卡新增/受影响IT}"`（**不带 `-am`**；仅重跑单个 IT 跳过单测时加 `"-Dtest=__none__" "-Dsurefire.failIfNoSpecifiedTests=false"`，严禁用 `-DskipTests`；核对 `Tests run > 0`；单模块工程去掉 `-pl`）；新增路由/DDL/基础种子数据须同步更新全量断言 IT 并纳入 `-Dit.test`；核对单条 < 10s
<!-- arch:end -->
```

<!-- arch:microservices -->
HTTP 微服务类骨架示意（以 `{project}-{domain-a}` 调用下游 `{project}-{domain-b}` 为例）：

```java
// {project}-{domain-a}/{domain-a}-impl/src/test/java/.../it/{Scenario}IT.java
@DisplayName("STORY-E{nn}-{序号} AC-01：{domain-a} 创建业务单落库并调用下游 {domain-b}")
class {Scenario}IT extends AbstractIntegrationTest {

    @Autowired
    private {Entity}Mapper entityMapper;   // 验证本服务真实落库

    @Test
    void createEntity_persistsRecordAndCallsDownstream() {
        // given：下游微服务用 WireMock 桩模拟（对齐 docs/api/{project}-{domain-b}/openapi.yaml）
        wireMockServer.stubFor(post("/internal/v1/{service}/{resources}/reserve")
                .willReturn(okJson("{\"code\":200,\"data\":{\"reserved\":true}}")));

        // when：真实 HTTP 进入本服务内部入口 → 业务逻辑 → 落本服务库 → 调下游桩
        ResponseEntity<{Result<T>}> resp = restTemplate
                .postForEntity(url("/internal/v1/{service}/{resources}"), requestBody, {Result}.class);

        // then：断言响应 + 本服务真实落库 + 下游调用符合契约
        assertThat(resp.getBody().getCode()).isEqualTo(200);
        {Entity}DO row = entityMapper.selectByBizNo("...");
        assertThat(row.getStatus()).isEqualTo({Entity}Status.CREATED.name());
        wireMockServer.verify(postRequestedFor(urlEqualTo("/internal/v1/{service}/{resources}/reserve")));
    }
}
<!-- arch:monolith -->
类骨架示意（以 `{domain-a}` 模块创建业务单、经 `{DomainB}Api` 占用 `{domain-b}` 模块资源、再调外部系统为例）：

```java
// {project}-app/src/test/java/.../{domain-a}/{Scenario}IT.java
@DisplayName("STORY-E{nn}-{序号} AC-01：{domain-a} 创建业务单并占用 {domain-b} 资源")
class {Scenario}IT extends AbstractIntegrationTest {

    @Autowired
    private JdbcTemplate jdbcTemplate;   // 验证两个模块的真实落库

    @Test
    void shouldCreateAndReserve() {
        // given：只有外部系统用 WireMock 桩模拟；{domain-b} 模块是真实实现
        wireMockServer.stubFor(post("/{external}/notify")
                .willReturn(okJson("{\"code\":0}")));

        // when：真实 HTTP 进入对外接口 → 业务逻辑 → 经 {DomainB}Api 调 {domain-b} → 同一事务落库
        ResponseEntity<{Result}> resp = restTemplate
                .postForEntity(url("/api/v1/{project}/app/{resources}"), requestBody, {Result}.class);

        // then：断言响应 + 两个模块的表 + 外部调用符合契约
        assertThat(resp.getStatusCode().is2xxSuccessful()).isTrue();
        assertThat(jdbcTemplate.queryForObject("select status from {domain_a}_{entity} where biz_no = ?", String.class, bizNo)).isEqualTo("CREATED");
        assertThat(jdbcTemplate.queryForObject("select locked from {domain_b}_{resource} where id = ?", Integer.class, resourceId)).isEqualTo(1);
        wireMockServer.verify(postRequestedFor(urlEqualTo("/{external}/notify")));
    }
}
```
<!-- arch:end -->
```

---

## 5. 数据准备与隔离清理

### 5.1 为什么 `RANDOM_PORT` 下不能靠 `@Transactional` 回滚

`RANDOM_PORT` 下测试方法与 HTTP 请求**分属不同线程、不同连接**：服务端线程跑自己的事务，测试方法的 `@Transactional` **覆盖不到**。依赖事务回滚做清理**必然失效**。

**清理三选一**（优先前两者，禁止依赖事务回滚）：

| 方式 | 用法 | 适用 |
|------|------|------|
| ① 唯一业务标识 | 每用例生成 `userId` / `bizNo`（UUID/时间戳后缀），数据天然不冲突 | 写链路 |
| ② `@Sql` 前后置脚本 | `BEFORE_TEST_METHOD` 插数据、`AFTER_TEST_METHOD` 清理（`DELETE`/`TRUNCATE`） | 需要指定数据形态的用例 |
| ③ 手动清理 | `@AfterEach` 用 `jdbcTemplate` 删本用例产生的行 | 兜底 |

### 5.2 隔离原则

- **每用例独立数据**；禁止共享可变 DB 状态。
<!-- arch:microservices -->
- 只读断言（查本服务库）用 `jdbcTemplate` 或持久化访问层，**不 Mock** 本服务持久化层。
<!-- arch:monolith -->
- 只读断言（查库）用 `jdbcTemplate` 或持久化访问层，**不 Mock** 任何模块的持久化层。
<!-- arch:end -->
- 集成测试不依赖用例执行顺序（除明确 `@Order` 的场景）；全量跑前须可重复。
<!-- arch:microservices -->
- 同服务内多用例共享同一 Spring Context（见 §6），容器与 schema 只初始化一次。
<!-- arch:monolith -->
- 全部用例共享同一 Spring Context（见 §6），容器与 schema 只初始化一次。
<!-- arch:end -->

---

## 6. 超时控制（Rule 必守 5）

| 红线 | 值 | 落地做法 |
|------|-----|---------|
| 单条集成用例 | < 10s | `@Timeout(10)` 兜底 |
<!-- arch:microservices -->
| 单服务全量集成测试 | < 3min | 同服务同配置多用例共享单 Context；**`@DirtiesContext` 仅必要时使用** |
<!-- arch:monolith -->
| 制品全量集成测试 | < 3min（模块很多时按画像或项目约定放宽，并写进 `standards/integration-testing.md`） | 所有 `*IT` 共享单 Context；**`@DirtiesContext` 仅必要时使用** |
<!-- arch:end -->
| 上下文复用 | 复用 | 不在每类上换 `@SpringBootTest` 配置；Testcontainers 容器跨类共享 |

<!-- arch:microservices -->
- 下游超时/慢响应测试使用 WireMock 延迟 stub 模拟，不要真实 `Thread.sleep`。
<!-- arch:monolith -->
- 外部系统超时/慢响应测试使用 WireMock 延迟 stub 模拟，不要真实 `Thread.sleep`。
<!-- arch:end -->

---

## 7. 断言对齐 AC

| 层 | 断言 |
|----|------|
<!-- arch:microservices -->
| 服务响应 | 状态码、业务码（对齐画像 §3.7）与关键返回字段 |
| 本服务 DB | 持久化层/`jdbcTemplate` 查库断言状态、金额，以及画像 §5.4 P-3 删除分支规定的列（软删支含 `deleted`）等真实落库结果 |
| 下游交互 | 校验对下游微服务的调用路径、关键入参、内部透传头（画像 §5.4 P-5）与下游错误码处理（P-4） |
<!-- arch:monolith -->
| 接口响应 | 状态码、业务码（对齐画像 §3.7）与关键返回字段 |
| 数据库 | 持久化层/`jdbcTemplate` 查库断言状态、金额，以及画像 §5.4 P-3 删除分支规定的列（软删支含 `deleted`）等真实落库结果；跨模块写要逐个模块断言，失败用例要断言全部回滚 |
| 外部交互 | 校验对外部系统的调用路径、关键入参、签名与对方错误码的处理（P-4） |
<!-- arch:end -->

`@DisplayName` 或注释标明 `STORY-xxx AC-n`；失败类 AC 必须断言具体文案/错误码，禁止只断言「抛异常」。

---

## 8. 反模式

```java
// ❌ 用 MockMvc 冒充 HTTP 集成测试（绕 Servlet 容器 + Filter）
@SpringBootTest @AutoConfigureMockMvc class FakeIT { MockMvc mockMvc; }

<!-- arch:microservices -->
// ❌ 单服务集成测试 Mock 本服务内部的 Service / 持久化层
@MockBean {Entity}Mapper

// ❌ 单服务集成测试强依赖真实下游微服务进程或真实注册中心（Nacos/Consul）
<!-- arch:monolith -->
// ❌ 集成测试 Mock 制品内部的 Service / 持久化层 / 其他模块的 {Domain}Api
@MockBean {Entity}Mapper

// ❌ 集成测试强依赖真实外部系统或远程配置中心
<!-- arch:end -->

// ❌ 依赖事务回滚清理数据（RANDOM_PORT 下必然失效）
@Test @Transactional void leakData() { ... }

// ❌ 固定端口（并发冲突）
@SpringBootTest(webEnvironment = DEFINED_PORT)
```

---

## 9. 与其它测试的边界

| 测试 | 位置 | 判定 |
|------|------|------|
<!-- arch:microservices -->
| 单元测试 | 各服务 `*-impl/src/test/java/` | 无 DB，Mock 持久化层与远程 Client |
| 入口 API 测试 | 各 BFF / 领域服务 `src/test/java/` | 无 DB，MockMvc + Mock 下游或 Service |
| 单服务集成测试（本指南） | 各微服务 `src/test/java/` | 本服务真实入口 + 真实容器 DB，**下游微服务与外部系统模拟隔离** |
| 跨服务主链路验证 | `tests/blackbox/`（部署后） | 多微服务真实联调（`api-blackbox-test`） |
<!-- arch:monolith -->
| 单元测试 | 各业务模块 `src/test/java/` | 无 DB，Mock 持久化层、其他模块的 `api/`、外部 Client |
| 入口 API 测试 | Controller 所在模块 `src/test/java/` | 无 DB，MockMvc + Mock 本模块 Service |
| 集成测试（本指南） | 制品 `src/test/java/` | 真实入口 + 真实容器 DB，同制品内其他模块走真实实现，**只模拟外部系统** |
| 部署后主链路验证 | `tests/blackbox/`（部署后） | 连真实外部环境联调（`api-blackbox-test`） |
<!-- arch:end -->
