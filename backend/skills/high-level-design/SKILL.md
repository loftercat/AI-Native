---
name: high-level-design
description: >-
  从 Epic/PRD 产出概要设计（HLD）：模块/服务边界、集成矩阵、粗 API、关键 ADR、建议 Story 列表。
  Epic 已明确后、story-splitting 之前使用。不写 Story AC、不写全字段 OpenAPI、不改 Java 业务代码。
---

# 概设（high-level-design）

## 1. 定位

**把 Epic / PRD 转成可评审、可拆 Story 的概要设计（HLD）**，汇总为 `HLD-EPIC-{Epic编号}-{slug}.md`（编号取自输入 Epic 卡表头「编号」）。

本 Skill 是流水线**上游**；下游 `story-splitting`。  
<!-- arch:microservices -->
**本仓库**：**微服务架构**（API 网关 + 独立 BFF + 独立领域微服务，每服务独立启动与独立数据库），服务边界、通信矩阵与两档技术选型以 [system-landscape.md](../../architecture/system-landscape.md)（§二、§3.6、§5.4）为准；边界细则见 [architecture-boundary.md](../../standards/architecture-boundary.md)，项目依赖基座时先读 [base-integration.md](../../standards/base-integration.md)。
<!-- arch:monolith -->
**本仓库**：**单体架构**（一个制品，业务按模块划分，模块间进程内调用），模块边界、调用矩阵与两档技术选型以 [system-landscape.md](../../architecture/system-landscape.md)（§二、§3.6、§5.4）为准；边界细则见 [architecture-boundary.md](../../standards/architecture-boundary.md)，项目依赖基座时先读 [base-integration.md](../../standards/base-integration.md)。
<!-- arch:end -->

---

## 2. 何时触发

- 新 Epic / 能力域立项，拆 Story 之前
<!-- arch:microservices -->
- 跨模块改造（`{project}-{domain-a}` ↔ `{project}-{domain-b}` ↔ `{project}-adapter` ↔ 双 BFF）
<!-- arch:monolith -->
- 跨模块改造（`{module-a}` ↔ `{module-b}` ↔ 适配模块）
<!-- arch:end -->
- 用户要求产出/更新 `docs/design/hld/`

**不触发**：拆 Story、单 Story 详设、写 Java 实现。

---

## 3. Skill 与 Rule 分工

| 谁 | 管什么 |
|----|--------|
| **本 Skill** | 十步流程、Epic→HLD、粗契约、建议 Story 列表 |
| **rules/card-naming-conventions.md** | Epic / HLD 命名与路径 |
| **system-landscape.md** | 模块清单、集成、URL（概设只在两种情况回写：缺节时问到的答案、定稿后的模块边界与调用矩阵，按 [rules/system-landscape-change.md](../../rules/system-landscape-change.md)） |

---

## 4. 前置加载（按序）

