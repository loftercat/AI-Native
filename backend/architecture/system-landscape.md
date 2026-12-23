# 系统画像：{项目名}

> **AI Skill 上下文资产**（`architecture/system-landscape.md`）。全部 Skill 的项目层事实唯一定义处——凡「仓库模式、服务 / 模块名、端口、数据库归属、调用方式、公共库、号段、测试账号、两档技术选型」都只写在这里，通用 Skill 与 Rule 引用本文件而不复制。
> 写法指南：[docs/methodology/system-landscape.md](../docs/methodology/system-landscape.md)
> **按需填写，不必一次填完**：开工只需要**最小画像**——`§二` 服务 / 模块清单、`§5.4` 第一档 4 项（P-1~P-4）、`§3.7` 响应与公共库；其余小节在对应 Skill 首次用到时再补（缺失时 Skill 会阻断提问并回写）。怎么写代码的规矩不写在这里，见 [standards/](../standards/README.md)。存量项目由 `onboard.py` 扫码起草、新项目由预设填入，流程见 [ONBOARDING.md](../../ONBOARDING.md)。
> **标记约定**：`[TBD]` = 未定；`[待确认]` = 接入脚本推断或预设填入、尚未经人确认（用户写的和读到的事实在接入时直接写入，不留这个标记）。两者对 Skill **同等阻断**，确认后去掉标记。

---

## 一、产品全景

### 需求是什么

用一段话 + 一张端职责表说清产品做什么、每个端（C 端 / B 端 / 对接侧）各自负责什么，以及**本系统职责边界**（明确「不实现」的部分）。

| 端 | 做什么 |
|----|--------|
| **C 端**（如有） | {核心面向终端用户的业务流程} |
| **B 端**（如有） | {核心面向运营/管理的配置、查询与审批流程} |

> 领域术语见 [domain-glossary.md](../glossary/domain-glossary.md)。

### 系统边界

列出与本系统交互的全部外部系统（含另仓前端），逐个说明一句话定位、与本系统关系、对接方式。Skill 在「外部系统联调」「集成测试」环节依赖此表判断 Mock 边界。

| 系统 | 一句话定位 | 与本系统关系 |
|------|-----------|-------------|
<!-- arch:microservices -->
| **{本系统}** | {一句话定位，如：API 网关 + BFF + 多领域微服务后端} | 对外 API；不含前端 UI |
<!-- arch:monolith -->
| **{本系统}** | {一句话定位，如：单体后端，按业务模块划分} | 对外 API；不含前端 UI |
<!-- arch:end -->
<!-- arch:microservices -->
| **{外部系统 A}** | {一句话定位，如：第三方支付/结算平台} | 由 `{service-a}` 编排对接；本系统不实现其内部能力 |
<!-- arch:monolith -->
| **{外部系统 A}** | {一句话定位，如：第三方支付/结算平台} | 由 `{module-a}` 对接；本系统不实现其内部能力 |
<!-- arch:end -->

<!-- arch:microservices -->
**核心关系图**：用一张 text/Mermaid 图画出 端 → API 网关 → BFF → 领域微服务 → 外部系统 的调用拓扑。
<!-- arch:monolith -->
**核心关系图**：用一张 text/Mermaid 图画出 端 → 制品（Controller → 业务模块）→ 外部系统 的调用拓扑。
<!-- arch:end -->

---

<!-- arch:microservices -->
## 二、服务清单与数据归属

服务表是 Story 拆卡（`affected_modules`）、详设（服务归属与契约路径判定）、集成测试（独立 DB 归属）与 bugfix（责任服务定位）的判定依据，必须与实际微服务工程一一对应。

> **架构底线**：每个微服务独立启动、独立数据库（各自管自己的表，严禁跨服务连表 JOIN、跨服务外键与跨域本地 `@Transactional`）；服务间严禁直接依赖对方 `*-impl` 内部代码。

| 服务 | 服务标识（简称） | 仓库 / 路径 | 职责与数据归属（独占表） | 默认端口 | 对外 / 对内契约路径 |
|------|------------------|-------------|--------------------------|----------|---------------------|
| API 网关（可选） | `{project}-gateway` | `{project}-gateway/` | 统一入口路由、剥离外部伪造请求头、拦截内部路径 | `{端口}` | — |
| C 端 BFF（如有） | `{project}-bff-app` | `{project}-bff-app/` | 面向 C 端对外 HTTP（无业务库，仅编排/聚合） | `{端口}` | `docs/api/{project}-bff-app/openapi.yaml` |
| B 端 BFF（如有） | `{project}-bff-admin` | `{project}-bff-admin/` | 面向 B 端对外 HTTP（无业务库） | `{端口}` | `docs/api/{project}-bff-admin/openapi.yaml` |
| 领域服务 A | `{project}-{domain-a}` | `{project}-{domain-a}/`（`{domain-a}-api` + `{domain-a}-impl`） | {核心职责；独占 `{table_a*}` 表} | `{端口}` | 按 §5.4 P-2（如 `docs/api/{project}-{domain-a}/openapi.yaml` 或 `{domain-a}-api`） |
| 领域服务 B | `{project}-{domain-b}` | `{project}-{domain-b}/`（`{domain-b}-api` + `{domain-b}-impl`） | {核心职责；独占 `{table_b*}` 表} | `{端口}` | 按 §5.4 P-2 |
| 公共库（可选） | `{project}-common` | `{project}-common/` | 通用横切工具（严格受 §5.4 P-6 边界约束，禁放业务 DTO/DO） | — | — |

