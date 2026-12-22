---
name: detail-design
description: >-
  将 Story 需求卡（AC + BR）转化为详细设计：OpenAPI、schema、Java 代码骨架、
  时序图与 DD 文档。支持增量与全新设计，产出可被 feature-coding 直接消费。
  用于详细设计、接口设计、API 设计、数据模型设计、表结构设计、详设等场景。
---

# 详细设计（Story → OpenAPI + schema + Java 骨架 + 时序图 + DD）

把 Story 中的 AC/BR 转化为可直接指导编码与测试的**技术契约**：OpenAPI、领域模型、schema、
Java 类/方法骨架、关键时序图，汇总为 `DD-STORY-{Epic编号}-{序号}-{slug}.md`。

<!-- arch:microservices -->
本 Skill 继承**公司级十一步流程**，按本仓库 **Java 21 + Spring Boot / Spring Cloud 微服务架构**特化（仓库模式、调用协议、ORM、响应格式与内部鉴权等技术选型以画像 §5.4 为准）。权威边界：[system-landscape.md](../../architecture/system-landscape.md)、[coding.md](../../standards/coding.md)。
<!-- arch:monolith -->
本 Skill 继承**公司级十一步流程**，按本仓库 **Java 21 + Spring Boot 单体架构**特化（仓库模式、调用方式、ORM、响应格式与入站鉴别等技术选型以画像 §5.4 为准）。权威边界：[system-landscape.md](../../architecture/system-landscape.md)、[architecture-boundary.md](../../standards/architecture-boundary.md)、[coding.md](../../standards/coding.md)。
<!-- arch:end -->

## 定位与边界

- **做什么**：Story + AC + BR → OpenAPI、schema、领域模型、Java 骨架、时序图、详设文档（六类产出）
- **不做**：需求拆解（`story-splitting`）、编码实现与测试（`feature-coding`）
- **不做**：完整架构设计 / 正式 ADR（仅轻量决策记入详设 §1.3）
- **不做**：改 Story 卡、Rule、`_golden/`、system-landscape
- **不做**：同步 Jira/看板；产出仅落本地 Markdown/YAML

> **契约变更的下游影响**：改了 operation 的路径/字段/错误码语义 → 前端 handoff 必须重新发布
> （见 [api-handoff](../api-handoff/SKILL.md)），否则前端会对着旧快照开发。只改描述/示例时前端语义不变，
> 但快照仍需重发——门禁是整文件比对，不区分改了哪一段。

## 输入方式

- **必备**：Story 需求卡（用户 `@` 或按编号查找），重点消费 **AC / BR**
- **可选**：原型 HTML/图片、HLD、ADR（`@` 引用）
<!-- arch:microservices -->
- **自动获取**：存量 OpenAPI、schema、`*-api`/`*-impl`/BFF Java 代码
<!-- arch:monolith -->
- **自动获取**：存量 OpenAPI、schema、归属模块的 Java 代码
<!-- arch:end -->

### 触发示例

```text
/detail-design STORY-E{nn}-{序号}
@docs/requirements/{Epic编号}/STORY-{Epic编号}-{序号}-{slug}.md

增量详设：为 STORY-{Epic编号}-{序号} 补 OpenAPI 错误示例
```

---

## 流程

### 步骤 1：加载上下文资产

> **开工前先查回写候选**：运行 `python AI-Native/backend/scripts/workflow_checks.py writebacks --target STORY-{Epic编号}-{序号}` 和 `stale --epic {Epic编号}`。有指向本卡的未关条目，先把它们落到本卡的需求卡或详设里，并在被改文件的变更记录里写上 WB 编号（落到已确认或已完成的卡时按下面「改动已确认的卡」处理）；`stale` 提示本卡引用的 ADR 在卡之后修订过的，先按新版 ADR 核对需求卡。再读运行台账 `RUN-E{nn}.md` 两栏里涉及本卡的决定，逐条和基座事实表核对（台账「依赖的事实」一栏列了编号的先看那几行）：决定被事实证伪的，写进台账「要你定的」重新给方案，不按旧决定设计。本卡发现要改别的工件的地方，**只写进模板 §10.1 回写候选表**（固定格式、WB 编号），不在正文里用自由文字写「回写候选」「另案修订」；其中发往**本卡需求卡**的，测试规格起草前先由主会话落到需求卡（变更记录写 WB 编号），测试规格只按卡上已有的口径写断言。

> **改动已确认的卡**（落回写候选、详设发现要改本卡或别的卡时都按这条）：
> - **只补口径**（不改 AC 含义、不加 AC、不扩范围）：照常落卡，状态不变。
> - **改了 AC 含义或扩了范围**，目标卡还没完成：手改它的需求卡表头状态为「评审中」（把已确认的需求卡、详设、测试规格退回「评审中」，是唯一允许手改、把状态往回改的情形，每个文件的变更记录都记一行，写 WB 编号和退回原因），按 [story-review.md](../../rules/story-review.md) 按原风险档只审改动部分，通过后用 `card_ops.py confirm` 再确认；那张卡的详设、测试规格已确认的，一并退回「评审中」并按新口径改，按 artifact-review 审完后用 `confirm --what dd,ts` 再确认。
> - 目标卡**已完成**：不改原文，在它的需求卡、详设、测试规格末尾追加「由 STORY-xxx 变更」一节，写清改了什么，变更记录写 WB 编号，状态不退；要改它的代码或冻结的 IT 基类，也在本卡做，由本卡的详设审查和代码审查一起审。后卡要改前卡冻结的 IT 基类（编码时才发现的也算），必须在本卡 §10.1 写一条发往那张卡的回写候选，「目标工件」写「测试规格」。发往已完成卡的回写候选由**本卡**在标「已完成」前关掉：追加上面那一节，并在目标卡的变更记录写 WB 编号。

