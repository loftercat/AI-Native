# AI Native 使用手册：前端线

在父目录开会话或与其他项目联合开发，见 [多项目协作](../README.md#多项目协作)。

> 新需求按 **需求拆解 → 详细设计 → 编码** 推进。已有功能的独立缺陷见[缺陷修复](#缺陷修复)。契约文件、baseUrl、成功判据、错误码号段以 `architecture/system-landscape.md` §四 为准。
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
| 修复已有功能 | [缺陷修复](#缺陷修复) |
| 看端到端流程示例 | [端到端流程示例](#端到端流程示例) |
| 查提示词通用模板 | [提示词通用模板](#提示词通用模板) |
| 看反模式 | [常见反模式](#常见反模式) |
| 查文件落点 | [文件落点速查](#文件落点速查) |
| 延伸阅读 | [延伸阅读](#延伸阅读) |

---

## 总览

流程图见 [README.md](README.md)「工作流」。

| Skill | 做什么 | 产出 | 不做什么 |
|-------|--------|------|----------|
| `frontend-story-splitting` | 把需求拆成可验收的前端 Story | `docs/requirements/{Epic编号}/STORY-FE-*.md` | 详设、代码、改 OpenAPI |
| `frontend-detail-design` | 把 Story 转成页面详设 | `docs/design/{Epic编号}/DD-FE-*.md` | 改 Story、写代码 |
| `frontend-feature-coding` | TDD 实现页面/组件 | 项目代码与测试 | 拆卡、详设、改 OpenAPI |
| `frontend-bugfix` | 复现并修复独立缺陷 | 修复差异、回归证据和对话结论 | 新增需求、在途任务返修、改 OpenAPI |

**核心原则**：

1. **接口语义只认 OpenAPI**（`docs/handoff/openapi/{契约标识}.yaml`）；前端不得发明字段/错误码
2. **涉及接口的前端 Story 必须点名本卡 `operationId`**，不能只丢整份 YAML
3. 目标应用与端形态见画像 §三。按[执行节奏](rules/execution-cadence.md)选择本次适用的规则。
4. 接口调用遵循[请求层约定](rules/api-client-conventions.md)，服务入口与成功判据见画像 §四。
5. **设计稿登记**：视觉项在 STORY-FE「设计稿」节登记稿件位置与状态；无稿才标 `UI: TBD`，不允许整卡视觉项全留空

### 三段输入一览

| Skill | 关键输入 | 产出 |
|-------|----------|------|
| story-splitting | 后端 OpenAPI + 契约版本 + Epic/PRD/原型 + **后端 Story 摘要** | STORY-FE-*.md（含「设计稿」节） |
| detail-design | 前端 Story + 后端 OpenAPI + 设计稿（按卡登记） + Rule | DD-FE-*.md |
| feature-coding | 前端 Story + 前端详设 + 后端 OpenAPI + Rule | 项目代码与测试 |

> 详设输入 = 上一段产出 + OpenAPI；编码输入 = 上两段产出 + OpenAPI。OpenAPI 贯穿三段，超大 `openapi.yaml` 须先查 `stories-index.md` / grep 定位本卡 `operationId` 行号再局部读取，严禁整文件通读。

---

## 执行节奏与子代理调度

调度、并行条件和收尾验证见 [执行节奏与子代理调度](rules/execution-cadence.md)。

- 主会话根据依赖、共享资源和契约版本安排单卡、同质卡合批或分段执行。
- 审查另派只读子代理，结论在对话里闭环，不落盘报告；审查期间可以起草下一张无依赖的卡。

---

## 前置准备

```text
1. Epic 编号：取自后端 docs/handoff/stories-index.md 中的 STORY-E{nn}-*（纯 UI 卡询问用户）
2. 后端契约：docs/handoff/openapi/{契约标识}.yaml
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
| **后端 OpenAPI** | 涉及接口时 | `docs/handoff/openapi/{契约标识}.yaml` | 接口字段/错误码/examples 唯一真相；拆卡时检索本页 `operationId` |
| **契约版本** | 涉及接口时 | `docs/handoff/VERSION` | tag 或 commit SHA；联调对齐 |
| **Epic / PRD / 原型** | ✅ 必须有（至少其一） | `docs/requirements/epics/`、`docs/prototype/` | 用户价值与页面范围 |
| **后端 Story 摘要** | ⭐ 强烈推荐 | 后端 `STORY-*` 的 §1 用户故事 + §2.3 前端职责 + 相关 AC/BR | 范围、职责边界、业务规则；**默认只读摘要，整卡作链接** |
| **完整后端详设（DD）** | ◯ 可选 | 后端 `DD-STORY-*` §5 摘录 | OpenAPI 不足时只发 §5；**不必默认发整卡** |
| **领域词表** | ◯ 降级 | `glossary/domain-glossary.md` | 术语一致 |
| **规则** | 按需 | [按应用选择规则](rules/execution-cadence.md) | 影响拆卡的平台能力 |

### 产出格式

每张 `STORY-FE-*` 必含四节：

```markdown
## 契约
| 项 | 值 |
|----|-----|
| OpenAPI 文件 | docs/handoff/openapi/{契约标识}.yaml |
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

契约：docs/handoff/openapi/{契约标识}.yaml @ {VERSION}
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
- 契约：docs/handoff/openapi/{契约标识}.yaml @ {VERSION}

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
| **后端 OpenAPI** | 涉及接口时 | `docs/handoff/openapi/{契约标识}.yaml` | 读 schema/examples 设计状态机与字段展示 |
| **契约版本** | 涉及接口时 | `docs/handoff/VERSION` | 与 Story 一致 |
| **设计稿** | ◯ 按 Story 卡登记 | `docs/prototype/{稿件}` | 视觉参考；卡上 `UI: TBD` 项不可猜样式 |
| **系统画像** | ✅ 必读 | `architecture/system-landscape.md` | 路由/分包/集成边界/成功判据 |
| **领域词表** | ◯ 降级 | `glossary/domain-glossary.md` | 术语一致 |
| **规则** | 按需 | [按应用选择规则](rules/execution-cadence.md) | 分层/请求/错误/性能约束 |

### 产出必含

1. 路由与页面（应用目录、路径、导航、跳转关系）
2. 组件树与 props（用到的 `components/`）
3. 页面状态机（加载/空/错/成功 + 更新时机）
4. **AC → operationId 映射表**（核心）
5. 错误展示（失败分支的 Toast/Modal/跳转，对齐画像 §四）
6. 性能关注（倒计时/长列表/分包）
7. 设计稿追溯（沿用 Story 卡「设计稿」节登记并逐条核对）

### 提示词示例

```text
/frontend-detail-design

Story：@docs/requirements/{Epic编号}/STORY-FE-{Epic编号}-{序号}-{slug}.md
契约：docs/handoff/openapi/{契约标识}.yaml @ {VERSION}
设计稿：@docs/prototype/{稿件文件}（按 STORY-FE「设计稿」节登记）

请出 DD-FE-{Epic编号}-{序号}，含：
- 页面状态机（loading / empty / error / success）
- AC→operationId 映射表（{operationIdA}）
- 错误展示（鉴权失败由请求层统一处理；其余业务失败按画像 §四 展示）
- 性能关注（有效渲染、异步状态与资源释放）
- 组件拆分（跨页复用抽入 components/{comp}/）
```

---

## 编码

> Skill：`frontend-feature-coding`

### 何时用

- Story + 详设就绪，开始写代码
- 需求变更后同步实现（变更先由后端按 `backend/USAGE.md`「需求变更」分大小、改契约、重发 handoff；前端按新的 handoff 改卡再编码）

### 输入

| 输入 | 必须？ | 来源 | 说明 |
|------|--------|------|------|
| **前端 Story** | ✅ 必须 | `docs/requirements/{Epic编号}/STORY-FE-*.md` | AC + 本卡 operationId 范围 |
| **前端详设** | ✅ 必须 | `docs/design/{Epic编号}/DD-FE-*.md` | 页面状态机、组件树、AC→operationId 映射 |
| **后端 OpenAPI** | 涉及接口时 | `docs/handoff/openapi/{契约标识}.yaml` | 字段/错误码/examples；**不发明字段** |
| **契约版本** | 涉及接口时 | `docs/handoff/VERSION` | 与 Story/详设一致 |
| **系统画像** | ✅ 必读 | `architecture/system-landscape.md` | 分层/集成边界/成功判据 |
| **规则** | 按需 | [按应用选择规则](rules/execution-cadence.md) | 目录/性能/请求/错误 |
| **代码审查规则** | ✅ 必读 | `rules/code-review.md` | 步骤 7 的档位/分级/批量读与对话闭环 |
| **实现范围** | ◯ 可选 | 提示词指定 | 全 Story / 指定页 / 指定层 / 指定 AC |
| **领域词表** | ◯ 降级 | `glossary/domain-glossary.md` | 术语一致 |

### 流程

```text
1. 加载 STORY-FE + DD-FE + 画像 + Rule；按 Story「设计稿」节对照稿件（`UI: TBD` 项向用户要稿，不猜样式）；超大 OpenAPI 先定位本卡 `operationId` 行号再局部读取
2. 契约对齐：确认本卡 operationId，核对局部 schema/examples
3. TDD：先写 services/utils 或核心状态逻辑单测，再写页面/组件
4. 实现：页面只调 services / 统一请求层，不直接发裸请求
5. 按目标平台核对性能、权限与资源清理
6. 按执行节奏第 2 条分层验证，预览并核对关键 AC
7. 代码审查与收尾按 [代码审查规则](rules/code-review.md) 和 [执行节奏](rules/execution-cadence.md) 执行。
```

---

## 缺陷修复

联调、测试或上线后发现已有功能偏离预期时，用 [frontend-bugfix](skills/frontend-bugfix/SKILL.md)。可以直接描述现象或附截图，无需先补卡和详设。

> 用 frontend-bugfix 修复列表翻页后筛选条件丢失的问题。

当前任务自测或审查发现的问题，直接在原任务续修。

---

## 端到端流程示例

### 第 1 段：拆卡

```text
/frontend-story-splitting
后端 Story：STORY-{Epic编号}-{序号}（摘要：{业务意图与前端职责}）
契约：docs/handoff/openapi/{契约标识}.yaml @ {VERSION}
operationId：{operationIdA}
拆 STORY-FE-{Epic编号}-{序号}，AC 用 Given/When/Then，字段认 OpenAPI examples。
```

### 第 2 段：详设

```text
/frontend-detail-design
Story：@docs/requirements/{Epic编号}/STORY-FE-{Epic编号}-{序号}-{slug}.md
契约：docs/handoff/openapi/{契约标识}.yaml @ {VERSION}
设计稿：@docs/prototype/{稿件文件}
出 DD-FE-{Epic编号}-{序号}，含页面状态机 + AC→operationId 映射表 + 错误展示 + 性能关注。
```

### 第 3 段：编码

```text
/frontend-feature-coding 实现 STORY-FE-{Epic编号}-{序号}
@docs/requirements/{Epic编号}/STORY-FE-{Epic编号}-{序号}-{slug}.md
@docs/design/{Epic编号}/DD-FE-{Epic编号}-{序号}-{slug}.md
契约：docs/handoff/openapi/{契约标识}.yaml @ {VERSION}
仅实现本卡 operationId：{operationIdA}；不引入其它 operationId。
```

---

## 提示词通用模板

```text
{skill 名} {动作} {Story 编号}

@{Story 路径}
@{详设路径}            ← 编码段必填
契约：docs/handoff/openapi/{契约标识}.yaml @ {版本}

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
| 页面直接发请求 | 复用项目请求层 |
| 过期响应覆盖当前状态 | 核对请求顺序与页面生命周期 |
| 跨段越界（编码时改 Story/OpenAPI） | 先回 story-splitting/detail-design |
| 401 在页面处理 | 统一由请求层处理 |
| 视觉 AC 一律标 `UI: TBD`、不登记设计稿 | 有稿登记 STORY-FE「设计稿」节；无稿才标 TBD |

---

## 文件落点速查

| 工件 | 路径 |
|------|------|
| 前端 Story | `docs/requirements/{Epic编号}/STORY-FE-{Epic编号}-{序号}-{slug}.md` |
| 前端详设 | `docs/design/{Epic编号}/DD-FE-{Epic编号}-{序号}-{slug}.md` |
| 后端 OpenAPI 副本 | `docs/handoff/openapi/{契约标识}.yaml` |
| 契约版本 | `docs/handoff/VERSION` |
| 设计稿 | `docs/prototype/…`（位置登记在 STORY-FE「设计稿」节） |
| 页面、组件、服务与测试 | 以目标应用画像 §三 和工程现有结构为准 |

---

## 延伸阅读

| 主题 | 文档 |
|------|------|
| AI 入口 | [frontend/README.md](README.md) |
| 方法论总览 | [docs/methodology/readme.md](docs/methodology/readme.md) |
| 系统画像 | [architecture/system-landscape.md](architecture/system-landscape.md) |
| 平台工程与性能 | [按应用选择规则](rules/execution-cadence.md) |
| 请求层 | [rules/api-client-conventions.md](./rules/api-client-conventions.md) |
| 错误展示 | [rules/error-display-conventions.md](./rules/error-display-conventions.md) |
| Skill：拆卡 | [skills/frontend-story-splitting/SKILL.md](./skills/frontend-story-splitting/SKILL.md) |
| Skill：详设 | [skills/frontend-detail-design/SKILL.md](./skills/frontend-detail-design/SKILL.md) |
| Skill：编码 | [skills/frontend-feature-coding/SKILL.md](./skills/frontend-feature-coding/SKILL.md) |
