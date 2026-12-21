# 卡片命名

**工件主键 = Epic 编号**：`E{nn}`（两位，从 `E01` 起连续递增，不复用、不跳号）。编号写在 Epic 卡表头「编号」字段，**Epic 卡是唯一事实源**；不设全局「当前迭代」指针。

| 类型 | 模式 | 格式示意 |
|------|------|----------|
| Epic 需求 | `EPIC-{Epic编号}-{slug}.md` | `EPIC-E01-{feature-slug}.md` |
| 旅程场景（JSD） | `JSD-EPIC-{Epic编号}-{slug}.md` | `JSD-EPIC-E01-{feature-slug}.md` |
| 概设（HLD） | `HLD-EPIC-{Epic编号}-{slug}.md` | `HLD-EPIC-E01-{feature-slug}.md` |
| 交付计划 | `README-{Epic编号}-交付计划.md` | `README-E01-交付计划.md` |
| 运行台账 | `RUN-{Epic编号}.md`（放 `docs/requirements/{Epic编号}/`，主会话续跑记录） | `RUN-E01.md` |
| Story | `STORY-{Epic编号}-{序号}-{slug}.md` | `STORY-E01-001-{slug}.md` |
| 详设 | `DD-STORY-{Epic编号}-{序号}-{slug}.md` | `DD-STORY-E01-001-{slug}.md` |
| 实现汇总（可选） | `SUMMARY-STORY-{Epic编号}-{序号}-{slug}.md` | `SUMMARY-STORY-E01-001-{slug}.md`（默认仅对话输出，用户要求落盘时放 `docs/design/summaries/`） |
| 测试规格（TS） | `TS-STORY-{Epic编号}-{序号}-{slug}.md` | `TS-STORY-E01-001-{slug}.md` |
| 验收清单（QA） | `AC-STORY-{Epic编号}-{序号}-{slug}.md` | `AC-STORY-E01-001-{slug}.md` |
| 自动化覆盖汇总（QA） | `CI-COVERED-{Epic编号}.md`（`workflow_checks.py covered` 生成，禁止手改） | `docs/qa/E{nn}/CI-COVERED-E{nn}.md` |
| 跨卡测试清单 | `IT-CROSS-{Epic编号}.md`（放 `docs/test-spec/{Epic编号}/`，`integration-test-design` 复核时登记） | `docs/test-spec/E01/IT-CROSS-E01.md` |
| Epic 级验收汇总（QA） | `QA-SUMMARY-{Epic编号}.md`（`qa-acceptance-case-design` 产出） | `docs/qa/E01/QA-SUMMARY-E01.md` |
| 数据画像（QA） | `DP-STORY-{Epic编号}-{序号}-{slug}.yaml` | `DP-STORY-E01-001-{slug}.yaml` |
| 缺陷修复报告 | `FIX-{Epic编号}-{序号}-{slug}.md` | `FIX-E01-001-{slug}.md` |
| 归档摘要（可选） | `ARCHIVE-{Epic编号}-summary.md` | `ARCHIVE-E01-summary.md` |

- **独立只读审查不落盘**：阶段工件（JSD·HLD·DD·TS） / Story / 代码 3 道独立只读审查均在对话 / 子代理消息内闭环，**严禁在 `docs/reviews/` 下创建任何审查报告文件**（`validate-skills.sh` §4 强制拦截）。

- **编号从哪来**：新 Epic 卡由 `journey-scenario-design` / `high-level-design` 起草时分配，**新编号 = 现有 `EPIC-E{nn}-*` 最大编号 + 1**；下游 Skill 只从直接输入取编号（拆卡取自 HLD/Epic，DD/TS/编码/IT/QA 取自 Story 所在目录，bugfix 取自受影响 Story，推不出则询问），**禁止凭记忆或沿用上一个 Epic 的编号**。
<!-- arch:microservices -->
- **版本号不是主键**：目标版本与交付状态（`规划中 / 进行中 / 已完成`）写在 Epic 卡上，发布模式在画像 `§5.4 P-1` 声明（`unified` 默认打 `v{目标版本}`；多服务混仓 `per-service` 填 `发布服务版本` 并打 `{service}/v{x.y.z}`；`milestone-only` POM 固定不升版、打里程碑 tag `v{目标版本}`；后两者严禁随业务 Epic 改根/共享父 `pom.xml` 或 BOM 版本，见 [docs/agile/card-naming-conventions.md](../docs/agile/card-naming-conventions.md)「版本与发布」）。
<!-- arch:monolith -->
- **版本号不是主键**：目标版本与交付状态（`规划中 / 进行中 / 已完成`）写在 Epic 卡上，发布模式在画像 `§5.4 P-1` 声明（`unified` 默认打 `v{目标版本}`；多模块混仓才用的 `per-service` 填 `发布服务版本` 并打 `{module}/v{x.y.z}`；`milestone-only` POM 固定不升版、打里程碑 tag `v{目标版本}`；后两者严禁随业务 Epic 改根/共享父 `pom.xml` 或 BOM 版本，见 [docs/agile/card-naming-conventions.md](../docs/agile/card-naming-conventions.md)「版本与发布」）。
<!-- arch:end -->
- `slug`：小写英文连字符，简短表意；序号：三位数字，Epic 内从 `001` 递增。
- Golden 范本：`docs/requirements/_golden/` 等（不用真实 Epic 编号）。
- **机器校验**：`validate-skills.sh` §4「Epic 编号门禁」对以上命名、目录与 Epic 卡一致性做 FAIL 级校验。

详见 [docs/agile/card-naming-conventions.md](../docs/agile/card-naming-conventions.md)
