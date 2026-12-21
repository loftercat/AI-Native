# 敏捷卡片命名约定

<!-- arch:microservices -->
工件主键：**Epic 编号** `E{nn}`（例 `E01`）。Epic 卡是编号与目标版本的**唯一事实源**；是否已发布按画像 `§5.4 P-1` 发布模式以 `git tag` 为准（`v{目标版本}` 或多服务混仓 `{service}/v{x.y.z}`）。
<!-- arch:monolith -->
工件主键：**Epic 编号** `E{nn}`（例 `E01`）。Epic 卡是编号与目标版本的**唯一事实源**；是否已发布按画像 `§5.4 P-1` 发布模式以 `git tag` 为准（单体默认 `v{目标版本}`）。
<!-- arch:end -->

> 本文件是命名/落点契约；工作流全景见 [AI-Native/README.md](../../../README.md) 与 [standards/project-layout.md](../../standards/project-layout.md)。

## 文档路径

| 工件 | 路径 |
| --- | --- |
| Epic 需求 | `docs/requirements/epics/EPIC-{Epic编号}-{slug}.md` |
| 旅程场景（JSD） | `docs/requirements/epics/JSD-EPIC-{Epic编号}-{slug}.md` |
| 概设（HLD） | `docs/design/hld/HLD-EPIC-{Epic编号}-{slug}.md` |
| Epic 版本总览（自动生成） | `docs/requirements/epics/README.md` |
| 交付计划 | `docs/requirements/{Epic编号}/README-{Epic编号}-交付计划.md` |
| Story | `docs/requirements/{Epic编号}/STORY-{Epic编号}-{序号}-{slug}.md` |
| 详设 | `docs/design/{Epic编号}/DD-STORY-{Epic编号}-{序号}-{slug}.md` |
| 实现汇总（可选） | `docs/design/summaries/SUMMARY-STORY-{Epic编号}-{序号}-{slug}.md`（默认仅对话输出，按需落盘） |
| 测试规格（TS） | `docs/test-spec/{Epic编号}/TS-STORY-{Epic编号}-{序号}-{slug}.md` |
| QA 验收清单 / 追溯 CSV | `docs/qa/{Epic编号}/AC-STORY-{Epic编号}-{序号}-{slug}.md`、`tc-traceability-STORY-{Epic编号}-{序号}.csv` |
| 自动化覆盖汇总 | `docs/qa/{Epic编号}/CI-COVERED-{Epic编号}.md`（`scripts/workflow_checks.py covered` 生成） |
| 跨卡测试清单 | `docs/test-spec/{Epic编号}/IT-CROSS-{Epic编号}.md`（`integration-test-design` 复核时登记） |
| Epic 级验收汇总 | `docs/qa/{Epic编号}/QA-SUMMARY-{Epic编号}.md`（`qa-acceptance-case-design` 产出） |
| 数据画像（DP） | `docs/qa/data-profiles/{Epic编号}/DP-STORY-{Epic编号}-{序号}-{slug}.yaml` |
| 修复报告（FIX） | `docs/qa/{Epic编号}/FIX-{Epic编号}-{序号}-{slug}.md` |
| 归档摘要（可选） | `docs/archive/ARCHIVE-{Epic编号}-summary.md` |

> **无审查报告落盘**：JSD·HLD·DD·TS / Story / 前后端代码 3 道独立只读审查均在对话 / 子代理消息内闭环，**严禁创建 `docs/reviews/` 目录或任何审查报告文件**（Story 交付状态直接以表头「已确认 / 已完成」为准）。  
> 前端线 Story / DD 落点在前端工程根 `docs/{requirements,design}/{Epic编号}/`（编号取自后端 `docs/handoff/stories-index.md` 或对应 Epic）。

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
<!-- arch:microservices -->
| `api-handoff` | Epic 对应的 `git tag`（`v{目标版本}` 或 `per-service` 下的 `{service}/v{x.y.z}`；未打 tag 时用短 SHA 并标注「未打 tag」） |
<!-- arch:monolith -->
| `api-handoff` | Epic 对应的 `git tag`（`v{目标版本}`；未打 tag 时用短 SHA 并标注「未打 tag」） |
<!-- arch:end -->
| `frontend-*` | 后端 `docs/handoff/stories-index.md` 中的 `STORY-E{nn}-*` / 对应 Epic 卡；纯 UI 卡询问用户 |

## 版本与发布

Epic 卡表头必含：`编号`、`状态`（文档评审：草稿 / 评审中 / 已确认）、`交付状态`（`规划中 / 进行中 / 已完成`）、`前置 Epic`、`目标版本`（语义化版本 `x.y.z`；`per-service` 模式可填业务里程碑 `x.y.z` 或 `per-service`）。

- **三种发布模式（在画像 `§5.4 P-1` 声明，缺省 `unified`）**：
  - **`unified`（全仓统一版本，默认）**：全仓共用一套版本号；是否已发布看 `git tag v{目标版本}`；若根/一级 POM 声明了 `<revision>x.y.z-SNAPSHOT</revision>`，门禁校验其与当前 Epic `{目标版本}-SNAPSHOT` 一致。