> **详设不超前**：阻塞上游里有**装配卡**，或有会**新增、修改公共类和接口**（共享模块、跨模块 `api/`、基类、公共配置）的卡时，等这些上游编码完成再做本卡详设；其余可以并行写详设（比如只用到对方在概设里定好的接口），本卡编码开工前对照上游的实际代码核一遍，有出入先改详设再编码。同一波里几张卡共用装配类、配置或迁移脚本时，先定共享部分（由一张卡负责），再并行做其余卡，不要几张卡同时改同一份文档或同一个类。
>
> **基座事实**：项目依赖基座时，读基座源码得出的结论先写进 `standards/base-integration.md` 的「基座事实表」，详设里只引用编号（如 `BF-03`），不另写取证表。**送审前先跑基座事实验证**：本卡新拟的、承载设计决定且只依赖基座的事实，起草完按 `base-integration.md`「详设阶段的基座事实验证」在基座冒烟工程里串行跑一次，改成「已运行」再送审。事实表一行只写一个结论，补充新结论新开一行；一行里有几个子句的，每个子句要么有断言它的测试名，要么标「（推论）」，「已运行」只覆盖被断言的子句，事实值必须等于断言值（打印日志不算）。基座事实验证经设计实际使用的那个入口去验证（设计经 HTTP 用，基座事实验证就发 HTTP 请求，不用 Java API 直调代替；探针接口不用路径变量，先查事实表里的入口限制）。引用「推论（由 BF-xx 推出）」的行和引用「读源码」的行一样，算没验证。例外只有两种，都在 §1.3 写明编号和原因：**留到编码**（依赖尚未写出的宿主代码，详设阶段跑不了）；**留到部署**（本机和 CI 都验证不了，如反向代理头、网关请求体上限、真实短信通道，写明测试里的替身和部署后的验证步骤；`qa-acceptance-case-design` 读这一类，每行至少出一条黑盒或人工验收项）。**详设标「已确认」的条件**：承载设计决定的基座事实要么已是「已运行」，要么属于上述例外且写了原因；不再有「已确认，但待试验项保留」这种状态。

按顺序读取（Selection：只加载与当前 Story 相关的内容）：

| # | 资产 | 路径 | 缺失时 |
|---|------|------|--------|
| 1 | 详设模板 | `templates/design-template.md` | **阻断** |
| 2 | AC→契约 | `references/ac-to-contract-guide.md` | 按下方「卡类型裁剪」必读时 **阻断** |
| 3 | 代码骨架 | `references/code-skeleton-guide.md` | **阻断** |
| 4 | 领域模型 | `references/domain-model-guide.md` | 按下方「卡类型裁剪」必读时 **阻断** |
| 4b | schema / DDL | `references/schema-conventions.md` | 含持久化时 **阻断** |
<!-- arch:microservices -->
| 4c | BFF / 域边界 | `references/guard-domain-boundary-guide.md` | 含 BFF + 域时 **阻断** |
<!-- arch:monolith -->
| 4c | 入口 / 业务边界 | `references/guard-domain-boundary-guide.md` | 含对外接口时 **阻断** |
<!-- arch:end -->
| 5 | OpenAPI 约定 | `references/openapi-conventions.md` | 含 HTTP 时 **阻断** |
| 6 | Golden DD | `docs/design/_golden/DD-STORY-GOLDEN-001-*.md` | 降级 |
| 7 | 系统画像 | `architecture/system-landscape.md` | 提问 + §1.3 轻量 ADR |
| 8 | HLD（可选） | `docs/design/hld/HLD-EPIC-*.md` | 降级 |
| 9 | 词表 | `glossary/domain-glossary.md` | 降级 |
| 10 | Epic 编号 | Story 所在目录名 | 步骤 10 从 Story 路径推断 |
<!-- arch:microservices -->
| 11 | 技术规范 | `standards/coding.md`、`standards/architecture-boundary.md`、`standards/response-and-errors.md`、`standards/persistence.md`；`standards/base-integration.md`（状态为「适用」时） | 含 BFF+域时必读 boundary；规范文件标注「项目规范接管」时以其对照表与来源文档为准；画像 §5.4 第一档 P-1~P-4 含 `[TBD]`、或本 Story 命中的第二档项（P-5、P-6、E-1~E-7）仍为 `[TBD]` 时在步骤 4 **阻断** |
<!-- arch:monolith -->
| 11 | 技术规范 | `standards/coding.md`、`standards/architecture-boundary.md`、`standards/response-and-errors.md`、`standards/persistence.md`；`standards/base-integration.md`（状态为「适用」时） | 跨模块时必读 boundary；规范文件标注「项目规范接管」时以其对照表与来源文档为准；画像 §5.4 第一档 P-1~P-4 含 `[TBD]`、或本 Story 命中的第二档项（P-5、P-6、E-1~E-7）仍为 `[TBD]` 时在步骤 4 **阻断** |
<!-- arch:end -->

**卡类型裁剪**（先判卡类型，写进详设表头「卡类型」，再按下表读材料、写章节；表里「可省」的章节写一行「不适用：原因」即可，不填 N/A 表格）：

| 卡类型 | 判断 | 必读 | 可省章节 |
|--------|------|------|----------|
| 业务 | 新增或修改业务对象、对外接口、业务流程 | 1、2、3、4；含持久化加 4b；含对外接口加 4c、5 | 无 |
| 装配 / 基础设施 | 接基座、工程骨架、配置、过滤器、测试基类，不新增业务接口 | 1、3、`standards/base-integration.md`（适用时） | §4 领域模型；§5 接口（**没有宿主接口时不建 OpenAPI 文件**，§5 写「无宿主接口」）；没有表时 §6 |
| 集成 | 对接外部系统、回调、消息 | 1、2、3；含对外接口加 5 | 没有领域对象时 §4 |

**不复述需求卡**：需求卡已经写了的 AC、BR 原文，详设只引用编号（如「见 STORY-E01-003 AC-02」），不抄一遍。§2 只写需求卡没写清、到详设才定下来的异常与边界。

**Selection 阈值**：Golden ≤ 3 个全量；词表按 Story 关键词子集。

> 产品背景：本仓库以 `system-landscape.md` + Epic/HLD 替代独立 `product-overview.md`。

### 步骤 2：输入处理与 AC/BR 分析

**Story 自动查找**（用户 `@` 优先）：

```text
1. 用户 @ 的 Story 路径 → 直接使用
2. 指令含 STORY-E{nn}-{序号} → 按路径模式查找 docs/requirements/**/STORY-{编号}*.md
3. 仅关键词 → 标题模糊匹配（多命中则问用户）
4. 均未命中 → 阻断
```

