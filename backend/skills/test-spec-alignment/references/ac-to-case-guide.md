# AC → 用例映射指引（ac-to-case-guide）

> 配套 `test-spec-alignment` Skill。把 Story AC + 详设 §9 展开为**用例级**测试规格时的映射规则与常见坑。

## 1. 定位

回答三个问题，产出 TS §2~§6：

<!-- arch:microservices -->
1. **每条 AC 测不测、在哪层测**（单元 / 入口 API / 持久化层 / 单服务集成 `*IT` / 跨服务黑盒）
<!-- arch:monolith -->
1. **每条 AC 测不测、在哪层测**（单元 / 入口 API / 持久化层 / 集成 `*IT` / 部署后黑盒）
<!-- arch:end -->
2. **失败 AC 断言写什么**（具体错误码与文案，对齐画像 §3.7，禁止「提示错误」）
3. **Fixture 给什么**（输入、Mock/桩返回、边界值）

## 2. AC → 用例归属规则（按分层）

<!-- arch:microservices -->
适用：微服务分层。
<!-- arch:monolith -->
适用：单体分层。
<!-- arch:end -->

| AC 特征 | 归属层 | 理由 |
|---------|--------|------|
<!-- arch:microservices -->
| 纯算法/规则（匹配、排序、窗口、状态判断） | 单元 `*ServiceTest` 或专用工具类 Test | 本服务内逻辑，Mock 依赖即可验证（无 DB） |
| 领域业务成败（资源配额、状态机、错误码） | 单元（断言 `{BizException}` 的 code/message）+ 按需持久化层测试 | 错误码在 `*-api`，文案在 Story |
| HTTP 路由、参数校验、DTO 装配、鉴权 | 入口 API `@WebMvcTest`（BFF 或领域内部 HTTP，Mock 下游客户端/Service） | 只测入口层，不碰 DB |
| 数据过滤/映射 SQL（状态过滤、时间窗、条件更新） | 持久化层测试（按画像 §5.4 **P-3** ORM 选型 + 本服务 **Testcontainers MySQL**） | SQL/持久化语义须真实 MySQL 容器验证（禁止用 H2） |
| **单服务完整链路 + 下游远程契约保真** | **单服务集成 `*IT`（本服务真实 DB，进程外下游微服务按 P-2 用 WireMock/Stub 模拟）** | 归 `integration-test-design` 消费；守本服务事务、落库与远程协议层 |
| **跨微服务真实串联主链路** | **部署后 `api-blackbox-test`（及画像 §5.4 E-5 可选契约测试）** | 单服务 `*IT` 隔离下游进程，真实多服务联调由部署后黑盒补位 |
<!-- arch:monolith -->
| 纯算法/规则（匹配、排序、窗口、状态判断） | 单元 `*ServiceTest` 或专用工具类 Test | 本模块内逻辑，Mock 依赖即可验证（无 DB） |
| 领域业务成败（资源配额、状态机、错误码） | 单元（断言 `{BizException}` 的 code/message）+ 按需持久化层测试 | 错误码在归属模块，文案在 Story |
| HTTP 路由、参数校验、DTO 装配、鉴权 | 入口 API `@WebMvcTest`（Mock 本模块 Service） | 只测入口层，不碰 DB |
| 数据过滤/映射 SQL（状态过滤、时间窗、条件更新） | 持久化层测试（按画像 §5.4 **P-3** ORM 选型 + **Testcontainers MySQL**） | SQL/持久化语义须真实 MySQL 容器验证（禁止用 H2） |
| **完整链路、跨模块写一致性、外部系统契约保真** | **集成 `*IT`（放制品里，真实 DB，同制品内其他模块走真实实现，只模拟外部系统）** | 归 `integration-test-design` 消费；守事务、落库与跨模块协作 |
| **连真实外部环境的主链路** | **部署后 `api-blackbox-test`** | `*IT` 把外部系统隔离掉了，真实联调由部署后黑盒补位 |
<!-- arch:end -->
| 纯 UI / 可视化组件 / 第三方页面 | **前端-only / N/A** | 本后端不测，写 §5 标注 |

