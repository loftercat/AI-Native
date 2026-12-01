# 敏捷卡片命名约定

工件主键：**Epic 编号** `E{nn}`（例 `E01`）。Epic 卡是编号与目标版本的**唯一事实源**；是否已发布以 `git tag v{目标版本}` 为准。

> 本文件是命名/落点契约；工作流全景见 [AI-Native/README.md](../../../README.md) 与 [rules/project-layout.md](../../rules/project-layout.md)。

## 文档路径

| 工件 | 路径 |
| --- | --- |
| Epic 需求 | `docs/requirements/epics/EPIC-{Epic编号}-{slug}.md` |
| 旅程场景（JSD） | `docs/requirements/epics/JSD-EPIC-{Epic编号}-{slug}.md` |
| 概设（HLD） | `docs/design/epics/HLD-EPIC-{Epic编号}-{slug}.md` |
| Epic 版本总览（自动生成） | `docs/requirements/epics/README.md` |
| 交付计划 | `docs/requirements/{Epic编号}/README-{Epic编号}-交付计划.md` |
| Story | `docs/requirements/{Epic编号}/STORY-{Epic编号}-{序号}-{slug}.md` |
| 详设 | `docs/design/{Epic编号}/DD-STORY-{Epic编号}-{序号}-{slug}.md` |
| 测试规格（TS） | `docs/test-spec/{Epic编号}/TS-STORY-{Epic编号}-{序号}-{slug}.md` |
| QA 验收清单 / 追溯 CSV | `docs/qa/{Epic编号}/AC-STORY-{Epic编号}-{序号}-{slug}.md`、`tc-traceability-STORY-{Epic编号}-{序号}.csv` |
| 数据画像（DP） | `docs/qa/data-profiles/{Epic编号}/DP-STORY-{Epic编号}-{序号}-{slug}.yaml` |
| 修复报告（FIX） | `docs/qa/{Epic编号}/FIX-{Epic编号}-{序号}-{slug}.md` |
| Story 审查报告 | `docs/reviews/{Epic编号}/REVIEW-STORY-{Epic编号}-{序号}-{slug}.md` |
| DD / TS / 代码审查报告 | `docs/reviews/{Epic编号}/REVIEW-{DD\|TS\|CODE-IMPL\|CODE-IT\|CODE-BB\|CODE-SEED}-STORY-{Epic编号}-{序号}-{slug}.md` |
| 缺陷代码审查报告 | `docs/reviews/{Epic编号}/REVIEW-CODE-FIX-{Bug编号}-{slug}.md` |
| JSD / HLD 审查报告 | `docs/reviews/{Epic编号}/REVIEW-{JSD\|HLD}-{Epic编号}-{slug}.md` |
| 接入审查 | `docs/reviews/{Epic编号}/REVIEW-ONBOARD-{YYYY-MM-DD}.md` |
| 归档摘要（可选） | `docs/archive/ARCHIVE-{Epic编号}-summary.md` |

> 前端线 Story / DD / 代码审查报告落点在前端工程根 `docs/{requirements,design,reviews}/{Epic编号}/`（编号取自后端 `docs/handoff/stories-index.md` 或对应 Epic）。

## 命名规则

- **Epic 编号**：`E` + 两位数字，从 `E01` 起连续递增；新编号 = 现有最大编号 + 1，不复用、不跳号。
- **序号**：Epic 内从 `001` 递增。
- **slug**：小写英文连字符，如 `checkpoint-middleware`、`health-api`。
- **Golden**（方法论样例）：放在 `docs/requirements/_golden/`、`docs/design/_golden/HLD-EPIC-GOLDEN-*` 等 `_golden` 目录，不用真实 Epic 编号。

## 编号来源（无全局指针）

| 环节 | 编号取自 |
| --- | --- |
| `journey-scenario-design` / `high-level-design`（起草 Epic 卡） | 现有 `EPIC-E{nn}-*` 最大编号 + 1 |
| `story-splitting` | 输入的 HLD / Epic 卡表头「编号」 |
| `detail-design` / `test-spec-alignment` / `feature-coding` / `integration-test-design` / QA 专线 | Story 所在目录名 |
| `bugfix` | 受影响 Story 所属 Epic；推不出时询问 |
| `api-handoff` | Epic 对应的 `v{目标版本}` git tag（未打 tag 时 `v{目标版本}-rc1`） |
| `frontend-*` | 后端 `docs/handoff/stories-index.md` 中的 `STORY-E{nn}-*` / 对应 Epic 卡；纯 UI 卡询问用户 |

> `config/current-sprint` 与 `docs/agile/sprint-registry.yaml` 已废弃；校验器发现它们重新出现即 FAIL。

## 版本与发布

Epic 卡表头必含：`编号`、`状态`（文档评审：草稿 / 评审中 / 已确认）、`交付状态`（`规划中 / 进行中 / 已完成`）、`前置 Epic`、`目标版本`（语义化版本 `x.y.z`）。

- **是否已发布直接看 `git tag`**（如 `v0.2.0`）：不在 Epic 卡里维护「已发布」状态、不手填 commit SHA，避免「先打 tag 还是先改文档」的二次提交死循环。
- **版本说明（可选）**：卡内 `## 发布记录` 仅用于记录补丁版本（`0.x.1`）或合并发布备注（如「并入 `v0.2.0`」），不作为发布门禁；归档摘要 `docs/archive/ARCHIVE-{Epic编号}-summary.md` 同样为可选（需要复盘时再生成）。
- 约定：一个 Epic 完成 = 一次 minor 发布（E01→`0.1.0`、E02→`0.2.0`…，首个正式里程碑发 `1.0.0`）。
- **同一时刻最多 1 个 Epic 处于「进行中」**（FAIL）。
- **目标版本不得重复**（FAIL）；应随编号递增（不递增 WARN，允许「规划中」Epic 调整顺序）。
- **Maven `<revision>` 自适应校验**（FAIL）：若项目使用 Maven `${revision}`（如 `0.x.0-SNAPSHOT`），`<revision>` 须等于「进行中」Epic（无则取编号最大的「已完成」Epic）的 `{目标版本}-SNAPSHOT`；不使用 `${revision}` 的项目自动跳过。
- **OpenAPI `info.version` 校验**（FAIL）：`docs/api/*/openapi.yaml` 的 `info.version` 须为干净的 `x.y.z`（禁止 `-Snn` 等后缀），且不高于当前最大 Epic 目标版本。
- **收尾 / 前置未打 tag 提醒**（WARN）：进行中 Epic 全部 Story 已过代码审查时提醒可收尾；前置 Epic 未「已完成」或未打 `v{目标版本}` tag 时提醒。
- **编号连续、不跳号**（FAIL）：要先做后面的内容，就把中间的 Epic 建卡置「规划中」占位。
- **进度与总览**：随时运行 `python AI-Native/backend/scripts/epic_registry.py --status` 查看实时进度、git tag 与下一步命令；修改 Epic 卡后运行 `--write` 刷新 `docs/requirements/epics/README.md`（禁止手改，校验器比对不一致即 FAIL）。
