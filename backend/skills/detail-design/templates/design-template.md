# 详设：DD-STORY-{Epic编号}-{序号}-{slug}

> **精简目标**：DD 精简目标 300–450 行，聚焦契约/签名/ADR/增量 DDL 与 OpenAPI，不贴大段样板方法体。

| 字段 | 值 |
|------|-----|
| Story | [STORY-{Epic编号}-{序号}-{slug}](../../requirements/{Epic编号}/STORY-{Epic编号}-{序号}-{slug}.md) |
| Epic | `E{nn}` |
<!-- arch:microservices -->
| 服务标识 | `{project}-{domain-a}` / `{project}-{domain-b}` / `{project}-bff-app` / `{project}-bff-admin`（见 system-landscape §二） |
<!-- arch:monolith -->
| 模块标识 | `{project}-module-{domain-a}` / `{project}-module-{domain-b}`（见 system-landscape §二） |
<!-- arch:end -->
| 状态 | 草稿 / 评审中 / 已确认 |
| 复杂度 | 简单 / 中等 / 高复杂 |
| 卡类型 | 业务 / 装配·基础设施 / 集成（决定哪些章节可省，见 detail-design SKILL「卡类型裁剪」） |
| 风险 | 沿用需求卡表头；详设中发现命中高风险条件时升级并说明 |

## 1. 概述

### 1.1 目标与范围

- **目标**：
- **非目标**：

### 1.2 架构上下文

<!-- arch:microservices -->
- **服务/模块**：`{project}-gateway` / `{project}-bff-app` / `{project}-bff-admin` / `{domain-a}-api` + `{domain-a}-impl` / `{project}-{domain-b}` / `{project}-adapter` / `{project}-common`
- **集成与协议**：服务间同步调用按画像 §5.4 P-2 与 §3.6；异步/一致性按 E-2/E-3；外部系统见画像 §四
- **分层**：网关 → BFF（对外 Controller）→ `*-api`（远程契约 + `{Entity}DTO`）→ `*-impl`（内部远程入口 → `{Entity}Facade` → `{Entity}QueryService`/`{Entity}CommandService` → infrastructure + 独立库）
<!-- arch:monolith -->
- **制品/模块**：`{project}-app`（制品）/ `{project}-module-{domain-a}` / `{project}-module-{domain-b}` / 适配模块 / 共享模块
- **集成与协议**：模块间进程内调用（见画像 §3.6）；外部系统按画像 §5.4 P-2「跨系统」与 §四；异步/一致性按 E-2/E-3
- **分层**：Controller（对外）→ `{Entity}Facade`（跨模块编排，按需）→ `{Entity}QueryService`/`{Entity}CommandService` → `dal/`；其他模块只经本模块 `api/` 的 `{Domain}Api` 进来
<!-- arch:end -->
- **校验职责落点**（Story §2.3）：见 [guard-domain-boundary-guide.md](../../../AI-Native/backend/skills/detail-design/references/guard-domain-boundary-guide.md)

| Story §2.3 | 守卫 / 领域 | §8 落点 |
|------------|-------------|---------|
| | | |

### 1.3 轻量 ADR（若有）

| 决策 | 选项 | 结论 | 原因 |
|------|------|------|------|
| 事务与一致性边界 | | | |

**还不是「已运行」的基座事实**（承载本卡设计决定的；只允许两种例外，见 [base-integration.md](../../../AI-Native/backend/standards/base-integration.md)「验证方式」。引用「推论」行等同于引用「读源码」行，也要列在这里；「已运行」行里标「（推论）」的子句，本卡依赖它的也列在这里。「留到部署」的行由 QA 验收用例转成部署后的验收项。没有写「无」）

| 事实编号 | 例外 | 原因 | 编码第一步的试验，或测试替身与部署后的验证步骤 |
|----------|------|------|------------------------------------------------|
| BF-xx | 留到编码 / 留到部署 | | |

### 1.4 不变量与约束（INV）

