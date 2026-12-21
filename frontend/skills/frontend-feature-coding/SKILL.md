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

> **执行位置红线**：承担 **≥ 1 张 Story 编码/测试**或连续推进多卡/多 Epic 时，**主会话严禁直接编写源码或单测**，须由主会话按 [execution-cadence.md](../../rules/execution-cadence.md)「子代理调度规范」的 **3 档粒度**派发执行子代理运行本 Skill，并发消息复用原代理完成审查修复（豁免项见同一文件）。

## 2. 输入

- **必备**：STORY-FE 需求卡
- **必备**：详设 `DD-FE-*.md`
- **必备**：OpenAPI（`docs/handoff/openapi/{后端服务标识}.yaml` + `VERSION`）
- **可选**：实现范围（全 Story / 指定页 / 指定 AC）

### 触发示例

```text
/frontend-feature-coding 实现 STORY-FE-{Epic编号}-{序号}
@docs/requirements/{Epic编号}/STORY-FE-{Epic编号}-{序号}-*.md
@docs/design/{Epic编号}/DD-FE-{Epic编号}-{序号}-*.md
```

## 3. 流程

### 步骤 1：加载上下文

- STORY-FE、DD-FE、OpenAPI、系统画像
- 按 STORY-FE「设计稿」节加载稿件对照；标 `UI: TBD` 的项不猜样式，向用户要稿或确认
- Rule：`rules/miniprogram-project.md`、`rules/miniprogram-performance.md`、`rules/api-client-conventions.md`、`rules/error-display-conventions.md`

### 步骤 2：契约对齐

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

> 命令按项目画像与工程 Rule 映射：纯 JS 小程序对应受影响 jest 单测 + 开发者工具预览/构建；TS / Web 项目对应 `typecheck + lint + test + build`。

- **编码与 L3 修复期（局部快测，保 5 分钟 Cache TTL）**：只跑受影响单测/组件测试 + 增量 lint/typecheck（控在 10–60s 内），**严禁改局部问题就无过滤全跑全仓 E2E 或全量生产打包**；Windows PowerShell 传含 `.` / `,` / `*` 的参数与路径须加双引号
- **改共享基建烟雾自检**：若改动公共请求层（`api/http`）、鉴权/权限逻辑、全局壳层/布局、共享组件或 OpenAPI 生成类型，须先跑 1 次全量静态/类型检查 + 1 个下游典型页面测试，防止收尾全量构建连环返工
- 预览与交互核对（小程序开发者工具预览，或按项目栈执行本地预览），Story 范围内 AC 逐条对照

### 步骤 7：独立代码审查（联调/提测前）

- **触发**：步骤 6 局部快测与 AC 对照通过后、联调/提测前，本卡改动先本地提交；提交与送审的先后以 [frontend/rules/code-review.md](../../rules/code-review.md) 开头一条为准。
- **规则**：[code-review.md](../../rules/code-review.md)（前端线专用）。
- **动作**：按规则 §三 给全输入（档位、STORY-FE/AC、分组变更文件清单、DD-FE/局部 OpenAPI/VERSION、测试与预览结果、关注点）；独立只读审查人（新会话 / 只读审查子代理 / 人，首 2–3 轮并行读 6–10 个文件，**严禁重跑 `validate-skills.sh` 或全量构建**）在对话 / 子代理消息内返回 findings 与结论，主会话通过消息交由原实现代理定向修复闭环，**严禁创建或落盘 `docs/reviews/` 下的任何审查报告文件**。
- **闭环**：L1=P0/P1；L2=P0/P1 + 正确性/安全 P2；L3=P0–P2；不默认复审，仅 L3 且第 1 轮有 P0 或触及核心逻辑/契约的 P1 修复时差量复审一次（**与收尾全量构建/测试同步并行**）；连续 2 轮交还人工。
- **审查重点**：operationId 范围、字段只认 OpenAPI、页面不直接发请求、请求层/错误码、页面状态机、错误展示、`setData`/性能、`onUnload` 清理、设计稿还原（对照 STORY-FE「设计稿」节；纯 UI 卡为重点项）。
- **放行与 Story 状态收尾**：对话内审查结论「通过」、达到该档位闭环门槛，且收尾唯一 1 次全量门禁（按项目画像与工程 Rule 映射：纯 JS 小程序对应 `npm test` + lint/预览核对；TS / Web 项目对应 `typecheck + lint + test + build`）与 `validate-skills.sh --quiet-tick` 全绿后，将当前 `STORY-FE` 表头 `状态` 更新为「已完成」（仅改表头不改需求正文；档位 A/B 合批执行时于本批收尾统一跑 1 次全量门禁与校验器，并批量更新本批 `STORY-FE` 状态），才可联调/提测。
- **L0 例外**：文档/路径/重命名/机械移动不送审，回复说明自动门禁结果。

## 4. 验收

- Story 范围 AC 全绿
- 未引入非本卡 `operationId`
- 未发明 API 字段
- `onUnload` 清理完整
- diff 小，未改非本 Story 文件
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
