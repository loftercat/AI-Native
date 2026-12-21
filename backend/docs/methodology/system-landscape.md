# 系统画像：应写什么、给谁用

> **约定路径**：各业务仓库维护 `architecture/system-landscape.md`（文件名固定）。
>
> **本文性质**：方法论——说明系统画像**必须体现的内容**与 Skill 消费关系。
>
> **模板实例**：[`architecture/system-landscape.md`](../../architecture/system-landscape.md)。

---

## 1. 系统画像是什么

系统画像是 **项目级上下文资产**：描述产品由哪些模块/系统组成、如何集成、技术栈与 API 路径，供 **high-level-design**、**detail-design**、**feature-coding** 在拆 Story、画时序图、写 URL、选模块时自动读取。

| 属性 | 说明 |
|------|------|
| 层级 | **项目叠加**（每个仓库一份），不随方法论包整体复制 |
| 维护者 | 架构师 / TL |
| 与 glossary 区别 | 词表管**术语**；画像管**系统边界、集成、技术栈、URL** |
| 缺失时 | Skill **降级**：反复提问模块归属；详设中记**轻量 ADR** |

---

## 2. Skill 消费哪些内容

| 画像章节 | 主要消费者 | 用途 |
|----------|------------|------|
| 产品全景 / 系统边界 | high-level-design、story-splitting | Epic 范围、非目标 |
<!-- arch:microservices -->
| 模块清单 | 全部 Skill | Story「服务/模块」、详设服务标识 |
| 架构与分层 | detail-design、feature-coding | BFF vs 域、`*-api`/`*-impl`、依赖方向 |
<!-- arch:monolith -->
| 模块清单 | 全部 Skill | Story「服务/模块」、详设模块标识 |
| 架构与分层 | detail-design、feature-coding | Controller 与 Service 的分工、模块 `api/` 的用法、依赖方向 |
<!-- arch:end -->
| 外部集成 | HLD、详设 | Client、时序图、Mock 边界 |
<!-- arch:microservices -->
| 技术选型与部署形态（§5.4） | 全部主线 Skill | 两档 13 项微服务选型占位（4 项开工前必选 + 9 项用到再定）；命中 `[TBD]` 时阻断拍板 |
<!-- arch:monolith -->
| 技术选型与部署形态（§5.4） | 全部主线 Skill | 两档选型占位（4 项开工前必选，其余用到再定）；命中 `[TBD]` 时阻断拍板 |
<!-- arch:end -->
| URL 前缀 | detail-design、feature-coding | OpenAPI path、Controller `@RequestMapping` |
| 错误码号段 | detail-design | 业务码分段 |

---

## 3. 推荐章节结构

### 3.1 文档头（必备）

- 声明：AI Skill 上下文资产、约定路径、维护者。
<!-- arch:microservices -->
- 本文件描述的范围（如「XX 项目微服务后端」）。
<!-- arch:monolith -->
- 本文件描述的范围（如「XX 项目后端」）。
<!-- arch:end -->

### 3.2 产品全景（建议）

- 用户可见端（C 端小程序、B 端运营后台前端等）。
- **本系统职责**与**不做什么**（另仓前端、外部支付/鉴权等）。

### 3.3 服务清单与数据归属（必备）

| 子节 | 必备字段 |
|------|----------|
<!-- arch:microservices -->
| **本系统微服务** | 服务名、服务标识、仓库/路径、职责与独占表（数据归属）、端口、对外/对内契约路径 |
| **外部系统** | 系统名、集成方式、归属调用微服务 |
<!-- arch:monolith -->
| **本系统的制品与模块** | 名称、标识、路径、职责与独占表（数据归属）、端口（只有制品有）、对外契约路径 |
| **外部系统** | 系统名、集成方式、由哪个模块对接 |
<!-- arch:end -->

<!-- arch:microservices -->
**服务标识**与 `docs/api/{服务标识}/`、`docs/schema/{服务标识}/` 一致（如 `{project}-bff-app`、`{project}-{domain-a}`）。
<!-- arch:monolith -->
**标识**与 `docs/api/{制品标识}/`、`docs/schema/{模块标识}/` 一致（如制品 `{project}-app`、模块 `{project}-module-{domain-a}`）。
<!-- arch:end -->

### 3.4 架构与分层（必备）

**体现什么**

<!-- arch:microservices -->
- 微服务部署形态（API 网关 + 独立 BFF + 独立领域微服务，每服务独立启动与独立数据库）。
- `*-api`（远程契约）与 `*-impl`（独立服务实现）分工；严禁跨服务依赖 `*-impl` 或跨库 JOIN/外键。
- 跨服务通信矩阵（§3.6）：列出所有同步调用与异步消息的调用方、被调方与失败处理。
<!-- arch:monolith -->
- 部署形态（单体：一个制品，一个启动类，一套数据库；业务按模块划分）。
- 模块内分层（`api/`、`controller/`、`service/`、`dal/`）与依赖方向；模块之间只经对方 `api/` 进程内调用，严禁依赖对方内部类或跨模块 JOIN/外键。
- 模块调用关系（§3.6）：列出模块之间的调用、对外部系统的调用与异步消息，以及失败处理。
<!-- arch:end -->

### 3.5 两档技术选型占位（§5.4，必备）