> 本卡设计里声明的、系统必须一直守住的规则（唯一性、状态前置条件、金额或数量上下限、事务内禁止的动作、跨表一致性等），**全部编号集中列在这里**，正文其他地方只引用编号。每条都要在 §8.2 写守护点，在测试规格里至少有一条负向用例（喂非法输入或制造违规状态，断言被拒绝）。确实不需要负向用例的（如已由数据库唯一约束保证且有迁移测试覆盖），「负向用例」一栏写「不适用：原因」。没有不变量写「无」。
>
> 「守护点」一栏用前缀写明守护点在哪一层：`本项目：类#方法`、`基座：BF-xx`、`库：约束名`。它决定负向用例写在哪一层、要不要做反证：守护点在本项目的，测试规格 §2.1 反证表里要有一行。负向用例必须写进测试规格 §2 表，「AC」一栏带上 INV 编号、「成败」写「失败」，`workflow_checks.py inv` 按这一行核对，写在说明文字或变更记录里不算。

| 编号 | 不变量 / 约束 | 来源（BR / ADR / 基座事实） | 守护点（本项目：类#方法 / 基座：BF-xx / 库：约束名） | 负向用例 |
|------|---------------|-----------------------------|------------------------------------------------------|----------|
| INV-01 | | | 本项目：`类#方法` | `测试类#方法` / 不适用：原因 |

---

## 2. 详设补充的异常与边界

> **不复述需求卡**：AC、BR 原文只引用编号。这里只列需求卡没写清、到详设才定下来的异常与边界；没有就写「无补充」。

| AC/BR | 资源/动作 | 详设补充的异常与边界 |
|-------|-----------|------------|
| AC-01 | | |
| BR-01 | | |

---

## 3. AC → 契约映射（总表）

| AC | 契约类型 | 落点摘要 | 备注 |
|----|----------|----------|------|
| AC-01 | 领域模型 / OpenAPI / 类骨架 / N/A | | |

---

## 4. 领域模型设计

### 4.1 核心概念与术语

| 概念 | 类型 | 定义 | 词表对齐 |
|------|------|------|----------|
| | | | |

> 词表未收录的新业务概念标 `待回写词表（源于 STORY-xxx BR-xx）` 或 `暂缓入表（待上游回写）`；纯技术内部态标 `技术内部态（不入词表）`，供独立审查核对。

### 4.2 实体关系 / 类图（若适用）

> §4.1 有多个概念时，用类图标明聚合根、实体与**查询视图**（查询视图无独立状态机）。

```mermaid
classDiagram
```

### 4.3 {业务对象}有哪些状态（{Entity}）（若适用）

> **§4.3 标题（必读）**  
> - **主标题用白话问句或陈述**，让读者一眼知道「谁的状态」；英文类名放括号内。  
> - **技术信息**（聚合根/实体、枚举名、表字段、查询视图类名）写在标题下 **「> 技术：…」** 引导句，不堆进主标题。  
> - **禁止**无主体的「状态与生命周期」；**禁止**把 `Story BR-xx`、「查询视图」「查询过滤」等术语作主标题。  
> - 本 Story **只读**状态时，标题加「（本 Story 只读）」；负责迁移时在 §4.3.1 表内写进入/退出条件。  
> - §4.1 有**查询视图**时，全量状态写 **§4.3.1**，「算不算某业务子集」写 **§4.3.2**（见下方范例）。

<!-- arch:microservices -->
> **技术**：{聚合根/实体}；主权服务 `{service}`；状态枚举 `{Entity}Status`；持久化 `{table_name}.{status}`（若已知；新业务状态机加注 `待回写词表` 或 `暂缓入表`，纯技术态加注 `技术内部态`）。
<!-- arch:monolith -->
> **技术**：{聚合根/实体}；主权模块 `{module}`；状态枚举 `{Entity}Status`；持久化 `{table_name}.{status}`（若已知；新业务状态机加注 `待回写词表` 或 `暂缓入表`，纯技术态加注 `技术内部态`）。
<!-- arch:end -->

#### 4.3.1 {业务对象}全量状态

| 状态（枚举） | 中文 label | 进入条件 | 退出条件 | 关联 AC/BR |
|--------------|------------|----------|----------|------------|
| | | | | |

> 只读 Story 可省略「进入/退出条件」，改列「本 Story 是否迁移」。

#### 4.3.2 哪些{业务对象}算「{业务说法}」（若适用）

> **技术**：查询视图 `{ViewName}` / 读模型；筛选规则对齐 Story **BR-xx**（编号写此处，不写进主标题）。

