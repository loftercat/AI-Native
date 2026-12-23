---
name: api-handoff
description: >-
  把后端已定稿的 OpenAPI 契约打包发布为前端可离线消费的 handoff 包：
  契约快照 + VERSION 版本 pin + Story↔operationId 索引，并校验三件套一致性。
  用于前端开工前交付契约、契约变更后重新发布、前后端联调对不上版本、
  「发一版接口给前端」「handoff 包」「契约同步给前端」等场景。
  只发布不改契约——契约定义归 detail-design。
---

# API handoff 发布（OpenAPI → 前端交接包）

把后端**已定稿**的 OpenAPI 冻结成一份快照包，让前端在没有后端仓库访问权的情况下，
按一个确定版本开发。本质是「以文件为界，而不是以仓库为界」。

## 定位与边界

- **做什么**：契约预检 → 整文件复制快照 → 生成 Story↔operationId 索引 → 写 VERSION → 跑一致性校验
- **不做**：定义或修改契约（归 `detail-design`）；改前端代码；替前端拆卡
- **不做**：增量包（每次都是全量快照 + 全量索引，增量会让前端拼多文件才能理解契约）
- **不做**：打 tag / push（版本标签由用户提供；需要打 tag 时提示用户手动执行）

## 何时触发

- **前端要开工**：契约已定稿，需要交付 handoff 包
- **契约变更后**：`openapi.yaml` 的 operation 语义变了（新增端点/改字段/改错误码）→ 必须重新发布
- **联调对不上版本**：前后端对同一接口行为不一致，先核对双方 VERSION
- **不触发**：单张卡 DD 刚写完、契约还在改；前端是纯 UI 卡且不调接口；代码审查还没闭环（审查修复常会改 OpenAPI 的说明和错误码，快照随即过期）。默认在相关 Story 标「已完成」之后发布

## 前置加载（按序点名）

| # | 资产 | 路径 | 缺失时 |
|---|------|------|--------|
<!-- arch:microservices -->
| 1 | 契约 | `docs/api/{服务标识}/openapi.yaml` | **阻断** |
| 2 | 系统画像（服务标识、前端线位置） | `architecture/system-landscape.md` | **阻断**（不知道目标目录） |
<!-- arch:monolith -->
| 1 | 契约 | `docs/api/{制品标识}/openapi.yaml` | **阻断** |
| 2 | 系统画像（制品标识、前端线位置） | `architecture/system-landscape.md` | **阻断**（不知道目标目录） |
<!-- arch:end -->
| 3 | handoff 目录约定 | `{前端线根}/docs/handoff/README.md` | 降级（用本 Skill §产出 约定） |
| 4 | 版本标签 | 用户提供，或由步骤 5 从 git 推导 | **阻断**（契约有未提交改动 / git 不可用且未显式提供） |

## 输入

<!-- arch:microservices -->
- **必备**：服务标识（如 `{project}-bff-app`、`{service}`）
<!-- arch:monolith -->
- **必备**：制品标识（画像 §二，如 `{project}-app`）
<!-- arch:end -->
- **可选**：目标目录（**先读画像**：画像写了前端独立仓或 handoff 位置的，按画像；没写才用默认 `<项目根>/AI-Native/frontend/docs/handoff`）
- **可选**：版本标签（不提供时由步骤 5 从 git 推导；`TBD` 或推导失败时阻断）

### 触发示例

```text
<!-- arch:microservices -->
/api-handoff 把 {service} 的契约发一版给前端，tag 用 v0.1.0-rc1
<!-- arch:monolith -->
/api-handoff 把 {制品标识} 的契约发一版给前端，tag 用 v0.1.0-rc1
<!-- arch:end -->
前端说建议接口对不上，重新发个 handoff
<!-- arch:microservices -->
/api-handoff {project}-bff-app --target ../frontend/docs/handoff
<!-- arch:monolith -->
/api-handoff {project}-app --target ../frontend/docs/handoff
<!-- arch:end -->
```

---

## 流程

### 步骤 1：定位目标目录（阻断）

1. 读画像，确认前端线根；未配置则问用户要 `--target`
2. 目录不存在 → **阻断**，给出两个选项：
   - 建目录（按 §产出 的三件套约定初始化）
   - 显式指定跨仓路径（`--target`；提示：跨仓写入后需在前端仓自行提交）
3. 非标准布局（前端独立仓库、多前端线）用环境变量 `HANDOFF_DIR` 固定目录；
   **自检时必须指向同一目录**，否则门禁会按「未发布」跳过
4. 前端线根与后端仓不在同一 git 仓库时，**只写文件不提交**，并在报告里注明「跨仓，需前端仓提交」

### 步骤 2：契约预检（阻断）

逐项检查，任一失败即停，不要生成半成品包：

