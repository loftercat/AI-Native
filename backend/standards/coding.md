# 工程与编码规范（Java）

> 规范槽位 `coding`（见 [README.md](README.md)）：分层与依赖方向、目录归属、注入与 Lombok、构建命令。项目有自己的编码规范时由它接管本文件。

读代码或改代码前，先扫一眼 [AGENTS.md](../../AGENTS.md) 与 [architecture/system-landscape.md](../architecture/system-landscape.md)（重点看 §二 服务 / 模块清单、§3.6 调用矩阵、§5.4 两档技术选型）。

<!-- arch:microservices -->
## 服务分层与依赖方向

```text
统一入口（API 网关，可选模块）
    └── 路由转发至 BFF、清理外部伪造请求头、拦截内部路径

对外 HTTP（独立启动服务）
    {project}-bff-app / {project}-bff-admin
        └── 仅依赖各领域服务 *-api（远程契约）与通用公共库；无业务库

领域微服务（每服务独立启动、独立数据库）
    {domain-a}-impl / {domain-b}-impl / ...
        ├── 依赖本服务 *-api + 下游服务 *-api（远程契约）+ 通用公共库
        └── 严禁依赖任何其他服务的 *-impl
```

**服务间同步调用**：严格按画像 §5.4 **P-2** 选定的远程协议（如 OpenFeign / Dubbo / gRPC 等）通过 `*-api` 契约经 `app/client` 封装调用；**严禁假设服务同进程直调**。若画像 P-2 仍为 `[TBD]`，编码与详设前必须阻断请用户拍板。

<!-- arch:monolith -->
## 分层与依赖方向

```text
制品（唯一启动模块，如 {project}-app）
    └── 启动类、全局配置与装配；依赖全部业务模块；自身不写业务逻辑

业务模块（{project}-module-{domain}，同一进程内）
    ├── controller/   对外 HTTP 入口（按端分包，如 admin / app）
    ├── api/          模块对外接口（进程内）：接口、DTO、错误码；其他模块只能依赖这里
    ├── service/      业务逻辑、状态机、事务
    └── dal/          持久层（DO、Mapper / Repository）

适配模块（可选，如 {project}-module-adapter）
    └── 对接外部系统，隔离外部协议
```

**模块间调用**：只经对方模块 `api/` 里的接口在进程内调用，不引入 HTTP / RPC；**严禁**引用对方的 `service/`、`dal/` 与持久层对象。调用外部系统按画像 §5.4 **P-2**「跨系统」一项执行，未定时阻断请用户拍板。

<!-- arch:end -->
## 必守底线

> 仓库组织与聚合模块约定见 [project-layout.md](project-layout.md)。

<!-- arch:microservices -->
1. **API 网关 + BFF + 领域服务职责分离**：
   - 对外 C 端 / B 端 HTTP 只在对应 BFF（`{project}-bff-*`）暴露，由 API 网关统一路由；
   - 领域微服务只暴露供服务间互调的**内部远程接口**（按画像 P-2：HTTP 内部 Controller 或 RPC Provider），不直接对外网用户开放。
2. **每服务独立启动与独立数据库**：
   - 每个 BFF 与每个领域服务的 `*-impl` 各自持有独立启动类、独立配置与独立数据源（BFF 通常无业务库）；
   - **严禁跨服务连表查询（JOIN）、严禁跨服务外键、严禁把跨服务调用包进本地 `@Transactional`**；跨服务写一致性按画像 §5.4 **E-3** 执行（未定则阻断）。
3. **契约与实现分离（`*-api` / `*-impl`）**：
   - `*-api` 仅放远程契约接口/客户端、DTO、枚举、域错误码（及按需事件对象）；
   - 严禁跨服务依赖对方 `*-impl` 内部类；外部南向适配（第三方平台/硬件接入）须收拢在各自专属适配微服务中，业务域不直连外部厂商。
4. **内部接口防外泄与鉴权底线**：
   - 拆成微服务后内部接口经网络可达，**严禁依赖单体的进程内不可达假设**；
   - 严禁直接信任来自公网客户端的身份/内部请求头；具体隔离方式、内部鉴权机制与透传头名严格按画像 §5.4 **P-5** 执行（未定则阻断）。
