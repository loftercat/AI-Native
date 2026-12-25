---
name: frontend-feature-coding
description: >-
  将 STORY-FE + 详设 + OpenAPI 落地为可运行微信小程序代码：按 TDD 编写页面/组件/services
  与测试，支持全新实现、增量补全、需求变更后同步。用于前端功能编码、Story 实现、
  按详设编码、按 AC 写测试与实现等场景。不改 OpenAPI、不直连后端域。
---

# 前端功能编码（Story + 详设 → 小程序 + 测试）

以 STORY-FE + 详设 + OpenAPI 为输入，在 Story 范围内**一体化 TDD**（先写/补测试，再写/修页面/组件），
产出 `pages/`/`components/`/`services/`/`api/` 代码与测试，Story 范围内测试全绿后交付。

## 1. 定位与边界

- **做什么**：Story 范围内页面/组件/services/api + 测试一体化 TDD
- **不做**：需求拆解（`frontend-story-splitting`）、详设从零编写（`frontend-detail-design`）
- **不做**：改 OpenAPI、改 Story 需求正文（仅完成放行时更新当前 `STORY-FE` 表头 `状态` 为「已完成」）、直连后端域、改 Rule
- **不做**：改**非当前 Story** 的详设

> 开工前按 [执行节奏](../../rules/execution-cadence.md)「子代理调度规范」第 1、2 条核对执行者、在办任务与可推进范围，沿用有效分工。

## 2. 输入

- **必备**：STORY-FE 需求卡
- **必备**：详设 `DD-FE-*.md`
- **涉及接口时必备**：OpenAPI（`docs/handoff/openapi/{后端服务标识}.yaml` + `VERSION`）
- **可选**：实现范围（全 Story / 指定页 / 指定 AC）

### 触发示例

```text
/frontend-feature-coding 实现 STORY-FE-{Epic编号}-{序号}
@docs/requirements/{Epic编号}/STORY-FE-{Epic编号}-{序号}-*.md
@docs/design/{Epic编号}/DD-FE-{Epic编号}-{序号}-*.md
```

## 3. 流程

### 步骤 1：加载上下文

- STORY-FE、DD-FE、系统画像，涉及接口时加载 OpenAPI
- 按 STORY-FE「设计稿」节加载稿件对照；标 `UI: TBD` 的项不猜样式，向用户要稿或确认
- Rule：`rules/miniprogram-project.md`、`rules/miniprogram-performance.md`、`rules/api-client-conventions.md`、`rules/error-display-conventions.md`

### 步骤 2：契约对齐（涉及接口时）

- 确认本卡 `operationId` 范围（来自 Story §本卡 API 范围）
- 超大 `openapi.yaml` 须先定位本卡 `operationId` 行号再按行号局部读取 对应 schema / examples（**严禁整文件通读**），确认字段名、错误码
- **不**发明字段；与 `api/generated/` 或 `api/http.js` 对齐

### 步骤 3：TDD（先测试）

- `services/`、`utils/`、纯逻辑：jest 单测（优先）
- 页面/组件：开发者工具预览 + 关键交互手测；复杂状态可用组件测试
- 测试命名：`{file}.test.js`，与被测同目录或 `__tests__/`

### 步骤 4：实现

按详设分层：

```text
pages/{page}/        页面四同名文件（js/wxml/wxss/json）
  └─ 调 services/ 或 api/，不直接 wx.request
components/{comp}/   自定义组件
services/{domain}/   业务封装（调 api/generated 或 api/http.js）
api/http.js          统一请求层（code/401/baseUrl）
api/generated/       OpenAPI client（可选）
```

### 步骤 5：性能自检（`rules/miniprogram-performance.md`）

- setData 合并、低频、单次 < 256KB
- `onUnload` 解绑 `wx.on*`、清定时器、清全局引用
- 长列表分页/虚拟列表
- 倒计时不用 `setInterval` + 高频 setData

### 步骤 6：分层验证（对齐 `rules/execution-cadence.md`「执行节奏」）

- 执行者按 [执行节奏](../../rules/execution-cadence.md) 第 2 条做局部快测和必要的共享层烟雾验证，命令按项目画像映射。
- 预览与交互核对（小程序开发者工具预览，或按项目栈执行本地预览），Story 范围内 AC 逐条对照

### 步骤 7：独立代码审查（联调/提测前）

- 局部快测与 AC 对照通过后，按实际变更核对画像。只回写本卡已由代码、配置或已交接契约确认的项目事实，注明路径或版本。保留无关占位，不根据页面实现推断后端契约。主会话按 [代码审查规则](../../rules/code-review.md) 组织本卡或本批送审。
- 主会话按 [执行节奏](../../rules/execution-cadence.md) 第 1、2、6 条组织收尾验证。审查闭环、收尾验证通过后，统一将本卡或本批 `STORY-FE` 表头状态更新为「已完成」，才可联调或提测。

## 4. 验收

- Story 范围 AC 全绿
- 未引入非本卡 `operationId`
- 未发明 API 字段
- `onUnload` 清理完整
- 只改本卡或本批相关文件，画像变更可追溯到本次差异。
- 独立只读代码审查已在对话内闭环且结论通过（L0 除外，需说明跳过原因；严禁落盘 `docs/reviews/` 报告），且当前 `STORY-FE` 表头 `状态` 已更新为「已完成」

## 5. 需求变更

1. 后端 OpenAPI 变更 → 同步 `docs/handoff/` + `VERSION`
2. 读 Story 变更记录 → 改测试 → 改实现
3. 接口/字段变更 **必须先确认 OpenAPI 已更新**

## 6. 反模式

- 页面直接 `wx.request`
- 自行定义后端字段名
- `onUnload` 不解绑监听/不清定时器（内存泄漏）
- `setInterval` 倒计时 + 每秒 `setData`
- 引入非本卡 `operationId`
- 改 OpenAPI / Story 卡 / Rule
