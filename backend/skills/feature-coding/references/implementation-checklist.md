# 功能编码实现检查清单（Java）

<!-- arch:microservices -->
适用架构：微服务。
<!-- arch:monolith -->
适用架构：单体。
<!-- arch:end -->

> 执行 Skill：`../SKILL.md`
> 每层实现与测试完成后勾选；阻断项未解除不得进入下一层。

---

## 0. 开工前（步骤 1～4）

- [ ] Story 编号、AC/BR、变更记录已读
- [ ] 详设 §8 代码骨架 / AC→追溯表已读
- [ ] 画像 `architecture/system-landscape.md` §5.4 第一档（P-1~P-4）及本 Story 命中的第二档（P-5、P-6、E-1~E-7）均已定稿（无未决 `[TBD]`）
- [ ] 缺口清单已输出（阻断 / 整改 / 可补充）
- [ ] 服务终判与 Story「服务/模块」及画像 §二 一致
<!-- arch:microservices -->
- [ ] 对外 BFF OpenAPI / 服务间内部契约（按画像 P-2）与详设 §5 对齐
<!-- arch:monolith -->
- [ ] 对外 OpenAPI 与详设 §5 对齐；要给其他模块用的 `api/` 接口与详设 §8 对齐
<!-- arch:end -->
- [ ] 错误码号段与响应格式符合画像 §3.7（P-4）与 `standards/response-and-errors.md`

---

<!-- arch:microservices -->
## 1. 持久化层（本服务 `*-impl/infrastructure/`，详设 §6 要求时）

### 实现

- [ ] **无跨服务 SQL JOIN、无跨服务外键**，仅操作本服务独占表（见画像 §二）
- [ ] DO/Entity 字段与 `docs/schema/{服务标识}/schema.md`（含 DDL）或详设 §6 一致；若使用 Lombok，DO 用类级 `@Getter` + `@Setter`（禁 `@Data` / `@EqualsAndHashCode`），不可变 DTO/VO 优先 `record`（见 `standards/coding.md`「Lombok 使用约定」）
- [ ] Flyway：`docs/schema/{服务标识}/ddl/V{序号}__{Story}.sql` 已落盘到**本服务** `{service}-impl/src/main/resources/db/migration/`；**禁止修改已合并的** `V{n}__*.sql`
- [ ] 若本服务持久化单测另维护 `src/test/resources/schema.sql`，已与本服务 Flyway 结果逐表同构
- [ ] ORM 实现严格遵循画像 §5.4 **P-3** 与 schema-conventions §1.2 的执行口径（若选 MyBatis：非主键 SQL 仅 XML，只执行画像 P-3 已定的主键分支与删除分支；若选其他 ORM：按替换后的持久化 Rule，主键与删除同样读画像 P-3，未定则阻断。软删支条件查询含 `deleted = 0` 且软删用 `UPDATE`；状态作废支不追加 `deleted = 0`；两支都不用 `deleteById` 做业务删除）
<!-- arch:monolith -->
## 1. 持久化层（归属模块 `dal/`，详设 §6 要求时）

### 实现

- [ ] **无跨模块 SQL JOIN、无跨模块外键**，仅操作本模块独占表（见画像 §二）；没有直接使用其他模块的 Mapper / DO
- [ ] DO/Entity 字段与 `docs/schema/{模块标识}/schema.md`（含 DDL）或详设 §6 一致；若使用 Lombok，DO 用类级 `@Getter` + `@Setter`（禁 `@Data` / `@EqualsAndHashCode`），不可变 DTO/VO 优先 `record`（见 `standards/coding.md`「Lombok 使用约定」）
- [ ] Flyway：`docs/schema/{模块标识}/ddl/V{序号}__{Story}.sql` 已落盘到迁移目录（位置见画像 §二）；全制品共用版本序列时已取下一个未占用序号；**禁止修改已合并的** `V{n}__*.sql`
- [ ] 若持久化单测另维护 `src/test/resources/schema.sql`，已与 Flyway 结果逐表同构
- [ ] ORM 实现严格遵循画像 §5.4 **P-3** 与 schema-conventions §1.2 的执行口径（若选 MyBatis：非主键 SQL 仅 XML，只执行画像 P-3 已定的主键分支与删除分支；若选其他 ORM：按 `standards/persistence.md` 被项目规范接管后的内容，主键与删除同样读画像 P-3，未定则阻断。软删支条件查询含 `deleted = 0` 且软删用 `UPDATE`；状态作废支不追加 `deleted = 0`；两支都不用 `deleteById` 做业务删除）
<!-- arch:end -->