| {业务对象}状态 | 计入「{业务说法}」 | 说明 | 关联 AC/BR |
|----------------|-------------------|------|------------|
| | | | |

**标题范例**

| 推荐（主标题） | 不推荐 |
|----------------|--------|
| `### 4.3 {主实体}有哪些状态（{Entity}）（本 Story 只读）` | `### 4.3 状态与生命周期` |
| `#### 4.3.2 哪些{主实体}算「{业务子集A}」` | `#### 4.3.2 {业务子集A}查询过滤（查询视图 · Story BR-01）` |
| `### 4.3 {子资源}有哪些状态（{ResourceEntity}）（本 Story 只读）` | `### 4.3 状态与生命周期（本 Story 只读）` |
| `#### 4.3.2 哪些{子资源}算「{业务子集B}」` | `#### 4.3.2 {业务子集B}筛选规则（查询视图）` |

### 4.4 AC → 领域对象映射

> **§4 概念 ≠ 必有 Java 领域类**；须填 **代码落点（§8）** 与 **领域厚度**（薄/中/厚）。规则见 [domain-model-guide.md](../../../AI-Native/backend/skills/detail-design/references/domain-model-guide.md)「务实领域模型」。

| AC | 领域概念 | 代码落点（§8） | 领域厚度 | 职责 / 不变量 |
|----|----------|----------------|----------|---------------|
| AC-01 | {业务对象}（文档） | `{Entity}DO` / 可选 `domain.model.{Entity}` | 薄 | |

---

## 5. 接口设计（若 Story 含 HTTP）

### 5.1 AC → API 映射表

| AC | Method | Path | 说明 |
|----|--------|------|------|
| | | | |

### 5.2 OpenAPI 增量摘要

<!-- arch:microservices -->
- 文件：`docs/api/{服务标识}/openapi.yaml`
<!-- arch:monolith -->
- 文件：`docs/api/{制品标识}/openapi.yaml`
<!-- arch:end -->
- **变更摘要**：（须用户确认后合并）
- **约定**：[openapi-conventions.md](../../../AI-Native/backend/skills/detail-design/references/openapi-conventions.md)

### 5.3 错误码（若适用）

| 场景 | HTTP | 业务码 | 用户可见 message | OpenAPI example 名 |
|------|------|--------|------------------|-------------------|
| | | | | `ErrorXxx` |

### 5.4 OpenAPI 自动化测试自检

- [ ] `servers` 含本地与相对路径
- [ ] `securitySchemes` + 需鉴权 operation 已标注
- [ ] 每 operation 有成功 + 失败 `examples`
- [ ] Story 失败类 AC ↔ `components/examples` 可追溯
- [ ] §9 测试策略注明 MockMvc / Newman / springdoc 计划

---

## 6. 持久化与数据模型（若适用）

### 6.1 schema 变更摘要

<!-- arch:microservices -->
- 文件：`docs/schema/{服务标识}/schema.md`
<!-- arch:monolith -->
- 文件：`docs/schema/{模块标识}/schema.md`
<!-- arch:end -->
- 表 / 索引：
- **DDL**：每张表须 `CREATE TABLE`（新表）或 `ALTER TABLE`（增量）；见 [schema-conventions.md](../../../AI-Native/backend/skills/detail-design/references/schema-conventions.md)

### 6.2 数据访问（按画像 §5.4 P-3 ORM 选型填写）

<!-- arch:microservices -->
> **选型说明**：下方表格以画像 §5.4 **P-3** 选定 **MyBatis** 为例，主键与删除执行画像 §5.4 P-3 的结论（未定则阻断）。若选用 JPA / jOOQ 等其他 ORM，按替换后的持久化 Rule 填写 Repository/Query。无论何种 ORM，严禁跨服务 SQL JOIN 与外键。
<!-- arch:monolith -->
> **选型说明**：下方表格以画像 §5.4 **P-3** 选定 **MyBatis** 为例，主键与删除执行画像 §5.4 P-3 的结论（未定则阻断）。若选用 JPA / jOOQ 等其他 ORM，按 `standards/persistence.md` 被项目规范接管后的内容填写 Repository/Query。无论何种 ORM，严禁跨模块 SQL JOIN 与外键。
<!-- arch:end -->