5. **公共库防膨胀（`{project}-common`）**：
   - 严格遵守画像 §5.4 **P-6** 边界；仅放通用横切工具与基础抽象，**严禁放入业务 DTO/DO、业务枚举或具体领域逻辑**，避免微服务退化为紧耦合单体。
<!-- arch:monolith -->
1. **入口、业务、持久三层分开**：
   - 对外 HTTP 只在模块的 `controller/` 暴露；Controller 只做鉴权、参数守卫与 VO 转换，不写状态机，不编排跨模块写操作；
   - 业务规则只在归属模块的 `service/` 实现一次。
2. **数据归属与事务**：
   - 每张表只归一个模块读写；**严禁跨模块连表查询（JOIN）、严禁跨模块外键、严禁直接使用其他模块的 Mapper / DO**；
   - 同一制品内的多模块写入用本地事务，事务边界放在发起方模块的 `service/`；跨制品或跨外部系统的写一致性按画像 §5.4 **E-3** 执行（未定则阻断）。
3. **模块对外接口与内部实现分离**：
   - `api/` 仅放供其他模块调用的接口、DTO、枚举与错误码（及按需事件对象）；
   - 外部南向适配（第三方平台 / 硬件接入）收拢在适配模块，业务模块不直连外部厂商。
4. **身份与入站鉴别**：
   - 严禁直接信任来自客户端的身份头；出现内部远程接口或回调入站时，隔离与鉴权方式按画像 §5.4 **P-5** 执行（未定则阻断）。
5. **共享代码防膨胀**：
   - 严格遵守画像 §5.4 **P-6** 边界；共享模块与公共库仅放通用横切工具与基础抽象，**严禁为了跨模块复用放入业务 DTO/DO、业务枚举或具体领域逻辑**。
<!-- arch:end -->
6. **数据访问（ORM）**：
   - 按画像 §5.4 **P-3** 选型执行（未定则阻断）；若选用 MyBatis，须遵守 [persistence.md](./persistence.md)；若选用 JPA/jOOQ 等，按该文件被项目规范接管后的内容执行。
7. **领域模型**：
   - 默认 **Service + DO + DTO**；复杂场景可选 **贫血** `domain/model`；状态迁移优先条件更新，非「查聚合 → 内存改 → 全量覆盖」（见 [domain-model-guide.md](../skills/detail-design/references/domain-model-guide.md)）。

## 依赖注入写法

- 纯 Bean 依赖：`@RequiredArgsConstructor` + `private final` 字段（Controller / Provider / Service / Facade 主流写法）。
- 带 `@Value` 配置注入、或需构造期归一化/校验：**手写显式构造器** + `private final` 字段；**禁止 `@Value` 字段注入**（非 final 可变字段，不可测）；把 `@Value` 挪到 `final` 字段也不行——Lombok 生成构造器**不携带** `@Value`，Spring 按类型解析失败。
- 同前缀多个 `@Value` 优先收拢为 `@ConfigurationProperties` 配置类。

## 典型目录归属（以画像 §二 为准）

| 路径 | 归属 |
|------|------|
<!-- arch:microservices -->
| `{project}-gateway/`（可选） | API 网关路由、外部不可信头剥离、内部路径拦截 |
| `{project}-bff-app/`（如有） | 独立启动；C 端对外 Controller、鉴权、DTO↔VO 转换、下游远程调用封装 |
| `{project}-bff-admin/`（如有） | 独立启动；B 端对外 Controller、鉴权、DTO↔VO 转换、下游远程调用封装 |
| `{project}-{domain}/{domain}-api/` | 远程契约客户端/接口、DTO、域错误码（及按 E-4 约定的事件对象） |
| `{project}-{domain}/{domain}-impl/interfaces/` 或 `app/provider/` | 独立启动类 + 内部远程服务入口（HTTP 内部 Controller 或 RPC Provider，按 P-2） |
| `{project}-{domain}/{domain}-impl/app/facade\|service\|client/` | 编排、域逻辑、下游微服务/外部系统 Client 封装 |
| `{project}-{domain}/{domain}-impl/domain/model/` | 可选贫血领域类（复杂 Story） |
| `{project}-{domain}/{domain}-impl/infrastructure/` | 数据实体 DO、持久化访问层（Mapper/Repository）、DO↔DTO 转换 |
| `{project}-{domain}/{domain}-impl/src/main/resources/db/migration/` | 本服务独立数据库迁移脚本（每服务各自维护） |
| `{project}-common/` | 横切通用工具（严格受画像 P-6 约束；响应/异常公共基建按画像 §3.7） |
| `docs/api/{服务标识}/` | 对外 BFF OpenAPI + 内部服务间接口契约（按 P-2） |

