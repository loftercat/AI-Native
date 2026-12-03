---
name: frontend-story-splitting
description: >-
  将 Epic/PRD/原型 + 后端 OpenAPI handoff 拆为带 AC 的前端 Story 卡（STORY-FE-*）。
  用于前端需求拆解、迭代规划、写 docs/requirements 时。不改 OpenAPI、不写后端代码。
---

# 前端 Story 拆分（frontend-story-splitting）

## 1. 定位

**把 Epic/PRD/原型 + 后端 OpenAPI 拆成可独立验收的前端 Story（AC/BR + 本卡 operationId 范围），落盘到迭代目录——只做需求语义，不做详设、页面代码。**

项目专属契约路径、baseUrl 与鉴权信息一律从 [architecture/system-landscape.md](../../architecture/system-landscape.md) §四 读取。

## 2. 何时触发

- 新 Epic / 迭代规划 / 从 PRD 或后端 Story 拆前端卡
- 用户要求写 `docs/requirements/{Epic编号}/STORY-FE-*.md`

**不触发**：页面详设、组件代码、OpenAPI 设计。

## 3. 前置加载（按序）

| # | 资产 | 路径 | 缺失时 |
|---|------|------|--------|
| 1 | Epic 编号 | 后端 `docs/handoff/stories-index.md` 中的 `STORY-E{nn}-*` / 输入 Epic 卡 | 询问用户 |
| 2 | 系统画像 | `architecture/system-landscape.md` | **阻断** |
| 3 | AGENTS.md | 做什么 / 不做什么 | 必须读 |
| 4 | 后端 OpenAPI | `docs/handoff/openapi/{后端BFF服务标识}.yaml`（见画像 §四） | **阻断**（仅含集成层的 Story；纯 UI 卡豁免） |
| 5 | 契约版本 | `docs/handoff/VERSION` | **阻断**（随第 4 项豁免；纯 UI 卡不适用） |
| 6 | Epic/PRD/原型 | Epic 来源路径 | 必须有（至少其一） |
| 7 | 后端 Story 摘要 | §1 用户故事 + §2.3 前端职责 + 相关 AC/BR | 强烈推荐 |
| 8 | 词表 | `glossary/domain-glossary.md` | 降级 |
| 9 | Rule | `rules/miniprogram-project.md`、`rules/api-client-conventions.md` | 必须读 |

## 4. 拆卡步骤

```text
1. 读 Epic/PRD/原型 → 划定页面/用户价值 → 候选 STORY-FE
2. 读 docs/handoff/stories-index.md（**只读**；由后端 `api-handoff` 生成，手工增删会在下次重发时被整文件覆盖）或按关键字检索 openapi.yaml 定位本页 paths 与 operationId 行号（**超大 openapi.yaml 仅按行号局部 read_file，严禁整文件通读**）
3. 读每个 operation 的局部 schema / examples → 把分支写成可验收 AC（Given/When/Then）
4. 视觉项在「设计稿」节登记稿件位置与状态（§6）；无稿的项标 `UI: TBD`；不调 API 的 Story 可不绑 operationId
5. 产出 STORY-FE-*.md（文首须含表头元信息：`Epic` 与 `状态`，见 §6），每条 API 相关 AC 附追溯（§7 格式）
6. **确认放行（进入详设前）**：常规简单卡经人工确认、复杂/多卡 Epic 建议派独立只读审查人按批并行核对（`operationId` 归属、权限/状态边界、设计稿登记、不越界，对话内闭环，**严禁落盘 `docs/reviews/` 报告**），确认无误后将表头 `状态` 置为「已确认」再进入 `frontend-detail-design`
```

## 5. 与后端 Story 的分工

- **后端 Story**：领域规则、BFF/微服务职责、「前端另仓」行为线索
- **OpenAPI**：字段名、枚举、错误码、examples——**接口语义只认 YAML**
- **前端 Story**：页面路由、交互、状态机、错误展示；**不得**重新定义 API 字段

## 6. 前端 Story 必含节

```markdown
# STORY-FE-{Epic编号}-{序号}-{slug}

| 字段 | 值 |
|------|-----|
| Epic | {Epic编号} |
| 状态 | 草稿 |

## 契约
| 项 | 值 |
|----|-----|
| OpenAPI 文件 | docs/handoff/openapi/{后端BFF服务标识}.yaml |
| 契约版本 | `{tag 或 commit SHA}` |
| baseUrl | {见画像 §四} |

## 本卡 API 范围
| AC | operationId | Method | Path | 说明 |
|----|-------------|--------|------|------|

## 设计稿
| 页面/组件 | 稿件位置 | 状态 |
|-----------|---------|------|
| {页面-区域} | docs/prototype/{稿件文件} | 已定稿 / 草稿 |

- 有稿登记位置与状态；无稿写 `无 → UI: TBD`；纯 UI 卡本节是主要验收依据

## 不在本卡范围
- 列出其它 operationId，防止编码越界
```

## 7. AC 追溯格式

```markdown
- **后端 Story**：STORY-{Epic编号}-{序号}（摘要：§1 + §2.3 + 相关 AC/BR；完整文件见后端仓）
- **OpenAPI**：operationId `{operationId}`（{METHOD} `{baseUrl}/{path}`）
- **契约版本**：{后端BFF服务标识} @ `{VERSION}`
- **Given/When/Then**：…（视觉项引用 §设计稿 锚点；无稿才标 `UI: TBD`）
```

## 8. 不做

- 改 OpenAPI、写后端代码
- 页面详设（组件树、状态机）→ `frontend-detail-design`
- 页面/组件代码 → `frontend-feature-coding`
- 重新定义 API 字段或错误码

## 9. 反模式

- 只丢整份 openapi.yaml、不在 Story 点名本卡 operationId
- 只写接口 path、不提供 OpenAPI 文件或版本
- 前端 AC 重新定义后端字段名
- 视觉 AC 一律标 `UI: TBD`、不登记设计稿位置（验收标准实际为空）