<!-- arch:microservices -->
**判定顺序**：先看 AC 语义属于「入口契约」「领域规则」「数据访问」「单服务集成」「跨服务主链路」哪一类，再落到上表。同一条 AC 可拆多个层（如 AC-01 在单元 + 入口 API + 跨服务黑盒各一条用例）。
<!-- arch:monolith -->
**判定顺序**：先看 AC 语义属于「入口契约」「领域规则」「数据访问」「集成」「部署后主链路」哪一类，再落到上表。同一条 AC 可拆多个层（如 AC-01 在单元 + 入口 API + 集成各一条用例）。
<!-- arch:end -->

## 3. 失败 AC 断言写法

- **必须有具体断言**：`code={Domain}ErrorCode.{ERR_ENUM}`、`message=「{Story/详设约定的错误文案}」`。禁止「断言返回错误」「提示错误」。
- 文案来源：**Story AC 的 `Then` 优先**；Story 未给文案时查详设错误码表；两者都没有 → 写进 §6 缺口阻断，要求补 Story。
- 错误码三段式校验：
  ```java
  assertEquals({Domain}ErrorCode.{ERR_ENUM}.getCode(), ex.getCode());
  assertEquals("{预期错误文案}", ex.getMessage());
  ```
- **HTTP 层**：按项目画像 §3.7（`§5.4 P-4`）响应形态断言——若采用统一包装体（如 `{Result<T>}`，业务失败码非成功码），断言 `body.code` 与 `body.message`（HTTP 状态按项目约定）；若采用 HTTP 状态码模式，断言对应 `4xx/5xx` 与错误响应体。

## 4. Fixture / 边界值设计

| 维度 | 必查边界 |
|------|----------|
| 字符串 | 空串 `""` vs `null` vs 仅空白 `"   "` vs 含多余空格 `"示例  名称"` |
| 数值/阈值 | 恰好阈值（上限/下限边界）、多候选并列、0 个候选 |
| 时间 | `end == start`、`end < start`、跨日、有效时间窗边界 |
| 状态 | 可用/锁定/已占用/禁用 各状态在结果中的去留 |
| 空数据 | 列表空、可选说明字段未配置（返回空串或默认值而非 500） |

每个边界给一行 `输入 → Mock/种子返回 → 期望`，`feature-coding` 直接照写。

## 5. 与详设 §9 的关系

- 详设 §9 给**测试类/关注点 + 覆盖 AC** 粒度（不写方法名）；本指引把它细化到**方法 + Given/When/Then 断言**。
- 详设 §9 没列的 AC：按 §2 归属表自行落层，仍须出现在 TS §2。
- 详设 §9 与 OpenAPI 错误码不一致 → §6 阻断，**不猜**。

## 6. 常见坑

| 坑 | 解法 |
|----|------|
<!-- arch:microservices -->
| 把 BFF API 测试写成带 DB 的集成测试 | BFF `@WebMvcTest` Mock 域，不碰 DB |
<!-- arch:monolith -->
| 把 Controller API 测试写成带 DB 的集成测试 | Controller `@WebMvcTest` Mock 本模块 Service，不碰 DB |
<!-- arch:end -->
| 失败 AC 只写「返回错误」 | 回 Story/详设找文案；找不到写 §6 阻断 |
| 所有 AC 堆到一个 `@SpringBootTest` | 按 §2 分层归属，越底层越多 |
| 断言 HTTP 状态与响应体不对齐画像 §3.7 | 按画像 §3.7（P-4）约定断言（统一包装体模式断言 `{Result<T>}` 业务码字段；HTTP 状态码模式断言对应 `4xx/5xx`） |
| 遗漏「前端-only」AC 的 Java 测试 | 标 §5 N/A，`feature-coding` 不写 |
