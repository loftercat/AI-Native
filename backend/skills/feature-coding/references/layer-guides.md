# 分层编码指引（Java）

> `feature-coding` 步骤 6 进入对应层前按需读取。对应公司级 `api-layer`、`service-layer`、`integration-client`、`repository` 等 Rule 的本仓库落点。

## 总原则

- 编码权威：**详设 §8** + 对外/对内接口契约（按画像 §5.4 **P-2**）
<!-- arch:microservices -->
- 依赖方向见 `standards/coding.md`：对外 HTTP 仅在 BFF；领域微服务按画像 **P-2** 暴露内部远程入口（HTTP 内部 Controller 或 RPC Provider），严禁跨服务依赖对方 `*-impl`
<!-- arch:monolith -->
- 依赖方向见 `standards/coding.md`：对外 HTTP 只在各模块 `controller/`；模块之间只经对方 `api/` 进程内调用，严禁依赖对方的 `service/`、`dal/` 内部类
<!-- arch:end -->
- **领域厚度**：按详设 §4.4 / §8 标注；默认 **贫血 + 条件更新**，见 [domain-model-guide.md](../../detail-design/references/domain-model-guide.md)
<!-- arch:microservices -->
- 每层完成后按 `standards/coding.md`「构建命令约定」跑单服务局部快测（单仓库多服务：上游纯单测 `*-api` 改后先 `mvn -B -o install -pl {api-module}` 不跳单测，含容器 IT 上游 `install -DskipTests`；目标服务跑 `mvn -B -o test -pl {service-module} -Dtest={受影响单测}` **不带 `-am`**；一服务一仓用 `mvn -B -o test`）
<!-- arch:monolith -->
- 每层完成后按 `standards/coding.md`「构建命令约定」跑局部快测：改了被依赖模块（共享模块或其他模块的 `api/`）先 `mvn -B -o install -pl {被依赖模块}`（纯单测模块不跳单测，含容器 IT 的加 `-DskipTests`）；目标模块跑 `mvn -B -o test -pl {目标模块} -Dtest={受影响单测}` **不带 `-am`**；单模块工程直接 `mvn -B -o test`
<!-- arch:end -->

---

## 1. 持久化（Repository / Mapper，按画像 §5.4 P-3 ORM 选型）

<!-- arch:microservices -->
> **选型说明**：下方表格以项目在画像 §5.4 **P-3** 选定 **MyBatis / MyBatis-Plus** 为例（须遵守 `standards/persistence.md`）；若选用 JPA / jOOQ 等其他 ORM，按接入时替换的持久化 Rule 执行。无论何种 ORM，均须守住 **每服务独立库、禁止跨服务 SQL JOIN 与外键**。
<!-- arch:monolith -->
> **选型说明**：下方表格以项目在画像 §5.4 **P-3** 选定 **MyBatis / MyBatis-Plus** 为例（须遵守 `standards/persistence.md`）；若选用 JPA / jOOQ 等其他 ORM，按 `standards/persistence.md` 被项目规范接管后的内容执行。无论何种 ORM，均须守住 **每张表只归一个模块读写、禁止跨模块 SQL JOIN 与外键**。
<!-- arch:end -->

| 项 | 约定（MyBatis 示例） |
|----|------|
<!-- arch:microservices -->
| DO | `*-impl/infrastructure/dataobject/*DO.java`（仅软删支含 `deleted` / `deletedAt`） |
| Mapper | 接口在 `infrastructure/mapper/`；XML 在 `resources/mapper/` |
<!-- arch:monolith -->
| DO | 模块 `dal/dataobject/*DO.java`（仅软删支含 `deleted` / `deletedAt`） |
| Mapper | 接口在模块 `dal/mapper/`；XML 在 `resources/mapper/` |
<!-- arch:end -->
| 主键 | 按 schema-conventions §1.2：应用侧 ID 无 `AUTO_INCREMENT` 且写前赋值；自增则 `AUTO_INCREMENT` 且应用不 `setId`。其他 ORM 以替换规则文首为准 |
| 主键查询 | 允许 `BaseMapper<DO>`；软删支排除已删行按详设 §6.2 |
| 其它 SQL | **仅 XML**；禁止 `@Select` 复杂查询。软删支条件查询默认 `AND deleted = 0`；状态作废支不追加 |
| 业务删除 | 软删支 XML `UPDATE deleted=1`；状态作废支按状态列更新。两支都禁止把 `deleteById` 当作业务删除 |
| **状态迁移写库** | **条件 `UPDATE`**：`WHERE id=? AND status=?`；软删支再加 `deleted=0`。`affected_rows=0` 抛业务异常 |
| **禁止默认** | 查整行 → 改 DO 字段 → 全量覆盖（除非详设明确） |
| 测试 | Service 层 Mock 持久化层；复杂 SQL 可选容器持久化单测（Testcontainers MySQL） |