<!-- arch:microservices -->
从每条 **AC** 提取：资源、动作、Given/When/Then、异常、**影响层**（BFF / `{domain-a}` / `{domain-b}` 等）。  
<!-- arch:monolith -->
从每条 **AC** 提取：资源、动作、Given/When/Then、异常、**影响层**（Controller / `{module-a}` / `{module-b}` 等）。  
<!-- arch:end -->
从每条 **BR** 提取：唯一性、数值/格式、状态流转、跨实体引用。  
从 Story §2、§5 提取：非目标、依赖 Story、原型对齐表。  
从 Story **§2.3 校验职责** 提取守卫 vs 领域规则，产出「校验职责落点表」（见 [guard-domain-boundary-guide.md](references/guard-domain-boundary-guide.md) §2）。

### 步骤 3：架构上下文确定

<!-- arch:microservices -->
1. **服务归属**：Story「服务/模块」+ 画像 §二 → `{project}-gateway` / `{project}-bff-app` / `{project}-bff-admin` / `{project}-{domain-a}` / `{project}-{domain-b}` / `{project}-adapter`；无法匹配 → 提问，记 §1.3
2. **微服务契约分层（读画像 §5.4 P-2 / P-5 与 §3.6）**：
   - **BFF 层**：对外 HTTP（经 API 网关路由），`/api/v1/{project}/app|admin/...`，维护对外 OpenAPI
   - **领域微服务层**：每服务独立启动与独立数据库；按画像 **P-2** 暴露**内部远程接口**（HTTP 内部 Controller 或 RPC Provider），内部防外泄与透传头按画像 **P-5** 执行
   - 跨服务调用（BFF → `{domain-a}` → `{domain-b}` / `adapter`）的 AC **须**画 Mermaid 时序图
3. **增量契约自动查找**：
   - 对外契约：`docs/api/{bff服务标识}/openapi.yaml`
   - 内部服务间契约：按画像 P-2（HTTP 为 `docs/api/{领域服务标识}/openapi.yaml`；RPC 为 `*-api` 接口定义或 `.proto`）
   - 异步事件契约（若有）：按画像 §5.4 E-4
   - 表结构：`docs/schema/{服务标识}/schema.md`（每服务独立数据库与迁移脚本）
4. **存量代码扫描**（增量场景）：
   - 扫描归属服务的 BFF、`*-api`、`*-impl` 已有接口、Client、Service、持久化代码，供 §8.4 修改清单对齐；优先运行 `python scripts/gen_code_map.py --stdout --service <涉及服务>`（或读已刷新的本地代码地图）1 秒获取路由、表/XML、DDL 下一版本号、枚举常量与跨模块接口签名，避免全仓按文件名漫游搜索

<!-- arch:monolith -->
1. **模块归属**：Story「服务/模块」+ 画像 §二 → 具体的业务模块（及所属制品）；无法匹配 → 提问，记 §1.3
2. **契约分层（读画像 §3.6 与 §5.4 P-2 / P-5）**：
   - **对外接口**：归属模块 `controller/` 的 HTTP 接口，`/api/v1/{project}/app|admin/...`，维护所属制品的对外 OpenAPI
   - **模块间接口**：需要其他模块能力时，用对方 `api/` 里的 Java 接口（进程内）；对方缺接口就在本详设 §5 给它补接口签名，**不设计** HTTP / RPC 内部接口
   - **外部系统**：经适配模块或本模块 Client 调用，协议按画像 P-2「跨系统」
   - 跨模块或涉及外部系统的 AC **须**画 Mermaid 时序图
3. **增量契约自动查找**：
   - 对外契约：`docs/api/{制品标识}/openapi.yaml`
   - 模块间接口：各模块 `api/` 包下的接口源码
   - 异步事件契约（若有）：按画像 §5.4 E-4
   - 表结构：`docs/schema/{模块标识}/schema.md`（迁移脚本位置见画像 §二；那一行仍是模板占位时先找工程里现有的迁移目录，找不到就问一次并回写 §二）
4. **存量代码扫描**（增量场景）：
   - 扫描归属模块已有的 Controller、`api/` 接口、Service、持久化代码，供 §8.4 修改清单对齐；优先运行 `python scripts/gen_code_map.py --stdout --service <涉及模块>`（或读已刷新的本地代码地图）1 秒获取路由、表/XML、DDL 下一版本号、枚举常量与跨模块接口签名，避免全仓按文件名漫游搜索
5. **基座能力核对**（`standards/base-integration.md` 状态为「适用」时）：本 Story 要用的通用能力（登录、权限、租户、字典、文件等）先查基座是否已提供；已提供的直接引用，不在详设里重新设计

<!-- arch:end -->
### 步骤 4：信息缺口评估与提问

**若 AI 补充错误会导致下游（feature-coding / 测试）实质缺陷 → 阻断，必须问。**

| 类型 | 示例 |
|------|------|
<!-- arch:microservices -->
| **阻断** | 服务归属无依据、鉴权方式不明、状态机关键转换未定义、AC/BR 歧义、详设与接口契约业务字段冲突、**同一 BR 在 BFF 与领域服务重复实现且无分工**、**画像 §5.4 第一档（P-1~P-4）任一项仍为 `[TBD]`**、**本 Story 命中内部接口暴露或服务间鉴权（P-5）/ 向公共库新增内容（P-6）/ 异步消息/跨服务写一致性/事件契约/定时任务/链路追踪但画像 §5.4 对应第二档项（P-5、P-6、E-1~E-7）仍为 `[TBD]`**、**画像 §5.4 P-3 的主键或删除结论仍为 `[TBD]`** |
<!-- arch:monolith -->
| **阻断** | 模块归属无依据、鉴权方式不明、状态机关键转换未定义、AC/BR 歧义、详设与接口契约业务字段冲突、**同一 BR 在 Controller 与 Service、或两个模块里重复实现且无分工**、**引用其他模块的内部实现而不是 `api/` 接口**、**画像 §5.4 第一档（P-1~P-4）任一项仍为 `[TBD]`**、**本 Story 命中回调入站或对外开内部接口（P-5）/ 向共享模块新增内容（P-6）/ 异步消息/跨系统写一致性/事件契约/定时任务/链路追踪但画像 §5.4 对应第二档项（P-5、P-6、E-1~E-7）仍为 `[TBD]`**、**要用的基座能力在 `standards/base-integration.md` 里仍是 `[TBD]`**、**画像 §5.4 P-3 的主键或删除结论仍为 `[TBD]`** |
<!-- arch:end -->
| **可补充** | 常规 DTO 类型、审计字段、分页默认值、`[AI推断]` 标注 |