### 测试

- [ ] 默认 **不在** Service 测试外单独测简单 CRUD（复杂 SQL 按需跑容器持久化测试）
- [ ] Service 层用 Mock 持久化层覆盖 AC（无真实 DB）

---

<!-- arch:microservices -->
## 2. 服务契约层（`*-api/`）

### 实现

- [ ] 远程契约接口/客户端（按画像 P-2）+ DTO/枚举，**无业务实现代码**
- [ ] DTO 命名与详设 §8.3 一致；请求/响应分离
- [ ] 服务错误码枚举（如 `{Domain}ErrorCode`）含 code + 默认 message，号段对齐画像 §3.7
- [ ] 内部 DTO 不泄漏 BFF VO；不违反画像 §5.4 P-6 公共库边界

### 测试

- [ ] 本层通常无独立测试；由服务单测与单服务 `*IT` 覆盖
<!-- arch:monolith -->
## 2. 模块对外接口（`api/`，只有其他模块要用时才有）

### 实现

- [ ] `{Domain}Api` 接口 + DTO/枚举，**无业务实现代码**；实现类在 `service/`，薄委托本模块 Service
- [ ] DTO 命名与详设 §8.3 一致；请求/响应分离
- [ ] 模块错误码枚举（如 `{Domain}ErrorCode`）含 code + 默认 message，号段对齐画像 §3.7
- [ ] DTO 里没有 DO、没有 Controller 的 VO；不违反画像 §5.4 P-6 公共库边界
- [ ] 没有为它写 OpenAPI 或 HTTP 路径

### 测试

- [ ] 本层通常无独立测试；由模块单测与制品 `*IT` 覆盖
<!-- arch:end -->

---

<!-- arch:microservices -->
## 3. 领域微服务实现层（`*-impl/`）

### 实现

- [ ] 内部远程入口（HTTP 内部 Controller 或 RPC Provider，按画像 P-2）薄委托 → Facade，且落实画像 **P-5** 防外泄与鉴权/透传头要求
- [ ] Facade 编排；**核心状态机在 Service / 可选贫血 domain**，不在 BFF
- [ ] **领域厚度**按详设 §4.4：薄 Story 用 Service+DO+DTO；复杂可选 `domain/model`（贫血）
- [ ] **状态迁移落库**：条件 `UPDATE`（`WHERE status=?`）；`affected_rows=0` → 抛业务异常；**非**默认全量覆盖
- [ ] DO↔DTO 经 `infrastructure/converter` MapStruct（或详设已列 `*Converter`）；**禁止** Service 内大段手写拷贝
- [ ] Service 抛业务异常 + 域错误码，入口层不吞异常；跨服务错误传播按画像 §3.7（P-4）统一在客户端解包层处理
- [ ] 跨服务调用经 `app/client` 封装下游服务的 `*-api` 远程客户端（按画像 P-2）+ 透传请求头（按 P-5）；**严禁依赖其他服务的 `*-impl`**
- [ ] 外部厂商南向对接仅在专属适配微服务中实现；业务服务不直连外部厂商
- [ ] **事务与一致性核对**：本地 `@Transactional` **仅限本服务单库多步写**，严禁包裹跨服务远程调用；涉及跨服务写一致性按详设与画像 **E-3** 落实幂等/补偿/发件箱

### 测试（本服务 `*-impl/src/test/java/`）

- [ ] `*ServiceTest`：JUnit 5 + Mockito；Mock 持久化层 / 下游远程客户端 / 外部 Client
- [ ] 覆盖 Story BR 边界（详设 §9）
- [ ] 断言业务异常的 code 与 message（对齐 AC）
- [ ] 单测不启动完整容器与外部注册中心（测试规格列出的本卡定点 `*IT` 可起容器数据库，按 integration-testing.md 写）
<!-- arch:monolith -->
## 3. Service 层（归属模块 `service/`）

