# 功能编码 Skill（feature-coding）核心思想

> **可执行正文**：`skills/feature-coding/SKILL.md`  
> **实现检查清单**：`skills/feature-coding/references/implementation-checklist.md`  
> **分层指引 / 测试质量**：`layer-guides.md`、`test-quality.md`  
> **格式规范**：`standards/coding.md`、`standards/unit-testing.md`、`standards/response-and-errors.md`

---

## 1. 一句话定位

**把 Story + 详设 + OpenAPI 在 Story 范围内用 TDD 落地为可运行 Java 代码，并以 `mvn test` 验收。**

<!-- arch:microservices -->
本 Skill 继承公司级 **九步流程**（加载 → 解析 → 查找契约 → 缺口 → 计划 → 分层实现 → 测试验收 → 独立代码审查 → 汇总），按 **Java 21 + Spring Boot / Spring Cloud 微服务架构**特化（仓库模式、调用协议、ORM、响应格式与内部鉴权读画像 §5.4）。
<!-- arch:monolith -->
本 Skill 继承公司级 **九步流程**（加载 → 解析 → 查找契约 → 缺口 → 计划 → 分层实现 → 测试验收 → 独立代码审查 → 汇总），按 **Java 21 + Spring Boot 单体架构**特化（模块划分、调用方式、ORM、响应格式读画像 §二 与 §5.4）。
<!-- arch:end -->

---

## 2. 核心思想（七条）

### 2.1 详设 §8 是编码权威

- 类名、包路径、AC→代码追溯以详设 **§8 代码骨架** 为准
<!-- arch:microservices -->
- OpenAPI 管 BFF HTTP 契约；`XxxApi` 管域边界
<!-- arch:monolith -->
- OpenAPI 管对外 HTTP 契约；`{Domain}Api` 管模块边界
<!-- arch:end -->
- 编码阶段**不发明**详设未列的公共 API

### 2.2 一体化 TDD

```text
红（失败测试）→ 绿（最小实现）→ 重构（小 diff）
```

- 阻断未解除前可先写红测，不得写实现
- 增量场景：已有绿测保留；AC 变更先改测再改实现

### 2.3 分层实现顺序（自下而上）

```text
<!-- arch:microservices -->
DO/持久化 + 本服务迁移脚本 → *-api（远程契约）→ Service → Facade/内部远程入口 → BFF Controller → 网关/服务配置（按需）
<!-- arch:monolith -->
DO/持久化 + 迁移脚本 → api/（其他模块要用时）→ Service → Facade（按需）→ Controller → 制品配置（按需）
<!-- arch:end -->
```

用户限定单层时只执行该层，但下层须已满足 AC。

### 2.4 测试落点

| 层 | 路径 | 工具 |
|----|------|------|
<!-- arch:microservices -->
| 领域 Service | 各服务 `*-impl/src/test/java/` | JUnit 5 + Mockito |
| 入口 HTTP / BFF | 各 BFF 或领域服务 `src/test/java/` | `@WebMvcTest` + MockMvc |
| 单服务集成 | 各微服务 `src/test/java/` | `@SpringBootTest` + 独立容器 DB + 下游模拟桩（归 `integration-test-design`） |
<!-- arch:monolith -->
| Service | 归属模块 `src/test/java/` | JUnit 5 + Mockito |
| 入口 HTTP / Controller | Controller 所在模块 `src/test/java/` | `@WebMvcTest` + MockMvc |
| 集成 | 制品 `src/test/java/` | `@SpringBootTest` + 容器 DB，只模拟外部系统（归 `integration-test-design`） |
<!-- arch:end -->

<!-- arch:microservices -->
对外 Controller 测试在 **BFF**，内部远程入口测试在对应领域微服务 `*-impl`。
<!-- arch:monolith -->
Controller 测试放 Controller 所在模块；Service 测试放归属模块。
<!-- arch:end -->

### 2.5 缺口三分法

| 类型 | 动作 |
|------|------|
| **阻断** | 错误码/字段/OpenAPI 冲突、权限不明 → 不写实现 |
| **整改** | URL 不合规 → 步骤 6 同步 Controller + OpenAPI + 详设 |
| **可补充** | `[AI推断]` 标注后实现 |

### 2.6 契约偏差

- 详设 vs OpenAPI **业务语义**冲突 → **以 OpenAPI 为准**，暂停并回溯 detail-design
- 仅 URL/路径 → 本 Skill 可同步整改
- AC 无法满足 → 列偏差，建议改 Story，不静默改需求

### 2.7 独立代码审查

- **触发**：`mvn test` 全绿后、commit / IT / 提测前；规则见 `rules/code-review.md`
- **档位**：L0 机械改动不派；L1 ≤3 文件；L2 一般；L3 核心链路/DDL/跨模块契约
- **闭环方式**：独立只读审查代理首轮批量并行读文件（每批 6–10 个文件），在对话 / 子代理消息内输出 findings 并由主会话转发给原实现代理定向修复，**严禁创建或落盘 `docs/reviews/` 下的任何审查报告文件**
- **放行**：按档位闭环（L1=P0/P1；L2=P0/P1 + 正确性/安全 P2；L3=P0–P2）后才允许 commit / 进入 IT（若触发 L3 R2 差量复审，与收尾全仓 `clean verify` 并行）

---