详见 `standards/persistence.md`、详设 §6.2、[schema-conventions.md](../../detail-design/references/schema-conventions.md) §1.2、[domain-model-guide.md](../../detail-design/references/domain-model-guide.md)。

---

## 2. 域 Service 与 Domain（可选）

| 项 | 约定 |
|----|------|
<!-- arch:microservices -->
| 位置 | `app/service/`（默认）；复杂可选 `domain/model/` + `domain/service/` |
| 简单 Story | `{Entity}QueryService` / `{Entity}CommandService`：`持久化 → DO → Converter → DTO`；**只读推荐归 Query** |
| **复杂 Story** | 可选贫血 `domain/model/*` 做 `canXxx()` / 状态判断；落库仍走条件更新 |
| 职责 | 业务规则、抛 `{BizException}`；跨服务调用走 `app/client` 远程封装（按 P-2）；本地 `@Transactional` 仅限本服务单库 |
| **对象转换** | DO↔DTO（及可选 domain）放 `infrastructure/converter/`，**优先 MapStruct `@Mapper(componentModel = "spring")`**；条件字段用 `@Mapping` / `@AfterMapping` |
| 禁止 | 在 Service 直接散落原生 HTTP/RPC 调用代码；直连外部厂商；大段手写字段拷贝（应进 Converter） |
| **单点** | 匹配/normalize/推荐等算法**仅**在归属领域微服务一处；BFF 不得重复同名工具类 |
| 测试 | `{Entity}QueryServiceTest` / `{Entity}CommandServiceTest`；JUnit 5 + `@ExtendWith(MockitoExtension.class)` |
| Mock | `@Mock` 持久化层、下游远程 `{Domain}Client`、外部 `{External}Client` |
<!-- arch:monolith -->
| 位置 | 模块 `service/`（默认）；复杂可选 `domain/model/` + `domain/service/` |
| 简单 Story | `{Entity}QueryService` / `{Entity}CommandService`：`持久化 → DO → Converter → DTO`；**只读推荐归 Query** |
| **复杂 Story** | 可选贫血 `domain/model/*` 做 `canXxx()` / 状态判断；落库仍走条件更新 |
| 职责 | 业务规则、抛 `{BizException}`；要用其他模块的能力时注入对方 `{Domain}Api`；本地 `@Transactional` 可以覆盖同一制品内多个模块的写，外部系统调用不进事务 |
| **对象转换** | DO↔DTO（及可选 domain）放 `dal/` 或 `service/` 下的 `converter/`，**优先 MapStruct `@Mapper(componentModel = "spring")`**；条件字段用 `@Mapping` / `@AfterMapping` |
| 禁止 | 直接注入其他模块的 Service、Mapper 或 DO；在 Service 直接散落原生 HTTP 调用代码；直连外部厂商；大段手写字段拷贝（应进 Converter） |
| **单点** | 匹配/normalize/推荐等算法**仅**在归属模块的 `service/` 一处；Controller 不得重复同名工具类 |
| 测试 | `{Entity}QueryServiceTest` / `{Entity}CommandServiceTest`；JUnit 5 + `@ExtendWith(MockitoExtension.class)` |
| Mock | `@Mock` 持久化层、其他模块的 `{Domain}Api`、外部 `{External}Client` |
<!-- arch:end -->
| 断言 | 断言 `{BizException}` 的 `code` / `message` 对齐 AC（响应/异常规则见画像 §3.7） |