> **公共库与错误码号段**：本 Story 要新增错误码，或要用统一响应、业务异常、分页类时，画像 §3.7 对应格仍是模板占位（`{...}`）→ 先看 HLD §9.1 横切决定，再到代码和基座里找（找到的写明出处），找不到在步骤 4 **阻断**问一次；本模块号段还没分配的一并问，答案回写 §3.7 后继续。接入时这些格按设计留空，不要退回接入流程。

> **其他中间件**：本 Story 要用缓存、搜索、对象存储、分库分表等 §5.4 没有的技术时，先读画像 §3.10 登记表，按其中的「封装类」和「约束」设计；该行有 `[TBD]`、或要用的组件不在表里 → 步骤 4 **阻断**，问人后回写 §3.10（新组件登记一行）再继续，不凭经验选型或另写一套封装。

> **选型占位禁令**：画像 §5.4 处于 `[TBD]` 时，**严禁** AI 用 `[AI推断]` 擅自选定调用协议、ORM、响应格式、鉴权或一致性方案；必须阻断请用户拍板并回写画像后再继续。

存在阻断 → 集中提问；仅可补充 → 标注后继续。

#### 新状态机与领域词条判定（三类情形）

详设中发现 `glossary/domain-glossary.md` 未收录的新术语或新状态机时，按以下三类处理（**词表本身缺失时按降级策略仅汇总提示，不擅自新建词表**；只读消费方无数据主权，不得擅自补全状态迁移，须溯源数据归属方并在入表时注明归属方/聚合）：

| 情形 | 处理方式 |
|------|----------|
| **① 业务缺口或冲突**（Story/PRD 未定义关键状态迁移/前置/副作用，或命名与存量词表冲突） | **阻断提问**，严禁 `[AI推断]`；人工拍板后：① 仅属补充明确（不改 Story/PRD 语义）或上游 Story/PRD **已同步回写** → 列入待回写候选；② 改变了既有 Story/PRD 语义且**上游尚未回写** → **暂不写入词表**，仅本次 DD 使用并记入 `DD §10 开放问题` 与步骤 11 汇总，待 Story BR 回写后再入词表 |
| **② Story/PRD 已写清，仅漏入词表**（如跳过 JSD/HLD） | **不阻断 DD**，按 Story BR 正常完成 DD §4.3，并将候选条目汇总到步骤 11 提请人工确认 |
| **③ 纯技术内部态**（异步发件箱重试态、幂等锁、临时 DTO 等非业务概念） | **不入词表**，仅留在当前 `DD-STORY-*` 定义 |

- **防步骤 10.8 审查误报**：落盘 DD 时，须在 `§4.1 词表对齐` 列（及 `§4.3` 引导句）显式标注 `待回写词表（源于 STORY-xxx BR-xx）`、`暂缓入表（待上游回写）` 或 `技术内部态（不入词表）`，让独立只读审查有据可查。
- **单点回写与并发保护**：DD 执行体（尤其是执行子代理）**严禁静默直接修改 `glossary/domain-glossary.md`**（防多卡并行写冲突）；仅在步骤 11 提报候选、**经人工确认且上游已对齐后**，由**主会话统一单点增量写入**（无子代理的单会话环境在确认后由当前会话写入），写入格式严格对齐 `glossary/domain-glossary.md`「使用规则」。

<!-- arch:microservices -->
### 步骤 5：接口设计（AC→对外/内部契约）

按 [ac-to-contract-guide.md](references/ac-to-contract-guide.md) **五步推导法**逐条 AC 推导对外 BFF API 与内部领域服务契约：

- **对外 BFF OpenAPI**（HTTP Story **必守** [openapi-conventions.md](references/openapi-conventions.md)）：
  1. `info.description` 写明响应成功判据（对齐画像 §3.7 / P-4）
  2. `servers` + `securitySchemes.bearerAuth`
  3. 错误响应结构 + 每 operation 成功/失败 `examples`
  4. 每条失败类 AC ↔ §5.3 错误码表 ↔ OpenAPI `examples` 可追溯
  5. `operationId` / `summary` / 请求响应 `example` 完整
- **内部服务间契约**（按画像 §5.4 P-2 / P-5）：
  - 若 P-2 选 HTTP（如 OpenFeign）：同步维护 `docs/api/{领域服务标识}/openapi.yaml`，标明内部路径前缀（如 `/internal/v1/{service}/...`）、防外泄要求与透传头（按 P-5）以及返回结构/错误码（按 P-4）；
  - 若 P-2 选 RPC（如 Dubbo / gRPC）：在详设 §5 与 §8 写明 `*-api` 远程接口/DTO 或 `.proto` 定义，以及错误传播语义（按 P-4）。

<!-- arch:monolith -->
### 步骤 5：接口设计（AC→对外契约 + 模块接口）

按 [ac-to-contract-guide.md](references/ac-to-contract-guide.md) **五步推导法**逐条 AC 推导对外 API 与需要的模块接口：

- **对外 OpenAPI**（HTTP Story **必守** [openapi-conventions.md](references/openapi-conventions.md)）：
  1. `info.description` 写明响应成功判据（对齐画像 §3.7 / P-4）
  2. `servers` + `securitySchemes.bearerAuth`
  3. 错误响应结构 + 每 operation 成功/失败 `examples`
  4. 每条失败类 AC ↔ §5.3 错误码表 ↔ OpenAPI `examples` 可追溯
  5. `operationId` / `summary` / 请求响应 `example` 完整
- **模块接口**（本 Story 要调用或要提供给其他模块的能力）：
  - 在详设 §5 与 §8 写明 `api/` 接口的方法签名、入参出参 DTO 与可能抛出的错误码；
  - 进程内接口不写 OpenAPI，不设路径前缀；抛出的业务异常直接上浮（见 `standards/response-and-errors.md`）。
- **外部系统接口**（如有）：写明对方接口出处、本方 Client 签名、超时与失败处理（按画像 P-2「跨系统」与 P-4）。

