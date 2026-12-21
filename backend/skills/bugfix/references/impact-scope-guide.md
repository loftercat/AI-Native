# 受影响测试范围分级规则（impact-scope-guide）

<!-- arch:microservices -->
适用架构：微服务。
<!-- arch:monolith -->
适用架构：单体。
<!-- arch:end -->

> bugfix Skill Step 6 使用。按「改动符号的可见性与服务契约边界」判定，不按「文件位置」。
<!-- arch:microservices -->
> 微服务底线：严禁跨服务依赖对方 `*-impl` 内部类；跨服务影响只经 `*-api` 远程契约 / 内部接口契约 / `{project}-common` 公共库传导。构建命令按画像 `§5.4 P-1`（单仓库多服务 vs 一服务一独立仓库）执行。
<!-- arch:monolith -->
> 单体底线：严禁依赖其他模块的内部类；跨模块影响只经模块 `api/` 接口与共享模块传导。集成测试 `*IT` 在制品里，改了任何模块的落库或跨模块逻辑都可能影响它。
<!-- arch:end -->

## 判定决策树

```text
<!-- arch:microservices -->
改动的符号是什么？是否改变了对外/对内服务契约或公共库？
│
├─ 改本服务 *-impl 内部逻辑或内部类签名（未改变 *-api 远程契约 / 内部接口路径与报文）
│  → 仅跑本服务测试（对齐 standards/coding.md「构建命令约定」，卡内 -pl 不带 -am）：
│    · 单仓库多服务（画像 P-1）：mvn -B -o test -pl <service>/<impl>
│    · 一服务一独立仓库（画像 P-1）：本仓执行 mvn -B -o test
│
├─ 改 *-api 远程契约接口 / DTO / 内部 OpenAPI 或 .proto（跨服务契约变）
│  → 跑本服务 + 所有消费该契约的下游/上游服务测试：
│    · 单仓库多服务：先 mvn -B -o install -pl <service>/<api>（纯单测契约模块不跳单测），
│      再 mvn -B -o test -pl "<本服务>,<消费服务1>,<消费服务2>"（不带 -am，含逗号参数须加双引号）
│    · 一服务一独立仓库：先在本仓跑通 mvn -B -o test 并发布新契约制品/同步契约文档，
│      再在受影响服务仓逐个拉取并执行 mvn -B -o test（或触发 CI 验证）
│
├─ 改 {project}-common（公共横切库，按画像 §5.4 P-6）
│  → · 单仓库多服务：先 mvn -B -o install -pl {project}-common（不跳单测），再跑受影响服务或全量 mvn -B -o test
│    · 一服务一独立仓库：发版后触发所有消费服务仓回归测试
│
├─ 改外部公司级公共基础库（画像 §3.7 公共基础库）
│  → 停下来，不归当前项目仓，交还人工
│
├─ 改持久化查询（如画像 §5.4 P-3 选 MyBatis 时的 Mapper XML，或 JPA Query/SQL）
│  → 跑本服务测试 + 显式跑对应持久化测试类（不带 -am；含 . / , / * 参数须加双引号）：
│    · 单仓库多服务：mvn -B -o test -pl <service>/<impl> "-Dtest=<PersistenceTestClass>"
│      （若持久化测试为 Testcontainers *IT，改用 mvn -B -o verify -pl <service>/<impl> "-Dit.test=<PersistenceIT>"）
│    · 一服务一独立仓库：mvn -B -o test "-Dtest=<PersistenceTestClass>"（*IT 改用 mvn -B -o verify "-Dit.test=<PersistenceIT>"）
│
└─ 改对外/对内接口契约（docs/api/）或跨服务联动逻辑
   → 额外跑 tests/blackbox 下相关黑盒脚本：
     pytest tests/blackbox/ -k <相关用例>
<!-- arch:monolith -->
改动的符号是什么？是否改变了模块对外接口、对外 HTTP 契约或共享模块？
│
├─ 改模块内部逻辑或内部类签名（没动 api/ 下的接口与 DTO，没动对外 HTTP 契约）
│  → 仅跑本模块测试（对齐 standards/coding.md「构建命令约定」，卡内 -pl 不带 -am）：
│    · 多模块工程：mvn -B -o test -pl <归属模块>
│    · 单模块工程：mvn -B -o test "-Dtest=<受影响单测>"
│
├─ 改模块 api/ 下的接口、DTO、枚举或错误码（跨模块接口变）
│  → 跑本模块 + 所有用到该接口的模块的测试 + 制品里相关 *IT：
│    · 先 mvn -B -o install -pl <归属模块>（纯单测模块不跳单测），
│      再 mvn -B -o test -pl "<归属模块>,<消费模块1>,<消费模块2>"（不带 -am，含逗号参数须加双引号），
│      最后 mvn -B -o verify -pl <制品> "-Dit.test=<相关IT>"
│
├─ 改共享模块（公共横切代码，按画像 §5.4 P-6）
│  → 先 mvn -B -o install -pl <共享模块>（不跳单测），再跑受影响模块或全量 mvn -B -o test
│
├─ 改外部公司级公共基础库（画像 §3.7 公共基础库）
│  → 停下来，不归当前项目仓，交还人工
│
├─ 改持久化查询（如画像 §5.4 P-3 选 MyBatis 时的 Mapper XML，或 JPA Query/SQL）或迁移脚本
│  → 跑本模块测试 + 显式跑对应持久化测试类（不带 -am；含 . / , / * 参数须加双引号）：
│    · mvn -B -o test -pl <归属模块> "-Dtest=<PersistenceTestClass>"
│      （若持久化测试为 Testcontainers *IT，改用 mvn -B -o verify -pl <制品> "-Dit.test=<PersistenceIT>"）
│
└─ 改对外接口契约（docs/api/）或跨模块联动逻辑
   → 跑制品里相关 *IT，并额外跑 tests/blackbox 下相关黑盒脚本：
     pytest tests/blackbox/ -k <相关用例>
<!-- arch:end -->
```