**快捷路径**：持久化层未就绪时先 Mock 持久化层写 Service 测试，不得直连 DB。

---

<!-- arch:microservices -->
## 3. Facade 与领域服务内部远程入口（内部 Controller / RPC Provider）

| 项 | 约定 |
|----|------|
| 内部远程入口 | 按画像 §5.4 **P-2** 落地：HTTP 协议为 `interfaces/*InternalController`（路径前缀与防外泄按 **P-5**，严禁暴露到公网网关）；RPC 协议为 `app/provider/*ProviderImpl`——均薄委托 Facade |
| Facade | `app/facade/` — 本服务多 Service 编排；跨服务写按画像 **E-3** 落实一致性（严禁本地 `@Transactional` 跨服务） |
| 测试 | HTTP 内部入口可用 `@WebMvcTest` Mock Facade/Service；复杂编排单测 `*FacadeTest` |
<!-- arch:monolith -->
## 3. Facade（跨模块编排，按需）

| 项 | 约定 |
|----|------|
| 什么时候建 | 一次操作要编排本模块多个 Service，或要调其他模块的 `{Domain}Api` 时才建；简单 Story 直接用 `*CommandService` |
| Facade | 模块 `service/` 下的 `{Entity}Facade` — 编排本模块 Service 与其他模块的 `api/`；同一制品内的多模块写用一个本地 `@Transactional`；涉及外部系统的写一致性按画像 **E-3** |
| 测试 | 复杂编排单测 `*FacadeTest`，Mock 本模块 Service 与其他模块的 `{Domain}Api` |
<!-- arch:end -->

---

<!-- arch:microservices -->
## 4. 服务远程契约（`*-api`）

| 项 | 约定 |
|----|------|
| 契约接口 | 远程客户端/接口（按画像 §5.4 **P-2**）+ DTO/枚举（及按 **E-4** 的事件对象） |
| 错误码 | 领域服务：`*-api` 的 `{Domain}ErrorCode`（号段对齐画像 §3.7）；入口守卫 `{GuardErrorCode}` 与系统错误码 `{SystemErrorCode}` 对齐 `standards/response-and-errors.md` |
| 禁止 | 放入业务实现类或违反画像 **P-6** 公共库边界的内部实体 |
<!-- arch:monolith -->
## 4. 模块对外接口（`api/`）

| 项 | 约定 |
|----|------|
| 接口 | `{Domain}Api`（Java 接口，进程内调用）+ DTO/枚举（及按 **E-4** 的事件对象）；实现类 `{Domain}ApiImpl` 放 `service/`，薄委托本模块 Service；只有其他模块要用时才建 |
| 错误码 | `api/` 下的 `{Domain}ErrorCode`（号段对齐画像 §3.7）；入口守卫 `{GuardErrorCode}` 与系统错误码 `{SystemErrorCode}` 对齐 `standards/response-and-errors.md` |
| 禁止 | 放入业务实现类、DO，或违反画像 **P-6** 公共库边界的内部实体；为它写 OpenAPI 或 HTTP 路径 |
<!-- arch:end -->

---

## 5. 对外 API

<!-- arch:microservices -->
BFF 里的对外 Controller。
<!-- arch:monolith -->
各模块 `controller/` 里的对外接口。
<!-- arch:end -->

