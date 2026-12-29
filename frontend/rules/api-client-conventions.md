# 请求层与 OpenAPI Client 约束

> 契约唯一真相：`docs/handoff/openapi/{契约标识}.yaml`（以 [architecture/system-landscape.md](../architecture/system-landscape.md) §四 为准）。
> 后端 OpenAPI 约定见后端仓 `skills/detail-design/references/openapi-conventions.md`。

## 1. 统一请求层

所有请求复用目标应用的统一请求层。页面和组件通过业务封装或客户端调用，不直接拼接地址、注入凭证或解析协议。

- 从项目环境配置读取服务地址。按画像 §四 和契约核对请求参数、响应结构和成功判据，区分 HTTP 状态与业务码。
- 按项目鉴权机制统一处理凭证及失效响应，不在页面重复登录或重试。避免并发刷新、循环重试和重复提交。
- 统一处理超时、网络失败及业务失败，保留契约约定的错误信息，日志不输出凭证和敏感数据。用户提示按[错误展示](error-display-conventions.md)处理。

## 2. OpenAPI Client（可选但推荐）

### 生成

- 工具选型（任一）：`openapi-typescript-codegen` / `orval` / 手写封装
- 输入：`docs/handoff/openapi/{契约标识}.yaml`（见画像 §四）
- 输出到项目约定的生成目录，方法名与 `operationId` 一致
- 何时跑：契约更新时手动 / commit hook / CI

### 封装

- 生成的客户端接入项目统一请求层，按操作调用，业务代码不手写 path / method。
- 切换环境通过项目配置选择入口，禁止硬编码服务地址。