| 场景 | 落点（MyBatis 示例） | 说明 |
|------|------|------|
| 新建写入 | `{Entity}CommandService` 按画像 §5.4 P-3 主键分支写入 | 应用侧分支：注入 `{IdGenerator}`，`INSERT` 前 `do.setId(...)`。自增分支：不 `setId` |
| 主键查询 | `{Entity}Mapper` 继承 `BaseMapper<{Entity}DO>` | 允许 `selectById` 等；软删支若要排除已删行，在本表或 XML 写明 |
| 业务删除 | `{Entity}Mapper` XML | 软删支：`UPDATE ... SET deleted=1, deleted_at=NOW()`。状态作废支：按状态列条件 `UPDATE`。两支都**禁止**把 `deleteById` 当作业务删除 |
<!-- arch:microservices -->
| 条件查询、分页、批量更新 | `resources/mapper/**/*.xml` | Mapper 接口只声明方法签名，SQL **仅** 写 XML。软删支默认 `AND deleted = 0`；状态作废支不追加该条件（严禁跨服务表 JOIN） |
<!-- arch:monolith -->
| 条件查询、分页、批量更新 | `resources/mapper/**/*.xml` | Mapper 接口只声明方法签名，SQL **仅** 写 XML。软删支默认 `AND deleted = 0`；状态作废支不追加该条件（严禁跨模块表 JOIN） |
<!-- arch:end -->
| 禁止 | `@Select` 等注解 SQL、`QueryWrapper` 条件查询 | 见 `standards/persistence.md`（MyBatis 条件规则） |

**标准列 / 主键**：见 [schema-conventions.md](../../../AI-Native/backend/skills/detail-design/references/schema-conventions.md) §1.2。

**§8 追溯**：每条涉及持久化的 AC 须列出持久化方法（选用 MyBatis 时含 XML `id`）与写路径主键策略。

---

## 7. 时序图（按条件必填）

<!-- arch:microservices -->
> 跨服务调用或有 MQ 时必填。
<!-- arch:monolith -->
> 跨模块调用、调外部系统或有 MQ 时必填。
<!-- arch:end -->

```mermaid
sequenceDiagram
    participant Client
<!-- arch:microservices -->
    participant BFF as {project}-bff-app|admin
    participant DomainA as {domain-a}-impl
    participant DomainB as {domain-b}-impl
<!-- arch:monolith -->
    participant Controller as {Entity}Controller
    participant ModuleA as {domain-a} 模块
    participant ModuleB as {domain-b} 模块（经 {DomainB}Api）
<!-- arch:end -->
```

---

## 8. 代码骨架（feature-coding 权威来源）

> 推导规则见 [code-skeleton-guide.md](../../../AI-Native/backend/skills/detail-design/references/code-skeleton-guide.md)。只写类名、公开方法签名、修改清单；不写方法体、不写测试类名。

### 8.1 依赖方向

```text
<!-- arch:microservices -->
{project}-bff-app / {project}-bff-admin  →  *-api
*-impl                                   →  *-api、{project}-common
<!-- arch:monolith -->
{project}-app（制品）      →  全部业务模块（只做装配）
业务模块 controller/      →  本模块 service/
业务模块 service/         →  本模块 dal/、其他模块的 api/、共享模块
<!-- arch:end -->
```

### 8.2 AC → 代码追溯表

| AC / INV | 模块路径 | 类/方法 | 操作 | 守护点（INV 行填：在哪儿拦） | 负向用例编号（INV 行填） |
|----|----------|---------|------|------|------|
| AC-01 | | | 新建 | | |
| INV-01 | | | | | |

### 8.3 新建

| 文件 | 类/方法签名 | 职责 |
|------|-------------|------|
| | | |

### 8.4 增量修改清单

| 文件 | 修改点 |
|------|--------|
| | |

---

## 9. 测试策略

