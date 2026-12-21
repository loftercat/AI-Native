# 项目公共基础库登记与适配指南

> **定位**：按需补全指南（配合 [ONBOARDING.md](../../../ONBOARDING.md) 第 2、3 步）。
> 公共基础库的事实**只登记在画像 `§3.7` 一处**；`standards/response-and-errors.md` 与各 Skill 引用画像，不再另存一份速查。存量项目的坐标与核心类名由 `onboard.py draft` 从构建文件和源码探测后填入并标 `[待确认]`，本指南说明探测不到时怎么补。

---

## 一、AI 自动采集清单（不要求用户一次手填）

数据来源优先级：

1. 目标项目构建文件：`pom.xml` / parent POM → 公共库 Maven 坐标、版本属性、模块路径。
2. 公共库源码 / API 文档 / jar：统一响应体、业务异常、错误码接口、分页、全局异常处理器、ID 生成器的真实类与方法签名。
<!-- arch:microservices -->
3. 用户拍板：画像 §5.4 **P-4**（对外/对内响应形态、跨服务错误码透传或映射策略）与各微服务错误码号段分配。
<!-- arch:monolith -->
3. 用户拍板：画像 §5.4 **P-4**（对外响应形态、外部系统错误码透传或映射策略）与各模块错误码号段分配。
<!-- arch:end -->

| 信息 | 优先来源 | 缺失时 |
|------|----------|--------|
<!-- arch:microservices -->
| 对外/对内响应形态与下游错误码策略 | 用户拍板（画像 §5.4 P-4） | **阻断**：无法确定接口契约与 Feign/RPC 错误解包写法 |
<!-- arch:monolith -->
| 响应形态与下游错误码策略 | 用户拍板（画像 §5.4 P-4） | **阻断**：无法确定接口契约与外部 Client 的错误解包写法 |
<!-- arch:end -->
| 公共库坐标、版本属性与包根 | `pom.xml` / 源码 import（若项目自研封装则填本仓公共模块） | **阻断**：无法生成正确依赖与 import |
| 统一响应体 API 与成功判据（若采用包装体） | 公共库源码 / 文档 | **阻断**：无法判断 `code === ?` 与成功/失败构造方式 |
| 业务异常与错误码接口（`BizException` / `ErrorCode`） | 公共库源码 / 文档 | **阻断**：生成代码无法编译 |
| 分页请求/响应对象（如 `PageQuery` / `PageResult`） | 公共库源码 / 文档 | 记录待补或按项目约定写明 |
| 主键生成器（若画像 P-3 选用应用侧 ID 生成） | 公共库源码 / 文档 | **阻断**：写路径无法生成主键 |
<!-- arch:microservices -->
| 微服务错误码号段分配表 | 现有枚举扫描 / 用户拍板 | **阻断**：OpenAPI examples 与 `bugfix` 责任定位无依据 |
<!-- arch:monolith -->
| 模块错误码号段分配表 | 现有枚举扫描 / 用户拍板 | **阻断**：OpenAPI examples 与 `bugfix` 责任定位无依据 |
<!-- arch:end -->
| 全局异常处理与远程解包组件行为 | 公共库源码 / 文档 | 影响详设与单测断言 |

---

## 二、登记流程

### 步骤 1：提取与确认

<!-- arch:microservices -->
AI 扫描目标项目构建文件与公共库源码，整理出一份《公共基础库与错误码登记草案》（含坐标、核心类签名、成功判据、跨服务错误传播规则、各微服务号段表），标出缺失项交用户一次性确认。
<!-- arch:monolith -->
AI 扫描目标项目构建文件与公共库源码，整理出一份《公共基础库与错误码登记草案》（含坐标、核心类签名、成功判据、错误传播规则、各模块号段表），标出缺失项交用户一次性确认。
<!-- arch:end -->

### 步骤 2：写入画像 §3.7（唯一登记处）

<!-- arch:microservices -->
确认后，AI 只更新 `AI-Native/backend/architecture/system-landscape.md` 的 §3.7 与 §5.4 P-4：对外/对内响应形态、下游错误码策略、公共基础库锚点表（含响应体构造 API、业务异常构造器、分页 API 三行签名）与微服务错误码号段分配表。不碰任何 `skills/` 与 `rules/` 正文。
<!-- arch:monolith -->
确认后，AI 只更新 `AI-Native/backend/architecture/system-landscape.md` 的 §3.7 与 §5.4 P-4：响应形态、下游错误码策略、公共基础库锚点表（含响应体构造 API、业务异常构造器、分页 API 三行签名）与模块错误码号段分配表。不碰任何 `skills/`、`rules/` 与 `standards/` 正文。
<!-- arch:end -->

---

## 三、验收

1. 跑 `bash AI-Native/backend/scripts/validate-skills.sh --quiet-tick` → **PASSED**。
2. `python AI-Native/scripts/onboard.py check` 通过（画像 §3.7 无未填占位、无 `[待确认]` 残留）。
3. 走通一张真实 Story（`detail-design → feature-coding`），确认生成的 import、响应封装、错误码号段与全局异常处理可直接通过编译与单测。