| 项 | 约定 |
|----|------|
<!-- arch:microservices -->
| 位置 | `{project}-bff-app` / `{project}-bff-admin` `controller/` |
<!-- arch:monolith -->
| 位置 | 归属模块的 `controller/`（C 端放 `controller/app/`，B 端放 `controller/admin/`；存量项目按现状） |
<!-- arch:end -->
| URL | 对外前缀对齐画像 §六（如 `/api/v1/{project}/app/` 或 `/api/v1/{project}/admin/` + OpenAPI path） |
| 响应 | 严格遵循画像 §3.7（**P-4**）与 `standards/response-and-errors.md`（若采用统一包装体 `{Result<T>}`，按约定的成功码判定成功） |
<!-- arch:microservices -->
| 依赖 | 经 `client/` 注入下游服务的 `*-api` 远程客户端（按画像 **P-2**）；**严禁**依赖任何领域服务的 `*-impl` |
| **守卫** | 鉴权、空参/`isBlank`、简单格式（如 `endTime > startTime`）；**禁止** normalize/匹配/状态机/跨服务复杂写编排 |
<!-- arch:monolith -->
| 依赖 | 只依赖本模块 Service / Facade；**严禁**直接依赖其他模块的内部类或任何 Mapper |
| **守卫** | 鉴权、空参/`isBlank`、简单格式（如 `endTime > startTime`）；**禁止** normalize/匹配/状态机/跨模块写编排 |
<!-- arch:end -->
| **守卫异常** | 抛入口守卫错误码枚举 `{GuardErrorCode}`；**禁止** Controller 内 magic number / 硬编码文案 |
| **系统异常** | 鉴权/框架层用公共系统错误码枚举 `{SystemErrorCode}` |
<!-- arch:microservices -->
| **对象转换** | DTO↔VO 放 `{basePackage}.bff.app.converter`（或 `bff.admin.converter`），**优先 MapStruct**；**禁止**在 Controller 内手写字段 builder 映射 |
<!-- arch:monolith -->
| **对象转换** | DTO↔VO 放模块 `controller/` 下的 `converter/`，**优先 MapStruct**；**禁止**在 Controller 内手写字段 builder 映射 |
<!-- arch:end -->
| **中文说明** | 类与公开方法须有中文 JavaDoc；`summary` 对齐 OpenAPI |
| **Swagger** | 见下方「文档注解」；依赖 `swagger-annotations-jakarta` |
<!-- arch:microservices -->
| 测试 | `{Resource}ControllerTest`：`@WebMvcTest` + `@MockBean` 下游远程客户端 + MockMvc |
<!-- arch:monolith -->
| 测试 | `{Resource}ControllerTest`：`@WebMvcTest` + `@MockBean` 本模块 Service + MockMvc |
<!-- arch:end -->
| 断言 | 按画像 §3.7 响应格式断言状态码、业务码、提示文案与关键字段 |

路径与 OpenAPI、详设 §5.1 三者一致。守卫 vs 领域规则见 `standards/architecture-boundary.md` 与 [guard-domain-boundary-guide.md](../../detail-design/references/guard-domain-boundary-guide.md)。

### 5.0 对象转换（MapStruct）

| 项 | 约定 |
|----|------|
<!-- arch:microservices -->
| 包 | `{basePackage}.bff.app.converter` / `{basePackage}.bff.admin.converter` |
<!-- arch:monolith -->
| 包 | 模块 `controller/` 下的 `converter/` |
<!-- arch:end -->
| 实现 | MapStruct `@Mapper(componentModel = "spring")`；接口名 `*Converter` |
| Controller | 返回 `{Result<T>}` 封装（如 `return {Result}.success(converter.toVo(dto));`）— **不**内联 `toVo`/`toSummaryVo` |
<!-- arch:microservices -->
| 职责边界 | 仅 DTO↔VO；**禁止**在 BFF converter 写域规则（状态筛选、截止时间业务判断等属领域微服务 `*-impl`） |
<!-- arch:monolith -->
| 职责边界 | 仅 DTO↔VO；**禁止**在 converter 写域规则（状态筛选、截止时间业务判断等属模块 `service/`） |
<!-- arch:end -->
| 依赖 | `org.mapstruct:mapstruct`；父 POM 已配 `mapstruct-processor` + `lombok-mapstruct-binding` |

示意：

```java
@Mapper(componentModel = MappingConstants.ComponentModel.SPRING)
<!-- arch:microservices -->
public interface {Entity}BffConverter {
<!-- arch:monolith -->
public interface {Entity}VoConverter {
<!-- arch:end -->
    {Entity}QueryResultVO toVo({Entity}QueryResultDTO dto);
    {Entity}SummaryVO toSummaryVo({Entity}SummaryDTO dto);
}
```

### 5.1 文档注解（必守）

**契约权威**仍是 `docs/api/**/openapi.yaml`；Java 注解用于代码可读性 + springdoc UI，须与 YAML **语义一致**（`summary` / `description` / 字段说明）。