<!-- arch:end -->
### 步骤 6：专项设计场景识别

按 [special-scenarios.md](references/special-scenarios.md) 扫描 AC/BR 关键词；命中则加载对应指南或 Rule，并核对画像 §5.4 对应选型：

<!-- arch:microservices -->
| 场景 | 微服务落点与画像依赖 |
|------|----------------------|
| 幂等 / 回调 / 服务间重试 / 消息防重 | 外部回调、创建/扣减/资源占用、跨服务重试、MQ 消费去重；见 [idempotency-guide.md](../../reference/idempotency-guide.md) |
| 外部系统 / 第三方南向适配 | 归属对应微服务 `app/client/*` 或 `{project}-adapter` 适配服务 + 时序图（对接边界见画像 §四） |
| **异步消息 / 事件契约** | 按画像 §5.4 **E-2 / E-4** 选型设计（未定则步骤 4 阻断） |
| **跨服务写一致性** | 单操作涉及 ≥2 个微服务写库 → 按画像 §5.4 **E-3** 选型设计（Outbox/Saga/对账/Seata，未定则步骤 4 阻断），严禁本地 `@Transactional` 跨服务 |
<!-- arch:monolith -->
| 场景 | 落点与画像依赖 |
|------|----------------|
| 幂等 / 回调 / 重试 / 消息防重 | 外部回调、创建/扣减/资源占用、对外部系统的重试、MQ 消费去重；见 [idempotency-guide.md](../../reference/idempotency-guide.md) |
| 外部系统 / 第三方南向适配 | 归属适配模块或本模块 `client/` + 时序图（对接边界见画像 §四） |
| **异步消息 / 事件契约** | 按画像 §5.4 **E-2 / E-4** 选型设计（未定则步骤 4 阻断） |
| **跨系统写一致性** | 单操作既写本库又要外部系统或其他制品同步生效 → 按画像 §5.4 **E-3** 选型设计（发件箱/补偿/对账，未定则步骤 4 阻断）；同一制品内多模块写入用本地事务，不在此列 |
<!-- arch:end -->
| **定时任务** | 超时取消、对账、批处理；多实例默认必防重，方案按画像 §5.4 **E-6**（未定则阻断）；见 [scheduled-task-guide.md](../../reference/scheduled-task-guide.md) |
| **大文件 IO** | 上传/导入/导出/ZIP；见 [memory-safe-io-guide.md](../../reference/memory-safe-io-guide.md) + `rules/memory-safe-io.md` |

指南缺失 → 通用知识 + `[AI推断]` + 汇总建议补充。

### 步骤 7：数据模型设计（schema + DDL）

按 [schema-conventions.md](references/schema-conventions.md) 与画像 §5.4 **P-3（ORM 选型）**落盘；**每张表须字段说明表 + 可执行 DDL**，禁止仅写字段表。

<!-- arch:microservices -->
1. **数据归属红线**：每张表只归属一个领域微服务写入（对齐画像 §二）；**严禁跨服务 SQL JOIN、严禁跨服务建外键**。
<!-- arch:monolith -->
1. **数据归属红线**：每张表只归属一个模块读写（对齐画像 §二）；**严禁跨模块 SQL JOIN、严禁跨模块建外键**。
<!-- arch:end -->
2. 表结构：业务字段 + **标准列**（权威见 [schema-conventions.md](references/schema-conventions.md) **§1.2**）。主键与删除：只执行画像 §5.4 P-3 已定的那一支（任何 ORM 相同）；未定则阻断。
<!-- arch:microservices -->
3. **命名**：表名 snake_case；DO/Entity 在本服务 `infrastructure/dataobject/`（或对应 ORM 目录）。
<!-- arch:monolith -->
3. **命名**：表名 snake_case，带模块前缀；DO/Entity 在归属模块 `dal/dataobject/`（或对应 ORM 目录）。
<!-- arch:end -->
<!-- arch:microservices -->
4. **DDL**（`docs/schema/{服务标识}/schema.md` 每张表必写）：
<!-- arch:monolith -->
4. **DDL**（`docs/schema/{模块标识}/schema.md` 每张表必写）：
<!-- arch:end -->
   - 新表 → 完整 `CREATE TABLE`（含标准列、索引、`COMMENT`、`ENGINE=InnoDB`）
   - 增量 → `ALTER TABLE` + 变更摘要表
   - 索引说明表与 DDL 内 `KEY`/`UNIQUE KEY` 一致
5. **数据访问**（详设 §6.2 必写，按画像 §5.4 P-3 选型）：
   - 遵守 `standards/persistence.md`（默认内容是 MyBatis；被项目规范接管时按接管后的内容）。先读画像 §5.4 P-3 的主键与删除结论；仍为 `[TBD]` 则阻断。业务 SQL 仅 XML。软删支才使用 `deleted` 条件与软删 `UPDATE`；状态作废支不追加 `deleted = 0`。
   - 画像 P-3 选了 MyBatis 以外的 ORM 而 `standards/persistence.md` 仍是默认内容：阻断，请用户提供持久化规范或确认写法后接管该文件。
6. 增量：变更字段/索引 + 存量数据影响说明
7. 产出「请求/DTO 字段 → 表字段」映射
8. 验收种子数据（若有）单独一节 `INSERT`，**不能替代** `CREATE TABLE`
<!-- arch:microservices -->
9. **本服务独立数据库迁移脚本**（涉及建表/改表，见 schema-conventions **§1.4**）：
   - `docs/schema/{服务标识}/ddl/V{n}__STORY-{Epic编号}-{序号}-{slug}.sql` 与**本服务** `{service}-impl/src/main/resources/db/migration/` 内容一致、服务内序号递增
   - 已合并的迁移脚本**禁止修改**；增量只能新增更高序号
10. **持久化测试 schema 同步**：
   - 若本服务持久化单测使用独立 `src/test/resources/schema.sql`，须与本服务 Flyway 迁移结果逐表同构（见 schema-conventions §1.4）

<!-- arch:monolith -->
9. **数据库迁移脚本**（涉及建表/改表，见 schema-conventions **§1.4**）：
   - `docs/schema/{模块标识}/ddl/V{n}__STORY-{Epic编号}-{序号}-{slug}.sql` 与运行时迁移目录（位置见画像 §二）内容一致；全制品共用一个版本序列时序号全局递增，落盘前先查当前最大序号
   - 已合并的迁移脚本**禁止修改**；增量只能新增更高序号