## 3. 标准流程（九步摘要）

```text
 1. 加载清单、Rule、画像、详设 §8/§9
 2. 解析 Story（AC、模块、执行模式）
 3. 查找详设、OpenAPI、schema
 4. 模块终判 + 缺口清单
 5. 增量计划（默认继续执行）
 6. 分层 TDD 实现
 7. Story 范围 mvn test
 8. 独立代码审查
 9. 对话输出实现汇总
```

---

## 4. Skill 与 Rule 分工

| 谁 | 管什么 |
|----|--------|
| **feature-coding Skill** | 九步流程、缺口、增量 TDD、授权边界 |
| **rules/code-review.md** | 代码审查触发、档位、P0–P3、批量读与对话闭环 |
<!-- arch:microservices -->
| **standards/coding.md** | 双 BFF、api/impl、依赖方向、URL 前缀 |
<!-- arch:monolith -->
| **standards/coding.md** | 模块内分层、依赖方向、URL 前缀 |
<!-- arch:end -->
| **standards/unit-testing.md** | JUnit 5、测试分层、断言约定 |
| **standards/response-and-errors.md** | `Result`、`BizException`、错误码号段 |
| **standards/persistence.md** | Mapper/XML、MyBatis Plus 范围 |
| **implementation-checklist.md** | 每层可勾选自检项 |

冲突时：**规范听 Rule，流程听 Skill**。

---

## 5. 边界：本 Skill 不做

- Epic → Story（story-splitting）
- 详设/OpenAPI 从零编写（detail-design）
- 无变更记录时修改 Story AC
- 改 Rule、`_golden/`、非当前 Story 的业务契约

---

## 6. 与上下游衔接

```text
detail-design ──► feature-coding ──► mvn test 绿
  详设§8/OpenAPI      TDD 实现         实现汇总
```

| 上游 | 消费 |
|------|------|
| Story | AC/BR、变更记录、服务/模块 |
| 详设 | §4 领域模型、§5 API、§6 持久化、§8 骨架、§9 测试策略 |
<!-- arch:microservices -->
| OpenAPI | BFF path、请求/响应、错误 examples |
<!-- arch:monolith -->
| OpenAPI | Controller path、请求/响应、错误 examples |
<!-- arch:end -->

---

## 7. 需求变更

1. **Story**：更新 AC + §7 变更记录（story-splitting 或人工）
2. **detail-design**：增量详设 + OpenAPI
3. **feature-coding**：读变更记录 → 删/改废弃测试 → 红绿 → mvn test

Story 未更新但要求改实现 → **拒绝**。

---

## 8. 与公司级 Python Demo 的差异

| 维度 | 公司级 Demo | 本仓库 |
|------|-------------|--------|
<!-- arch:microservices -->
| 代码根 | `app/modules/` | `*-api`/`*-impl`、BFF |
<!-- arch:monolith -->
| 代码根 | `app/modules/` | 制品 + 业务模块 |
<!-- arch:end -->
| 测试 | `pytest tests/unit/` | `mvn test` + `src/test/java` |
| Epic 编号 | Story 所在目录名（`docs/requirements/E{nn}/`）| Epic 卡表头「编号」 |
| 测试样板 | `tests/_golden/` | Golden DD §9 + 同模块 `*Test.java` |
| URL | `/{product}/api/v1/{module}/` | `/api/v1/{project}/app/`、`/api/v1/{project}/admin/` |
| 单元测试质量 Rule | `unit-test-quality.md` | [test-quality.md](../../skills/feature-coding/references/test-quality.md) |
| 分层 Rule | `api-layer` 等 | [layer-guides.md](../../skills/feature-coding/references/layer-guides.md) |
| 架构 Rule | `architecture.md` | `standards/coding.md` |
| 其它 Skill | `test-quality-audit` / `bugfix` | `test-quality-audit` 未落地；`bugfix` 已落地（旁路） |

---

## 9. 延伸阅读

| 文档 | 说明 |
|------|------|
| [implementation-checklist.md](../../skills/feature-coding/references/implementation-checklist.md) | 分层自检清单 |
<!-- arch:microservices -->
| [layer-guides.md](../../skills/feature-coding/references/layer-guides.md) | Mapper/Service/BFF/Client 编码 |
| [guard-domain-boundary-guide.md](../../skills/detail-design/references/guard-domain-boundary-guide.md) | BFF guard vs 域规则；§8 重复时阻断 |
<!-- arch:monolith -->
| [layer-guides.md](../../skills/feature-coding/references/layer-guides.md) | Mapper/Service/Controller/Client 编码 |
| [guard-domain-boundary-guide.md](../../skills/detail-design/references/guard-domain-boundary-guide.md) | Controller guard vs 域规则；§8 重复时阻断 |
<!-- arch:end -->
| [test-quality.md](../../skills/feature-coding/references/test-quality.md) | 单元测试质量 |
| [README.md](../../skills/feature-coding/README.md) | 配套与公司级映射 |
| [detail-design.md](./detail-design.md) | 上游详设思想 |
| [memory-safe-io-guide.md](../../reference/memory-safe-io-guide.md) | 上传/导出流式 IO（命中时） |
| [story-splitting.md](./story-splitting.md) | 上游 Story 思想 |
| [AGENTS.md](../../../AGENTS.md) | 系统画像入口 |