| 落点 | 注解 / 文档 | 要求 |
|------|-------------|------|
| Controller 类 | 中文 JavaDoc + `@Tag(name, description)` | `name` 对齐 OpenAPI `tags` |
| 公开方法 | 中文 JavaDoc + `@Operation(summary, description)` | `summary` = YAML `summary`；`description` 含 Story AC 编号 |
| 请求/路径/查询参数 | `@Parameter` 或 `@Schema` | 中文 `description` |
| 响应 VO / 请求体字段 | `@Schema(description = "…")` | 中文；必填可加 `requiredMode` |
| 鉴权接口 | `@SecurityRequirement(name = "bearerAuth")`（若 YAML 声明了 security） | 与 OpenAPI `securitySchemes` 名一致 |

依赖：

```xml
<!-- arch:microservices -->
<!-- {project}-bff-*：编译期注解 -->
<!-- arch:monolith -->
<!-- 含 Controller 的业务模块：编译期注解 -->
<!-- arch:end -->
<dependency>
  <groupId>io.swagger.core.v3</groupId>
  <artifactId>swagger-annotations-jakarta</artifactId>
</dependency>

<!-- arch:microservices -->
<!-- 独立启动 HTTP 服务（BFF 或需要暴露 Swagger UI 的服务）：运行时 Swagger UI（按需引入） -->
<!-- arch:monolith -->
<!-- 制品（启动模块）：运行时 Swagger UI（按需引入） -->
<!-- arch:end -->
<dependency>
  <groupId>org.springdoc</groupId>
  <artifactId>springdoc-openapi-starter-webmvc-ui</artifactId>
</dependency>
```

示意：

```java
/**
 * App 端 {资源} 查询。
 */
@Tag(name = "{resource}", description = "{资源}查询")
@RestController
@RequestMapping("/api/v1/{project}/app/{resources}")
public class {Resource}Controller {

    /**
     * 查询当前进行中 {实体} 摘要。
     */
    @Operation(
            summary = "查询当前进行中{实体}摘要",
            description = "Story AC-01～04、AC-06。无进行中记录时返回空状态标记，非业务错误。")
    @SecurityRequirement(name = "bearerAuth")
    @GetMapping("/active")
    public {Result<T>} getActive() { ... }
}
```

<!-- arch:microservices -->
**禁止**：无中文说明的空 `@Operation`；注解文案与 OpenAPI YAML 明显冲突；将领域服务内部 HTTP Controller 暴露到对外网网关。
<!-- arch:monolith -->
**禁止**：无中文说明的空 `@Operation`；注解文案与 OpenAPI YAML 明显冲突；为模块间调用另开 HTTP 接口。
<!-- arch:end -->

---

<!-- arch:microservices -->
## 6. 跨服务与外部集成 Client

| 场景 | 落点 |
|------|------|
| 跨服务同步调用 | `*-impl/app/client/{Domain}Client`（或 BFF `client/`）→ 封装下游 `*-api` 远程契约（协议见画像 §5.4 **P-2**，如 OpenFeign / Dubbo / gRPC），并落实请求头透传（**P-5**）与错误解包（**P-4**） |
| 第三方外部服务 | `{domain-a}-impl/app/client/{External}Client` |
| 外部厂商南向对接 | 专属适配微服务 `{project}-adapter` 的 `adapter-api` 契约接口；实现在 `adapter-impl` |

Service **调 Client**，不直接把原生 HTTP/RPC 调用代码散落在业务逻辑里。单元测试 Mock Client；单服务集成测试按 `standards/integration-testing.md` 对下游微服务做模拟隔离。
<!-- arch:monolith -->
## 6. 跨模块调用与外部集成 Client

| 场景 | 落点 |
|------|------|
| 跨模块同步调用 | 注入对方 `api/` 下的 `{Domain}Api` 直接调用（见画像 §3.6）；不封装 Client，不透传请求头，对方抛的 `{BizException}` 直接向上传 |
| 第三方外部服务 | 归属模块的 `client/{External}Client`（协议见画像 §5.4 P-2「跨系统」），在这里统一解包对方的失败响应（**P-4**） |
| 外部厂商南向对接 | 适配模块（如 `{project}-module-adapter`）的 `api/` 接口；实现在适配模块内部 |