| 测试层 | 测试类 / 关注点 | 覆盖 AC | Mock 边界 | 备注 |
|--------|----------------|---------|-----------|------|
<!-- arch:microservices -->
| 单元 | `{Entity}ServiceTest` | AC-01, AC-02 | 持久化层 / 下游远程客户端 / 外部 Client | 无 DB |
| 入口 API | `{Entity}ControllerTest`（`@WebMvcTest`） | AC-01 | 下游远程客户端或 Service | 按画像 §3.7 断言响应与 AC 文案 |
| 持久化（按需） | `{Entity}MapperTest` / `{Entity}RepositoryTest` | AC-03 | 无 | 按画像 P-3 ORM + 本服务 Testcontainers MySQL |
| 单服务集成 | `{Entity}IT` | AC-04 | **进程外下游微服务（按 P-2 用 WireMock/Stub）** + 外部系统（第三方接口/认证服务等） | 随卡由 `feature-coding` 写；本服务真实 DB |
| 跨服务主链路 | 部署后黑盒用例（按需） | AC-01~04 | 仅外部环境沙箱 | 归 `api-blackbox-test`（及可选 E-5 契约测试） |
<!-- arch:monolith -->
| 单元 | `{Entity}ServiceTest` | AC-01, AC-02 | 持久化层 / 其他模块的 `api/` 接口 / 外部 Client | 无 DB |
| 入口 API | `{Entity}ControllerTest`（`@WebMvcTest`） | AC-01 | 本模块 Service | 按画像 §3.7 断言响应与 AC 文案 |
| 持久化（按需） | `{Entity}MapperTest` / `{Entity}RepositoryTest` | AC-03 | 无 | 按画像 P-3 ORM + Testcontainers MySQL |
| 集成 | `{Entity}IT` | AC-04 | **只模拟外部系统**（第三方接口/认证服务等）；同制品内其他模块走真实实现 | 随卡由 `feature-coding` 写；放制品 `src/test/java`，真实 DB |
| 部署后主链路 | 部署后黑盒用例（按需） | AC-01~04 | 仅外部环境沙箱 | 归 `api-blackbox-test` |
<!-- arch:end -->

> 填写规则：
> - 只到**测试类/关注点**粒度，**不写测试方法名**；方法级展开由 `test-spec-alignment` 的 TS 负责。
> - 每条 AC 至少出现一次；不测的 AC 填 `N/A（原因，如前端-only）`，不能留空。
> - 一条 AC 跨多层时拆多行；一个测试类覆盖多条 AC 时全部列出。
> - 标题固定为 `## 9. 测试策略`，不要用 `## §9`、`## 九、` 等变体。

---

## 10. 风险、开放问题与推断项

| 类型 | 内容 |
|------|------|
| 风险 | |
| 开放问题 | |
| [AI推断] | |

### 10.1 回写候选（本卡发现、要改别的工件的地方）

> 本卡不改、但别的工件（其他卡、概设、画像、词表）要跟着改的，**一律写在这张表里**，不在正文或别的表里用自由文字写「回写候选」「另案修订」。编号 `WB-{Epic编号}-{本卡序号}-{nn}`。目标工件改完后，在它的**变更记录**一节里写上这个编号，`workflow_checks.py writebacks` 就会判为已关（写在正文或别的表里不算）。表里不设「状态」列，关没关以脚本结果为准（加了「状态」列脚本也不读）。**延后规则**：目标卡还没展开、是草稿未开工，或本详设自己还在草稿 / 评审中时，`workflow_checks.py all` 和 `writebacks --epic` 对这条只提示「延后」，不算失败；目标卡开工时用 `writebacks --target STORY-xxx` 严格查，那时没关的报失败。还要等某个决定的，在「依据」一栏写「待决：D-xx」（台账「要你定的」里的编号）。目标是已完成的卡时，走 [change-intake](../../../AI-Native/backend/rules/change-intake.md) 或 bugfix，不直接改。「目标卡」写卡号（发往概设、画像、词表、JSD 的写「—」），「目标工件」只写 需求卡 / 详设 / 测试规格 / 概设 / 画像 / 词表 / JSD，别的文档写反引号路径；**运行台账不是回写目标**：要用户定的、AI 自己定的事直接记台账，不进这张表（脚本会把目标写成台账、或找不到目标文件的条目报成「永远关不掉」）。没有写「无」。

| 编号 | 目标卡 | 目标工件 | 要改什么 | 依据 |
|------|--------|----------|----------|------|
| WB-{Epic编号}-{序号}-01 | STORY-{Epic编号}-{序号} / — | 需求卡 / 详设 / 测试规格 / 概设 / 画像 / 词表 / JSD / `路径` | | ADR / BF / 审查意见 / 待决：D-xx |

---

## 11. 变更记录

| 日期 | 变更 | 作者 |
|------|------|------|
| | | |