<!-- arch:monolith -->
| `{project}-app/`（制品，名称以画像 §二 为准） | 唯一启动类、全局配置与装配；不写业务逻辑 |
| `{project}-module-{domain}/…/controller/` | 对外 Controller（按端分包）、鉴权、Request/VO 转换 |
| `{project}-module-{domain}/…/api/` | 模块对外接口（进程内）、DTO、错误码（及按 E-4 约定的事件对象） |
| `{project}-module-{domain}/…/service/` | 编排、业务逻辑、状态机、本地事务 |
| `{project}-module-{domain}/…/domain/model/` | 可选贫血领域类（复杂 Story） |
| `{project}-module-{domain}/…/dal/` | 数据实体 DO、持久化访问层（Mapper/Repository）、DO↔DTO 转换 |
| 迁移脚本目录（位置以画像 §二 为准） | 数据库迁移脚本；文件名带模块前缀，表名带模块前缀 |
| `{project}-module-adapter/`（可选） | 外部系统 Client 封装与回调入站 |
| 共享模块 / 公共库 | 横切通用工具（严格受画像 P-6 约束；响应/异常公共基建按画像 §3.7） |
| `docs/api/{制品标识}/` | 对外 OpenAPI（一个制品一份） |

> 单模块工程没有 `{project}-module-*` 时，上表的「模块」指按业务域划分的顶层包，规则不变。

<!-- arch:end -->
## URL 与接口文档约定

<!-- arch:microservices -->
- 对外 BFF URL 前缀以画像 §六 为准（格式：`/api/v1/{project}/{end}/`）；内部接口前缀与防外泄策略以画像 §5.4 P-5 为准（如 `/internal/v1/{service}/...`）。
<!-- arch:monolith -->
- 对外 URL 前缀以画像 §六 为准（格式：`/api/v1/{project}/{end}/`）；模块之间不设 HTTP 内部接口。
<!-- arch:end -->
- 响应格式与业务成败判据以画像 §3.7（P-4）与 [response-and-errors.md](response-and-errors.md) 为准。
- HTTP Controller / VO：**中文 JavaDoc** + `@Tag` / `@Operation` / `@Schema`（`swagger-annotations-jakarta`），文案对齐 OpenAPI（细则见 [layer-guides.md](../skills/feature-coding/references/layer-guides.md) §5.1）。

## Lombok 使用约定（白名单）

> **JDK 23+ 重要提示**：自 JDK 23 起 `javac` 默认不再自动发现 classpath 上的注解处理器（JDK-8321314）。若父 POM 未在 `maven-compiler-plugin` 中显式配置 `annotationProcessorPaths`（按 `lombok` → `mapstruct-processor` → `lombok-mapstruct-binding` 顺序），编译时会静默跳过 Lombok 导致所有 getter/setter 报错。新项目启用 Lombok 时务必在父 POM 配齐处理器路径。

| 类别 | 注解 |
| --- | --- |
| **允许** | `@Getter`、`@Setter`、`@Builder`（含 `@Builder.Default`）、`@RequiredArgsConstructor`、`@NoArgsConstructor`、`@AllArgsConstructor`、`@ToString`（须 `exclude` 敏感字段）、`@Slf4j` |
| **禁止** | `@Data`、`@Value`、`@EqualsAndHashCode`（ORM 实体 DO 的 equals/hashCode 语义易错，如需须手写并说明）、`@SneakyThrows`、`@Cleanup`、`@Synchronized`、`val` / `var`、`lombok.experimental.*` |