> **服务标识**：与上表「服务标识」一致，必须与 `docs/api/{服务标识}/`、`docs/schema/{服务标识}/` 的目录名对齐。

---

<!-- arch:monolith -->
## 二、制品、模块与数据归属

模块表是 Story 拆卡（`affected_modules`）、详设（模块归属与契约路径判定）、集成测试与 bugfix（责任模块定位）的判定依据，必须与实际工程一一对应。

> **架构形态：单体**（制品：{制品清单}）。**架构底线**：同一制品内的模块之间只经对方模块的对外接口在进程内调用，不得引用对方的内部实现与持久层；每张表只归一个模块读写，禁止跨模块连表 JOIN 与跨模块外键。细则见 [standards/architecture-boundary.md](../standards/architecture-boundary.md)。

| 类型 | 标识（简称） | 路径 | 职责与数据归属（独占表） | 默认端口 | 对外契约路径 |
|------|--------------|------|--------------------------|----------|--------------|
| 制品 | `{project}-app` | `{project}-app/` | 制品的启动类、全局配置与装配；不含业务逻辑 | `{端口}` | `docs/api/{project}-app/openapi.yaml` |
| 模块 | `{project}-module-{domain-a}` | `{project}-module-{domain-a}/` | {核心职责；独占 `{table_a*}` 表} | — | 同所属制品 |
| 模块 | `{project}-module-{domain-b}` | `{project}-module-{domain-b}/` | {核心职责；独占 `{table_b*}` 表} | — | 同所属制品 |
| 适配模块（可选） | `{project}-module-adapter` | `{project}-module-adapter/` | 对接外部系统；无业务表 | — | — |
| 共享模块（可选） | `{project}-common` | `{project}-common/` | 通用横切工具（严格受 §5.4 P-6 边界约束，禁放业务 DTO/DO） | — | — |

> 每个制品单列一行，写明入口职责。登记已知制品，未知模块留到首个概设定稿。
> **标识**：制品标识与 `docs/api/{制品标识}/` 的目录名对齐；模块标识与 `docs/schema/{模块标识}/` 的目录名对齐。数据库迁移脚本位置：`{如 {project}-app/src/main/resources/db/migration/}`。

---

<!-- arch:end -->
## 三、架构与分层规范

### 3.1 架构约束

<!-- arch:microservices -->
逐条列出硬约束：微服务独立部署、API 网关 + BFF + 领域微服务分层、数据归属隔离、内部接口防外泄底线。Rule（`rules/`）是权威来源时本节只给概览并指过去。

| 约束 | 说明 |
|------|------|
| 服务独立 | 每个 BFF 与领域微服务独立启动、独立打包、独立数据源 |
| 对外入口 | 对外 HTTP 仅由网关路由至 BFF；领域服务只暴露内部远程接口（具体协议见 §5.4 P-2） |
| 数据隔离 | 每服务独立 DB 与迁移脚本；严禁跨服务 JOIN、跨服务外键与跨域本地 `@Transactional` |
| 内部安全 | 严禁依赖进程内不可达假设；严禁直信来自公网的身份/内部请求头（具体方案见 §5.4 P-5） |

<!-- arch:monolith -->
逐条列出硬约束：入口、业务、持久三层分开，模块边界，数据归属隔离。规范（`standards/`）是权威来源时本节只给概览并指过去。

| 约束 | 说明 |
|------|------|
| 部署边界 | 制品与模块归属见 §二，跨制品调用按 §5.4 P-2 执行 |
| 对外入口 | 对外 HTTP 只在各模块 `controller/` 暴露；同制品内模块之间不设 HTTP / RPC 接口 |
| 模块边界 | 同制品内模块间只经对方 `api/` 进程内调用；严禁引用对方 `service/`、`dal/` |
| 数据隔离 | 每张表只归一个模块读写；严禁跨模块 JOIN 与跨模块外键；同制品内多模块写入用本地事务 |

<!-- arch:end -->
### 3.2 模块与包结构