### 实现

- [ ] 需要编排多个 Service 或其他模块时才建 Facade；**核心状态机在 Service / 可选贫血 domain**，不在 Controller
- [ ] **领域厚度**按详设 §4.4：薄 Story 用 Service+DO+DTO；复杂可选 `domain/model`（贫血）
- [ ] **状态迁移落库**：条件 `UPDATE`（`WHERE status=?`）；`affected_rows=0` → 抛业务异常；**非**默认全量覆盖
- [ ] DO↔DTO 经 MapStruct `*Converter`（或详设已列 `*Converter`）；**禁止** Service 内大段手写拷贝
- [ ] Service 抛业务异常 + 模块错误码，入口层不吞异常；外部系统的失败响应统一在 Client 解包层处理（画像 §3.7 / P-4）
- [ ] 跨模块调用只注入对方 `api/` 下的 `{Domain}Api`；**严禁注入其他模块的 Service、Mapper 或 DO**
- [ ] 外部厂商南向对接只在适配模块里实现；业务模块不直连外部厂商
- [ ] **事务与一致性核对**：同一制品内多模块写用一个本地 `@Transactional`；外部系统调用与发消息不放进事务，涉及时按详设与画像 **E-3** 落实幂等/补偿/发件箱

### 测试（归属模块 `src/test/java/`）

- [ ] `*ServiceTest`：JUnit 5 + Mockito；Mock 持久化层 / 其他模块的 `{Domain}Api` / 外部 Client
- [ ] 覆盖 Story BR 边界（详设 §9）
- [ ] 断言业务异常的 code 与 message（对齐 AC）
- [ ] 单测不启动完整容器（测试规格列出的本卡定点 `*IT` 可起容器数据库，按 integration-testing.md 写）
<!-- arch:end -->

---

<!-- arch:microservices -->
## 4. BFF 层（`{project}-bff-app` / `{project}-bff-admin`）

### 实现

- [ ] Controller 仅：鉴权上下文、**守卫**（空参/格式）、调用下游远程客户端（按 P-2）、VO 转换与响应封装（按 P-4）
- [ ] DTO↔VO 经 `{basePackage}.bff.*.converter` MapStruct；**禁止** Controller 内手写字段映射
- [ ] **禁止**在 BFF 实现 normalize、分词、匹配、推荐、状态机、资源锁定或跨服务复杂写编排
- [ ] **禁止** BFF 与领域微服务各建同职责工具类；详设 §8 重复时**阻断**并回溯 `detail-design`
<!-- arch:monolith -->
## 4. Controller 层（归属模块 `controller/`）

### 实现

- [ ] Controller 仅：鉴权上下文、**守卫**（空参/格式）、调用本模块 Service / Facade、VO 转换与响应封装（按 P-4）
- [ ] DTO↔VO 经 `controller/` 下的 MapStruct `*Converter`；**禁止** Controller 内手写字段映射
- [ ] **禁止**在 Controller 实现 normalize、分词、匹配、推荐、状态机、资源锁定或跨模块写编排
- [ ] **禁止** Controller 与 Service 各建同职责工具类；详设 §8 重复时**阻断**并回溯 `detail-design`
<!-- arch:end -->
- [ ] 对外 URL 前缀与画像 §六 完全一致（不要照抄模板示例 `/api/v1/{project}/...`）
- [ ] `@Valid` 请求体；校验失败由全局异常处理器统一处理
- [ ] Controller 类/公开方法有**中文 JavaDoc**；`@Tag` + `@Operation(summary, description)`，对齐 OpenAPI YAML
- [ ] 需登录接口有 `@SecurityRequirement(name = "bearerAuth")`（与 YAML 一致）
- [ ] 请求/响应 VO 字段有中文 `@Schema(description)`
- [ ] 模块依赖 `io.swagger.core.v3:swagger-annotations-jakarta`（见 layer-guides §5.1）

