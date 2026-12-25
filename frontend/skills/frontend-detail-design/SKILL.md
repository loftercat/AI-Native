---
name: frontend-detail-design
description: >-
  将前端 Story（STORY-FE-*）+ OpenAPI 落地为页面详设：页面状态机、组件树、
  AC→operationId 映射、路由、错误展示。产出 DD-FE-*.md，供 feature-coding 直接消费。
  不改 OpenAPI、不写页面代码。
---

# 前端详设（frontend-detail-design）

## 1. 定位

**把 STORY-FE + OpenAPI 转成页面详设：路由、组件树、状态机、AC→operationId 映射、错误展示。不改 Story 卡、不写页面代码。**

> 开工前按 [执行节奏](../../rules/execution-cadence.md)「子代理调度规范」第 1、2 条核对执行者、在办任务与可推进范围，沿用有效分工。

## 2. 何时触发

- `STORY-FE` 表头 `状态` 已置「已确认」（简单卡经人工确认、复杂卡经轻量只读核对闭环），需出页面详设
- 用户要求写 `docs/design/{Epic编号}/DD-FE-*.md`

**不触发**：Story 拆解（`frontend-story-splitting`）、页面代码（`frontend-feature-coding`）。

## 3. 前置加载

| # | 资产 | 路径 |
|---|------|------|
| 1 | STORY-FE | `docs/requirements/{Epic编号}/STORY-FE-*.md` |
| 2 | OpenAPI（涉及接口时） | `docs/handoff/openapi/{后端服务标识}.yaml` + `VERSION`，按 [执行节奏](../../rules/execution-cadence.md) 调度规范第 1 条核对依赖。超大 YAML 仅按本卡 `operationId` 行号局部读取 |
| 3 | 系统画像 | `architecture/system-landscape.md` |
| 4 | 设计稿 | 按 STORY-FE「设计稿」节登记的位置（`docs/prototype/`）或 handoff |
| 5 | Rule | `rules/miniprogram-project.md`、`rules/api-client-conventions.md`、`rules/error-display-conventions.md`、`rules/miniprogram-performance.md` |

## 4. 详设必含

> **精简约定（目标 200–350 行）**：聚焦元信息、路由、组件 props/事件、页面状态机、AC→`operationId` 映射、错误分支、性能与设计稿追溯；**严禁在详设中粘贴大段完整页面模板或样板实现代码**。核对与确认按 [执行节奏](../../rules/execution-cadence.md) 第 4 条及调度规范第 2 条。

### 4.0 元信息表头（必含）

```markdown
| 字段 | 值 |
|------|-----|
| Epic | {Epic编号} |
| 状态 | 草稿 |
| 对应 Story | STORY-FE-{Epic编号}-{序号}-{slug}.md |
| 契约版本 | `{tag 或 commit SHA}`（纯 UI 填「不适用」） |
```

### 4.1 路由与页面

- 页面路径（`pages/xxx`）
- 是否分包、分包路径
- tabBar 归属
- 页面间跳转关系

### 4.2 组件树与 props

- 页面用到的自定义组件（`components/`）
- 组件 props / 触发事件
- 跨页复用标注

### 4.3 页面状态机

- 加载 / 空 / 错 / 成功
- 各状态触发条件与展示
- 与 `setData` 的关系（合并、低频）

### 4.4 AC → operationId 映射表

| AC | operationId | Method | Path | 成功展示 | 失败展示 |
|----|-------------|--------|------|----------|----------|

- 每条 API 相关 AC 必须映射到具体 `operationId`
- 成功/失败分支引用 OpenAPI `examples`

### 4.5 错误展示

- 按画像 §四 约定的成功判据处理失败分支（Toast / Modal / 跳转）
- 401 统一由 `http.js` 处理（页面不感知）
- 领域业务码按 Story AC 展示 `message`（对齐后端画像 §3.7）

### 4.6 性能关注

- 倒计时/动画实现方式（避免高频 setData）
- 长列表（虚拟列表 / 分页）
- 分包加载点

### 4.7 设计稿追溯

- 沿用 STORY-FE「设计稿」节的登记（稿件位置 + 状态），逐条核对一致；不一致时停下问用户，不自行改卡
- 条目为 `无 → UI: TBD` 的按无稿处理；STORY-FE 未登记的：有稿列 `docs/prototype/` 文件名并注明「详设补登」；无稿标 `UI: TBD`

## 5. 不做

- 改 Story 卡正文
- 写页面/组件代码（`frontend-feature-coding`）
- 重新定义 API 字段/错误码
- 改 OpenAPI

## 6. 输出路径

`docs/design/{Epic编号}/DD-FE-{Epic编号}-{序号}-{slug}.md`

## 7. 反模式

- 详设里重新定义 API 字段（应认 OpenAPI）
- 无 AC→operationId 映射表
- 未考虑 setData 性能
- 把后端域逻辑写进前端详设
