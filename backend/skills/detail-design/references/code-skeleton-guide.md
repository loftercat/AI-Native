# Java 代码骨架推导指引

> 配套 `detail-design` Skill 步骤 9。产出写入详设 **§8**；`feature-coding` 按 §8 精确落地，不得擅自改名或越界改文件。

## 目标

把「做什么」落到「哪些 Maven 模块、哪些类/方法做」，减少下游编码 Agent 的分层与命名漂移。

---

## 五步推导法

<!-- arch:microservices -->
### 1. 定模块与服务

从 Story「服务/模块」+ §1.2 架构上下文（对齐画像 §二）确定：

| Story 字段示例 | Maven 模块 |
|----------------|------------|
| `{project}-bff-app` | `{project}-bff-app/` |
| `{project}-bff-admin` | `{project}-bff-admin/` |
| `{project}-{domain-a}` | `{project}-{domain-a}/{domain-a}-api` + `{domain-a}-impl` |
| `{project}-{domain-b}` | `{project}-{domain-b}/{domain-b}-api` + `{domain-b}-impl` |
| `{project}-adapter` | `{project}-adapter/adapter-api` + `adapter-impl` |

跨模块编排 → `{Entity}Facade` 或 `app/client`，**禁止** BFF 直调 `*-impl` 内部 Service。

<!-- arch:monolith -->
### 1. 定模块

从 Story「服务/模块」+ §1.2 架构上下文（对齐画像 §二）确定：

| Story 字段示例 | Maven 模块 / 包 |
|----------------|-----------------|
| `{project}-module-{domain-a}` | `{project}-module-{domain-a}/`，包内 `api / controller / service / dal` |
| `{project}-module-{domain-b}` | `{project}-module-{domain-b}/`，同上 |
| 适配模块 | `{project}-module-adapter/` |

跨模块编排 → 发起方模块的 `{Entity}Facade` 或 `*CommandService`，经对方 `{Domain}Api` 调用；**禁止**直调其他模块的内部 Service 或 Mapper。

<!-- arch:end -->
### 2. AC → 层映射

| AC 特征 | 落点 |
|---------|------|
<!-- arch:microservices -->
| 对外 HTTP | BFF `*Controller` + `{Entity}VO`；OpenAPI 同 path；实现时补中文 JavaDoc + `@Tag`/`@Operation`/`@Schema`（见 feature-coding layer-guides §5.1） |
| HTTP **守卫**（空参、格式、未登录） | BFF `*Controller` 内 guard → `{GuardErrorCode}`；鉴权 Filter → 公共错误码（`{company-common}`） |
| 域内部远程接口 | 按画像 §5.4 P-2：`*-api` 远程客户端/接口 + `{Entity}DTO`（HTTP 协议同步维护内部 OpenAPI；RPC 协议维护接口/`.proto`），`*-impl` 提供内部远程入口（内部 Controller 或 RPC Provider） |
| 域规则 / 状态机 / 匹配算法 | `*-impl` `{Entity}QueryService`/`{Entity}CommandService`、可选 `domain/model/{Entity}`（贫血）、`*Validator`、`util/*` |
<!-- arch:monolith -->
| 对外 HTTP | 归属模块 `controller/` 的 `*Controller` + `{Entity}VO`；OpenAPI 同 path；实现时补中文 JavaDoc + `@Tag`/`@Operation`/`@Schema`（见 feature-coding layer-guides §5.1） |
| HTTP **守卫**（空参、格式、未登录） | `*Controller` 内 guard → `{GuardErrorCode}`；鉴权 Filter → 公共错误码（`{company-common}`） |
| 给其他模块用的能力 | `api/` 下 `{Domain}Api` 接口 + `{Entity}DTO`，实现类在 `service/`；进程内调用，不写 OpenAPI |
| 域规则 / 状态机 / 匹配算法 | `service/` 下 `{Entity}QueryService`/`{Entity}CommandService`、可选 `domain/model/{Entity}`（贫血）、`*Validator`、`util/*` |
<!-- arch:end -->
| 状态迁移落库 | 按画像 §5.4 P-3（ORM）：条件更新（非查聚合全量覆盖）；见 domain-model-guide |
| 新建实体落库 | `{Entity}CommandService`：按 schema-conventions §1.2 主键分支写入（应用侧赋值，或自增由库生成） |
| 业务删除实体 | `{Entity}CommandService` 按 §1.2 删除分支（软删 `UPDATE deleted=1`，或状态作废）；禁止把 `deleteById` 当作业务删除 |
<!-- arch:microservices -->
| 编排多服务 | `{Entity}Facade`（不跨服务包本地事务；跨服务写一致性按画像 §5.4 E-3） |
| 跨服务调用 | `*-impl/app/client/*Client` → 封装下游服务的远程客户端（按画像 §5.4 P-2 与 §3.6）+ 请求头透传（按 P-5） |
| 外部系统对接 | `{domain-a}-impl/app/client/{External}Client` |
| 第三方南向适配 | `adapter-api` `{External}Gateway`；实现在 `adapter-impl` |
<!-- arch:monolith -->
| 编排多个模块 | 发起方模块的 `{Entity}Facade`（同一制品内可用一个本地事务；外部调用不进事务，跨系统写一致性按画像 §5.4 E-3） |
| 跨模块调用 | 注入对方 `{Domain}Api`（见画像 §3.6），不封装 Client，不透传请求头 |
| 外部系统对接 | 适配模块或 `{module}/client/{External}Client` |
<!-- arch:end -->
| 落库 | `{Entity}DO` + `{Entity}Mapper` 接口 + XML `id`；仅软删支的 DO 含 `deleted`/`deletedAt` |
| 前端-only | §8.2 追溯表标 **N/A** |