- **数据库实体 DO**：使用类级 `@Getter` + `@Setter`，禁止 `@Data`。
- **不可变 DTO / VO / 值对象**：优先 Java `record`；需要可变或 Builder 时再用 Lombok。
- **跨端 / 协议契约模块**：若项目存在无框架协议模块，按需禁止引入 Lombok。
- **机器校验**：`validate-skills.sh` §6 扫描全仓 Java 源码，命中禁止的 Lombok 注解即 FAIL（Lombok 为 SOURCE 级注解，ArchUnit 无法检查）。

## 构建命令约定（多模块提速与保缓存）

| 场景 | 命令 | 说明 |
| --- | --- | --- |
| 上游模块有改动，下游要用 | 纯单测/契约模块（契约包、公共库）：`mvn -B -o install -pl <上游模块>`（**不加 `-DskipTests`**，数秒即可拦下枚举/契约计数回归）；含容器 IT 的上游模块：`mvn -B -o -q install -DskipTests -pl <上游模块> -am` | 兼顾零契约漏测与编译提速 |
| 卡内迭代（编码 / L3 修复自测） | • 仅单测（无 IT）：`mvn -B -o test -pl <目标模块> "-Dtest=<受影响单测>"`<br>• 单测 + 定点 IT：`mvn -B -o verify -pl <目标模块> "-Dtest=<受影响单测>" "-Dit.test=<本卡新增/受影响IT>"`<br>• 仅重跑单个 IT（跳过单测）：`mvn -B -o verify -pl <目标模块> "-Dtest=__none__" "-Dsurefire.failIfNoSpecifiedTests=false" "-Dit.test=<改动IT类>"` | **不带 `-am`，且编码与 L3 修复期均须定点过滤（单次控在 30–90s 内）**：<br>① 严禁对无 IT 改动执行 `mvn verify` 而不带 `-DskipITs`（省略 `-Dit.test` 会静默跑完整模块全部存量 `*IT`）；<br>② 仅重跑 IT 时**严禁用 `-DskipTests`**（会连 Failsafe 一并跳过）；<br>③ 单模块精确指定测试类时默认**不加** `failIfNoSpecifiedTests=false`（保留拼写/模块防呆，并核对 `Tests run > 0`；仅多模块逗号 `-pl "modA,modB"` 或 `"-Dtest=__none__"` 时按需附带）；<br>④ L3 修复重容器模块须先定点绿灯，严禁修局部问题无过滤全跑整套容器 IT；新增路由/DDL/基础种子数据须同步更新全量路由或种子数据断言 IT 并纳入 `-Dit.test` |
| 跨模块装配 / 可选依赖 / 全局键改动 | 编码期自检：排查全仓测试清理逻辑 + 对 1 个未引入该 `<optional>true</optional>` 依赖的下游模块跑单测或单 IT 烟雾验证 | 改动共享框架自动装配、可选依赖或全局缓存/锁键前缀时，把跨模块装配冲突与测试清理误伤提前拦截在编码现场，避免收尾全仓 `clean verify` 连续返工 |
| 送审前（代码审查自动门禁） | 无 IT：`mvn -B -o test -pl <目标模块>`；含 IT：`mvn -B -o verify -pl <目标模块> "-Dit.test=<本卡新增/受影响IT>"`（不传 `-Dtest` 自动覆盖模块全量单测） | **受影响模块全量单测 + 本卡新增及直接受影响的定点 IT 全绿即可**；严禁编码/修复/送审前无过滤跑整个模块全量存量 IT 或整套端到端 E2E（既与收尾全仓重复，又易超 5 分钟导致上下文缓存过期重算）；见 [code-review.md](../rules/code-review.md) §一 |
<!-- arch:microservices -->
| Story 收尾 | • `unified` 模式或改动父 POM / 共享库 / 跨服务 `*-api`：`mvn -B -o clean verify`（全量）<br>• 多服务混仓（`per-service` / `milestone-only`）仅改局部独立业务服务：`mvn -B -o -pl "<受影响服务模块>" -am -amd clean verify` | **每张 Story 1 次**：在 `feature-coding` 代码审查后（定点 IT 已随卡写，不再有单独的 IT 阶段）L3 修复完局部快测由主会话发起；**若触发 L3 R2 差量复审，与 R2 复审同步并行启动** |
| Epic 收尾 / 发布前 | • `unified` 模式或改动父 POM / 共享库 / 跨服务 `*-api`：`mvn -B -o clean verify`（全量）<br>• 多服务混仓（`per-service` / `milestone-only`）仅改局部独立业务服务：`mvn -B -o -pl "<涉及服务模块>" -am -amd clean verify` | 1 次；多服务混仓**严禁随业务 Epic 修改根 `pom.xml` 版本 / `<revision>`**（父 POM 仅固定管 BOM 与插件基线，各服务独立维护版本或固定快照） |