| # | 资产 | 路径 | 缺失时 |
|---|------|------|--------|
<!-- arch:microservices -->
| 1 | Epic/PRD | `docs/requirements/epics/EPIC-E{nn}-*.md` | **阻断**。Epic 卡缺失需本 Skill 从 PRD 起草时，先读取画像 `§5.4 P-1` 发布模式（若为多服务混仓但尚未写明 `发布模式`，仅首次暂停问用户选定 `unified / per-service / milestone-only` 并回写画像 `P-1`，已定则不再重复问），再按 [epic-input-template.md](templates/epic-input-template.md) 填表头（编号 = 现有最大编号 + 1、交付状态、前置 Epic、目标版本及 `per-service` 的 `发布服务版本`）；落盘后同步运行 `python AI-Native/backend/scripts/epic_registry.py --write`（**仅 `unified` 模式**按需推进根 Maven `${revision}`；**多服务混仓严禁改根/共享父 `pom.xml` 或 BOM 版本**）并提醒前置 Epic 打齐对应 tag。Epic 来源：PRD 提炼，或 JSD 先行时由 journey-scenario-design 起草；旅程仅轻量文字时建议先跑 JSD 展开 |
<!-- arch:monolith -->
| 1 | Epic/PRD | `docs/requirements/epics/EPIC-E{nn}-*.md` | **阻断**。Epic 卡缺失需本 Skill 从 PRD 起草时，先读取画像 `§5.4 P-1` 发布模式（未写明 `发布模式` 时，仅首次暂停问用户并回写画像 `P-1`，单体一般为 `unified`，已定则不再重复问），再按 [epic-input-template.md](templates/epic-input-template.md) 填表头（编号 = 现有最大编号 + 1、交付状态、前置 Epic、目标版本）；落盘后同步运行 `python AI-Native/backend/scripts/epic_registry.py --write`（**仅 `unified` 模式**按需推进根 Maven `${revision}`）并提醒前置 Epic 打齐对应 tag。Epic 来源：PRD 提炼，或 JSD 先行时由 journey-scenario-design 起草；旅程仅轻量文字时建议先跑 JSD 展开 |
<!-- arch:end -->
| 1b | JSD（建议） | `docs/requirements/epics/JSD-EPIC-*.md`（旅程+场景） | 降级；有则 HLD §5 关键流程与 §10 建议 Story **引用其旅程编号 J*／场景编号**，勿重复展开 |
| 2 | HLD 模板 | `templates/hld-template.md` | **阻断** |
| 3 | 边界指引 | `references/hld-dd-boundary-guide.md` | **阻断** |
| 4 | 系统画像 | `architecture/system-landscape.md` | **按节判断，不整体阻断**：① 接入确认过的选型（`§5.4` P-1~P-4、`§3.7`「选型结论」三行）仍带 `[TBD]` / `[待确认]` → **阻断**，说明接入还没确认完，提示先完成 [ONBOARDING](../../../ONBOARDING.md)。接入时按设计留空的不算：`§二` 模块的「职责」、`§3.7` 公共库锚点与错误码号段、新项目整张 `§二` 模块表；② `§二` 模块职责为 `[TBD]` → 只就本 Epic 涉及的模块一次问清职责与独占表；新项目 `§二` 还是模板占位 → 由本 HLD 提出模块划分，定稿后回写 `§二`；③ 本 Skill 用到的其余小节（`§一` 系统边界、`§3.6` 通信矩阵、`§四` 外部系统、`§六` URL 前缀）仍是模板占位 → **只就缺的那一节暂停提问**（一次问全，确无内容可答「无」），把答案回写画像后继续，不要求把整份画像填完。存量项目的模块边界直接读画像 §二，不另起炉灶 |
| 4b | 基座事实表与基座接入冒烟 | `standards/base-integration.md`「基座事实表」「基座接入冒烟」两节 | 基座接入规范状态「适用」、或画像 §四 登记了关键外部依赖时：**本项目首个 Epic 的概设定稿前先做基座接入冒烟**（范围见该节），结果写回事实表；基座接入冒烟没做完时 HLD 可以起草，但不得标「已确认」。基座相关结论先写进事实表，HLD 里只引用编号（如 `BF-03`），不另写取证表。状态「不适用」且没有关键外部依赖：跳过 |
| 5 | 领域词表 | `glossary/domain-glossary.md` | 降级 |
| 6 | Golden HLD | `docs/design/_golden/HLD-EPIC-*.md` | 降级；范本是微服务示例，单体或依赖基座的项目只参考章节结构和写法粒度，模块划分以本项目画像为准 |
| 7 | 存量 HLD | `docs/design/hld/` | 增量；同名不覆盖 |
| 8 | AGENTS.md | 做什么 / 不做什么 | 必须读 |

---

<!-- arch:microservices -->
## 5. 本仓库微服务语境（写 HLD 时必对齐）

> 下表为标准微服务拓扑抽象模板，实际服务清单与职责以 [system-landscape.md](../../architecture/system-landscape.md) §二 为准。

| 服务 / 外部系统 | 概设中如何描述 |
|------|----------------|
| `{project}-gateway`（可选） | 统一入口路由、剥离外部伪造请求头、拦截内部路径 |
| `{project}-bff-app` | C 端独立 BFF；`/api/v1/{project}/app/...`（无业务库） |
| `{project}-bff-admin` | B 端独立 BFF；`/api/v1/{project}/admin/...`；Token 来自 `{外部认证服务}` |
| `{project}-{domain-a}` | 核心领域微服务 A：承载 `{Entity}` 生命周期、`{StateA}`→`{StateB}` 状态机与编排（独占业务库） |
| `{project}-{domain-b}` | 核心领域微服务 B：承载 `{Resource}` 可用性、占用/释放等核心能力（独占业务库） |
| `{project}-adapter` | 南向适配微服务：对接 `{南向第三方系统}`，隔离外部协议差异 |
| 外部：`{外部系统A}` | 领域服务编排调用，本仓库不实现其内部逻辑 |
| 外部：`{外部认证服务}` | 仅 `{project}-bff-admin` / 网关校验 |
| 外部：独立前端仓（C 端 / B 端） | 另仓维护，不在本仓库 |