<!-- arch:microservices -->
包结构概览（权威来源为 `standards/coding.md` 与 `standards/project-layout.md`）。写清：网关/BFF/领域服务（`*-api` + `*-impl`）的目录职责、`*-impl` 内部分层（接口入口/facade/service/client/infrastructure 等）、基础包根 `{basePackage}`。
<!-- arch:monolith -->
包结构概览（权威来源为 `standards/coding.md` 与 `standards/project-layout.md`）。写清：制品与各业务模块的目录职责、模块内部分包（`api / controller / service / dal`）、基础包根 `{basePackage}`。
<!-- arch:end -->

### 3.3 命名规范

| 类型 | 命名模式 | 所在位置 |
|------|----------|----------|
<!-- arch:microservices -->
| 远程契约客户端 / 接口 | `{Domain}Client` / `{Domain}Api` | `*-api/`（按 §5.4 P-2 协议定名） |
| 内部服务入口 | `{Domain}InternalController` / `{Domain}ProviderImpl` | `*-impl/interfaces/` 或 `app/provider/` |
| 数据库实体 | `{Entity}DO` / `{Entity}` | `*-impl/infrastructure/dataobject/`（按 §5.4 P-3） |

<!-- arch:monolith -->
| 模块对外接口 | `{Domain}Api` | `{module}/api/` |
| 对外入口 | `{End}{Entity}Controller` | `{module}/controller/{end}/` |
| 数据库实体 | `{Entity}DO` / `{Entity}` | `{module}/dal/dataobject/`（按 §5.4 P-3） |

<!-- arch:end -->
### 3.4 依赖方向

<!-- arch:microservices -->
用 text 图画出 网关 → BFF →（远程契约 `*-api`）→ 领域服务入口 → facade → service / client → infrastructure 的依赖方向；强调严禁跨服务依赖 `*-impl`。
<!-- arch:monolith -->
用 text 图画出 制品 → 业务模块（controller → service → dal）、模块 → 其他模块 `api/` 的依赖方向；强调严禁依赖其他模块的 `service/` 与 `dal/`。
<!-- arch:end -->

### 3.5 部署与运行形态

<!-- arch:microservices -->
| 服务 / 类别 | 部署形态 | 实例数与伸缩 | 独立数据库 | 备注 |
|-------------|----------|--------------|------------|------|
| 网关 / BFF | 独立容器 / 进程 | 多实例无状态 | 无 | 外部流量入口 |
| 领域微服务 | 独立容器 / 进程 | 多实例无状态 | 每服务独立库 | 定时任务须防重叠（见 §5.4 E-6） |

<!-- arch:monolith -->
| 制品 | 部署形态 | 实例数与伸缩 | 数据库 | 备注 |
|------|----------|--------------|--------|------|
| `{project}-app` | 独立容器 / 进程 | `{多实例无状态 / 单实例}` | `{一个库，表按模块前缀区分}` | 多实例时定时任务须防重叠（见 §5.4 E-6） |

<!-- arch:end -->
<!-- arch:microservices -->
### 3.6 跨服务调用与通信矩阵

列出服务间同步调用与异步消息清单（接入及 HLD 定稿后维护），作为详设、集成测试下游模拟与链路追踪的权威依据：

| 调用方 | 被调方 | 通信方式（同步/异步） | 协议/主题（对齐 §5.4 P-2 / E-2） | 关键接口/事件 | 失败处理 / 一致性（对齐 §5.4 E-3） |
|--------|--------|----------------------|----------------------------------|---------------|-------------------------------------|
| `{project}-bff-app` | `{project}-{domain-a}` | 同步 | 按 P-2 | `{核心操作}` | 超时重试限制，错误按 P-4 处理 |
| `{project}-{domain-a}` | `{project}-{domain-b}` | 同步 / 异步 | 按 P-2 / E-2 | `{跨服务操作}` | 按 E-3 选定的一致性方案 |

> **Skill 结论**：单服务集成测试 `*IT` 必须把上表中所有进程外下游服务视为外部依赖做模拟隔离（见 `standards/integration-testing.md`）。

<!-- arch:monolith -->
### 3.6 模块间调用与外部调用矩阵

列出模块间调用、对外部系统的调用与异步消息清单（接入及 HLD 定稿后维护），作为详设、集成测试模拟边界与排障的权威依据：

| 调用方 | 被调方 | 方式 | 接口 / 协议 / 主题 | 关键操作 / 事件 | 失败处理 / 一致性 |
|--------|--------|------|--------------------|-----------------|-------------------|
| `{module-a}` | `{module-b}` | 进程内同步 | `{module-b}` 的 `api/` 接口 | `{核心操作}` | 同一本地事务，或说明为何分开 |
| `{module-a}` | `{外部系统 A}` | 远程同步 / 异步 | 按 §5.4 P-2「跨系统」/ E-2 | `{外部操作}` | 不放进本地事务；按 E-3 选定的一致性方案 |

> **Skill 结论**：集成测试 `*IT` 对同制品内的模块走真实实现，对上表中的外部系统一律模拟隔离（见 `standards/integration-testing.md`）。

<!-- arch:end -->
### 3.7 异常与统一响应（对齐 §5.4 P-4）

