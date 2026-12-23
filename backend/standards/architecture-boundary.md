<!-- arch:microservices -->
# 对外入口与领域微服务边界

> 规范槽位 `architecture-boundary`（见 [README.md](README.md)）：谁对外、业务规则写在哪、服务之间怎么互相调用。项目有自己的分层 / 服务边界规范时由它接管本文件。

改入口层或领域实现前必读。详设对照 [guard-domain-boundary-guide.md](../skills/detail-design/references/guard-domain-boundary-guide.md)。

## 角色

按画像 §二、§3.1、§3.4、§3.6、§3.9 与 §六 逐个接口确定调用链、契约归属和对外前缀。对外 HTTP 可由独立 BFF 或领域服务的入口层提供，均可经网关路由。同一项目可并存多种入口。仅路由的网关不持有业务契约。无对外 HTTP 的任务或服务不增加 HTTP 入口。

| 角色 | 本结构里是什么 | 位置 |
|------|----------------|------|
| 制品 | 每个可独立启动的服务 | 见画像 §二 |
| 对外入口层 | 承接对外契约的服务接口层 | 对应服务的 Controller |
| 业务模块 | 领域微服务 | `{project}-{domain}/` |
| 模块对外接口 | 远程契约包 | `{domain}-api` |
| 模块内部实现 | 独立启动的实现模块 | `{domain}-impl` |
| 外部系统适配 | 南向适配微服务 | `{project}-adapter`（如有） |

## 两类职责

| 类型 | 落点 | 典型职责 |
|------|------|----------|
| **守卫与聚合（guard）** | 入口层 `*Controller` / 聚合层 | 非空校验、基本范围校验（如 `endTime <= startTime`）、用户鉴权、多服务读数据组装、VO 转换 |
| **领域规则（domain）** | 领域微服务 `*-impl` `*Service` / `*Validator` / `util/` | 标准化/归一化、匹配、推荐、状态机推进、资源锁定、写操作幂等与一致性编排 |

入口层只负责鉴权、参数守卫、读聚合与响应转换。独立 BFF 无业务库。入口和业务同属一个服务时，入口调用本服务的应用层，领域逻辑和持久化仍归业务层。禁止在入口层写领域算法、状态机、资源锁定或跨服务写事务编排。

## 必守

1. **单点实现**：同一 BR/算法仅在归属领域微服务中实现一次；多服务复用的纯技术工具按画像 §5.4 **P-6** 边界放入 `{project}-common`（严禁放业务 DTO/逻辑）。
2. **端到端验收**按守卫和业务规则分工，同一职责不得在入口和领域重复实现。详设 §8 出现重复实现或越界写编排时阻断并回溯 `detail-design`。
3. **调用边界**。同一制品内通过模块接口调用。跨服务只经画像 §5.4 P-2 的远程契约调用，严禁依赖其他服务的 `*-impl`。
4. **内外隔离**。按画像 §5.4 P-5 隔离内部接口，不向公网开放内部路径，不信任外部传入的身份或内部请求头。每条对外路径均须落实项目鉴权要求。

## 示例

```java
// ✅ BFF：参数守卫 + 经远程客户端调用领域服务
if (StringUtils.isBlank(req.getKeyword())) {
    throw new {BizException}({GuardErrorCode}.INVALID_PARAM);
}
return {Result}.success(toVo({domainClient}.query(req)));

// ❌ BFF：直接写领域算法或本地状态机（应下沉至领域微服务 *-impl）
String normalized = {Domain}Normalizer.normalize(req.getKeyword());
```
<!-- arch:monolith -->
# 入口层与业务模块边界

> 规范槽位 `architecture-boundary`（见 [README.md](README.md)）：谁对外、业务规则写在哪、模块之间怎么互相调用。项目有自己的分层 / 模块规范时由它接管本文件。

改 `controller/` 或业务模块 `service/` 前必读。完整流程见 [guard-domain-boundary-guide.md](../skills/detail-design/references/guard-domain-boundary-guide.md)。

## 角色

| 角色 | 本结构里是什么 | 位置 |
|------|----------------|------|
| 制品 | 可独立部署的单元 | 启动模块（见画像 §二） |
| 对外入口层 | 各业务模块的 Controller | `{module}/controller/` |
| 业务模块 | 按业务域划分的模块（单模块工程里是顶层包） | `{project}-module-{domain}/` |
| 模块对外接口 | 给其他模块用的进程内接口 | `{module}/api/` |
| 模块内部实现 | 业务逻辑与持久层 | `{module}/service/`、`{module}/dal/` |
| 外部系统适配 | 对接第三方的 Client 与回调入站 | 适配模块（如有） |

## 两类职责

| 类型 | 落点 | 典型职责 |
|------|------|----------|
| **守卫（guard）** | `controller/` 的 `*Controller` | 非空校验、基本范围校验（如 `endTime <= startTime`）、用户鉴权、VO 转换 |
| **领域规则（domain）** | 归属模块 `service/` 的 `*Service` / `*Validator` / `util/` | 标准化/归一化、匹配、推荐、状态机推进、资源锁定、写操作幂等与一致性编排 |

Controller 保持**薄**：只负责对外 HTTP 入口、鉴权、参数守卫与 VO 转换。**禁止**在 Controller 写核心领域算法、状态机推进、资源锁定或跨模块写编排。

## 必守

1. **单点实现**：同一 BR/算法仅在归属模块的 `service/` 实现一次；多模块复用的纯技术工具按画像 §5.4 **P-6** 边界放入共享模块（严禁放业务 DTO/逻辑）。
2. **禁止重复造工具**：禁止在 Controller 层与 `service/`、或两个模块里各建同名同职责业务工具类（如双份 `{Domain}Normalizer`）。
3. **端到端验收不双做**：AC 影响层含 Controller + Service 时，guard 在 Controller，业务规则在 Service，**不得双层各做一遍**。
4. **同制品内模块间只经 `api/` 调用**：跨制品调用按画像 §5.4 P-2。同制品内需要其他模块的能力或数据时，注入对方 `api/` 里的接口在进程内调用；**严禁**引用对方的 `service/`、`dal/`、Mapper 与 DO，**严禁**为模块间调用新建 HTTP / RPC 接口。
5. **读聚合放在发起方模块**：一个页面要拼多个模块的数据时，由承载该接口的模块 `service/` 调各模块 `api/` 组装；不在 Controller 里组装，也不新建独立的聚合服务。
6. **详设拦截**：详设 §8 出现 Controller 与 Service 双层重复实现、或跨模块引用内部实现 → **阻断**，回溯 `detail-design`。

## 示例

```java
// ✅ Controller：参数守卫 + 调本模块 Service
if (StringUtils.isBlank(req.getKeyword())) {
    throw new {BizException}({GuardErrorCode}.INVALID_PARAM);
}
return {Result}.success(toVo({entity}QueryService.query(req)));

// ✅ Service：需要其他模块的数据时调对方 api/ 接口
{Other}DTO other = {other}Api.getById(otherId);

// ❌ Controller 直接写领域算法（应下沉至 service/）
String normalized = {Domain}Normalizer.normalize(req.getKeyword());

// ❌ 引用其他模块的内部实现
@Autowired {Other}Mapper otherMapper;
```
<!-- arch:end -->