<!-- arch:monolith -->
| Story 收尾 | `mvn -B -o clean verify`（全量） | **每张 Story 1 次**：在 `feature-coding` 代码审查后（定点 IT 已随卡写，不再有单独的 IT 阶段）L3 修复完局部快测由主会话发起；**若触发 L3 R2 差量复审，与 R2 复审同步并行启动** |
| Epic 收尾 / 发布前 | `mvn -B -o clean verify`（全量） | 1 次 |

<!-- arch:end -->
<!-- arch:microservices -->
- **单模块仓 / 一服务一独立仓库（画像 §5.4 P-1 模式 B）**：上述命令直接去掉 `-pl <目标模块>`；上游契约变更通过私服制品或契约同步验证。
<!-- arch:monolith -->
- **单模块工程**：上述命令直接去掉 `-pl <目标模块>`。
<!-- arch:end -->
- **离线 `-o` 退路**：首次拉仓、本地 `~/.m2` 缓存为空或本次新增/升级 `pom.xml` 依赖/插件时去掉 `-o` 完成拉取，本地缓存就绪后恢复 `-o`。
- **避免** `-am` 搭配 `test` / `verify` 且不加过滤：会把全部上游模块的单测与容器 IT 重跑一遍。
- **避免** 编码期与 L3 修复期提前无过滤全跑存量 IT 与整套 E2E：容易诱发多次 >3 分钟长等导致上下文缓存过期重算。
- **Windows PowerShell 引号防呆**：传递含点号 `.`、逗号 `,` 或通配符 `*` 的参数（如 `-pl "modA,modB"`、`"-Dtest=A,B"`、`"-Dit.test=..."`、`"-Dsurefire.failIfNoSpecifiedTests=false"`）必须加双引号（Linux/macOS bash 与 PowerShell 均合法），避免被 PowerShell 拆分为非法 Maven lifecycle phase 或参数数组。
- 后台运行构建或等待独立审查时，并行推进不依赖其结论的工作（如 L3 R2 差量复审或下一张无依赖卡的 DD / TS），不要空等。

## 严禁事项

<!-- arch:microservices -->
- 严禁跨服务依赖对方 `*-impl` 或绕过远程契约直接读取他服务数据库表。
- 严禁在未拍板画像 §5.4 第一档（P-1 ~ P-4）或命中未定第二档（P-5、P-6、E-1 ~ E-7）时，由 AI 自行猜测具体中间件或协议写法。
- 严禁在 C 端 BFF 暴露 B 端接口，或在 B 端 BFF 暴露 C 端接口（除双端评审过的共用回调）。
- 严禁将领域服务内部远程路径暴露到公网 API 网关路由。
<!-- arch:monolith -->
- 严禁引用其他模块的 `service/`、`dal/`，或绕过对方 `api/` 直接读写其他模块的表。
- 严禁在未拍板画像 §5.4 第一档（P-1 ~ P-4）或命中未定第二档（P-5、P-6、E-1 ~ E-7）时，由 AI 自行猜测具体中间件或协议写法。
- 严禁在一端的 Controller 分包里暴露另一端的接口（除双端评审过的共用回调）。
- 严禁为了套用别处的写法新建独立的入口服务、远程接口或把模块拆成独立进程；结构变更先改画像 §二 并经用户确认。
<!-- arch:end -->