<!-- arch:microservices -->
**主键生成**：按 schema-conventions §1.2 的执行口径。应用侧分支使用 `{basePackage}.common.core.util.{IdGenerator}`（来自 `{groupId}:{common-core}`，版本与 `{company-common}` 根 POM 对齐），DDL **禁止** `AUTO_INCREMENT`。自增分支由数据库生成主键，应用不 `setId`。**禁止** BFF 生成业务主键。JPA / jOOQ 以 `standards/persistence.md` 被项目规范接管后的内容为准，文首未写明主键则阻断。
<!-- arch:monolith -->
**主键生成**：按 schema-conventions §1.2 的执行口径。应用侧分支使用 `{basePackage}.common.core.util.{IdGenerator}`（来自 `{groupId}:{common-core}`，版本与 `{company-common}` 根 POM 对齐），DDL **禁止** `AUTO_INCREMENT`。自增分支由数据库生成主键，应用不 `setId`。**禁止**在 Controller 生成业务主键。JPA / jOOQ 以 `standards/persistence.md` 被项目规范接管后的内容为准，文首未写明主键则阻断。
<!-- arch:end -->

<!-- arch:microservices -->
**AC 影响层含 BFF + domain**：端到端验收；guard 落 BFF、算法落 domain，**禁止**两层各建同名工具类。见 [guard-domain-boundary-guide.md](./guard-domain-boundary-guide.md)。
<!-- arch:monolith -->
**AC 影响层含 Controller + Service**：端到端验收；guard 落 Controller、算法落 Service，**禁止**两层各建同名工具类。见 [guard-domain-boundary-guide.md](./guard-domain-boundary-guide.md)。
<!-- arch:end -->

### 3. 命名对齐

#### 3.1 域 Service：统一 `{Entity}QueryService` / `{Entity}CommandService`

全仓库域内业务 Service **仅**使用两种后缀；**具体动作写在方法名**，不用 `*LockService`、`*AllocateService` 等能力类名。

| 后缀 | 含义 | 典型方法 |
|------|------|----------|
| `{Entity}QueryService` | **无副作用**读（含只读推荐/统计） | `getActive{Entity}`、`queryAvailable`、`findBestCandidate` |
| `{Entity}CommandService` | **改库**写（INSERT、条件 UPDATE、以及画像 §5.4 P-3 删除分支） | `createPending{Entity}`、`lockResource`、`softDelete{Entity}` 或状态作废方法 |