| 检查 | 判定 |
|------|------|
<!-- arch:microservices -->
| 文件存在、零 Tab、结构合法且全量 `$ref` 零悬空 | 运行 `python scripts/openapi_ops.py --check docs/api/{服务标识}/openapi.yaml`（零三方依赖，一站式校验 Tab / `$ref` / `operationId` / `x-stories`） |
<!-- arch:monolith -->
| 文件存在、零 Tab、结构合法且全量 `$ref` 零悬空 | 运行 `python scripts/openapi_ops.py --check docs/api/{制品标识}/openapi.yaml`（零三方依赖，一站式校验 Tab / `$ref` / `operationId` / `x-stories`） |
<!-- arch:end -->
| 发布范围 | 按画像 §3.9 核对整份契约，仅发布供目标前端使用的对外接口。混有内部接口时阻断，交 `detail-design` 分离契约 |
| 每个 operation 有 `operationId` 且**文档内全局唯一** | 缺失/重复 → 阻断，提示回 `detail-design` 补 |
| 每个 operation 有 `x-stories`（行内数组） | 缺失或块状写法 → 阻断（索引无法生成） |
| `info.description` 含全局约定 | 至少覆盖 Result 语义、错误码分段，以及画像里本项目实际有的约定（对外 ID、幂等、额度等，画像没有的不要求）；缺必需项 → 阻断 |

> 契约缺元数据时**不要**在本 Skill 里补写契约——那属于 `detail-design`。阻断并给出要补的清单。

### 步骤 3：生成快照

```bash
mkdir -p {target}/openapi
<!-- arch:microservices -->
cp docs/api/{服务标识}/openapi.yaml {target}/openapi/{服务标识}.yaml
<!-- arch:monolith -->
cp docs/api/{制品标识}/openapi.yaml {target}/openapi/{制品标识}.yaml
<!-- arch:end -->
```

整文件复制，**不改任何内容**（换行符差异由门禁忽略，字段/描述一律不改）。

### 步骤 4：生成索引

```bash
# 一份契约
<!-- arch:microservices -->
bash scripts/gen-stories-index.sh {target}/stories-index.md {target}/openapi/{服务标识}.yaml
<!-- arch:monolith -->
bash scripts/gen-stories-index.sh {target}/stories-index.md {target}/openapi/{制品标识}.yaml
<!-- arch:end -->
# 多份契约一次生成（不要逐个生成再拼接——生成器整文件重写，后一个会清掉前一个）
bash scripts/gen-stories-index.sh {target}/stories-index.md {target}/openapi/*.yaml
```

<!-- arch:microservices -->
脚本从 `x-stories` 反查，按服务分节、服务内按 Story 分组，输出：
<!-- arch:monolith -->
脚本从 `x-stories` 反查，按制品分节、制品内按 Story 分组，输出：
<!-- arch:end -->

```markdown
# Story ↔ operationId 索引

> 由 `scripts/gen-stories-index.sh` 从 OpenAPI 的 `x-stories` 自动生成，不要手工编辑。

<!-- arch:microservices -->
## {project}-bff-app
<!-- arch:monolith -->
## {project}-app
<!-- arch:end -->

### STORY-E01-011
| operationId | Method | Path | 说明 |
|---|---|---|---|
| listItems | GET | /api/v1/{project}/app/{resources} | 查询资源列表 |
| updateItem | PATCH | /api/v1/{project}/app/{resources}/{id} | 更新资源 |
```

> 契约里出现脚本不支持的 HTTP 方法、或 `x-stories` 缺失，脚本会非 0 退出并列出具体 operation——不要绕过，回 `detail-design` 补契约。

### 步骤 5：写 VERSION（版本来源必须可复现）

先确定版本标签。三条硬规则：

<!-- arch:microservices -->
1. **契约有未提交改动 → 阻断**。`git status --porcelain docs/api/{服务标识}/` 非空时，
<!-- arch:monolith -->
1. **契约有未提交改动 → 阻断**。`git status --porcelain docs/api/{制品标识}/` 非空时，
<!-- arch:end -->
   VERSION 指向的 commit 里没有这份契约——前端按 SHA 找不到对应代码。
   先提交或打 tag 再发；不要用「反正是本地文件」绕过。
2. **git 不可用（不在仓 / 未 init / 没装 git）→ 阻断**，要求用户显式提供版本标签。
   没有可追溯的锚点，VERSION 就是一句空话。
<!-- arch:microservices -->
3. **无 tag 时用短 SHA，并标注「未打 tag」**：`{service} @ {short-sha}（未打 tag）`。
<!-- arch:monolith -->
3. **无 tag 时用短 SHA，并标注「未打 tag」**：`{制品标识} @ {short-sha}（未打 tag）`。
<!-- arch:end -->
   让前端知道这是临时版本，不是正式发布；同时提醒后续补 tag。

```text
<!-- arch:microservices -->
{服务标识} @ {tag 或 commit SHA 前 7 位}[（未打 tag）]
<!-- arch:monolith -->
{制品标识} @ {tag 或 commit SHA 前 7 位}[（未打 tag）]
<!-- arch:end -->
播种：{YYYY-MM-DD}
变更：{本版相对上一版的摘要；首次发布写「首版」}
```