把尚未定型或不同项目差异大的 13 项技术选型集中放在画像 `§5.4`，分为两档：
<!-- arch:microservices -->
- **第一档（开工前必选，P-1~P-4）**：仓库组织与发布模式、服务间同步调用协议、ORM（含主键与删除）、响应与跨服务错误码规则（同步写入 `§3.7`）。这 4 项决定第一张 Story 的详设与代码能否写对，存量项目基本都能从代码探测出来。
- **第二档（用到再定，P-5、P-6、E-1~E-7）**：内部接口防外泄与鉴权、公共库边界、服务注册配置、异步 MQ、跨服务数据一致性、异步消息结构约定、自动化契约测试、多实例定时任务防重、调用链追踪。
<!-- arch:monolith -->
- **第一档（开工前必选，P-1~P-4）**：仓库组织与发布模式、调用方式（模块间进程内；调外部系统的协议）、ORM（含主键与删除）、响应与下游错误码策略（同步写入 `§3.7`）。这 4 项决定第一张 Story 的详设与代码能否写对，存量项目基本都能从代码探测出来。
- **第二档（用到再定，P-5、P-6、E-1~E-7）**：入站鉴别与内部接口保护、共享代码边界、配置中心、异步 MQ、外部写一致性、异步消息结构约定、自动化契约测试、多实例定时任务防重、调用链追踪。
<!-- arch:end -->

接入时只确认第一档（存量项目由 `onboard.py` 扫码起草并标 `[待确认]`，新项目由预设填入，流程见 [ONBOARDING.md](../../../ONBOARDING.md)）；第二档保留 `[TBD]`，开发期命中时由 Skill 阻断拍板并回写画像。`[待确认]` 与 `[TBD]` 同等阻断。

### 3.6 技术栈基线（必备）

| 维度 | 示例 |
|------|------|
| 语言 | Java 21 |
<!-- arch:microservices -->
| 框架 | Spring Boot / Spring Cloud（每服务独立启动） |
| 数据库 | MySQL 8（每服务独立实例/库） |
<!-- arch:monolith -->
| 框架 | Spring Boot（一个制品一个启动类） |
| 数据库 | MySQL 8（一个制品一套库） |
<!-- arch:end -->
| ORM / 调用协议 / MQ / 注册中心 | 见画像 `§5.4` 选型结果 |
| 测试 | JUnit 5、Mockito、Testcontainers、WireMock |
<!-- arch:microservices -->
| 构建 | Maven（单仓库多服务或多仓按 P-1） |
<!-- arch:monolith -->
| 构建 | Maven（单仓多模块，或单模块工程） |
<!-- arch:end -->

### 3.7 URL 基线（Web/API 项目必备）

对外前缀（以画像 §六 为准）：

```text
<!-- arch:microservices -->
/api/v1/{project}/app/...      → {project}-bff-app
/api/v1/{project}/admin/...    → {project}-bff-admin
<!-- arch:monolith -->
/api/v1/{project}/app/...      → 各模块 controller/app/（同一个制品）
/api/v1/{project}/admin/...    → 各模块 controller/admin/（同一个制品）
<!-- arch:end -->
```

响应格式、成功判据与错误码号段以画像 `§3.7`（`§5.4 P-4`）为准。

---

## 4. OpenAPI / schema 路径规则

```text
读 system-landscape 服务清单
<!-- arch:microservices -->
  → OpenAPI: docs/api/{服务标识}/openapi.yaml
  → schema:  docs/schema/{服务标识}/schema.md
<!-- arch:monolith -->
  → OpenAPI: docs/api/{制品标识}/openapi.yaml
  → schema:  docs/schema/{模块标识}/schema.md
<!-- arch:end -->
```

<!-- arch:microservices -->
服务标识模式：`{project}-bff-app`、`{project}-bff-admin`、`{project}-{domain-a}`、`{project}-{domain-b}`。
<!-- arch:monolith -->
标识模式：制品 `{project}-app`；模块 `{project}-module-{domain-a}`、`{project}-module-{domain-b}`。
<!-- arch:end -->

---

## 5. 与其他文档的分工

| 文档 | 分工 |
|------|------|
| `domain-glossary.md` | 领域术语 |
| `system-landscape.md` | 模块边界、集成、技术栈、URL |
| Story / HLD / DD | 单次需求与 Epic 级设计 |
<!-- arch:microservices -->
| `docs/api/{服务标识}/openapi.yaml` | 机器可读 HTTP 契约（详设产出） |
<!-- arch:monolith -->
| `docs/api/{制品标识}/openapi.yaml` | 机器可读 HTTP 契约（详设产出） |
<!-- arch:end -->
| `openapi-conventions.md` | OpenAPI / Swagger / 自动化测试写法（HTTP Story **必守**） |

详设 Skill **只读**系统画像；发现与事实不符时，提示人更新画像后再设计。

---

## 6. 新建 / 迁移检查清单

- [ ] 已创建 `architecture/system-landscape.md`
<!-- arch:microservices -->
- [ ] 模块清单含 Maven 路径与服务标识
- [ ] **分层**节明确 BFF / api / impl 与 V1 调用方式
<!-- arch:monolith -->
- [ ] 模块清单含 Maven 路径与模块标识
- [ ] **分层**节明确 Controller / Service / 模块 `api/` 的分工与模块间调用方式
<!-- arch:end -->
- [ ] 外部系统与 MVP 优先级
- [ ] URL 前缀与至少一条完整 path 示例
- [ ] 从方法论包同步时：**不覆盖**目标仓库已有画像

---

## 7. 延伸阅读

| 文档 | 说明 |
|------|------|
| [readme.md](./readme.md) | 本仓库 AI Native 总览 |
| [AGENTS.md](../../../AGENTS.md) | AI 协作者入口 |
| [system-landscape.md](../../architecture/system-landscape.md) | 本仓库完整画像 |