**决策树**（详设 §8 命名须与此一致）：

```text
该方法是否会改库（INSERT / UPDATE / 画像 §5.4 P-3 规定的删除）？
├─ 否 → {Entity}QueryService
└─ 是 → {Entity}CommandService

是否跨域或多步事务编排？
├─ 是 → {Entity}Facade（如 {Entity}CreateFacade）
└─ 否 → 留在本域 Query/Command

是否仅为纯规则、无 Mapper 编排？
└─ 是 → *Validator / *Calculator / *Generator / *Normalizer，不单独建 *Service
```

**命名示例**：

| 模块 / 域 | QueryService | CommandService |
|-----------|--------------|----------------|
| `{domain-a}` | `{EntityA}QueryService` | `{EntityA}CommandService` |
| `{domain-b}`（主实体） | `{EntityB}QueryService` | —（主数据 CRUD Story 再建） |
| `{domain-b}`（子资源） | `{Resource}QueryService`（含 `findBestCandidate`） | `{Resource}CommandService`（含 `lockResource`） |

| 类型 | 约定 | 示例 |
|------|------|------|
<!-- arch:microservices -->
| BFF Controller | `App*` / `Admin*` + 资源 + `Controller` | `App{Entity}Controller` |
| BFF Converter | `*Converter`（MapStruct，DTO↔VO） | `{Entity}BffConverter` |
| 域 API | `{Domain}Api` | `{DomainB}Api` |
| Provider | `{Domain}ApiImpl` | `{DomainB}ApiImpl` |
<!-- arch:monolith -->
| Controller | `App*` / `Admin*` + 资源 + `Controller` | `App{Entity}Controller` |
| VO Converter | `*Converter`（MapStruct，DTO↔VO） | `{Entity}VoConverter` |
| 模块对外接口 | `{Domain}Api`（放 `api/`） | `{DomainB}Api` |
| 接口实现 | `{Domain}ApiImpl`（放 `service/`） | `{DomainB}ApiImpl` |
<!-- arch:end -->
| Facade | `{Entity}Facade` / `{用例}Facade` | `{Entity}CreateFacade` |
| QueryService | `{Entity}QueryService` | `{Entity}QueryService` |
| CommandService | `{Entity}CommandService` | `{Entity}CommandService` |
| Domain（可选，贫血） | `domain/model/*` | `{Entity}`（仅复杂 Story） |
| 域 Converter | `*Converter`（MapStruct，DO↔DTO） | `{Entity}Converter` |
| DTO | `{Entity}DTO`、`*Request`、`*Response` | `{Entity}AllocateRequestDTO` |
| DO | `{Entity}DO` | `{Entity}DO` |
| Mapper | `{Entity}Mapper` | `{Entity}Mapper` |
<!-- arch:microservices -->
| 错误码 | 域：`*-api` `{Domain}ErrorCode`；BFF 守卫：`{project}-common` `{GuardErrorCode}` | `{Domain}ErrorCode` / `{GuardErrorCode}` |
<!-- arch:monolith -->
| 错误码 | 模块：`api/` 下 `{Domain}ErrorCode`；入口守卫：共享模块 `{GuardErrorCode}` | `{Domain}ErrorCode` / `{GuardErrorCode}` |
<!-- arch:end -->
<!-- arch:microservices -->
| Client | `*Client` | `{External}Client`、`{DomainB}Client` |
<!-- arch:monolith -->
| Client（仅外部系统） | `*Client` | `{External}Client` |
<!-- arch:end -->

包路径遵循 `standards/coding.md` 与 system-landscape §3.2（根包 `{basePackage}`）。

### 4. 增量扫描

已有模块时 **§8.4 修改清单必填**：

<!-- arch:microservices -->
- 扫描 `*-api`、`*-impl`、BFF 已有类
<!-- arch:monolith -->
- 扫描归属模块 `api/`、`controller/`、`service/`、`dal/` 已有类
<!-- arch:end -->
- 只列将**新建**或**新增/修改方法**的类
- 每条关联 AC；禁止「修改 service 逻辑」等模糊描述