Service **调 Client**，不直接把原生 HTTP 调用代码散落在业务逻辑里。单元测试 Mock Client 与其他模块的 `{Domain}Api`；集成测试按 `standards/integration-testing.md`：同制品内其他模块走真实实现，只模拟外部系统。
<!-- arch:end -->

**写操作幂等与消息防重**：见 [idempotency-guide.md](../../../reference/idempotency-guide.md)；状态迁移优先 **方案 D** 条件更新。

---

## 8. 定时 / 批处理任务

| 项 | 约定 |
|----|------|
<!-- arch:microservices -->
| 落点 | 业务在归属领域微服务 `*-impl`；**禁止** BFF 写定时/批处理入口 |
| 触发与防重 | 微服务多副本下**默认必须防重叠执行**，具体调度/分布式锁框架按画像 §5.4 **E-6**（未定则阻断） |
| 入口层 | `*-impl/app/scheduler/`（或等价包）— **薄入口**：触发、加锁、执行记录、委托 Job |
<!-- arch:monolith -->
| 落点 | 任务类放归属模块；**禁止**在 Controller 里写定时/批处理入口 |
| 触发与防重 | 制品多实例部署时**默认必须防重叠执行**，具体调度/分布式锁框架按画像 §5.4 **E-6**（未定则阻断）；确定只跑单实例时在详设里写明 |
| 入口层 | 模块 `scheduler/`（或等价包）— **薄入口**：触发、加锁、执行记录、委托 Job |
<!-- arch:end -->
| 编排层 | `*Job` / `*TaskRunner` — 防重叠、重试、批处理游标 |
<!-- arch:microservices -->
| 业务层 | `*Service` — 状态机、幂等；跨服务调用走 `app/client` 远程客户端 |
<!-- arch:monolith -->
| 业务层 | `*Service` — 状态机、幂等；要用其他模块的能力时走对方 `{Domain}Api` |
<!-- arch:end -->
| 设计 | [scheduled-task-guide.md](../../../reference/scheduled-task-guide.md) |

<!-- arch:microservices -->
**禁止**：BFF 写定时触发；入口类内大段状态机/业务逻辑；多副本微服务省略防重设计。
<!-- arch:monolith -->
**禁止**：在 Controller 里写定时触发；入口类内大段状态机/业务逻辑；多实例部署时省略防重设计。
<!-- arch:end -->

---

<!-- arch:microservices -->
## 9. 服务独立启动与网关配置

- 每个 BFF 与每个领域服务 `*-impl` 各自维护独立启动类与配置（`application.yml` / `application-test.yml`）
- 测试配置须关闭外部服务注册与远程配置拉取（按画像 §5.4 E-1），确保离线可测
- 涉及对外路由调整时，确认 API 网关不转发领域服务内部路径并清理外部伪造请求头（按画像 P-5）
<!-- arch:monolith -->
## 9. 制品启动与配置

- 一个制品只有一个启动类和一套配置（`application.yml` / `application-test.yml`），放在制品（启动模块）里；业务模块不放启动类
- 测试配置须关闭远程配置拉取与对外部系统的真实连接，确保离线可测
- 鉴权、登录态解析放制品里的 Filter / 拦截器；不要为了套用模板新建网关
<!-- arch:end -->

---

## 公司级 Rule 映射

| 公司级 | 本仓库 |
|--------|--------|
| `architecture`（公司级示例） | `standards/coding.md` |
| `api-layer`（公司级规则） | 本章 §5 + `standards/response-and-errors.md` + `standards/architecture-boundary.md` |
| `service-layer`（公司级规则） | 本章 §2、§3 |
| `integration-client`（公司级规则） | 本章 §6 |
| `repository`（公司级规则） / `database-model`（公司级规则） | 本章 §1 + `standards/persistence.md` |
| `data-objects`（公司级规则） | DO/DTO 命名；§8 详设 |
| `exception-handling`（公司级规则） | `standards/response-and-errors.md` |