> 本节编号 `§3.7` 被校验器与 `bugfix` / `detail-design` Skill 固定引用，**不得更改编号**。
> 接入时须先在 §5.4 P-4 拍板「对外/对内返回格式」与「下游错误码传递方式」，再填写下方公共库锚点与号段表（登记流程见 [common-foundation-migration.md](../docs/methodology/common-foundation-migration.md)）。

**选型结论（接入必填，未定写 `[TBD]`）**：

| 项 | 当前结论 |
|----|----------|
| 对外响应形态 | `[TBD]`（备选：统一包装体 `{Result<T>}` 按业务码判成功 / 或 裸 DTO + HTTP 状态码） |
| 内部调用响应形态 | `[TBD]`（备选：统一包装体由调用层解包 / 或 裸 DTO + 状态码 / RPC 异常） |
| 下游错误码策略 | `[TBD]`（备选：默认透传下游业务码 / 调用方按需映射转义） |

**公共基础库锚点**（若项目自研封装则填本仓公共模块；本表是公共库 API 的**唯一登记处**，`standards/response-and-errors.md` 只引用不复制）：

| 项 | 值 |
|----|----|
| 依赖坐标 | `{公共库的 groupId:artifactId}` |
| 版本属性 | `${common.version}` |
| 包根 | `{公共库包根}` |
| 成功判据 | `{怎么判定业务成功}` |
| 统一响应 | `{统一响应类全限定名或 N/A}` |
| 错误码 / 异常 | `{错误码与业务异常类全限定名}` |
| 分页 | `{分页请求类全限定名}` / `{分页响应类全限定名}` |
| ID 生成器 | `{ID 生成器类全限定名或 N/A}`（按 §5.4 P-3 主键策略） |
| 全局异常处理 | `{全局异常处理在哪：类全限定名，或基座 starter 统一映射}` |
| 响应体构造 API | `{Result.success / fail / isSuccess 的签名}`（采用包装体时填） |
| 业务异常构造器 | `{BizException 构造器清单}` |
| 分页 API | `{PageQuery / PageResult 的字段与构造签名}` |

<!-- arch:microservices -->
**微服务错误码号段分配表**（`bugfix` 责任服务定位依赖此表）：

| 区间 / 前缀 | 责任服务 | 定义位置 |
|-------------|----------|----------|
| `{系统码区间}` | 通用与网关/入口层 | `{公共库}` → `{SystemErrorCode}` |
| `{守卫码区间}` | BFF 入口守卫 | `{project}-common` → `{GuardErrorCode}` |
| `{号段 A}` | `{project}-{domain-a}` | `{domain-a}-api` → `{DomainAErrorCode}` |
| `{号段 B}` | `{project}-{domain-b}` | `{domain-b}-api` → `{DomainBErrorCode}` |

<!-- arch:monolith -->
**错误码号段分配表**（`bugfix` 责任模块定位依赖此表）：

| 区间 / 前缀 | 责任模块 | 定义位置 |
|-------------|----------|----------|
| `{系统码区间}` | 通用与入口层 | `{公共库}` → `{SystemErrorCode}` |
| `{号段 A}` | `{project}-module-{domain-a}` | `{domain-a}/api/` → `{DomainAErrorCode}` |
| `{号段 B}` | `{project}-module-{domain-b}` | `{domain-b}/api/` → `{DomainBErrorCode}` |

<!-- arch:end -->
### 3.8 消息与缓存

异步消息中间件选型结论（对齐 §5.4 E-2），说明哪些场景用消息队列及防重策略。缓存（如 Redis）等其他中间件的用法登记在 §3.10。

### 3.9 接口与表结构契约路径

| 类型 | 路径 | 说明 |
|------|------|------|
<!-- arch:microservices -->
| 对外 BFF OpenAPI | `docs/api/{bff服务标识}/openapi.yaml` | 每个 BFF 一份，供前端 `docs/handoff/` 同步 |
| 内部服务间契约 | 按 §5.4 P-2：HTTP 为 `docs/api/{领域服务标识}/openapi.yaml`；RPC 为 `*-api` 接口定义 / `.proto` | 详设阶段同步维护，供调用方对照开发 |
| 异步事件契约 | 按 §5.4 E-4（如 `docs/api/{服务标识}/asyncapi.yaml` 或 `*-api` 事件 DTO） | 接入异步消息后维护 |
| 表结构与设计 DDL | `docs/schema/{服务标识}/schema.md` 与 `docs/schema/{服务标识}/ddl/` | 与服务标识一致；运行时迁移脚本落各服务 `{service}-impl/src/main/resources/db/migration/` |

服务标识与 §二 服务表的「服务标识」一致；新增/拆分服务时同步调整目录。

