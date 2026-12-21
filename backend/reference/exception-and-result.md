# 异常处理与统一响应（实践指南）

<!-- arch:microservices -->
> **选型驱动**：本指南只沉淀微服务下的异常处理通用实践；具体对外/对内返回结构、跨服务错误码传递策略与公共基础库坐标，一律以 [system-landscape.md](../architecture/system-landscape.md) §3.7（及 §5.4 **P-4**）和 [standards/response-and-errors.md](../standards/response-and-errors.md) 为准。
<!-- arch:monolith -->
> **选型驱动**：本指南只沉淀单体下的异常处理通用实践；具体返回结构、调外部系统时对方错误码的处理策略与公共基础库坐标，一律以 [system-landscape.md](../architecture/system-landscape.md) §3.7（及 §5.4 **P-4**）和 [standards/response-and-errors.md](../standards/response-and-errors.md) 为准。
<!-- arch:end -->

---

## 1. 为何不重复造轮子

<!-- arch:microservices -->
若项目已引入公司级或团队级公共基础库（见画像 §3.7），各微服务与 `{project}-common` 只负责复用其统一响应、业务异常、错误码接口与全局异常处理器，**禁止**新建同名封装类导致跨服务反序列化与错误识别分裂。
<!-- arch:monolith -->
若项目已引入公司级或团队级公共基础库（见画像 §3.7），各模块与共享模块只负责复用其统一响应、业务异常、错误码接口与全局异常处理器，**禁止**新建同名封装类导致同一个进程里出现两套响应与异常。
<!-- arch:end -->

---

## 2. 依赖分层原则

<!-- arch:microservices -->
- **`*-api` 契约模块**：仅引入核心契约依赖（`{groupId}:{common-core}`），用于定义服务错误码枚举与分页/响应 DTO，不引入 Web 容器或数据库依赖。
- **独立启动服务（各 BFF 与各领域服务 `*-impl`）**：引入 Web/协议异常处理依赖（`{groupId}:{common-web}`），确保各自的全局异常处理器与远程解包拦截器独立生效。
<!-- arch:monolith -->
- **模块 `api/`**：只依赖核心契约（`{groupId}:{common-core}`），用于定义模块错误码枚举与分页/响应 DTO，不依赖 Web 容器或数据库。
- **制品（启动模块）**：引入 Web 异常处理依赖（`{groupId}:{common-web}`），全局异常处理器只在制品里注册一次，对所有模块生效。
<!-- arch:end -->

---

## 3. 分层职责

| 层级 | 成功 | 失败 |
|------|------|------|
<!-- arch:microservices -->
| **BFF 对外 Controller** | 按画像 §3.7 包装或返回 VO | 不 `try/catch` 业务异常；异常上浮给全局处理器 |
| **领域微服务内部入口** | 按画像 §3.7（P-4）与 §5.4（P-2）返回 | 抛 `{BizException}({Domain}ErrorCode.…)` |
| **远程调用封装层（`client/`）** | 统一解包下游响应 | 统一将下游失败还原为 `{BizException}`（透传或映射按 P-4） |
<!-- arch:monolith -->
| **对外 Controller** | 按画像 §3.7 包装或返回 VO | 不 `try/catch` 业务异常；异常上浮给全局处理器 |
| **Service / 模块 `api/` 实现** | 直接返回 DTO（进程内调用不包装） | 抛 `{BizException}({Domain}ErrorCode.…)`；调用方模块不拦截，直接向上传 |
| **外部系统调用封装层（`client/`）** | 统一解包对方响应 | 统一将对方失败还原为 `{BizException}`（透传或映射按 P-4） |
<!-- arch:end -->
| **全局异常处理器** | — | 统一转换为标准失败响应，屏蔽内部堆栈 |

---

## 4. 错误码号段治理（画像 §3.7）

| 层级 | 定义位置 | 说明 |
|------|----------|------|
| 系统级错误码 | 公共基础库 `{SystemErrorCode}` | 鉴权失败、无权限、参数非法、内部错误、远程服务不可用 |
<!-- arch:microservices -->
| 入口守卫错误码 | `{project}-common` `{GuardErrorCode}` | BFF 参数守卫，禁止 Controller 硬编码数字或文案 |
| 领域服务业务码 | 各 `{domain}-api` `{Domain}ErrorCode` | 按画像 §3.7 分配的独立号段，严禁跨服务抢号段 |
<!-- arch:monolith -->
| 入口守卫错误码 | 共享模块 `{GuardErrorCode}` | Controller 参数守卫，禁止 Controller 硬编码数字或文案 |
| 模块业务码 | 各模块 `api/` 下的 `{Domain}ErrorCode` | 按画像 §3.7 分配的独立号段，严禁模块之间抢号段 |
<!-- arch:end -->

Story AC 的失败提示文案必须与错误码枚举的默认文案或映射规则保持一致。

---

<!-- arch:microservices -->
## 5. 微服务跨服务错误传播参考（按画像 §3.7 / §5.4 P-4 选定）

| 选型模式 | 实践要点 |
|----------|----------|
| **统一包装体 + 透传下游码**（参考方案 A） | 对外 BFF 与内部 HTTP 均返回统一包装体 `{Result<T>}`；下游失败时由调用方统一 Decoder / Filter 还原为 `{BizException}(code, message)` 并默认透传下游业务码，必要时按场景映射 |
| **裸 DTO + HTTP 状态码**（参考方案 B） | 内部接口成功直接返回 DTO，失败返回 `4xx/5xx` + 标准错误体；由调用方 `ErrorDecoder` 解析并转为本服务或下游 `{BizException}` |
| **RPC 异常传播**（若画像 P-2 选 Dubbo/gRPC） | 由统一 RPC Filter 序列化业务错误码与消息，调用方还原为 `{BizException}` |
<!-- arch:monolith -->
## 5. 错误传播参考（按画像 §3.7 / §5.4 P-4 选定）

| 场景 | 实践要点 |
|----------|----------|
| **模块之间** | 进程内调用，被调模块抛的 `{BizException}` 原样向上传到全局异常处理器；调用方只在需要换成自己的错误语义时才捕获并改抛 |
| **调外部系统，对方返回业务失败** | 在 `client/` 解包层统一还原为 `{BizException}`；对方错误码是透传还是映射成本项目的码，按画像 P-4「下游错误码策略」 |
<!-- arch:end -->
| **网络/超时/5xx 故障** | 统一归入远程调用失败类错误（如 `REMOTE_SERVICE_ERROR`），禁止伪装成业务成功 |

---

## 6. 反模式

<!-- arch:microservices -->
- 在 `{project}-common` 或各服务中重复造与公共基础库同名的响应/异常类
<!-- arch:monolith -->
- 在共享模块或各业务模块中重复造与公共基础库同名的响应/异常类
<!-- arch:end -->
- Controller / 内部远程入口内 `catch (BizException e)` 手工拼失败响应
- 在业务 Service 中散落手写解析下游 HTTP 状态码或 JSON 错误体（应统一收拢到远程客户端解包层）
<!-- arch:microservices -->
- 在系统级错误码枚举中硬塞各微服务的业务码
<!-- arch:monolith -->
- 在系统级错误码枚举中硬塞各模块的业务码
<!-- arch:end -->
- 用纯字符串消息抛业务异常而不指定明确错误码枚举

写操作幂等与防重见 [idempotency-guide.md](./idempotency-guide.md)。
