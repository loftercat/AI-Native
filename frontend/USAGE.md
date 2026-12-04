# AI Native 使用手册：前端线

> 本手册说明在接入前端工作流模板后，如何用三个 AI Skill 完成 **需求拆解 → 详细设计 → 编码** 全流程，并给出可直接复制的提示词模板。所有项目专属值（契约文件、baseUrl、成功判据、错误码号段）均以 `architecture/system-landscape.md` §四 为准。
>
> 配套：[frontend/README.md](README.md) · [docs/methodology/readme.md](docs/methodology/readme.md) · [architecture/system-landscape.md](architecture/system-landscape.md)

---

## 快速导航

| 我想… | 看 |
|--------|----|
| 看总览 | [总览](#总览) |
| 看执行节奏与子代理调度 | [执行节奏与子代理调度](#执行节奏与子代理调度) |
| 确认开工前提 | [前置准备](#前置准备) |
| 看需求拆解 | [需求拆解](#需求拆解) |
| 看详细设计 | [详细设计](#详细设计) |
| 看编码 | [编码](#编码) |
| 看端到端流程示例 | [端到端流程示例](#端到端流程示例) |
| 查提示词通用模板 | [提示词通用模板](#提示词通用模板) |
| 看反模式 | [常见反模式](#常见反模式) |
| 查文件落点 | [文件落点速查](#文件落点速查) |
| 延伸阅读 | [延伸阅读](#延伸阅读) |

---

## 总览

```text
Epic/PRD/原型 + 后端 OpenAPI handoff
        ↓
frontend-story-splitting   →  STORY-FE-*.md（AC + 本卡 operationId 范围）→ [按需] 轻量只读审查（对话闭环，不落盘）
        ↓
frontend-detail-design      →  DD-FE-*.md（200–350 行：状态机、组件树、AC→operationId 映射）→ [按需] 轻量只读审查（对话闭环，不落盘）
        ↓
frontend-feature-coding     →  pages/ components/ services/ + 分层测试
        ↓
独立只读代码审查（rules/code-review.md，对话 / 消息内闭环，不落盘）→ Story 表头置「已完成」
```

| Skill | 做什么 | 产出 | 不做什么 |
|-------|--------|------|----------|
| `frontend-story-splitting` | 把需求拆成可验收的前端 Story | `docs/requirements/{Epic编号}/STORY-FE-*.md` | 详设、代码、改 OpenAPI |
| `frontend-detail-design` | 把 Story 转成页面详设 | `docs/design/{Epic编号}/DD-FE-*.md` | 改 Story、写代码 |
| `frontend-feature-coding` | TDD 实现页面/组件 | `pages/`/`components/`/`services/` + 测试 | 拆卡、详设、改 OpenAPI |

**核心原则**：

1. **接口语义只认 OpenAPI**（`docs/handoff/openapi/{后端BFF服务标识}.yaml`）；前端不得发明字段/错误码
2. **每张前端 Story 必须点名本卡 `operationId`**，不能只丢整份 YAML
3. **只调 BFF**（`baseUrl` 与成功判据以画像 §四 为准）；严禁直连后端领域微服务
4. **性能**：setData 合并低频、`onUnload` 解绑监听/清定时器（见 `rules/miniprogram-performance.md`）
5. **设计稿登记**：视觉项在 STORY-FE「设计稿」节登记稿件位置与状态；无稿才标 `UI: TBD`，不允许整卡视觉项全留空

### 三段输入一览

| Skill | 关键输入 | 产出 |
|-------|----------|------|
| story-splitting | 后端 OpenAPI + 契约版本 + Epic/PRD/原型 + **后端 Story 摘要** | STORY-FE-*.md（含「设计稿」节） |
| detail-design | 前端 Story + 后端 OpenAPI + 设计稿（按卡登记） + Rule | DD-FE-*.md |
| feature-coding | 前端 Story + 前端详设 + 后端 OpenAPI + Rule | pages/components/services + 测试 |

> 详设输入 = 上一段产出 + OpenAPI；编码输入 = 上两段产出 + OpenAPI。OpenAPI 贯穿三段，超大 `openapi.yaml` 须先查 `stories-index.md` / grep 定位本卡 `operationId` 行号再局部 `read_file`，严禁整文件通读。

---

## 执行节奏与子代理调度

> 与后端线同源（纯技术栈无关约定）：在不削减独立审查与测试质量的前提下，防止长会话上下文膨胀、反复全量构建与空等。具体测试/构建命令按画像或项目工程 Rule 映射（小程序或 Web 后台均适用）。

| # | 约定 | 要点 |
| --- | --- | --- |
| 1 | **不空等（安全重叠）** | ① 审查 R1 期间严禁改本卡源码，可并行起草下一张无依赖卡的 `DD-FE` 或跑只读核查；② **L3 R2 差量复审与收尾全量 `typecheck / lint / test / build` 强制同步并行**（只读复审与构建零冲突，直接吞掉全量构建等待） |
| 2 | **测试与构建分层（保 Cache TTL + 防共享层返工）** | ① 编码与 L3 修复期**只跑受影响单测/组件测试 + 增量 lint/typecheck**（控在 10–60s 内保 5 分钟 Prompt Cache TTL），严禁改局部问题就无过滤全跑全仓 E2E 或全量生产打包；② 改动公共请求层（`api/http`）、鉴权/权限指令、全局 Layout、共享组件或 OpenAPI 生成类型时，编码期先跑 1 次全量 `typecheck` + 1 个下游典型页面测试做烟雾自检；③ 全量 `typecheck + lint + test + build` **每张 Story（档位 A/B 合批执行时为每批）收尾跑唯一 1 次**；④ Windows PowerShell 传含 `.` / `,` / `*` 的参数与路径必须加双引号 |
| 3 | **超大 OpenAPI 局部按行读 + 精简 `DD-FE`** | 先通过 `docs/handoff/stories-index.md` 或关键字搜索定位本卡 `operationId` 行号，按行号局部 `read_file` 对应 path 与 schema（严禁每卡整读数千行 `openapi.yaml`）；`DD-FE` 控在 **200–350 行**（保路由、组件 props/事件、状态机、AC→`operationId` 映射、错误分支与权限边界，严禁贴大段模板/样板代码） |
| 4 | **轻量化文档审查 + 代码复审按例外** | 全部审查在对话 / 子代理消息内闭环，**严禁创建或落盘 `docs/reviews/` 报告文件**；复杂/高耦合前端卡在拆卡或 `DD-FE` 后可派轻量只读审查（多卡可并行，修完回复闭环记录即置「已确认」，不默认复审）；代码审查首轮每批并行 6–10 个 `read_file`，仅 L3 且第 1 轮有 P0 或触及核心逻辑/契约的 P1 修复时差量复审一次（只看 diff） |
| 5 | **主会话薄调度（硬红线）+ 前端 3 档子代理** | 承担 **≥ 1 张 Story 详设或编码/测试**时，**主会话严禁直接写 `DD-FE`/业务源码/单测**（仅豁免 L0 极小改、1–2 文件纯单点 `bugfix` 且上下文 `<30%`、或无子代理环境），须派执行子代理按 **3 档粒度**（≤3 卡常规小 Epic 合 1 代理 / ≥4 卡大 Epic 拆多批 / 高侵入大卡拆 2 段）落地；审查意见通过 `send_message` **复用原执行子代理**定向修复；严格**写串读并**、写子代理禁套娃（详见下方规范） |
| 6 | **校验器每卡/每批 1 次（禁审查代理重跑）** | `validate-skills.sh --quiet-tick` 在 Story（档位 A/B 合批执行时为每批）收尾跑 1 次即可；**禁止只读审查代理在审查过程中重复运行 `validate-skills.sh` 或全量构建** |
| 7 | **跨 Epic 开新主会话 + 连续推进兜底** | 一个 Epic 收尾提交后，下一个 Epic 优先开启全新主对话并核对 `docs/handoff/VERSION`；若用户一次性授权连续推进多个 Epic，**每切入下一个 Epic 必须派发全新执行子代理**，严禁把多 Epic 源码堆进主会话上下文 |

### 子代理调度规范（防上下文爆炸、写冲突与缓存失效）

1. **主会话执行边界（硬红线与 3 类豁免）**：
   - **硬红线**：只要当前会话承担 **≥ 1 张 Story 的 `DD-FE` 详设或功能编码/测试**，或连续推进多卡 / 多 Epic，**主会话严禁直接调用 `write_file` / `edit_file`（或等价文件写入工具）编写详设、业务源码或单测**，必须通过 `invoke_subagent`（或等价子代理工具；无子代理环境按豁免 ③ 执行）派发独立执行子代理完成。主会话仅负责：Epic 级编排与拆卡（或派发拆卡）、标准化派发简报、调度独立只读审查、用 `send_message`（或等价消息工具）转发 findings 复用原执行子代理修复、更新 Story 表头状态与最终汇总提交。
   - **仅允许 3 类豁免**：① **L0 极小改动**（单处文档错别字、单行配置/路径/Story 状态表头更新）；② **极简独立 `bugfix`**（仅 1–2 个文件的单点缺陷修复且当前主会话上下文 `< 30%`）；③ **当前运行环境不支持子代理工具**（此时按单卡推进，跨 Epic 强制新开会话）。
2. **前端 3 档派发粒度（保高速缓存、防 500k 自动压缩）**：
   - **档位 A（常规小 Epic 合并，默认推荐）**：同一 Epic 内 **≤ 3 张常规页面 / CRUD / 纯组件卡**（不改全局壳层、请求层或动态路由），由 **1 个 Epic 执行子代理**连续跑完 `DD-FE → 编码 → 分层测试 → 审查续修（常规卡按 L1/L2；含 L3 核心卡按第 3 条单卡先审）`，上下文稳压在 `200–350k`（0 压缩）且吃满 ~95% Prompt Cache，省去多卡重复冷启。常规卡 `DD-FE` 契约自检无误可直接置「已确认」顺接编码；若人工要求先审/确认 `DD-FE`，则先回报主会话闭环后再经 `send_message` 续跑编码。
   - **档位 B（大 Epic 拆批 / 单卡派发）**：同一 Epic **≥ 4 张卡**，按单卡或 **多批执行子代理（每批 ≤ 3 张卡）**依次派发，避免单代理上下文逼近 500k 触发压缩。
   - **档位 C（高侵入大卡拆 2 段）**：涉及 0→1 建仓、改造全局壳层/布局、统一请求层（`api/http`）、全局路由/权限拦截或跨多页共享状态，或设计段定稿上下文已超 ~60% 水位时，拆 **2 个子代理**：**设计子代理**（起草并闭环 `DD-FE` 后销毁）→ **实现子代理**（全新上下文，只读定稿 `STORY-FE + DD-FE` 与局部 OpenAPI，完成编码、分层测试与 L3 续修）。**禁止机械拆成 3~4 段**。**混合型 Epic 优先级**：同一 Epic 兼含高侵入卡与常规卡时，**档位 C 优先**（高侵入卡单拆 2 段先落地，其余常规卡按档位 A/B 合并或拆批）。
3. **合批审查粒度与修复复用（`send_message`），不换新人**：
   - **合批送审口径**：档位 A/B 合批（≤3 张同质常规卡）默认在**本批编码与分层快测完成后统一送审 1 次**（送审范围列齐本批 `STORY-FE` 与分组变更文件，**审查档位取批次内最高档**，合批闭环且全量门禁+校验器全绿后将本批 `STORY-FE` 统一置「已完成」；见 [rules/code-review.md](rules/code-review.md) §二/§三）；若批次内含 L3 核心卡或跨卡强依赖，应先单卡审闭环（或按档位 C 单独落地）再推进其余常规卡。
   - **修复复用**：审查期间保留执行子代理；只读审查代理在消息中返回 findings 后（**严禁写 `docs/reviews/` 文件**），主会话用 `send_message` 直接转发给**同一个子代理**定点修复，保留完整代码与排障记忆。
4. **写串读并 + 写调度单层化**：
   - **可并行**：所有只读审查子代理（多卡 `STORY-FE` / `DD-FE` / 代码审查）、互不修改共享文件的独立 `DD-FE` 起草、以及 **L3 R2 差量复审与收尾全量构建/测试**。
   - **必须串行**：同一时刻只允许运行 **1 个**修改源码、共享路由表、`package.json`、公共组件/请求层或运行全量构建/E2E 的实现子代理，防止工作区互踩。
   - **写子代理严禁套娃**：执行子代理不得再派生任何写操作子代理。
5. **标准化派发简报（执行与审查双规范）**：
   - **派发执行子代理（4 项必填）**：① 目标 `STORY-FE` / `DD-FE`、`docs/handoff/VERSION` 与项目 Rule 路径；② 前序卡已落地的公共组件/请求封装/权限约定摘要；③ 允许修改范围、禁止触碰边界与本卡 `operationId` 清单（明确局部读 OpenAPI、分层快测与共享基建烟雾验证约束）；④ 固定回传摘要（按「页面组件 / services 与请求层 / 测试」3 组列出的精确变更文件清单、测试计数、自检结论、遗留/阻塞点）。
   - **派发只读审查子代理（防几十轮串行 I/O）**：必须附精确变更文件分组清单与本卡 `operationId` 清单，要求**首 2–3 轮每批并行 6–10 个 `read_file`**，超大 `openapi.yaml` 仅按行号局部读取，严禁全仓漫游、严禁重跑 `validate-skills.sh` 或全量构建。
6. **跨 Epic 开新主会话与连续推进兜底**：
   - 一个 Epic 全部 `STORY-FE` 收尾提交后，下一个 Epic 优先开启全新主对话并先核对 `docs/handoff/VERSION` 与 `validate-skills.sh --quiet-tick`；若用户在当前对话一次性授权连续推进多个 Epic，**每切入下一个 Epic 必须派发全新执行子代理**，严禁主会话直接下场写码。

---

## 前置准备

```text
1. Epic 编号：取自后端 docs/handoff/stories-index.md 中的 STORY-E{nn}-*（纯 UI 卡询问用户，无 config/current-sprint）
2. 后端契约：docs/handoff/openapi/{后端BFF服务标识}.yaml
3. 契约版本：docs/handoff/VERSION（tag 或 commit SHA）
4. 原型/设计稿：docs/prototype/（或 handoff 登记位置）
```

若 `docs/handoff/VERSION` 为 `TBD`，先从后端同步 OpenAPI 再开工（纯 UI 卡除外——无接口集成时无需等待 OpenAPI 与契约版本）。

---

## 需求拆解

> Skill：`frontend-story-splitting`

### 何时用

- 新 Epic / 迭代规划 / 从 PRD 或后端 Story 拆前端卡
- 需要写 `docs/requirements/{Epic编号}/STORY-FE-*.md`

### 输入

| 输入 | 必须？ | 来源 | 说明 |
|------|--------|------|------|
| **后端 OpenAPI** | ✅ 必须 | `docs/handoff/openapi/{后端BFF服务标识}.yaml` | 接口字段/错误码/examples 唯一真相；拆卡时检索本页 `operationId` |
| **契约版本** | ✅ 必须 | `docs/handoff/VERSION` | tag 或 commit SHA；联调对齐 |
| **Epic / PRD / 原型** | ✅ 必须有（至少其一） | `docs/requirements/epics/`、`docs/prototype/` | 用户价值与页面范围 |
| **后端 Story 摘要** | ⭐ 强烈推荐 | 后端 `STORY-*` 的 §1 用户故事 + §2.3 前端职责 + 相关 AC/BR | 范围、职责边界、业务规则；**默认只读摘要，整卡作链接** |
| **完整后端详设（DD）** | ◯ 可选 | 后端 `DD-STORY-*` §5 摘录 | OpenAPI 不足时只发 §5；**不必默认发整卡** |
| **领域词表** | ◯ 降级 | `glossary/domain-glossary.md` | 术语一致 |
| **Rule** | ✅ 必读 | `rules/miniprogram-project.md`、`rules/api-client-conventions.md` | 目录/命名/请求层约束 |

### 产出格式

每张 `STORY-FE-*` 必含四节：

```markdown
## 契约
| 项 | 值 |
|----|-----|
| OpenAPI 文件 | docs/handoff/openapi/{后端BFF服务标识}.yaml |
| 契约版本 | {tag 或 commit SHA} |
| baseUrl | {见画像 §四} |

## 本卡 API 范围
| AC | operationId | Method | Path | 说明 |
|----|-------------|--------|------|------|

## 设计稿
| 页面/组件 | 稿件位置 | 状态 |
|-----------|---------|------|
| {页面-区域} | docs/prototype/{稿件文件} | 已定稿 / 草稿 |

- 有稿登记位置与状态；无稿写 `无 → UI: TBD`；纯 UI 卡本节是主要验收依据

## 不在本卡范围
- 列出其它 operationId，防止编码越界
```

### 提示词示例

#### 从后端 Story 拆前端卡

```text
/frontend-story-splitting

后端 Story：STORY-E{nn}-{序号}（{功能名称}）
后端 Story 摘要：
- §1 用户故事：{角色与目标}
- §2.3 前端职责：{页面分支、跳转与交互}
- 相关 AC：{AC 列表}

契约：docs/handoff/openapi/{后端BFF服务标识}.yaml @ {VERSION}
本卡涉及的 operationId：{operationIdA}（{METHOD} /{path}）

请拆出前端 Story STORY-FE-E{nn}-{序号}，AC 用 Given/When/Then，字段认 OpenAPI examples。
视觉项在「设计稿」节登记稿件位置；无稿才标 UI: TBD。
```

#### 从 PRD + 原型拆卡

```text
/frontend-story-splitting

输入：
- Epic：EPIC-{Epic编号}-{slug}
- 原型（交互稿）：docs/prototype/{原型文件}
- 契约：docs/handoff/openapi/{后端BFF服务标识}.yaml @ {VERSION}

请拆「{页面能力}」前端 Story，在 openapi.yaml 中检索相关 operation，列出本卡 operationId 范围。
设计稿已定稿的登记到「设计稿」节；后端 Story 尚未拆时标注「后端Story: TBD」。
```

---

## 详细设计

> Skill：`frontend-detail-design`

### 何时用

- `STORY-FE-*` 已定稿，需出页面详设
- 需要写 `docs/design/{Epic编号}/DD-FE-*.md`

### 输入

| 输入 | 必须？ | 来源 | 说明 |
|------|--------|------|------|
| **前端 Story** | ✅ 必须 | `docs/requirements/{Epic编号}/STORY-FE-*.md` | 含本卡 operationId 范围 |
| **后端 OpenAPI** | ✅ 必须 | `docs/handoff/openapi/{后端BFF服务标识}.yaml` | 读 schema/examples 设计状态机与字段展示 |
| **契约版本** | ✅ 必须 | `docs/handoff/VERSION` | 与 Story 一致 |
| **设计稿** | ◯ 按 Story 卡登记 | `docs/prototype/{稿件}` | 视觉参考；卡上 `UI: TBD` 项不可猜样式 |
| **系统画像** | ✅ 必读 | `architecture/system-landscape.md` | 路由/分包/集成边界/成功判据 |
| **领域词表** | ◯ 降级 | `glossary/domain-glossary.md` | 术语一致 |
| **Rule** | ✅ 必读 | `rules/miniprogram-project.md`、`rules/api-client-conventions.md`、`rules/error-display-conventions.md`、`rules/miniprogram-performance.md` | 分层/请求/错误/性能约束 |

### 产出必含

1. 路由与页面（路径、分包、tabBar、跳转关系）
2. 组件树与 props（用到的 `components/`）
3. 页面状态机（加载/空/错/成功 + setData 关系）
4. **AC → operationId 映射表**（核心）
5. 错误展示（失败分支的 Toast/Modal/跳转，对齐画像 §四）
6. 性能关注（倒计时/长列表/分包）
7. 设计稿追溯（沿用 Story 卡「设计稿」节登记并逐条核对）

### 提示词示例

```text
/frontend-detail-design

Story：@docs/requirements/{Epic编号}/STORY-FE-{Epic编号}-{序号}-{slug}.md
契约：docs/handoff/openapi/{后端BFF服务标识}.yaml @ {VERSION}
设计稿：@docs/prototype/{稿件文件}（按 STORY-FE「设计稿」节登记）

请出 DD-FE-{Epic编号}-{序号}，含：
- 页面状态机（loading / empty / error / success）
- AC→operationId 映射表（{operationIdA}）
- 错误展示（鉴权失败由 http.js 统一处理；其余业务失败按画像 §四 展示）
- 性能关注（setData 合并低频；含倒计时/监听时明确 onUnload 清理）
- 组件拆分（跨页复用抽入 components/{comp}/）
```

---

## 编码

> Skill：`frontend-feature-coding`

### 何时用

- Story + 详设就绪，开始写代码
- 需求变更后同步实现

### 输入

| 输入 | 必须？ | 来源 | 说明 |
|------|--------|------|------|
| **前端 Story** | ✅ 必须 | `docs/requirements/{Epic编号}/STORY-FE-*.md` | AC + 本卡 operationId 范围 |
| **前端详设** | ✅ 必须 | `docs/design/{Epic编号}/DD-FE-*.md` | 页面状态机、组件树、AC→operationId 映射 |
| **后端 OpenAPI** | ✅ 必须 | `docs/handoff/openapi/{后端BFF服务标识}.yaml` | 字段/错误码/examples；**不发明字段** |
| **契约版本** | ✅ 必须 | `docs/handoff/VERSION` | 与 Story/详设一致 |
| **系统画像** | ✅ 必读 | `architecture/system-landscape.md` | 分层/集成边界/成功判据 |
| **Rule** | ✅ 必读 | `rules/miniprogram-project.md`、`rules/miniprogram-performance.md`、`rules/api-client-conventions.md`、`rules/error-display-conventions.md` | 目录/性能/请求/错误 |
| **代码审查规则** | ✅ 必读 | `rules/code-review.md` | 步骤 7 的档位/分级/批量读与对话闭环 |
| **实现范围** | ◯ 可选 | 提示词指定 | 全 Story / 指定页 / 指定层 / 指定 AC |
| **领域词表** | ◯ 降级 | `glossary/domain-glossary.md` | 术语一致 |

### 流程

```text
1. 加载 STORY-FE + DD-FE + 画像 + Rule；按 Story「设计稿」节对照稿件（`UI: TBD` 项向用户要稿，不猜样式）；超大 OpenAPI 先定位本卡 `operationId` 行号再局部读取
2. 契约对齐：确认本卡 operationId，核对局部 schema/examples
3. TDD：先写 services/utils 或核心状态逻辑单测，再写页面/组件
4. 实现：页面只调 services / 统一请求层，不直接发裸请求
5. 性能与安全自检：遵守项目性能/权限/清理 Rule（如 setData 合并、onUnload 清理或组件卸载清理）
6. 分层验证：编码与修复期只跑受影响单测/组件测试 + 增量 lint/typecheck（改共享请求层/权限/Layout/公共组件须先跑全量 typecheck + 1 个下游页面烟雾测试）；结合预览/关键 AC 核对
7. 代码审查与收尾：按 rules/code-review.md 派独立只读审查人（首轮每批并行 6–10 个 read_file，禁重跑校验器）审分组变更清单 + STORY-FE/DD-FE/局部 OpenAPI，在对话 / 子代理消息内闭环（严禁落盘 docs/reviews/ 报告）；通过后跑唯一 1 次全量构建测试（触发 L3 R2 复审时同步并行）+ `validate-skills.sh --quiet-tick`，全绿后将 `STORY-FE` 表头置「已完成」（档位 A/B 合批执行时为每批收尾统一跑 1 次并批量置「已完成」；L0 跳过并说明）
```

---

## 端到端流程示例

### 第 1 段：拆卡

```text
/frontend-story-splitting
后端 Story：STORY-{Epic编号}-{序号}（摘要：{业务意图与前端职责}）
契约：docs/handoff/openapi/{后端BFF服务标识}.yaml @ {VERSION}
operationId：{operationIdA}
拆 STORY-FE-{Epic编号}-{序号}，AC 用 Given/When/Then，字段认 OpenAPI examples。
```

### 第 2 段：详设

```text
/frontend-detail-design
Story：@docs/requirements/{Epic编号}/STORY-FE-{Epic编号}-{序号}-{slug}.md
契约：docs/handoff/openapi/{后端BFF服务标识}.yaml @ {VERSION}
设计稿：@docs/prototype/{稿件文件}
出 DD-FE-{Epic编号}-{序号}，含页面状态机 + AC→operationId 映射表 + 错误展示 + 性能关注。
```

### 第 3 段：编码

```text
/frontend-feature-coding 实现 STORY-FE-{Epic编号}-{序号}
@docs/requirements/{Epic编号}/STORY-FE-{Epic编号}-{序号}-{slug}.md
@docs/design/{Epic编号}/DD-FE-{Epic编号}-{序号}-{slug}.md
契约：docs/handoff/openapi/{后端BFF服务标识}.yaml @ {VERSION}
仅实现本卡 operationId：{operationIdA}；不引入其它 operationId。
```

---

## 提示词通用模板

```text
{skill 名} {动作} {Story 编号}

@{Story 路径}
@{详设路径}            ← 编码段必填
契约：docs/handoff/openapi/{后端BFF服务标识}.yaml @ {版本}

本卡 operationId：{列出}
设计稿：@{稿件路径}（无稿写 `无 → UI: TBD`）
{特殊约束：性能/范围限制}
不要实现：{排除的 operationId}
```

---

## 常见反模式

| 反模式 | 正确做法 |
|--------|----------|
| 只丢整份 openapi.yaml、不点名 operationId | Story/提示词里明确本卡 operationId |
| 前端 AC 重新定义后端字段名 | 字段只认 OpenAPI schema |
| 页面直接 `wx.request` | 经 `api/http.js` 或 `services/` |
| `setInterval` 倒计时 + 每秒 `setData` | `setTimeout` 递归 + 时间差 |
| `onUnload` 不解绑 `wx.on*`/不清定时器 | onUnload 清理清单 |
| 跨段越界（编码时改 Story/OpenAPI） | 先回 story-splitting/detail-design |
| 401 在页面处理 | 401 统一在 `http.js` |
| 视觉 AC 一律标 `UI: TBD`、不登记设计稿 | 有稿登记 STORY-FE「设计稿」节；无稿才标 TBD |

---

## 文件落点速查

| 工件 | 路径 |
|------|------|
| 前端 Story | `docs/requirements/{Epic编号}/STORY-FE-{Epic编号}-{序号}-{slug}.md` |
| 前端详设 | `docs/design/{Epic编号}/DD-FE-{Epic编号}-{序号}-{slug}.md` |
| 后端 OpenAPI 副本 | `docs/handoff/openapi/{后端BFF服务标识}.yaml` |
| 契约版本 | `docs/handoff/VERSION` |
| 设计稿 | `docs/prototype/…`（位置登记在 STORY-FE「设计稿」节） |
| 页面代码 | `pages/{page}/{page}.{js,wxml,wxss,json}` |
| 组件代码 | `components/{comp}/{comp}.{js,wxml,wxss,json}` |
| 业务封装 | `services/{domain}.js` |
| 请求层 | `api/http.js` |
| 单测 | `{file}.test.js`（同目录或 `__tests__/`） |

---

## 延伸阅读

| 主题 | 文档 |
|------|------|
| AI 入口 | [frontend/README.md](README.md) |
| 方法论总览 | [docs/methodology/readme.md](docs/methodology/readme.md) |
| 系统画像 | [architecture/system-landscape.md](architecture/system-landscape.md) |
| 目录与命名 | [rules/miniprogram-project.md](./rules/miniprogram-project.md) |
| 性能与内存 | [rules/miniprogram-performance.md](./rules/miniprogram-performance.md) |
| 请求层 | [rules/api-client-conventions.md](./rules/api-client-conventions.md) |
| 错误展示 | [rules/error-display-conventions.md](./rules/error-display-conventions.md) |
| Skill：拆卡 | [skills/frontend-story-splitting/SKILL.md](./skills/frontend-story-splitting/SKILL.md) |
| Skill：详设 | [skills/frontend-detail-design/SKILL.md](./skills/frontend-detail-design/SKILL.md) |
| Skill：编码 | [skills/frontend-feature-coding/SKILL.md](./skills/frontend-feature-coding/SKILL.md) |