<!-- arch:monolith -->
| 对外 OpenAPI | `docs/api/{制品标识}/openapi.yaml` | 每个制品一份，供前端 `docs/handoff/` 同步 |
| 模块间接口 | 各模块 `api/` 包里的 Java 接口 | 进程内接口不单独出文档，详设 §5 写明签名即可 |
| 异步事件契约 | 按 §5.4 E-4（如 `docs/api/{制品标识}/asyncapi.yaml` 或事件 DTO） | 接入异步消息后维护 |
| 表结构与设计 DDL | `docs/schema/{模块标识}/schema.md` 与 `docs/schema/{模块标识}/ddl/` | 与模块标识一致；运行时迁移脚本位置见 §二 |

标识与 §二 模块表一致；新增/拆分模块时同步调整目录。

<!-- arch:end -->
**前端 handoff**（前后端分离时）：默认发布到 `{前端线根}/docs/handoff/`；跨仓或多前端线时在接入时约定固定路径，
自检用 `HANDOFF_DIR` 指向同一目录（发布流程见 [api-handoff](../skills/api-handoff/SKILL.md)）。

### 3.10 其他中间件与基础设施

模板的选型项（§5.4）和技术规范（`standards/`）没有覆盖的技术登记在这里，比如 Redis、Elasticsearch、MongoDB、对象存储、分库分表。接入时脚本扫依赖自动列出，用户技术约定第三部分写的也会写进来；消息队列、配置中心、定时任务防重等已有选型项的，以 §5.4 对应项为准，不在这里重复登记。

| 组件 | 用途 | 项目里的封装类或入口 | 约束 | 来源 |
|------|------|----------------------|------|------|
| `{组件}` | `{用途}` | `{封装类全限定名}` | `{用法要求，如缓存键命名、过期时间、禁放数据}` | `{依赖扫描 / 技术约定 / 人工}` |

用法：概设、详设、编码、修缺陷要用到本表的组件时，先读这一行，按「封装类」和「约束」写；其中有 `[TBD]` 就停下来问人，问到后回写本行再继续。要引入本表没有的中间件，同样先问人并登记一行，不凭经验直接加依赖或另写一套封装。

---

## 四、外部系统集成

<!-- arch:microservices -->
| 系统 | 职责 | 集成方式 | 归属微服务 | MVP |
|------|------|----------|------------|-----|
| `{外部系统 A}` | `{核心外部能力}` | `{HTTPS / RPC / MQ}` | `{service-a}` | `{P0}` |

<!-- arch:monolith -->
| 系统 | 职责 | 集成方式 | 归属模块 | MVP |
|------|------|----------|----------|-----|
| `{外部系统 A}` | `{核心外部能力}` | `{HTTPS / RPC / MQ}` | `{module-a}` | `{P0}` |

<!-- arch:end -->
每个外部系统一小节（§4.1 起）：职责边界（对方做什么 / 本系统做什么）、对接要点、新增厂商/通道的扩展方式。

### 4.1 {外部系统 A}

### 4.2 {认证/账号系统}（如有）

### 4.3 {权限体系}（如有）

#### 4.3.4 测试账号约定（供 `test-data-design` Skill 消费）

> 本节是**项目测试账号约定**（编号 `§4.3.4` 不可改），是 `test-data-design` Skill 造数时写身份列的**真源**，也是运维/CI 准备测试 Token 的依据。
> **Skill 本体不硬编码账号 id**：造数时读本节拿「什么角色/场景用什么 id」；换项目时重写本节，Skill 不动。

**测试账号约定表**：

| 角色 / 场景 | userId / ownerId | 数据范围 | 权限码 | 环境变量 | seed 写什么 |
|-------------|------------------|----------|--------|----------|-------------|
| `{管理员角色}` | `{u-admin}` | `{全部}` | `{全量}` | `{ADMIN_TOKEN}` | `{不需对齐}` |
| `{越权校验账号}` | `{u-denied}` | — | `[]` | `{ADMIN_TOKEN_DENIED}` | 验 403 |

**造数对齐规则**：功能权限不靠造数靠挑 Token；数据权限按归属键（层级 id / 创建人 / 本人 owner）与 Token 的 scope 对齐。Token 由测试环境准备并写入环境变量，**不进 Git**。

### 4.4 ~ 4.6 {其余外部系统}

<!-- arch:microservices -->
每个系统一节：能力表、对接要点、扩展方式（新增厂商 = 新增适配器服务，消费方零改动）。
<!-- arch:monolith -->
每个系统一节：能力表、对接要点、扩展方式（新增厂商 = 在适配模块新增一个适配器实现，消费方零改动）。
<!-- arch:end -->

### 4.7 端到端调用链与 bugfix 责任域定位

<!-- arch:microservices -->
> 跨服务 bug 复现策略与端到端调用链的权威来源见 [bugfix Skill](../skills/bugfix/SKILL.md)（编号 `§4.7` 不可改）。
> **责任服务速查**：优先按链路追踪号（见 §5.4 E-7）与失败 `code` 号段（见 §3.7）定位责任服务——鉴权失败 → 网关/BFF 鉴权层，入口参数校验失败 → BFF 守卫，业务码按号段路由到对应领域微服务；单服务内复现不出时转跨服务联调/黑盒排查。