10. **持久化测试 schema 同步**：
   - 若持久化单测使用独立 `src/test/resources/schema.sql`，须与迁移结果逐表同构（见 schema-conventions §1.4）

<!-- arch:end -->
<!-- arch:microservices -->
落盘：`docs/schema/{服务标识}/schema.md` + `ddl/V{n}__STORY-{Epic编号}-{序号}-{slug}.sql`（增量追加）；运行时迁移脚本可在 detail-design 或 feature-coding 落盘到本服务 `db/migration/`（须在 §6.1 注明）。落盘前过 schema-conventions §7 自检清单。
<!-- arch:monolith -->
落盘：`docs/schema/{模块标识}/schema.md` + `ddl/V{n}__STORY-{Epic编号}-{序号}-{slug}.sql`（增量追加）；运行时迁移脚本可在 detail-design 或 feature-coding 落盘到迁移目录（须在 §6.1 注明）。落盘前过 schema-conventions §7 自检清单。
<!-- arch:end -->

### 步骤 8：时序 / 交互设计

满足任一须 Mermaid 时序图（详设 §7）：

<!-- arch:microservices -->
- 多步骤串行、跨域（BFF → `{domain-a}` → `{domain-b}`）
<!-- arch:monolith -->
- 多步骤串行、跨模块（`{module-a}` → `{module-b}`）
<!-- arch:end -->
- 外部回调 / 异步通知
- 第三方南向适配器调用
- 事务 / 补偿 / 资源释放

<!-- arch:microservices -->
简单单表 BFF CRUD 可省略。标注正常路径 + `alt` 异常路径。  
**BFF 泳道**仅含守卫与 `{Domain}Api` 调用，领域算法只在域泳道出现一次（见 guard-domain-boundary-guide §5）。

<!-- arch:monolith -->
简单单表 CRUD 可省略。标注正常路径 + `alt` 异常路径。  
**Controller 泳道**仅含守卫与 Service 调用，领域算法只在 Service 泳道出现一次；被调用的其他模块单画一条泳道，只画 `api/` 接口调用（见 guard-domain-boundary-guide §5、§8）。

<!-- arch:end -->
### 步骤 9：Java 代码骨架设计

按 [code-skeleton-guide.md](references/code-skeleton-guide.md) 与 [guard-domain-boundary-guide.md](references/guard-domain-boundary-guide.md) 将契约**具名到类与方法**（详设 §8，**feature-coding 权威来源**）。

1. §1.2 / §8.1 填写服务/模块与依赖方向
2. **推导新建类**（按分层，调用方式与 ORM 对齐画像 §5.4 P-2 / P-3）：
<!-- arch:microservices -->
   - BFF：`*Controller` + Request/Response `{Entity}VO` + 远程客户端封装
   - 领域服务契约：`*-api` 远程客户端/接口 + `{Entity}DTO` + `{Domain}ErrorCode`（及按 E-4 的事件对象）
   - 领域服务实现：`*-impl` 内部远程入口（HTTP 内部 Controller 或 RPC Provider）→ `{Entity}Facade` → `{Entity}QueryService` / `{Entity}CommandService`
   - 跨服务调用：`app/client/*Client` 封装下游服务的远程契约（按 P-2）+ 请求头透传（按 P-5）
<!-- arch:monolith -->
   - 对外入口：`controller/` 下 `*Controller` + Request/Response `{Entity}VO`
   - 模块对外接口：`api/` 下 `{Domain}Api` 接口 + `{Entity}DTO` + `{Domain}ErrorCode`（及按 E-4 的事件对象）；只有其他模块要用时才建
   - 模块内部实现：`service/` 下 `{Entity}QueryService` / `{Entity}CommandService`（`{Domain}Api` 的实现类也放这里）
   - 跨模块调用：注入对方 `{Other}Api`，不封装 Client，不透传请求头
<!-- arch:end -->
   - 外部系统：`{External}Client`、`{External}Gateway` 等适配类
   - 持久化：`{Entity}DO` + 持久化访问层（`{Entity}Mapper` / Repository，按 P-3）
3. **§8.4 增量修改清单**（增量**必填**）：关联 AC，禁止模糊「改 Service」
4. **§8.2 AC→代码追溯表**：每条后端 AC 至少一个落点；纯前端 AC 标 N/A
<!-- arch:microservices -->
5. **§9 测试策略**：表格列「测试层 | 测试类/关注点 | 覆盖 AC | Mock 边界」；单服务 `*IT` 须写明下游微服务模拟方式（按 P-2）；跨服务主链路标明归部署后 `api-blackbox-test`（或 E-5 契约测试）
<!-- arch:monolith -->
5. **§9 测试策略**：表格列「测试层 | 测试类/关注点 | 覆盖 AC | Mock 边界」；`*IT` 对同制品内其他模块走真实实现，外部系统写明模拟方式；部署后主链路标明归 `api-blackbox-test`
<!-- arch:end -->
6. **落盘前**：过 guard-domain-boundary-guide §6 与 schema-conventions §7 自检清单
<!-- arch:microservices -->
7. **事务边界与跨服务一致性硬约束**（写路径必过）：
   - **单服务单库本地事务**：`{Entity}Facade` / `{Entity}CommandService` 方法涉及**本服务内多步本地写**（本服务状态迁移 + 本服务关联表）→ §8.3 方法签名**必须显式标注 `@Transactional`**（或注明为何不用）；**严禁将跨服务远程调用或外部系统/第三方接口调用包进本地长事务**
   - **跨服务写一致性**：单条业务链路需修改 ≥2 个微服务数据库时，必须按画像 §5.4 **E-3** 选定的方案（Outbox/MQ 最终一致、Saga 补偿、对账兜底或 Seata）设计补偿/幂等与失败兜底（若 E-3 为 `[TBD]` 则步骤 4 已阻断）；**严禁假设存在跨域同库本地事务**
   - §1.3 ADR **必须有「事务与一致性边界」行**：写明本服务本地事务范围、跨服务/外部调用与事务的隔离及失败兜底机制
   - §7 时序图用 `Note` 标注各服务本地事务开启/提交与补偿/异步边界
   - 禁止仅在职责列写「事务编排」而不在签名具名到注解——`feature-coding` 不据此推断

