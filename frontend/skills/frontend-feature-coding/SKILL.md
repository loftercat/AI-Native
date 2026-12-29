---
name: frontend-feature-coding
description: >-
  将前端 Story 和详设按项目技术栈实现为页面、组件和测试。用于新功能、增量补全和需求变更。
  采用 TDD，涉及接口时核对 OpenAPI。独立缺陷用 frontend-bugfix。
---

# 前端功能编码（Story + 详设 → 实现 + 测试）

以 STORY-FE、详设和适用的契约为输入，在 Story 范围内**一体化 TDD**（先写/补测试，再写/修页面/组件），
按项目目录产出代码与测试，Story 范围内测试全绿后交付。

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
- 按[执行节奏「按应用选择规则」](../../rules/execution-cadence.md)加载本卡适用规范。

### 步骤 2：契约对齐（涉及接口时）

- 确认本卡 `operationId` 范围（来自 Story §本卡 API 范围）
- 超大 `openapi.yaml` 须先定位本卡 `operationId` 行号再按行号局部读取 对应 schema / examples（**严禁整文件通读**），确认字段名、错误码
- **不**发明字段；与项目生成的客户端或统一请求层对齐

### 步骤 3：TDD（先测试）

- 用项目现有工具先写能捕获目标行为的逻辑或组件测试，沿用项目测试命名与目录。
- 页面交互按 AC 明确初始状态、操作和预期结果，按平台选用自动化或可复验的预览步骤。

### 步骤 4：实现

按详设和目标应用结构实现页面、组件与状态逻辑，涉及接口时复用业务封装和统一请求层。

### 步骤 5：性能自检

按适用的平台规则核对渲染频率、资源清理、长列表和异步响应。仅检查本卡涉及的场景。

### 步骤 6：分层验证（对齐 `rules/execution-cadence.md`「执行节奏」）

- 执行者按 [执行节奏](../../rules/execution-cadence.md) 第 2 条做局部快测和必要的共享层烟雾验证，命令按项目画像映射。
- 在目标运行环境预览并核对关键交互，Story 范围内 AC 逐条对照

### 步骤 7：独立代码审查（联调/提测前）

- 局部快测与 AC 对照通过后，按实际变更核对画像。只回写本卡已由代码、配置或已交接契约确认的项目事实，注明路径或版本。保留无关占位，不根据页面实现推断后端契约。主会话按 [代码审查规则](../../rules/code-review.md) 组织本卡或本批送审。
- 主会话按 [执行节奏](../../rules/execution-cadence.md) 第 1、2、6 条组织收尾验证。审查闭环、收尾验证通过后，统一将本卡或本批 `STORY-FE` 表头状态更新为「已完成」，才可联调或提测。

## 4. 验收

- Story 范围 AC 全绿
- 未引入非本卡 `operationId`
- 未发明 API 字段
- 退出或卸载时资源清理完整
- 只改本卡或本批相关文件，画像变更可追溯到本次差异。
- 独立只读代码审查已在对话内闭环且结论通过（L0 除外，需说明跳过原因；严禁落盘 `docs/reviews/` 报告），且当前 `STORY-FE` 表头 `状态` 已更新为「已完成」

## 5. 需求变更

1. 后端 OpenAPI 变更 → 同步 `docs/handoff/` + `VERSION`
2. 读 Story 变更记录 → 改测试 → 改实现
3. 接口/字段变更 **必须先确认 OpenAPI 已更新**

## 6. 反模式

- 页面绕过统一请求层
- 自行定义后端字段名
- 未清理监听与定时器，或过期响应覆盖当前页面状态
- 引入非本卡 `operationId`
- 改 OpenAPI / Story 卡 / Rule