### 5. 追溯闭环

§8.2 每条**后端** AC 至少映射：

- 一个类/方法（或 `{Entity}Mapper` XML `id`）
- 可选：建议测试类名（`{Entity}QueryServiceTest`、`App{Entity}ControllerTest`）

---

## 列与不列

| 列 | 不列 |
|----|------|
| 模块路径、类名、公开方法签名 | 方法体、私有方法 |
| §8.4 修改清单（文件 + 变更点） | import 列表 |
| Mapper 方法名 ↔ XML `id` | 测试函数实现 |
| 新建 vs 修改 操作列 | Spring 配置细节（除非 Story 要求） |

---

<!-- arch:microservices -->
## 分层依赖（§8.1 微服务写法）

```text
{project}-gateway（可选）              →  路由转发至 BFF、清理外部伪造请求头、拦截内部路径
{project}-bff-app / {project}-bff-admin  →  各领域服务 *-api（远程契约）、通用公共库（无业务库）
*-impl（独立启动微服务）                 →  本服务 *-api + 下游 *-api（远程契约）+ 通用公共库
```

写操作骨架示意（详设 §8.3 可照此列依赖字段，主键与持久化按画像 §5.4 P-3）：

```text
{EntityA}CommandService
  - createPending{EntityA}(...)   // 按 P-3 主键策略生成 ID → 写入本服务独立库

{EntityB}CommandService
  - lockResource(...)             // 条件 UPDATE（本服务独立库）
```

**禁止**：

- 跨服务依赖对方 `*-impl` 或绕过契约直连他服务数据库
- BFF 写核心状态机或跨服务复杂写编排
- BFF 与领域微服务各设计**同职责**工具类（如双份 `{Domain}Normalizer`）
- 详设 §8 写「各一份或 common」而不选定服务（或违反画像 §5.4 P-6 公共库边界）
- 在画像 §5.4 P-2（调用协议）/ P-3（ORM）/ P-4（响应错误码）/ P-5（内部鉴权）仍为 `[TBD]` 时擅自编造具体框架骨架

<!-- arch:monolith -->
## 分层依赖（§8.1 单体写法）

```text
制品（启动模块）          →  全部业务模块（只做装配）
业务模块 controller/      →  本模块 service/
业务模块 service/         →  本模块 dal/ + 其他模块的 api/ + 共享模块
业务模块 api/             →  只依赖最轻量的公共契约
```

写操作骨架示意（详设 §8.3 可照此列依赖字段，主键与持久化按画像 §5.4 P-3）：

```text
{EntityA}CommandService
  - createPending{EntityA}(...)   // @Transactional；按 P-3 主键策略写入本模块的表
      → {DomainB}Api.lockResource(...)   // 进程内调用，加入同一事务

{EntityB}CommandService（模块 B 内部，{DomainB}Api 的实现委托给它）
  - lockResource(...)             // 条件 UPDATE（模块 B 的表）
```

**禁止**：

- 引用其他模块的 `service/`、`dal/`，或绕过对方 `api/` 直接读写其他模块的表
- 在 Controller 写核心状态机或跨模块写编排
- 在 Controller 层与 Service 层、或两个模块里各设计**同职责**工具类（如双份 `{Domain}Normalizer`）
- 详设 §8 写「各一份或 common」而不选定模块（或违反画像 §5.4 P-6 共享代码边界）
- 为模块间调用设计 HTTP / RPC 接口、Client 封装或请求头透传
- 在画像 §5.4 P-2（调用方式）/ P-3（ORM）/ P-4（响应错误码）仍为 `[TBD]` 时擅自编造具体框架骨架

<!-- arch:end -->
---

## 与 feature-coding 衔接

| 优先级 | 编码阶段模块终判来源 |
|--------|------------------------|
| 1 | 详设 §8.2 / §8.3 / §8.4 |
| 2 | Story「服务/模块」 |
| 3 | OpenAPI operation + 画像 |

编码 Agent 应按 §8 创建/修改类与方法；OpenAPI 业务语义以 paths/components 为准。