<!-- arch:microservices -->
### 测试（`{project}-bff-*/src/test/java/`）

- [ ] `{Resource}ControllerTest`：`@WebMvcTest(controllers = {Resource}Controller.class)` + MockMvc
- [ ] Mock 下游远程客户端，不访问数据库
<!-- arch:monolith -->
### 测试（归属模块 `src/test/java/`）

- [ ] `{Resource}ControllerTest`：`@WebMvcTest(controllers = {Resource}Controller.class)` + MockMvc
- [ ] Mock 本模块 Service，不访问数据库
<!-- arch:end -->
- [ ] 断言 HTTP 状态、业务响应字段（对齐画像 §3.7）与关键返回数据
- [ ] 失败类 AC 对齐 Story 可见文案

---

<!-- arch:microservices -->
## 5. 服务独立配置与网关（按需）

- [ ] 本服务 `application-test.yml` 关闭外部服务注册与配置中心（按画像 E-1），保证单测与 `*IT` 离线可跑
- [ ] 若 Story 涉及网关路由，已确认 API 网关**剥离外部不可信头**且**禁止对外转发领域服务内部路径**（按画像 P-5）
- [ ] 单服务集成测试（若有）在本服务 `src/test/java/`，测试规格列出的随卡写，跨卡链路归 `integration-test-design` 收尾复核
<!-- arch:monolith -->
## 5. 制品配置（按需）

- [ ] 制品 `application-test.yml` 关闭远程配置拉取与对外部系统的真实连接，保证单测与 `*IT` 离线可跑
- [ ] 新增业务模块时，已在制品的 POM 里加依赖，并确认组件扫描、Mapper 扫描能扫到新模块的包
- [ ] 集成测试（若有）在制品 `src/test/java/` 下归属模块的分包，测试规格列出的随卡写，跨卡链路归 `integration-test-design` 收尾复核
<!-- arch:end -->

---

## 6. 契约 / 详设同步（整改或路径变更时）

- [ ] 仅改**当前 Story** 的对外/内部 OpenAPI paths / examples / components
- [ ] 错误响应示例与失败 AC 文案一致（见 `openapi-conventions.md`）
- [ ] 详设 §5 path 与 Controller `@RequestMapping` 一致
- [ ] 共享 component 影响其他 operation → 阻断，先 `detail-design`

---

## 7. Story 范围验收（对齐 `standards/coding.md`「构建命令约定」）

```bash
<!-- arch:microservices -->
# 单仓库多服务（画像 P-1；首次拉仓或增改 POM 依赖时去掉 -o；PowerShell 下含 . / , / * 参数须加双引号）：
# 1) 上游纯单测/契约模块（*-api / *-common）先 install（不跳单测）；含容器 IT 上游 install -DskipTests
mvn -B -o install -pl {上游纯单测模块路径}
# 2) 送审前局部验收（受影响模块全量单测 + 本卡新增/受影响定点 IT；-pl 不带 -am）：
#    - 纯单测（无 IT）：走 mvn test（严禁无 -Dit.test 跑 mvn verify 导致静默全跑存量 *IT）
mvn -B -o test -pl {目标服务模块路径}
#    - 含受影响 IT（不传 -Dtest 自动跑该模块全量单测；单模块默认不加 failIfNoSpecifiedTests=false 并核对 Tests run > 0）：
mvn -B -o verify -pl {目标服务模块路径} "-Dit.test={本卡新增/受影响IT}"
# 一服务一独立仓库（画像 P-1 模式 B / 单模块仓，直接去掉 -pl）
mvn -B -o test
<!-- arch:monolith -->
# 单仓多模块（首次拉仓或增改 POM 依赖时去掉 -o；PowerShell 下含 . / , / * 参数须加双引号）：
# 1) 被依赖模块（共享模块、其他模块的 api/ 有改动时）先 install（纯单测模块不跳单测；含容器 IT 的加 -DskipTests）
mvn -B -o install -pl {被依赖模块路径}
# 2) 送审前局部验收（受影响模块全量单测 + 本卡新增/受影响定点 IT；-pl 不带 -am）：
#    - 纯单测（无 IT）：走 mvn test（严禁无 -Dit.test 跑 mvn verify 导致静默全跑存量 *IT）
mvn -B -o test -pl {归属模块路径}
#    - 含受影响 IT（IT 在制品里；不传 -Dtest 自动跑该模块全量单测；核对 Tests run > 0）：
mvn -B -o verify -pl {制品路径} "-Dit.test={本卡新增/受影响IT}"
# 单模块工程（直接去掉 -pl）
mvn -B -o test
<!-- arch:end -->
```

