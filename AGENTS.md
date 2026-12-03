# AGENTS.md：AI-Native-template 仓库入口

本仓库是 **AI 原生开发工作流模板**（后端微服务线 + 前端线），不是一个可运行的业务项目。双线结构：`backend/` 后端线、`frontend/` 前端线（消费后端 handoff 契约）。流水线见 [README.md](README.md)；接入方法后端见 [backend/MIGRATION.md](backend/MIGRATION.md)、前端见 [frontend/MIGRATION.md](frontend/MIGRATION.md)。

## 在本仓库内工作时

- **修改 Skill / Rule**：遵循**纯通用模板 + 单点维护**——项目事实（仓库模式、服务名、包名、URL、公共库、号段、测试账号与两档技术选型）只写各线 `architecture/system-landscape.md`，Skill 与通用 Rule 引用画像而不复制、不硬编码具体源项目名称或业务词，接入项目时无需对 `skills/` 做全局字符串替换；改完跑对应线校验器，新增文件必须 UTF-8。
- **不要在本仓库造业务工件**：`{backend,frontend}/docs/*` 只放 `_golden/` 样例；接入项目后才会在迭代目录下产真实工件。
- **保持 Skill 自包含**：templates/ 与 references/ 随 SKILL.md 同目录；引用外部文档用相对路径且须可达（校验器管链接，tick 提及仅 WARN）。
- **修改画像模板**：`architecture/system-landscape.md` 是模板时，保留被 Skill 与校验器引用的小节编号（`§3.7` 错误码号段、`§4.3.4` 测试账号约定、`§4.7` 责任服务定位、`§5.4` 微服务选型占位）——Skill 按编号读画像，编号漂移锚点就断。接入后的画像变更须按 [backend/rules/system-landscape-change.md](backend/rules/system-landscape-change.md) 同步条件规则。
- **通用层与 `_golden/` 分离**：`skills/`、`rules/`、`reference/`、`templates/` 一律使用纯抽象占位符（`{project}`、`{service}`、`{domain}`、`{Entity}` 等），不夹带源项目/源公司专属标识；`_golden/` 保留完整端到端示范样例，接入时按本项目业务重写。

## 接入引导（AI 主导）

用户表达接入意图（如「帮我接入这套工作流」）时，AI 按以下序列引导，人只在各介入点决策。到达介入点时自报进度（「第 X/N 个确认点」，让人始终知道还剩几个决策）：

0. **定位模板**：会话不在模板仓时（如已开在目标项目），请用户提供模板仓路径，读取该路径下 AGENTS.md 的本节后继续。
1. **探测优先，能不问就不问**：探测**目标项目根**（用户已给路径时用该路径；会话开在模板仓时先取得目标根再探测）——空目录 → 新项目；有代码 → 已有代码项目；已有 `AI-Native/` → 阻断确认是否重复接入；已有 `AGENTS.md` → 走整合。仅探测有歧义或用户主动说明时才问形态与路径。
2. **引入**：按根 [README.md](README.md)「快速开始」步骤 1 执行（复制模板、命名 `AI-Native/`、建/整合项目根 `AGENTS.md`、链接加前缀）；目标目录非 git 仓库时提议 `git init`（接入完成即首提交）。
3. **接入（零全局替换，只填配置层）**：问接哪条线（后端 / 前端 / 都接，都接时先后端、再前端——契约单向流）。后端读 [backend/MIGRATION.md](backend/MIGRATION.md) 按任务书执行——立项 Epic 编号（无全局迭代指针）→ 画像（含两档 13 项选型，新项目走访谈、存量走扫码起草）→ 条件 Rule 适配与 Hook 路径配置 → 重写 Golden（建议）；介入点停下等人。前端读 [frontend/MIGRATION.md](frontend/MIGRATION.md)——handoff 包缺失时向用户提问（去后端拿 / 先后补），同样在介入点停下。分发方式与裁剪选项打包为一次收尾提问，不逐项问。分支细节住在各指南，本节只做路由，不复制。
4. **自验与接入审查**：跑对应线校验器（tick 类 WARN 用 `--quiet-tick` 只看计数）与指南内验收命令；自验通过后**自动**派独立审查人——机械问题由主流程修（审查人确认消除），涉及选型/画像事实的问题转问人；交人一行结论 + 修复摘要（3–5 行），不要求逐项核对。指南：后端 [backend/MIGRATION.md](backend/MIGRATION.md) §一.5、前端 [frontend/MIGRATION.md](frontend/MIGRATION.md) §一.5。

## Skill 与 Rule 的分工

**规范听 Rule（`rules/`），流程听 Skill（`skills/`）**：Rule 管跨阶段的编码与文档规范（分层、异常、测试、布局、审查），Skill 管端到端流程（触发时机、产出物、何时阻断）。冲突时对「怎么写代码」听 Rule，对「先做什么后做什么」听 Skill。项目布局见 [backend/rules/project-layout.md](backend/rules/project-layout.md)。

## 代码与工件审查（对话内闭环，不落盘报告）

> **无文件落盘约定**：以下 4 道独立只读审查**过程全部保留、不可跳过**，但**严禁创建或落盘 `docs/reviews/` 下的任何 `REVIEW-*.md` 文件**；审查结论与修复闭环全部在对话 / 子代理消息内完成，Story 交付进度以 Story 表头「已完成」为准。

| 对象 | 规则 | 闭环方式 |
|------|------|----------|
| 代码：`feature-coding` / `bugfix` / `frontend-feature-coding` / IT / 黑盒 / 造数脚本 | [backend/rules/code-review.md](backend/rules/code-review.md)（前端见 [frontend/rules/code-review.md](frontend/rules/code-review.md)） | 对话/消息内输出 findings，`send_message` 交原实现代理修复闭环，通过后标 Story「已完成」 |
| Story：拆卡后、进详设前 | [backend/rules/story-review.md](backend/rules/story-review.md)（后端必选；前端 `STORY-FE` 默认轻量按需核对，见 [frontend/rules/code-review.md](frontend/rules/code-review.md) §七） | 后端 10 条清单 Blocker=0 后置「已确认」；前端简单卡人工确认、复杂卡轻量只读闭环后置「已确认」 |
| 阶段工件：JSD / HLD / DD / TS | [backend/rules/artifact-review.md](backend/rules/artifact-review.md)（后端必选；前端 `DD-FE` 默认轻量按需核对，见 [frontend/USAGE.md](frontend/USAGE.md)） | 独立只读审查（DD/TS 可并行），修完回复闭环记录后置「已确认」，仅例外情形复审 |
| 接入审查：接入完成、§二 验收前 | [backend/MIGRATION.md](backend/MIGRATION.md) §一.5（前端见 [frontend/MIGRATION.md](frontend/MIGRATION.md) §一.5） | 独立只读核对，结论=通过并在对话输出一行结论 + 修复摘要 |

- 先跑自动门禁（受影响模块单测与定点 IT / 前端测试 / 校验器 / 链接检查），不过不送审。
- 档位 L0–L3、P0–P3 闭环、审查首轮批量并行读文件与例外复审策略以 `code-review.md` 为准；L0 文档/路径/机械改动不派 agent，在回复或提交说明写自动门禁结果。
- 审查通过前禁止 commit/push；审查人只读，可为独立 AI 会话 / 审查 agent / 人，不绑定具体 Agent。
- 接入项目时用 `templates/AGENTS.template.md` 生成项目 `AGENTS.md`，不要直接复制本文件。

## 常用命令

```bash
bash backend/scripts/validate-skills.sh    # 后端线校验
bash frontend/scripts/validate-skills.sh   # 前端线校验
```