**架构约束（读画像 §二 与 §5.4）**：
- **数据归属唯一**：每张表只能归属一个微服务写入，禁止跨服务连表 JOIN、跨服务外键与跨域本地 `@Transactional`。
- **服务间同步调用**：按画像 §5.4 **P-2** 选定的远程协议（如 OpenFeign / Dubbo / gRPC）描述集成矩阵，不假设进程内直调。
- **未定选型阻断**：当本 Epic 涉及**服务注册发现（E-1）**、**异步消息队列（E-2）**或**单操作跨 ≥2 个微服务写库（E-3 跨服务一致性）**，而画像 §5.4 对应项仍为 `[TBD]` 时，**严禁 AI 自行猜测选型**——必须在步骤 4 缺口评估中**阻断**并请用户拍板回写画像后再定稿 HLD。
- **其他中间件**：本 Epic 要用缓存、搜索、对象存储等 §5.4 没有的技术时，先查画像 §3.10 登记表；未登记或「约束」为 `[TBD]` → 在步骤 4 缺口评估中**阻断**问人，回写 §3.10 后再定稿 HLD。
- **回写画像**：HLD 定稿后，新增或调整的服务边界与跨服务通信矩阵须同步回写画像 §二 / §3.6（参见 [rules/system-landscape-change.md](../../rules/system-landscape-change.md)）。

<!-- arch:monolith -->
## 5. 本仓库单体语境（写 HLD 时必对齐）

> 下表为单体拓扑的抽象模板，实际制品、模块清单与职责以 [system-landscape.md](../../architecture/system-landscape.md) §二 为准。

| 模块 / 外部系统 | 概设中如何描述 |
|------|----------------|
| 制品（启动模块） | 唯一可部署单元；只做装配，不承载业务 |
| `{module-a}` | 业务模块 A：承载 `{Entity}` 生命周期、`{StateA}`→`{StateB}` 状态机与编排（独占 `{table_a*}` 表）；对外 HTTP 在本模块 `controller/` |
| `{module-b}` | 业务模块 B：承载 `{Resource}` 可用性、占用/释放等核心能力（独占 `{table_b*}` 表） |
| 适配模块（如有） | 对接 `{南向第三方系统}`，隔离外部协议差异 |
| 基座 / 公共库（如有） | 已提供的通用能力直接用，概设里只写「用基座的什么能力」，不重新设计 |
| 外部：`{外部系统A}` | 由业务模块经适配模块调用，本仓库不实现其内部逻辑 |
| 外部：`{外部认证服务}` | 仅鉴权层校验 |
| 外部：独立前端仓（C 端 / B 端） | 另仓维护，不在本仓库 |

**架构约束（读画像 §二 与 §5.4）**：
- **数据归属唯一**：每张表只能归属一个模块读写，禁止跨模块连表 JOIN 与跨模块外键。
- **模块间调用**：只经对方模块 `api/` 接口进程内调用，集成矩阵里写「调用方模块 → 被调模块的接口」；**不设计**模块间的 HTTP / RPC 接口，也不新增网关或独立入口服务。
- **事务**：同一制品内的多模块写入用本地事务，概设写明事务由哪个模块发起；只有跨制品或要外部系统同步生效时才涉及 E-3。
- **未定选型阻断**：当本 Epic 涉及**异步消息队列（E-2）**、**跨制品 / 跨外部系统的写一致性（E-3）**或**多实例定时任务（E-6）**，而画像 §5.4 对应项仍为 `[TBD]` 时，**严禁 AI 自行猜测选型**——必须在步骤 4 缺口评估中**阻断**并请用户拍板回写画像后再定稿 HLD。
- **其他中间件**：本 Epic 要用缓存、搜索、对象存储等 §5.4 没有的技术时，先查画像 §3.10 登记表；未登记或「约束」为 `[TBD]` → 在步骤 4 缺口评估中**阻断**问人，回写 §3.10 后再定稿 HLD。
- **回写画像**：HLD 定稿后，新增或调整的模块边界与调用矩阵须同步回写画像 §二 / §3.6（参见 [rules/system-landscape-change.md](../../rules/system-landscape-change.md)）。

<!-- arch:end -->
---

## 6. 核心思想

### 6.1 Epic 是设计输入

从 Epic 拆：业务能力、核心实体、用户旅程、非目标、NFR。**禁止**以 Sprint Story 集合代替 Epic（BR-01）。已加载 JSD（前置 #1b）时：旅程/场景直接引用 JSD 编号，**勿重复展开**；JSD 未覆盖的关键流程才补画。