<!-- arch:microservices -->
  - **`per-service`（多服务混仓独立版本）**：Epic 表头须增加 **`发布服务版本`**（如 `order-service@1.2.0, bff-admin@0.5.0`，规划中可写 `[TBD]`，纯基线/文档 Epic 写 `无`），按服务分别打 **`{service}/v{x.y.z}`** tag；判重与 OpenAPI `info.version` 均按服务维度独立校验，仅校验本 Epic 声明的受影响服务 POM（不碰未改动服务）。
  - **`milestone-only`（多服务混仓固定 POM · 纯镜像发布）**：Epic 表头可增加 **`涉及服务`**；所有 POM 保持常驻版本永不随 Epic 升版，跳过全部 POM `<revision>` 校验，`目标版本` 仅作业务里程碑 tag `v{目标版本}`。
- **多服务混仓共享父 POM / BOM 防误改阻断（FAIL）**：在 `per-service` / `milestone-only` 模式下，`epic_registry.py` 自动识别并保护根 `pom.xml`、一级共享 `*-parent`/`*-bom`/`*-dependencies` POM 以及被多模块跨目录引用的共享父 POM，精准比对 `HEAD` 与 `merge-base(HEAD, @{upstream})` 的顶层 `<version>` 及 `<properties>/<revision>`（改第三方 `<dependencyManagement>` 依赖版本不误报）；若检测到变更且当前活跃 Epic 未显式声明 `| 允许升级父POM | 是 |`，直接 **`[FAIL]` 阻断并提示停下交由用户决策**（回滚共享父 POM 版本，或确认属全仓基线升级后补充声明放行）。
- **是否已发布直接看 `git tag`**（`v{x.y.z}` 或 `{service}/v{x.y.z}`）：不在 Epic 卡里维护「已发布」状态、不手填 commit SHA，避免「先打 tag 还是先改文档」的二次提交死循环。
<!-- arch:monolith -->
  - **`per-service` / `milestone-only`**：给一个仓里放多个独立发布的服务用的，单体只有一个制品，一般不用。确实要用时，规则与校验口径见 `epic_registry.py --help`。
- **是否已发布直接看 `git tag`**（`v{x.y.z}`）：不在 Epic 卡里维护「已发布」状态、不手填 commit SHA，避免「先打 tag 还是先改文档」的二次提交死循环。
<!-- arch:end -->
- **版本说明（可选）**：卡内 `## 发布记录` 仅用于记录补丁版本（`0.x.1`）或合并发布备注（如「并入 `v0.2.0`」），不作为发布门禁；归档摘要 `docs/archive/ARCHIVE-{Epic编号}-summary.md` 同样为可选（需要复盘时再生成）。
<!-- arch:microservices -->
- 约定：`unified` / `milestone-only` 下一个 Epic 完成 = 一次 minor 推进（E01→`0.1.0`、E02→`0.2.0`…，首个正式里程碑发 `1.0.0`）；`per-service` 下各服务各自遵循 SemVer 独立推进。
- **并发「进行中」Epic 约束（FAIL）**：`unified` 模式全仓同一时刻最多 1 个「进行中」Epic；多服务混仓（`per-service` / `milestone-only`）当各进行中 Epic 均明确声明了服务范围（`发布服务版本` / `涉及服务`）、**服务集合互不相交**且均不涉及全仓父 POM 升级时允许并行，同一服务重叠、未声明范围或涉及父 POM 升级即 FAIL。
<!-- arch:monolith -->
- 约定：一个 Epic 完成 = 一次 minor 推进（E01→`0.1.0`、E02→`0.2.0`…，首个正式里程碑发 `1.0.0`）。
- **并发「进行中」Epic 约束（FAIL）**：`unified` 模式全仓同一时刻最多 1 个「进行中」Epic。
<!-- arch:end -->
- **版本不得重复**（FAIL）：`unified` / `milestone-only` 全局不重复、`per-service` 按 `(service, version)` 维度不重复；未随编号递增给 WARN（允许「规划中」Epic 调整顺序）。
- **OpenAPI `info.version` 校验**（FAIL）：`docs/api/*/openapi.yaml` 的 `info.version` 须为干净的 `x.y.z`（禁止 `-Snn` 等后缀），且不高于对应最大目标版本（`per-service` 按服务自身最大版本比对）。
- **收尾 / 前置未打 tag 提醒**（WARN）：进行中 Epic 全部 Story 表头状态为「已完成」时提醒可收尾；前置 Epic 未「已完成」或未打齐对应 tag 时提醒。
- **编号连续、不跳号**（FAIL）：要先做后面的内容，就把中间的 Epic 建卡置「规划中」占位。
- **进度与总览**：随时运行 `python AI-Native/backend/scripts/epic_registry.py --status` 查看实时进度、发布模式、git tag 与下一步命令；修改 Epic 卡或切换发布模式后运行 `--write` 刷新 `docs/requirements/epics/README.md`（禁止手改，校验器比对不一致即 FAIL）。