<!-- arch:monolith -->
7. **事务边界硬约束**（写路径必过）：
   - **本地事务**：`{Entity}CommandService` 方法涉及**多步本地写**（状态迁移 + 关联表，或经 `api/` 调其他模块的写操作）→ §8.3 方法签名**必须显式标注 `@Transactional`**（或注明为何不用），事务由发起方模块的 Service 开启，被调模块的方法加入同一事务；**严禁把外部系统 / 第三方接口调用包进本地长事务**
   - **跨系统写一致性**：既写本库又要外部系统或其他制品同步生效时，必须按画像 §5.4 **E-3** 选定的方案设计补偿/幂等与失败兜底（若 E-3 为 `[TBD]` 则步骤 4 已阻断）
   - §1.3 ADR **必须有「事务与一致性边界」行**：写明本地事务范围、覆盖哪些模块的写入、外部调用与事务的隔离及失败兜底机制
   - §7 时序图用 `Note` 标注本地事务开启/提交与补偿/异步边界
   - 禁止仅在职责列写「事务编排」而不在签名具名到注解——`feature-coding` 不据此推断

<!-- arch:end -->
<!-- arch:microservices -->
**禁止**：方法体、私有方法、测试函数实现；跨服务依赖对方 `*-impl`；在本地 `@Transactional` 内包裹跨服务远程写假设；**BFF 与领域服务各设计一份同职责工具类**。
<!-- arch:monolith -->
**禁止**：方法体、私有方法、测试函数实现；引用其他模块的 `service/`、`dal/`；把外部调用包进本地 `@Transactional`；**在 Controller 层与 Service 层、或两个模块里各设计一份同职责工具类**。
<!-- arch:end -->

### 步骤 10：组装设计文档与落盘

1. 按 `design-template.md` 组装；按复杂度裁剪章节，**DD 精简目标控制在 300–450 行**：聚焦接口契约、方法签名与 `@Transactional` 边界、轻量 ADR、增量 DDL 与 OpenAPI 映射，不贴大段样板方法体或重复展开已有基础表结构
2. **§4.3 可读性** + **§4.4 领域厚度**（含状态/写操作时 **必过** [domain-model-guide.md](references/domain-model-guide.md)）：
   - §4.3 主标题白话；技术信息在 `> **技术**：…`
   - §4.4 填 **代码落点（§8）** + **薄/中/厚**；写操作 §6.2 用条件 `UPDATE`，非默认全量 save
3. **Epic 编号**：用户指令 > Story 目录名 > 询问（无全局指针）
4. **路径**：`docs/design/{Epic编号}/DD-STORY-{Epic编号}-{序号}-{slug}.md`
<!-- arch:microservices -->
5. **OpenAPI**：diff 摘要 → **用户确认** → 合并到 `docs/api/{服务标识}/openapi.yaml`；当主契约较大或为增量追加时，优先将本次增量写入独立临时 `.yaml` 并通过 `python scripts/merge_openapi_delta.py --target docs/api/{服务标识}/openapi.yaml --source <delta.yaml>` 预演（校验零 Tab、全量 `$ref` 零悬空、同 path 新 method 合并与 `operationId` 唯一）后加 `--write` 落盘并清理临时文件——**严禁把数百行完整 OpenAPI YAML 塞进 DD 正文**（守住 300–450 行精简目标、防双份契约源漂移）
<!-- arch:monolith -->
5. **OpenAPI**：diff 摘要 → **用户确认** → 合并到 `docs/api/{制品标识}/openapi.yaml`；当主契约较大或为增量追加时，优先将本次增量写入独立临时 `.yaml` 并通过 `python scripts/merge_openapi_delta.py --target docs/api/{制品标识}/openapi.yaml --source <delta.yaml>` 预演（校验零 Tab、全量 `$ref` 零悬空、同 path 新 method 合并与 `operationId` 唯一）后加 `--write` 落盘并清理临时文件——**严禁把数百行完整 OpenAPI YAML 塞进 DD 正文**（守住 300–450 行精简目标、防双份契约源漂移）
<!-- arch:end -->
6. **同名 DD**：不静默覆盖，提示覆盖/重命名
7. **安全边界**：仅写详设、OpenAPI、schema 约定路径（`glossary/domain-glossary.md` 默认只读，不在本步直改；须经步骤 11 提报候选并获人工确认且上游已对齐后，由主会话统一单点增量写入）
8. **送审**：按需求卡表头「风险」分级（[rules/artifact-review.md](../../rules/artifact-review.md) §七）：**低风险**由主会话跑 `scripts/workflow_checks.py links` 后按短清单 B 轻审；**高风险和抽检卡**按 §二 的 DD 三项必查派独立只读审查人（可与 TS 并行送审；要求首轮并行读 6–10 个文件），在对话 / 子代理消息内闭环（**严禁落盘 `docs/reviews/` 报告文件**），通过后状态改「已确认」

### 步骤 11：产出汇总（对话输出，默认不落盘）

```markdown
## 详设汇总 — STORY-{Epic编号}-{序号}

### 1. 产出文件清单
### 2. AC → API / {Domain}Api 映射表
### 3. AC → 代码骨架追溯摘要
### 4. [AI推断] 清单
### 5. 阻断问题清单（若有）
### 6. 轻量 ADR（§1.3，若有）
### 7. 降级提示（缺失资产）
### 8. OpenAPI diff 摘要（若有）
### 9. 待回写词表候选（若有：区分「已对齐待确认回写」与「待上游 Story 回写后暂缓入表」；含术语 / 状态机及主权服务）
### 10. 建议后续 → test-spec-alignment → feature-coding
### 11. 请重点看（按 rules/review-focus.md；子代理写在回传摘要里，由主会话转述）
```

---

## AC→API 推导规则（摘要）

完整规则见 [ac-to-contract-guide.md](references/ac-to-contract-guide.md)。

