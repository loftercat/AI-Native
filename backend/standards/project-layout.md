# 项目布局与工作流边界

> 规范槽位 `project-layout`（见 [README.md](README.md)）：工作流资产、项目工件、业务代码各放哪。项目有自己的工程结构规范时，由它接管本文件的「标准布局」与「模块聚合」两节，其余小节是工作流自身约定，保留。

<!-- arch:microservices -->
> 目的：工作流（方法 + 工件）与业务代码各有其位，不混放。仓库组织模式（单仓库多服务 vs 一服务一独立仓库）不在模板写死，接入时按画像 [system-landscape.md](../architecture/system-landscape.md) §5.4 P-1 选定后落地。
<!-- arch:monolith -->
> 目的：工作流（方法 + 工件）与业务代码各有其位，不混放。业务代码的模块划分以画像 [system-landscape.md](../architecture/system-landscape.md) §二 为准。
<!-- arch:end -->

## 一、五类资产

| 类型 | 内容 | 归属 |
|------|------|------|
| 工作流方法 | `AI-Native/{线}/` 下 `skills/`、`rules/`、`standards/`（技术规范，项目可接管）、`templates/`、`reference/`、`hooks/`、`scripts/`、`docs/{methodology,agile,training,_golden}`（`agile`、`training` 仅后端线） | 工作流层 |
| 项目上下文（线根） | `AI-Native/{线}/` 下 `architecture/`（画像）、`glossary/`（词表）；前端 `docs/{handoff,prototype}`（契约快照与设计稿） | 工作流层（项目数据，模板升级不覆盖） |
| 项目产物 | **项目根** `docs/{requirements,design,test-spec,qa,api,schema,archive}`；前端线为前端工程根 `docs/{requirements,design}`（3 道独立只读审查在对话内闭环，严禁落盘 `docs/reviews/`；若项目按需用 `scripts/gen_code_map.py --write` 生成本地代码索引 `docs/code-map.md`，属可选只读派生视图，推荐直接 `--stdout` 即时直查或加入 `.gitignore`，不纳入强制门禁） | **项目根** |
| 可执行测试 | **项目根** `tests/{blackbox,data}` | **项目根**（或独立 QA/总仓） |
<!-- arch:microservices -->
| 业务代码 | 画像中的服务工程与构建文件 | 路径以画像 §二 服务表为准 |
<!-- arch:monolith -->
| 业务代码 | 制品（启动模块）、业务模块工程与构建文件 | 路径以画像 §二 模块表为准 |
<!-- arch:end -->

## 二、标准布局（AI-Native 嵌入式）

模板整目录嵌入项目根（由接入脚本放入并生成项目根 `AGENTS.md`，见 [ONBOARDING.md](../../ONBOARDING.md)）；存量项目原有代码不动。

<!-- arch:microservices -->
### 模式 A：单仓库多服务（画像 P-1 默认推荐）

多个微服务放在同一个 Git 仓库中，文档与工作流统一放在仓库根：

```text
{project}/
├── AGENTS.md                  # 项目 AI 入口（接入脚本生成）
├── README.md                  # 项目自己的说明
├── docs/                      # 项目工件：requirements / design / test-spec / qa / api / schema / archive（3 道独立只读审查对话内闭环，不落盘 reviews/）
├── tests/                     # 跨服务可执行测试：blackbox / data
├── {project}-gateway/         # 可选：API 网关服务（独立启动）
├── {project}-bff-app/         # 可选的 C 端 BFF 服务（独立启动，对外 HTTP）
├── {project}-bff-admin/       # 可选的 B 端 BFF 服务（独立启动，对外 HTTP）
├── {project}-{domain}/        # 领域微服务聚合目录（packaging=pom）
│   ├── {domain}-api/          # 契约包：远程客户端接口、DTO、域错误码、事件对象
│   └── {domain}-impl/         # 独立启动服务：内部接口入口、业务逻辑、独立 DB 迁移脚本与 *IT
├── {project}-common/          # 横切公共库（受画像 §5.4 P-6 边界约束）
└── AI-Native/                 # 工作流层（模板整目录；升级时只对比替换通用层）
    ├── backend/               # 后端线根
    └── frontend/              # 前端线根（可选）
```

### 模式 B：一服务一独立仓库（画像 P-1 选择多仓时）

每个微服务独占一个 Git 仓库；接入时须在画像 §5.4 P-1 明确以下 3 项并同步本节：

1. **跨服务文档总仓**：EPIC / JSD / HLD / 跨服务交付计划的存放仓库与目录路径（Epic 卡是编号唯一事实源）。
2. **契约跨仓同步方式**：`*-api`（如发布私服 Maven 制品）与 `docs/api/{服务标识}/` 接口文档如何在提供方与调用方仓库之间同步与锁定版本。
3. **工作流与校验复用**：每个服务仓引入 `AI-Native/backend/` 子集或通过统一同步脚本分发，服务内 Story / DD / TS 落本服务仓 `docs/`（3 道独立只读审查均在对话内闭环，不落盘 `docs/reviews/`），`validate-skills.sh` 在各仓独立执行。

<!-- arch:monolith -->
### 单仓多模块

按画像 §二 登记部署制品和业务模块。下图以一个启动模块为例，文档与工作流放在仓库根。