<!-- arch:monolith -->
> bug 复现策略与端到端调用链的权威来源见 [bugfix Skill](../skills/bugfix/SKILL.md)（编号 `§4.7` 不可改）。
> **责任模块速查**：优先按链路追踪号（见 §5.4 E-7）与失败 `code` 号段（见 §3.7）定位责任模块——鉴权失败 → 鉴权层，入口参数校验失败 → Controller 守卫，业务码按号段找到对应业务模块；本地复现不出时转测试环境黑盒排查。

<!-- arch:end -->
---

## 五、技术基线

### 5.1 核心栈

| 分类 | 技术 | 版本 | 说明 |
|------|------|------|------|
| 开发语言 | `{语言}` | `{版本}` | 如 Java 21 |
<!-- arch:microservices -->
| 核心框架 | `{框架}` | `{版本}` | 如 Spring Boot + Spring Cloud；每服务独立启动 |
<!-- arch:monolith -->
| 核心框架 | `{框架}` | `{版本}` | 如 Spring Boot，启动方式见 §二 |
<!-- arch:end -->
<!-- arch:microservices -->
| 数据库 | `{数据库}` | `{版本}` | 如 MySQL 8.0；每服务独立实例/库 |
<!-- arch:monolith -->
| 数据库 | `{数据库}` | `{版本}` | 如 MySQL 8.0；一个库，表按模块归属 |
<!-- arch:end -->
| 数据访问（ORM） | 见 §5.4 P-3 | — | 只在 P-3 写一次，这里不重复登记 |
| 测试 | `{测试框架}` | — | 如 JUnit 5、Mockito、Testcontainers；详见 `standards/unit-testing.md` 与 `standards/integration-testing.md` |

### 5.2 启动与打包

<!-- arch:microservices -->
各服务的本地启动命令、默认端口、独立打包形态（单仓库多服务 vs 多仓按 §5.4 P-1）。
<!-- arch:monolith -->
制品的本地启动命令、默认端口与打包形态。
<!-- arch:end -->

### 5.3 非功能与部署约束

- 部署：{多副本无状态 / 实例数；定时任务防重见 §5.4 E-6}
- ID：按 §5.4 P-3（应用侧分布式 ID / UUID / 数据库自增）
- 日志与数据：{保留期、脱敏、归档；链路追踪见 §5.4 E-7}
- 其他：{限流、熔断、灰度/回滚约束}

### 5.4 技术选型占位（接入拍板 / 按需演进）

> **设计原则**：不把未定型技术栈写死在模板里。以下 **13 项选型** 分两档管理——**第一档 4 项**在接入时确认（存量项目由脚本从代码探测并附依据、新项目由预设填入，人一屏确认，见 [ONBOARDING.md](../../ONBOARDING.md)）；**第二档 9 项**首次命中对应场景时再定。开发期若某张 Story 命中仍为 `[TBD]` / `[待确认]` 的项，Skill **禁止自行猜测**，必须阻断请用户拍板并回写本节（同步规范见 [rules/system-landscape-change.md](../rules/system-landscape-change.md)）。

#### 第一档：开工前必选（4 项 — 接入时一屏确认）

> 未拍板时，首次进入 `detail-design` / `feature-coding` 触发阻断。