| 步骤 | 动作 |
|------|------|
<!-- arch:microservices -->
| 1 | 定对外入口：BFF（C 端 `{project}-bff-app`；B 端 `{project}-bff-admin`） |
<!-- arch:monolith -->
| 1 | 定对外入口：归属模块 `controller/` 下对应端的分包（C 端 `app`；B 端 `admin`） |
<!-- arch:end -->
| 2 | AC 名词 → REST 资源（复数） |
| 3 | 创建 POST；查询 GET；更新 PATCH/PUT；动作 `POST .../动词` |
| 4 | Given→path/query；When→body；Then→`{Result<T>}.data`；异常→业务码 |
| 5 | 建 §3 总表 + §5.1 映射表；path 前缀**只读画像 `§六`**；`§六` 仍是模板占位时暂停问一次并回写（不要套用模板里的 `/api/v1/{project}/app/`、`/admin/` 示例） |

**业务判断**：嵌套 vs 扁平、分页 vs 全量、搜索 GET vs POST — 见 ac-to-contract-guide。

---

<!-- arch:microservices -->
## 微服务契约分层（本仓库）

```text
读 system-landscape §三（含 §3.6 / §3.7）与 §5.4（P-2 / P-4 / P-5）
  → 对外入口：API 网关 → BFF（对外 HTTP + OpenAPI）
  → 领域微服务：每服务独立启动与独立 DB，按 P-2 暴露内部远程接口（HTTP 内部 OpenAPI 或 RPC 契约）
  → 跨服务 AC 必画跨服务时序图（标注本地事务与失败/一致性边界）
```

<!-- arch:monolith -->
## 契约分层（本仓库）

```text
读 system-landscape §二、§三（含 §3.6 / §3.7）与 §5.4（P-2 / P-4）
  → 对外入口：归属模块 controller/（对外 HTTP + 所属制品的 OpenAPI）
  → 模块间：只经对方 api/ 接口进程内调用，接口签名写在详设 §5 / §8
  → 跨模块或含外部系统的 AC 必画时序图（标注本地事务范围与外部调用的失败处理）
```

<!-- arch:end -->
---

## 缺口评估判定

| 阻断 | 可补充 `[AI推断]` |
|------|-------------------|
<!-- arch:microservices -->
| 服务归属、鉴权、状态机、事务与跨服务一致性边界、AC 歧义、画像 §5.4 未拍板的 `[TBD]` 命中项 | 字段类型、分页默认、非关键阈值 |
<!-- arch:monolith -->
| 模块归属、鉴权、状态机、事务边界与跨系统一致性、AC 歧义、画像 §5.4 未拍板的 `[TBD]` 命中项 | 字段类型、分页默认、非关键阈值 |
<!-- arch:end -->

---

## 降级策略

| 缺失资产 | 处理 | 严重度 |
|----------|------|--------|
| `design-template.md` | **阻断** | 致命 |
| `ac-to-contract-guide` / `code-skeleton-guide` | **阻断** | 高 |
| `schema-conventions.md`（含持久化） | **阻断** | 高 |
| 系统画像 | 提问 + §1.3 ADR | 高 |
| 词表 | 跳过，汇总提示 | 中 |
| 存量 OpenAPI/schema | 视为首次设计 | 中 |
| Golden / HLD | 降级继续 | 低 |
| `reference/*` 专项指南 | 通用知识 + `[AI推断]` | 中 |

---

## 契约偏差

| 情形 | 处理 |
|------|------|
| Story AC vs 技术不可行 | 列开放问题，建议改 Story，不静默删 AC |
| 与 HLD 冲突 | 标注偏差，建议更新 HLD 或 Story |
| 仅 URL 不合规 | 详设/OpenAPI 直接按 `standards/coding.md` 整改 |

---

## 与 Rule 的协作

| 步骤 | 引导 |
|------|------|
| 步骤 5 接口 | `standards/coding.md` URL；`standards/response-and-errors.md` `{Result<T>}`/错误码 |
| 步骤 5 OpenAPI | `openapi-conventions.md` |
| 步骤 7 持久化 | 主键与删除读画像 §5.4 P-3；MyBatis 写法读 `standards/persistence.md`，其他 ORM 读替换后的持久化 Rule。[schema-conventions.md](references/schema-conventions.md) §1.2 |
| 步骤 9 骨架 | `standards/coding.md`、`standards/architecture-boundary.md` 分层、依赖方向 |
| 步骤 6 大文件 IO | `rules/memory-safe-io.md`；[memory-safe-io-guide.md](../../reference/memory-safe-io-guide.md) |
| 步骤 9 测试策略 | `standards/unit-testing.md`（编码阶段执行） |

冲突时：**规范听 Rule，流程听 Skill**。

---

## 授权边界

| 路径 | 默认 |
|------|------|
| `docs/design/{Epic编号}/DD-*.md` | ✅ |
| `docs/api/**/openapi.yaml`（当前 Story operation） | ✅ 增量合并 |
| `docs/schema/**/schema.md` | ✅ |
| `glossary/domain-glossary.md` | ❌ 默认只读（DD 执行体不直改；仅提报候选，经人工确认且上游已对齐后由主会话单点增量写入——无子代理环境在确认后由当前会话写入） |
| `docs/requirements/**`、`_golden/`、`rules/`、`system-landscape.md` | ❌ |

---

## 依赖的项目资产

| 资产 | 路径 |
|------|------|
| 详设模板 | `templates/design-template.md` |
| AC→契约 | `references/ac-to-contract-guide.md` |
| schema / DDL | `references/schema-conventions.md` |
<!-- arch:microservices -->
| BFF / 域边界 | `references/guard-domain-boundary-guide.md` |
<!-- arch:monolith -->
| 入口 / 业务边界 | `references/guard-domain-boundary-guide.md` |
<!-- arch:end -->
| 代码骨架 | `references/code-skeleton-guide.md` |
| OpenAPI 约定 | `references/openapi-conventions.md` |
| 专项场景 | `references/special-scenarios.md` |
| 内存安全 IO | `reference/memory-safe-io-guide.md` |
| Golden | `docs/design/_golden/` |
| 系统画像 | `architecture/system-landscape.md` |
| 词表 | `glossary/domain-glossary.md` |
| Epic 编号 | Story 所在目录 / Epic 卡「编号」 |

---

## 延伸阅读

- [docs/methodology/detail-design.md](../../docs/methodology/detail-design.md)
- [README.md](README.md)
- [hld-dd-boundary-guide.md](../high-level-design/references/hld-dd-boundary-guide.md)