### 6.2 概设产出

| 产出 | 路径 |
|------|------|
| HLD | `docs/design/hld/HLD-EPIC-{Epic编号}-{slug}.md` |
| 集成矩阵 | HLD §4 |
| 粗 API/事件 | HLD §7（资源 + 操作，无全字段 schema） |
| 建议 Story | HLD §10 |
| ADR | HLD §9 |

### 6.3 粗契约原则

<!-- arch:microservices -->
- **概设**：对外 BFF 粗路径（如 `POST /api/v1/{project}/app/{resources}`）+ 内部服务间同步/异步调用方向与一致性模式
<!-- arch:monolith -->
- **概设**：对外粗路径（前缀只读画像 §六，如 `POST {§六前缀}/{resources}`）+ 模块间调用方向、对外部系统的同步/异步调用与一致性模式
<!-- arch:end -->
<!-- arch:microservices -->
- **详设**：对外/对内完整接口契约（按画像 §5.4 P-2 / E-4）、全字段、错误码、幂等键与代码骨架
<!-- arch:monolith -->
- **详设**：对外完整接口契约、模块 `api/` 接口签名（事件按画像 §5.4 E-4）、全字段、错误码、幂等键与代码骨架
<!-- arch:end -->

### 6.4 建议 Story 列表

<!-- arch:microservices -->
只写序号 + 标题 + 一句话意图 + **主责微服务与协同服务**（`{project}-bff-app` / `{project}-{domain-a}` / `{project}-{domain-b}` 等）；**不写 AC 正文**。
<!-- arch:monolith -->
只写序号 + 标题 + 一句话意图 + **主责模块与协同模块**（`{module-a}` / `{module-b}` 等）；**不写 AC 正文**。
<!-- arch:end -->

建议卡先按 `story-splitting/references/granularity-guide.md` §5 粒度快查表过一遍（同对象的查看+编辑、只读派生查询默认合并）；这里是候选，最终卡数以拆卡概览为准。

---

## 7. 标准流程（十一步）

1. 加载资产  
2. 解析 Epic  
3. 对齐 system-landscape 模块与外部系统  
4. 缺口评估（阻断 / `[AI推断]` / 提醒）；发现外部词表时按 [glossary-intake.md](../journey-scenario-design/references/glossary-intake.md) 检查（已接入或 JSD 已记只读则跳过）  
5. 系统/模块边界 + 数据写归属  
6. 集成矩阵 + 粗 API  
7. 1～3 条主旅程 Mermaid  
8. 数据主权 + NFR + ADR；**横切决定上提**（模板 §9.1）：错误码号段、数据库迁移约定、幂等方案、冻结工件归属、宿主部署与装配在本概设一次定，定不了的指定由哪张装配卡定。依赖基座时，「宿主部署与装配」一行要把基座要宿主实现的回调（读基座源码里的 Host / 回调接口）逐个列出归属，不只看业务钩子  
9. 建议 Story 列表 + 落盘  
10. **送审**：按 [rules/artifact-review.md](../../rules/artifact-review.md) §二 的 HLD 三项必查派独立只读审查人（首轮批量并行读文件），在对话 / 子代理消息内闭环（**严禁落盘 `docs/reviews/` 报告文件**）；通过后、改「已确认」前先关本概设 §11.1 回写候选里发往 JSD、画像和其他文档的条目（跑 `workflow_checks.py writebacks --epic E{nn}` 看哪些还开着），再改状态  
11. 产出汇总（末尾按 [rules/review-focus.md](../../rules/review-focus.md) 出「请重点看」）→ 提示 `story-splitting`

---

## 8. 边界：本 Skill 不做

- Story AC/BR（`story-splitting`）
- 全字段 OpenAPI / Java 代码（`detail-design` / `feature-coding`）
- 修改 Story、Rule；画像只做上面两种回写，不改选型结论

---

## 9. 上下游

```text
原始需求 ──► journey-scenario-design ──► Epic ──► high-level-design ──► story-splitting ──► detail-design ──► feature-coding
              JSD（旅程+场景）                        HLD + 建议 Story      Story+AC/BR          六类契约          mvn test
```

---

## 10. 延伸阅读

- [hld-template.md](templates/hld-template.md)
- [hld-dd-boundary-guide.md](references/hld-dd-boundary-guide.md)
- [docs/methodology/readme.md](../../docs/methodology/readme.md)