| 编号 | 选型项 | 备选方案提纲 | 当前结论（接入替换 `[TBD]`） |
|------|--------|--------------|------------------------------|
<!-- arch:microservices -->
| **P-1** | **仓库组织与版本发布模式** | ① 仓库形态：`单仓库多服务（同一 Git 仓）` / `一服务一独立仓库` / `按业务域分仓`（若选多仓，须同时写清：跨服务文档总仓位置、`*-api` 契约发布/同步方式、各仓校验脚本复用方式）；<br>② **版本发布模式**（接入须写 `发布模式: unified\|per-service\|milestone-only`，供 `epic_registry.py` 自动识别，缺省 `unified`）：`unified`（全仓统一版本，tag `v{x.y.z}`）/ `per-service`（多服务混仓独立版本，父 POM 固定基线不随业务 Epic 变动，仅升受影响服务版本并打 `{service}/v{x.y.z}` tag）/ `milestone-only`（多服务混仓 POM 固定不动、纯镜像部署，打里程碑 tag `v{x.y.z}`） | `[TBD]` |
<!-- arch:monolith -->
| **P-1** | **仓库组织与版本发布模式** | ① 仓库形态：`单仓多模块` / `单仓多制品` / `单模块工程`；<br>② **版本发布模式**（接入须写 `发布模式: unified\|per-service\|milestone-only`，供 `epic_registry.py` 判定已发布状态；全仓统一发版时选 `unified`：全仓统一版本，打 `v{目标版本}`） | `[TBD]` |
<!-- arch:end -->
<!-- arch:microservices -->
| **P-2** | **服务间同步调用协议** | `Spring Cloud OpenFeign（HTTP）` / `Apache Dubbo` / `gRPC` / `RestClient / WebClient` / 混合模式。<br>同步明确：领域服务入口形态、内部契约载体（OpenAPI / `*-api` / `.proto`）与单服务 `*IT` 下游模拟方式（WireMock / RPC Stub） | `[TBD]` |
<!-- arch:monolith -->
| **P-2** | **调用方式** | 模块间：`进程内调用（只经对方 api/ 接口）`；<br>跨系统（调外部系统或其他制品）：`RestClient / WebClient（HTTPS）` / `Spring Cloud OpenFeign` / `Apache Dubbo` / `gRPC` / `无外部调用` | `模块间: 进程内调用；跨系统: [TBD]` |
<!-- arch:end -->
| **P-3** | **数据库访问框架（ORM）** | `MyBatis + XML` / `MyBatis-Plus` / `Spring Data JPA` / `jOOQ` / 其他；含主键策略（雪花 / UUID / 数据库自增）与删除策略（软删 / 状态作废） | `ORM: [TBD]；主键: [TBD]；删除: [TBD]`（三项都写在这里，Rule 不重复登记） |
<!-- arch:microservices -->
| **P-4** | **响应格式与跨服务错误码规则** | ① 返回格式：统一包装（如 `{Result<T>}`）vs 裸 DTO + 状态码；② 跨服务报错处理：解包透传下游码 vs 调用方映射转义；③ 公共库与服务号段（同步写进 §3.7） | 见 §3.7「选型结论」三行（只在那里写一次；任一行为 `[TBD]` 即视为 P-4 未定） |
<!-- arch:monolith -->
| **P-4** | **响应格式与错误码规则** | ① 返回格式：统一包装（如 `{Result<T>}`）vs 裸 DTO + 状态码；② 调用外部系统报错时：解包透传对方码 vs 映射为本系统错误码；③ 公共库与模块号段（同步写进 §3.7） | 见 §3.7「选型结论」三行（只在那里写一次；任一行为 `[TBD]` 即视为 P-4 未定） |
<!-- arch:end -->

#### 第二档：用到再定（9 项 — 接入时可先标 `[TBD]`，首次遇到对应需求时阻断拍板）

> 接入时已定即填，未定显式保留 `[TBD]`；开发期首次命中对应场景时由 Skill 暂停提问并回写。

| 编号 | 选型项 | 备选方案提纲 | 触发阻断场景 | 当前结论 |
|------|--------|--------------|--------------|----------|
<!-- arch:microservices -->
| **P-5** | **内部接口防外泄与服务间鉴权** | ① 防外泄：网关禁转 `/internal/**` / 独立内网端口 / 容器网络策略；② 内部鉴权：内部 Token / 签名校验 / mTLS / 仅内网隔离；③ 外部伪造头清理 + 透传头名（如 `X-User-Id`、`X-Trace-Id`） | HLD / DD 涉及内部远程接口、网关路由或身份透传头；单服务 `*IT` 需构造内部鉴权头 | `[TBD]` |
| **P-6** | **公共库边界（`*-common`）** | 明确允许放的通用工具（如通用错误码接口、请求头常量、工具类）与**严禁放入项**（业务 DTO/DO、业务枚举、业务 Service，防服务紧耦合） | DD / 编码要向公共库新增或移动内容；`bugfix` 触及公共库 | `[TBD]` |
| **E-1** | **服务注册与配置中心** | `Nacos` / `Consul` / `K8s 自带服务发现与配置` / 固定地址配置 | HLD 服务发现、编码/IT 测试环境关闭注册 | `[TBD]` |
| **E-2** | **异步消息队列（MQ）** | `RocketMQ` / `Kafka` / `RabbitMQ` / `暂不引入` | HLD / DD 涉及异步通知、解耦、延迟消息 | `[TBD]` |
| **E-3** | **跨服务数据一致性方案** | `本地事务 + 异步消息表（发件箱）最终一致` / `同步调用 + 失败补偿（Saga）` / `定时对账兜底` / `Seata` | HLD / DD 涉及一次操作同时修改 ≥2 个微服务数据库 | `[TBD]` |
| **E-4** | **异步消息结构约定** | `单独写异步接口文档（如 AsyncAPI）` / `*-api 共享事件对象` / `消息结构注册中心` | DD 定义消息生产/消费字段结构 | `[TBD]` |
| **E-5** | **自动化接口契约测试** | `仅模拟桩 + 对照接口文档` / `Spring Cloud Contract` / `Pact` | TS / IT 需自动校验上下游字段兼容性 | `[TBD]` |
| **E-6** | **多实例定时任务防重方案** | `ShedLock（DB/Redis）` / `XXL-JOB` / `K8s CronJob` / `自建 DB 锁表` | DD 涉及超时取消、对账、清理等定时任务 | `[TBD]` |
| **E-7** | **调用链追踪与日志排查** | `Micrometer + OpenTelemetry` / `SkyWalking` / `日志打印并透传 X-Trace-Id` | DD 跨服务日志规范、`bugfix` 跨服务排障 | `[TBD]` |