多份契约时**每份一行**，播种与变更可共用一段。

变更摘要的取法：与目标目录里的**旧快照**做 operation 级 diff（按 operationId 比对），
列出「新增 / 删除 / 变更」的 operationId；无旧快照则写「首版」，跳过 diff。

**交付说明（`README.md`）**：handoff 目录里放一份给前端看的说明，固定三段：**范围**（本版交付哪些 Story、哪些接口，没交付的明说）、**前端约定**（鉴权头、分页、错误码怎么处理、联调环境地址由谁提供）、**已知差异**（契约与当前实现不一致或尚未实现的点）。已有就增量更新，不要每版重写。
**不要**写「详见 git log」——前端不读后端仓。

### 步骤 6：校验（阻断）

```bash
bash scripts/validate-skills.sh
# 非标准布局（跨仓/多前端线）：HANDOFF_DIR=/path/to/handoff bash scripts/validate-skills.sh
```

输出里出现「[SKIP] handoff」说明校验器没找到 handoff 目录、**这一段没检查**，用 `HANDOFF_DIR` 指定后重跑。也可以单独跑 `python scripts/workflow_checks.py handoff [--handoff DIR]`，它会指出快照从第几行开始和源契约不一致。

第 5 段会检查三件套：存在性、快照逐字节一致、VERSION 非 TBD、索引覆盖全部 operationId。
失败 → 报告具体项并停；不要「先发布再修」。

> **前端词表轻提醒（非阻断）**：若本版契约新增或变更了前端可见的业务术语或状态枚举，可在 `VERSION` 变更摘要中顺带注明，并在交付后提醒前端按需同步至 `{前端线根}/glossary/domain-glossary.md`（本 Skill 不直接修改前端词表）。

---

## 产出

```text
{前端线根}/docs/handoff/
<!-- arch:microservices -->
├── openapi/{服务标识}.yaml   # 契约快照（整文件，未改）
<!-- arch:monolith -->
├── openapi/{制品标识}.yaml   # 契约快照（整文件，未改）
<!-- arch:end -->
├── VERSION                   # 版本 pin + 播种日期 + 变更摘要
└── stories-index.md          # Story ↔ operationId（脚本生成）
```

多份契约时 `openapi/` 下多个 yaml，`VERSION` 为每份契约各写一行（门禁按 yaml 文件名逐行校验），
`stories-index.md` 按服务分节（`## {服务}` → `### {Story}`）。

**多前端线**（App + Admin 各自消费不同服务）：每个前端线一个 handoff 目录，逐条发布——
生成器一次可传多个 yaml，但目标目录与 `HANDOFF_DIR` 是单值；门禁也只校验一个目录。

## 自检清单

<!-- arch:microservices -->
- [ ] 快照与 `docs/api/{服务标识}/openapi.yaml` **内容一致**（门禁忽略换行符差异，其余任何改动都会 FAIL）
<!-- arch:monolith -->
- [ ] 快照与 `docs/api/{制品标识}/openapi.yaml` **内容一致**（门禁忽略换行符差异，其余任何改动都会 FAIL）
<!-- arch:end -->
- [ ] VERSION 指向的 commit 里**确实包含**当前契约（发布时无未提交改动）
- [ ] 无 tag 时 VERSION 已标注「未打 tag」
- [ ] `VERSION` 非 TBD，含 tag/SHA + 播种日期 + 变更摘要
- [ ] `stories-index.md` 覆盖 openapi 里**全部** operationId（不是只列主流程）
- [ ] 目标目录缺失时已阻断并让用户选择，没有静默跳过
- [ ] 前端只看 `docs/handoff/` 就能开工——不需要问后端要任何东西

## 反模式

| 反模式 | 后果 |
|--------|------|
| 只发 `openapi.yaml` | 前端不知道对着哪版写，联调必踩「代码都对、接口不通」 |
| 把 `docs/api/` 整个目录拷过去 | 其中含非本前端用的服务；handoff 只放本前端消费的服务 |
| 在前端目录里改快照 | 快照失真；契约变更只能从后端重新发布 |
| 契约没定稿就发 | 前端按半成品开发，返工成本高于等待 |
| 后端改了契约不重发 | 前端快照过期且无人发现——靠 `validate-skills.sh` 第 5 段兜底 |
| 在本 Skill 里补 operationId / x-stories | 越界改了契约；应回 `detail-design` |

## 与相邻 Skill 的关系

| Skill | 关系 |
|-------|------|
| `detail-design` | 上游：定义契约（含 `operationId` + `x-stories`）；契约变更后通知重发 |
| `feature-coding` | 下游：按契约实现；不得改非当前 Story 的 operation 语义 |
| `frontend-story-splitting` | 消费方：handoff 是**阻断输入**（纯 UI 卡豁免） |
| `frontend-detail-design` / `frontend-feature-coding` | 消费方：同样以快照为准 |