## 边界判定示例

<!-- arch:microservices -->
| 改动 | 所在服务 | 契约是否变化 | 跑哪些测试 |
|------|----------|--------------|------------|
| `{Entity}QueryService` private 方法或内部逻辑 | `{domain-a}-impl` | 未变 | 仅本领域服务（`{domain-a}-impl`） |
| `{Entity}QueryService.getDetail` 加回 null 守卫 | `{domain-a}-impl` | 未变（内部方法体） | 仅本领域服务（上下游通过远程契约隔离） |
| `{Domain}Client` / `{Domain}Api`（`{domain-a}-api`）请求/响应 DTO 字段变 | `{domain-a}-api` | **契约变化** | 本领域服务 + 所有消费 `{domain-a}-api` 的服务（如 BFF、`{project}-{domain-b}`） |
| `{GuardErrorCode}` 枚举项或横切工具类 | `{project}-common` | 横切公共库 | 单仓全量 `mvn test` / 多仓触发消费服务回归 |
| `{Entity}Mapper.xml` SQL（MyBatis 栈） | `{domain-a}-impl` | 本服务持久层 | 本领域服务 + 该 Mapper 所有测试 |
<!-- arch:monolith -->
| 改动 | 所在位置 | 接口是否变化 | 跑哪些测试 |
|------|----------|--------------|------------|
| `{Entity}QueryService` private 方法或内部逻辑 | `{domain-a}` 模块 `service/` | 未变 | 仅本模块 |
| `{Entity}QueryService.getDetail` 加回 null 守卫 | `{domain-a}` 模块 `service/` | 未变（内部方法体） | 仅本模块；若其他模块经 `{Domain}Api` 用到这个返回值，加跑相关 `*IT` |
| `{Domain}Api` 方法签名或 DTO 字段变 | `{domain-a}` 模块 `api/` | **接口变化** | 本模块 + 所有注入 `{Domain}Api` 的模块 + 制品里相关 `*IT` |
| `{GuardErrorCode}` 枚举项或横切工具类 | 共享模块 | 横切公共代码 | 全量 `mvn test` |
| `{Entity}Mapper.xml` SQL（MyBatis 栈） | `{domain-a}` 模块 `dal/` | 本模块持久层 | 本模块 + 该 Mapper 所有测试 + 用到这张表的 `*IT` |
<!-- arch:end -->

## 跑测试的硬约束

- 失败时修**代码**，不修**测试断言**（BR-11）
- 禁止 `@Disabled` 跳过失败测试（BR-11）
- 循环计数器 > 3 → 交还人工（AC-08）

<!-- arch:microservices -->
## 如何确认受影响的消费服务

1. 查画像 [system-landscape.md](../../../architecture/system-landscape.md) §3.6 跨服务通信矩阵，列出所有调用本服务的上游方
2. 单仓库多服务下可 Grep 契约接口/DTO 类名或运行 `mvn dependency:tree` 确认消费模块
3. 不确定影响面时按「涉及跨服务契约」处理（宁可多跑不可漏跑，必要时走部署后 `api-blackbox-test`）
<!-- arch:monolith -->
## 如何确认受影响的模块

1. 查画像 [system-landscape.md](../../../architecture/system-landscape.md) §3.6 模块调用关系，列出所有调用本模块的模块
2. Grep `{Domain}Api` 与 DTO 类名，或运行 `mvn dependency:tree` 确认谁依赖了本模块
3. 不确定影响面时按「涉及跨模块接口」处理（宁可多跑不可漏跑，必要时跑一次制品全量 `*IT`）
<!-- arch:end -->