<!-- arch:monolith -->
| **P-5** | **入站鉴别与内部接口保护** | ① 身份来源：登录态 / Token 校验放在哪一层、身份头由谁写入；② 回调与内部远程接口（如有）：签名校验 / 内网隔离 / 独立端口；③ 透传头名（如 `X-Trace-Id`） | HLD / DD 涉及第三方回调入站、给其他系统开内部接口或身份透传；`*IT` 需构造鉴权头 | `[TBD]` |
| **P-6** | **共享代码边界（共享模块 / 公共库）** | 明确允许放的通用工具（如通用错误码接口、请求头常量、工具类）与**严禁放入项**（业务 DTO/DO、业务枚举、业务 Service，防模块紧耦合） | DD / 编码要向共享模块新增或移动内容；`bugfix` 触及共享模块 | `[TBD]` |
| **E-1** | **配置中心（及服务发现，如有）** | `本地配置文件` / `Nacos` / `Consul` / `K8s ConfigMap` | 引入远程配置或要被其他系统按服务名发现；编码/IT 测试环境需要关闭远程配置 | `[TBD]` |
| **E-2** | **异步消息队列（MQ）** | `RocketMQ` / `Kafka` / `RabbitMQ` / `进程内事件` / `暂不引入` | HLD / DD 涉及异步通知、解耦、延迟消息 | `[TBD]` |
| **E-3** | **跨制品 / 跨系统数据一致性方案** | `本地事务 + 异步消息表（发件箱）最终一致` / `同步调用 + 失败补偿` / `定时对账兜底`（同一制品内多模块写入不在此列，用本地事务） | HLD / DD 涉及一次操作既写本库又要外部系统或其他制品同步生效 | `[TBD]` |
| **E-4** | **异步消息结构约定** | `单独写异步接口文档（如 AsyncAPI）` / `模块 api/ 共享事件对象` / `消息结构注册中心` | DD 定义消息生产/消费字段结构 | `[TBD]` |
| **E-5** | **自动化接口契约测试** | `仅模拟桩 + 对照接口文档` / `Spring Cloud Contract` / `Pact` | TS / IT 需自动校验与外部系统的字段兼容性 | `[TBD]` |
| **E-6** | **多实例定时任务防重方案** | `单实例部署无需处理` / `ShedLock（DB/Redis）` / `XXL-JOB` / `K8s CronJob` / `自建 DB 锁表` | DD 涉及超时取消、对账、清理等定时任务 | `[TBD]` |
| **E-7** | **调用链追踪与日志排查** | `日志打印并透传 X-Trace-Id` / `Micrometer + OpenTelemetry` / `SkyWalking` | DD 日志规范、`bugfix` 排障 | `[TBD]` |

<!-- arch:end -->
---

## 六、URL 前缀（对外 API）

<!-- arch:microservices -->
| 前缀 | 服务 | 调用方 |
|------|------|--------|
| `/api/v1/{project}/app/` | `{project}-bff-app`（经 API 网关路由） | C 端 |
| `/api/v1/{project}/admin/` | `{project}-bff-admin`（经 API 网关路由） | B 端 |

> 对外 OpenAPI：`docs/api/{bff服务标识}/openapi.yaml` 分目录维护；内部接口前缀与防外泄规则见 §5.4 P-5；响应判成功规则见 §3.7（P-4）。

<!-- arch:monolith -->
| 前缀 | 承载方 | 调用方 |
|------|--------|--------|
| `/api/v1/{project}/app/` | 各模块 `controller/app/` | C 端 |
| `/api/v1/{project}/admin/` | 各模块 `controller/admin/` | B 端 |

> 对外 OpenAPI：`docs/api/{制品标识}/openapi.yaml`；响应判成功规则见 §3.7（P-4）。

<!-- arch:end -->
---

## 七、Harness / AI Runtime

说明本仓库使用哪个 AI Agent 入口（AGENTS.md 等）、Skill 资产位置（`skills/`）、校验方式（`scripts/validate-skills.sh`）。

---

## 变更记录

> 仅记录**当前有效决策**的关键转折，日常修订看 git log。
> 本文件变更后（含 §5.4 任意项从 `[TBD]` 拍板定稿），按 [rules/system-landscape-change.md](../rules/system-landscape-change.md) 同步派生项；「影响面」列标注本次需同步的文件。

| 日期 | 关键决策（当前有效） | 影响面（需同步项） | 详见 |
|------|----------------------|--------------------|------|
| `{YYYY-MM-DD}` | `{初版系统画像定稿}` | `{无}` | §二 / §5.4 |