- [ ] 若新增 HTTP 路由 / DDL / 基础种子数据，已检索并同步更新仓库已有全量路由或种子数据断言 IT 且纳入定点 `-Dit.test`
- [ ] 受影响模块全量单测与本卡定点 IT 全部通过，收尾验证按 [执行节奏](../../../rules/execution-cadence.md) 第 1、2 条执行。
- [ ] 无新增 `@Disabled` / 删断言 / skip
- [ ] 实现汇总含 AC → 测试 → 实现追溯表
- [ ] 按 [test-quality.md](./test-quality.md) 命名与断言

---

## 8. 大文件 IO（详设命中上传/导出/ZIP 时）

- [ ] 上传：`InputStream` 分块读取；无 `getBytes()` / `readAllBytes()`
- [ ] 上传：`spring.servlet.multipart.max-file-size` 与业务层二次校验一致
- [ ] ZIP：逐 entry + 路径校验（防 Zip Slip）；临时文件 `finally` 清理
- [ ] 导出：keyset 分批查询；无全表一次性加载
<!-- arch:microservices -->
- [ ] 下载：BFF `StreamingResponseBody` / `InputStreamResource`；无 `byte[]` 全量响应
<!-- arch:monolith -->
- [ ] 下载：Controller `StreamingResponseBody` / `InputStreamResource`；无 `byte[]` 全量响应
<!-- arch:end -->
- [ ] 大数据量（>10,000 条）：异步任务 + `task_id`，非同步全量 HTTP

详见 [memory-safe-io-guide.md](../../../reference/memory-safe-io-guide.md)、`rules/memory-safe-io.md`。

---

## 9. 常见反模式（禁止）

| 反模式 | 正确做法 |
|--------|----------|
<!-- arch:microservices -->
| BFF 或其他服务直接依赖 `*-impl` 内部类或表 | 通过 `*-api` 远程契约调用（按画像 P-2） |
| 把跨服务远程调用包进本地 `@Transactional` | 本地事务仅限单服务单库；跨服务写按画像 E-3 选型 |
| BFF 与领域微服务各建 `{Domain}Normalizer` 等同职责类 | 算法仅归属领域服务一处；guard 在 BFF |
| 将领域服务内部路径暴露到公网 API 网关 | 按画像 P-5 做好隔离与内部鉴权 |
| Service 单测连真实 DB 或真实下游服务 | Mock 持久化层与远程客户端 |
| 跨服务 SQL JOIN 或跨服务外键 | 严禁；经远程接口或本服务异步冗余副本获取 |
<!-- arch:monolith -->
| Controller 或其他模块直接用本模块的 Service、Mapper、DO 或表 | 只经本模块 `api/` 下的 `{Domain}Api` 进程内调用 |
| 把外部系统调用或发消息包进本地 `@Transactional` | 本地事务只包数据库写（可以覆盖同制品内多个模块）；外部写一致性按画像 E-3 选型 |
| Controller 与 Service 各建 `{Domain}Normalizer` 等同职责类 | 算法只在归属模块 `service/` 一处；guard 在 Controller |
| 为模块间调用另开 HTTP 接口，或为了套用模板新建网关 | 模块间走 `api/` 进程内接口 |
| Service 单测连真实 DB 或其他模块的真实实现 | Mock 持久化层与其他模块的 `{Domain}Api` |
| 跨模块 SQL JOIN 或跨模块外键 | 严禁；经对方 `{Domain}Api` 查询，或在本模块维护冗余副本 |
<!-- arch:end -->
| 在画像 §5.4 `[TBD]` 项未拍板时擅自猜测中间件写法 | 阻断提问，拍板回写画像后再编码 |
