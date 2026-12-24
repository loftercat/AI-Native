# STORY-{Epic编号}-{序号}-{slug}

| 字段 | 值 |
|------|-----|
| Epic | {Epic编号} |
| 状态 | 草稿 / 评审中 / 已确认 / 已完成（「已确认」= 独立只读审查 Blocker=0 且对话闭环通过，见 [rules/story-review.md](../../../AI-Native/backend/rules/story-review.md)；「已完成」= 代码与 IT 经独立审查闭环且全量门禁全绿；严禁落盘 `docs/reviews/` 报告） |
| 实现波次 | W0 Foundation / W1 主链路 / W2 扩展 / W3 低耦合 |
| 来源 | {Epic / PRD} · {HLD 建议 Story 若有} · 原型「{工程名}」`{主 HTML 路径或在线画布页面}`（如 `{主页面}.html`，墨刀等在线原型写页面名或链接） |
| 复杂度 | 简单 / 中等 / 高复杂 |
| 风险 | 高（R1/R2…，命中的条件）/ 低 / 低·抽检（判法见 [artifact-review.md](../../../AI-Native/backend/rules/artifact-review.md) §七；用户改过的加「用户确认」） |
<!-- arch:microservices -->
| 服务/模块 | {project}-gateway / {project}-bff-app / {project}-bff-admin / {project}-{domain-a} / {project}-{domain-b} / {project}-adapter / {project}-common / 集成 |
<!-- arch:monolith -->
| 服务/模块 | {project}-module-{domain-a} / {project}-module-{domain-b} / 适配模块 / 共享模块 / 集成 |
<!-- arch:end -->

## 1. 用户故事

作为 **{角色}**，我想 **{意图}**，以便 **{价值}**。

## 2. 范围

### 2.1 目标

- 

### 2.2 非目标

- 

## 3. 业务规则（BR）

> 简单 Story 可省略；跨 Story 共享 BR 在依赖链最上游定义，其他 Story 用 `STORY-xxx.BRn` 引用。

| 编号 | 规则 | 备注 |
|------|------|------|
| BR-01 | | |

## 4. 验收标准（AC）

> 格式见 `rules/story-ac-conventions.md`。失败类须写具体用户可见文案。  
> 落盘前按 [ac-completeness-checklist.md](../../../AI-Native/backend/skills/story-splitting/references/ac-completeness-checklist.md) 补全异常/边界 AC（主路径、BR 失败语义、参数校验、查询类输入规范化等）。

### AC-01：{标题}

- **Given** 
- **When** 
- **Then** 

## 5. 依赖与追溯

> 阻塞依赖与消费方须区分（见 story-splitting §5.6）。同一 Epic 的阻塞上游序号必须小于本卡。涉及外仓时按 [执行节奏](../../../AI-Native/backend/rules/execution-cadence.md) 调度第 5 条添加跨仓依赖行。

| 类型 | 引用 |
|------|------|
| 原型页 | `{主 HTML 或在线画布页面}` — 对齐检查见 story-splitting §5.4 |
| **阻塞依赖 Story** | `STORY-{Epic编号}-{序号}-{slug}`（无此前置不可验收本卡） |
| **消费方 Story** | `STORY-{Epic编号}-{序号}-{slug}`（本卡产出被其使用；本卡序号更小） |
| 后续 Story（同旅程） | |
| 引用 BR | `STORY-xxx.BRn` |
| 交付计划 | [README-{Epic编号}-交付计划.md](README-{Epic编号}-交付计划.md) |
| 系统画像 | [system-landscape.md](../../../AI-Native/backend/architecture/system-landscape.md) |

## 6. 测试关注点（可选）

> QA 风险提醒，不必每条对应 AC。简单 Story 可省略。

- 

## 7. 变更记录

| 日期 | 变更 | 作者 |
|------|------|------|
| | | |

## 8. AI 推断项（若有）

| 项 | 推断内容 | 依据 |
|----|----------|------|
| | `[AI推断]` | |
