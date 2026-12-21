# backend：后端 AI 原生工作流模板

<!-- arch:microservices -->
**微服务版**。项目事实只写在 `architecture/system-landscape.md`，技能、规则和规范都是通用模板。包含主线技能、QA / 跨服务验证专线、前端交接、旁路（bugfix / 存量迁移），以及流程规则（`rules/`）、技术规范（`standards/`）和项目画像（含两档 13 项选型占位）。
<!-- arch:monolith -->
**单体版**。项目事实只写在 `architecture/system-landscape.md`，技能、规则和规范都是通用模板。包含主线技能、QA 验收专线、前端交接、旁路（bugfix / 存量迁移），以及流程规则（`rules/`）、技术规范（`standards/`）和项目画像（含两档选型占位）。
<!-- arch:end -->

## 快速导航

| 我想… | 看 |
|--------|----|
| 日常使用 | [USAGE.md](USAGE.md) |
| 接入新项目 | [ONBOARDING.md](../ONBOARDING.md) |
| 查每个技能的触发时机、输入与产出 | [Skill清单与栈依赖.md](Skill清单与栈依赖.md) |
| 看审查规则 | [artifact-review.md](rules/artifact-review.md)（JSD / HLD / DD / TS）、[story-review.md](rules/story-review.md)（需求卡）、[code-review.md](rules/code-review.md)（代码） |
| 看执行节奏与子代理调度 | [execution-cadence.md](rules/execution-cadence.md) |
| 看技术规范各管什么 | [standards/README.md](standards/README.md) |
| 登记项目公共基础库 | [common-foundation-migration.md](docs/methodology/common-foundation-migration.md) |
| 看 Golden 约定 | [docs/methodology/golden.md](docs/methodology/golden.md) |
| 看 Skill 治理 | [docs/methodology/skill-governance.md](docs/methodology/skill-governance.md) |
| 看整体流水线 | 根 [README.md](../README.md) |
| 看前端线 | [frontend/README.md](../frontend/README.md) |

改完本线模板后运行 `bash scripts/validate-skills.sh`。