```text
{project}/
├── AGENTS.md                      # 项目 AI 入口
├── README.md                      # 项目自己的说明
├── docs/                          # 项目工件：requirements / design / test-spec / qa / api / schema / archive（3 道独立只读审查对话内闭环，不落盘 reviews/）
├── tests/                         # 部署后可执行测试：blackbox / data
├── {project}-app/                 # 制品：制品的启动类、全局配置与装配、集成测试 *IT
├── {project}-module-{domain}/     # 业务模块（每个业务域一个）
│   └── src/main/java/{pkg}/{domain}/
│       ├── api/                   # 模块对外接口（进程内）：接口、DTO、错误码
│       ├── controller/            # 对外 HTTP 入口（按端分包）
│       ├── service/               # 业务逻辑、状态机、事务
│       └── dal/                   # DO、Mapper / Repository
├── {project}-module-adapter/      # 可选：外部系统适配
└── AI-Native/                     # 工作流层（模板整目录；升级时只对比替换通用层）
    ├── backend/                   # 后端线根
    └── frontend/                  # 前端线根（可选）
```

- 模块名、制品名与迁移脚本位置以画像 §二 为准，上图只是默认形态；存量项目按现状登记，不为对齐上图改目录。
- 仓库里有多个制品时（例如另有一个独立的长连接服务），每个制品在画像 §二 单列一行；制品之间按画像 §5.4 P-2「跨系统」的协议调用，其余规则不变。
- 单模块工程（没有 `{project}-module-*`）：模块 = 按业务域划分的顶层包，包内同样分 `api / controller / service / dal`。

<!-- arch:end -->
### 通用路径约定

- **工作流资产按线根**（`AI-Native/backend/`、`AI-Native/frontend/`）解析：`skills/`、`rules/`、`docs/{methodology,agile,training}`、`docs/**/_golden`、前端 `docs/{handoff,prototype}` 均相对线根。
- **工件按项目根**解析：`docs/{requirements,design,test-spec,qa,api,schema,archive}` 与 `tests/{blackbox,data}` 相对项目根；前端线为**前端工程根** `docs/{requirements,design}`（与 `pages/` 同级）。
- **后端线校验器**同时扫描线根 `docs/`（模板仓自检）与项目根 `docs/`（接入后工件）；线根出现非 `_golden` 工件会提示迁移（前端线校验器只查链接，无 Story 门禁）。
- Skill 找业务代码按画像 §二 登记的路径，不依赖目录巧合。
- **不要拆散 `AI-Native/`**：把 skills/ 或画像挪到项目其他位置会让线根路径约定与校验器失效；要调整就整层一起动，并同步项目根 `AGENTS.md` 的指路。

## 三、模板升级

母版（GitHub）通用层更新后，只把 `AI-Native/{线}/` 下的方法目录（`skills/`、`rules/`、`templates/`、`reference/`、`scripts/`、`docs/methodology` 等）与母版对比合并；`architecture/`（画像）、`glossary/`、`standards/` 里已被项目规范接管的文件、`docs/**/_golden`（已按项目业务重写，视为项目资产）、前端 `docs/{handoff,prototype}` 与项目根 `docs/`、`tests/` 是项目自己的，**不随模板覆盖**。

<!-- arch:microservices -->
## 四、领域微服务模块聚合

```text
{project}-{domain}/              # packaging=pom，仅聚合
├── {domain}-api/                # 契约：远程接口/客户端、DTO、枚举、域错误码
└── {domain}-impl/               # 独立启动服务：内部远程入口/Service/Client/持久化 + 独立 DB 迁移 + *IT
```

- 外层聚合目录保留项目前缀（如 `meeting-room`）；内部子模块可去前缀（`room-api`、`room-impl`），避免 `meeting-room/meeting-room-api` 重复。
- artifactId 与目录一致；依赖方向只允许 `impl → api`，其他服务与 BFF 只能依赖 `*-api`，**严禁依赖其他服务的 `*-impl`**。
- 每个领域服务的 `{domain}-impl` 与每个 BFF 均为独立可执行服务；单仓库多服务下构建指定服务用相对路径并遵循 [coding.md](coding.md)「构建命令约定」：上游纯单测 `*-api` 先 `mvn -B -o install -pl {project}-{domain}/{domain}-api`（不跳单测），目标服务纯单测跑 `mvn -B -o test -pl {project}-{domain}/{domain}-impl`，含 IT 跑 `mvn -B -o verify -pl {project}-{domain}/{domain}-impl "-Dit.test=..."`（**不带 `-am`**，含 `.` / `,` / `*` 参数加双引号；裸 artifactId 不会解析），每张 Story 收尾再跑 1 次全仓 `mvn -B -o clean verify`。
- 仅单一简单服务可不设聚合目录；不要为了聚合造空模块或空 POM。

详细 Java 微服务约束见 [coding.md](coding.md)。
<!-- arch:monolith -->
## 四、业务模块聚合

```text
{project}-module-{domain}/       # 一个业务域一个 Maven 模块
└── src/main/java/{pkg}/{domain}/
    ├── api/                     # 对外接口：其他模块只能依赖这里
    ├── controller/              # 对外 HTTP 入口
    ├── service/                 # 业务逻辑
    └── dal/                     # 持久层
```

- artifactId 与目录一致；依赖方向只允许「制品 → 业务模块」「业务模块 → 其他模块的 `api/`」，**严禁依赖其他模块的 `service/`、`dal/`**。包级约束靠代码审查与 ArchUnit（如已引入）守住。
- 模块对外接口也可以拆成独立的 `{domain}-api` 子模块，用 Maven 依赖强制隔离；用哪种以画像 §二 登记为准，同一项目只用一种。
- 构建指定模块用相对路径并遵循 [coding.md](coding.md)「构建命令约定」：卡内纯单测跑 `mvn -B -o test -pl {project}-module-{domain}`，含 IT 跑 `mvn -B -o verify -pl {project}-app "-Dit.test=..."`（**不带 `-am`**，含 `.` / `,` / `*` 参数加双引号），每张 Story 收尾再跑 1 次全仓 `mvn -B -o clean verify`。
- 不要为了套用结构造空模块或空 POM。

详细编码约束见 [coding.md](coding.md)。
<!-- arch:end -->
