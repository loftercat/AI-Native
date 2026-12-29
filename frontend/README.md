# frontend：前端 AI 原生工作流模板

Web 与微信原生小程序共用四个技能。按[目标应用](rules/execution-cadence.md)选择规则，日常无需重复指定技术栈。

三段流水线：需求拆解 → 前端详设 → TDD 编码；消费后端 handoff 契约，编码后、联调/提测前做独立代码审查。所有项目专属值统一从 `architecture/system-landscape.md` 与 `docs/handoff/` 读取（工件编号取自后端 `docs/handoff/stories-index.md` 中的 Epic 编号 `E{nn}`，无全局迭代指针），接入时无需全局替换 Skill 正文。

## 快速导航

| 我想… | 看 |
|--------|----|
| 日常使用 | [USAGE.md](USAGE.md) |
| 修复已有功能的独立缺陷 | [frontend-bugfix](skills/frontend-bugfix/SKILL.md) |
| 接入新项目 | [ONBOARDING.md](../ONBOARDING.md) |
| 看目录结构 | [目录职责](#目录职责) |
| 看与后端关系 | [与 backend 线的关系](#与-backend-线的关系) |
| 看整体流水线 | 根 [README.md](../README.md) |

---

## 工作流

```text
Epic/PRD/原型 + 后端 OpenAPI handoff（docs/handoff/，超大 YAML 按 operationId 局部读）
  → frontend-story-splitting   → STORY-FE-*.md（AC + 本卡 operationId 范围）→ [按需] 轻量只读审查（对话闭环，不落盘）
  → frontend-detail-design     → DD-FE-*.md（200–350 行：状态机、组件树、AC→operationId 映射）→ [按需] 轻量只读审查（对话闭环，不落盘）
  → frontend-feature-coding    → 页面与组件 + 分层测试（TDD，调度见 `rules/execution-cadence.md`）
  → 独立只读代码审查（rules/code-review.md，对话 / 消息内闭环，不落盘）→ 全量构建回归→ Story 表头置「已完成」
```

---

## 目录职责

| 目录 | 职责 |
|------|------|
| `skills/` | 拆卡、详设、编码三个主流程技能，另有按需使用的缺陷修复技能 |
| `rules/` | 前端规则：API Client 约定、错误展示、性能、工程结构、代码审查、执行节奏与子代理调度 |
| `architecture/system-landscape.md` | 前端画像（含 §四 契约与鉴权、§六 与后端协作机制；接入时脚本写入探测结果，§四 等 handoff 到位后填） |
| `glossary/domain-glossary.md` | 前端词表（与后端仓对齐的子集） |
| `docs/handoff/` | 前后端契约交接区（openapi 快照 + VERSION pin + stories-index） |
| `docs/methodology/` | 前端方法论（与后端方法论的差异、两条主线） |
| `docs/{requirements,design}/_golden/` | STORY-FE / DD-FE 标准样例（接入时按本项目重写） |
| `scripts/validate-skills.sh` | 前端资产完整性校验 |

---

## 接入

- 由 AI 代接入：对 AI 说「把 AI-Native 工作流接入本项目」，有明确依据时自动起草画像并自检，仅核实未决项。AI 的执行步骤见 [ONBOARDING.md](../ONBOARDING.md)（含 handoff 缺失时怎么办）。
- **分工**：脚本做机械步骤与探测，人只核对确认屏。

---

## 使用

见 [USAGE.md](USAGE.md)（含可直接复制的提示词模板、端到端示例、反模式清单）。

---

## 与 backend 线的关系

- backend 线产出 OpenAPI 契约（`detail-design` 定稿），再由后端 `api-handoff`  Skill 冻结成 handoff 包（快照 + VERSION + Story↔operationId 索引）交给本线消费。
- **前端不定义契约**。
- 两线可独立接入；只用前端线时，handoff 包直接向你的后端团队索取（同样要求三件套齐全）。
- 本线**未含 e2e 与 frontend-test-spec-alignment**（规划中，定型后补抽）。
