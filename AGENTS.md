# AGENTS.md：AI-Native-template 仓库入口

本仓库是 **AI 原生开发工作流模板**（后端线 + 前端线；后端支持单体与微服务两种结构），不是一个可运行的业务项目。双线结构：`backend/` 后端线、`frontend/` 前端线（消费后端 handoff 契约）。流水线见 [README.md](README.md)；接入方法见 [ONBOARDING.md](ONBOARDING.md)（前后端、存量与新项目共用一份）。

## 在本仓库内工作时

- **修改 Skill / Rule**：遵循**纯通用模板 + 单点维护**——项目事实（仓库模式、服务名、包名、URL、公共库、号段、测试账号与两档技术选型）只写各线 `architecture/system-landscape.md`，Skill 与通用 Rule 引用画像而不复制、不硬编码具体源项目名称或业务词，接入项目时无需对 `skills/` 做全局字符串替换；改完跑对应线校验器，新增文件必须 UTF-8。
- **不要在本仓库造业务工件**：`{backend,frontend}/docs/*` 只放 `_golden/` 样例；接入项目后才会在迭代目录下产真实工件。
- **保持 Skill 自包含**：templates/ 与 references/ 随 SKILL.md 同目录；引用外部文档用相对路径且须可达（校验器管链接，tick 提及仅 WARN）。
- **修改画像模板**：`architecture/system-landscape.md` 是模板时，保留被 Skill、校验器与 `scripts/onboard.py` 引用的小节编号与表头（`§3.7` 错误码号段、`§4.3.4` 测试账号约定、`§4.7` 责任服务定位、`§5.4` 技术选型占位；`onboard.py` 按 `§二` 服务表、`§3.7` 各表与 `§5.4` P 行的行首文字定位）——Skill 按编号读画像，编号漂移锚点就断。接入后的画像变更须按 [backend/rules/system-landscape-change.md](backend/rules/system-landscape-change.md) 同步条件规则。
- **随结构变化的内容写两套**：单体和微服务写法不同的段落，用 `<!-- arch:microservices -->`、`<!-- arch:monolith -->`、`<!-- arch:end -->` 三个行级标记并排维护，接入脚本按结构只装一套并去掉标记；frontmatter 里不能放标记。改了其中一套要同步看另一套，校验器会查标记是否成对。
- **一条规则只写一处**：规则正文只在 `rules/` 或 `standards/` 的一个文件里写全，AGENTS、USAGE、技能里只写一句指向它（「以 xx.md §x 为准」），不复述条件。改一条规则前先按关键词搜一遍，把找到的复述改成指向，不一次性大改。
- 前后端独立分发。同步维护两线 `execution-cadence.md` 的主会话职责、写入隔离、接管和跨 Epic 规则，以及 `code-review.md` §五、六 的通用要求。保留执行节奏与调度条目的编号。
- **不写死具体 Agent 的工具名**：写「读文件」「发消息给子代理」「问用户」，不写某个 Agent 的工具名；两条线的 `validate-skills.sh` 第 1b 步会拦。
- **改了要已接入项目额外处理的东西**（新列、新状态、新检查从哪版生效、在途文档要补什么），在 [UPGRADE.md](UPGRADE.md) 按日期加一节；`onboard.py upgrade` 会打印给升级的人。
- **流程规则与技术规范分开放**：`backend/rules/` 只放流程规则；技术规范放 `backend/standards/`，文件名固定（见 [standards/README.md](backend/standards/README.md) 与 `slots.json`），Skill 只按文件名引用。
- **通用层与 `_golden/` 分离**：`skills/`、`rules/`、`standards/`、`reference/`、`templates/` 一律使用纯抽象占位符（`{project}`、`{service}`、`{domain}`、`{Entity}` 等），不夹带源项目/源公司专属标识；`_golden/` 保留完整端到端示范样例，接入时按本项目业务重写。

## 接入引导（AI 代接入）

用户要求接入工作区或项目父目录时，按 [ONBOARDING.md](ONBOARDING.md)「工作区接入」执行。

用户表达接入意图时，按 [ONBOARDING.md](ONBOARDING.md)「AI 执行步骤」执行。目标路径明确后由 AI 运行脚本，先查适用依据，只集中询问尚需用户决定的事项。

## Skill 与 Rule 的分工

**规范听 Rule（`rules/`），流程听 Skill（`skills/`）**：Rule 管跨阶段的编码与文档规范（分层、异常、测试、布局、审查），Skill 管端到端流程（触发时机、产出物、何时阻断）。冲突时对「怎么写代码」听 Rule，对「先做什么后做什么」听 Skill。项目布局见 [backend/standards/project-layout.md](backend/standards/project-layout.md)。

## 代码与工件审查（对话内闭环，不落盘报告）

> 代码、Story 与阶段工件均须按对应规则执行独立只读审查。审查意见和修复记录只在对话或子代理消息中传递，禁止创建 `docs/reviews/` 或 `REVIEW-*.md` 报告。以 Story 表头「已完成」为交付标记。

| 对象 | 规则 | 闭环方式 |
|------|------|----------|
| 代码：`feature-coding` / `bugfix` / `frontend-feature-coding` / `frontend-bugfix` / IT / 黑盒 / 造数脚本 | [backend/rules/code-review.md](backend/rules/code-review.md)（前端见 [frontend/rules/code-review.md](frontend/rules/code-review.md)） | 按对应线 §四至六 完成审查、验证与闭环 |
| Story：拆卡后、进详设前 | [backend/rules/story-review.md](backend/rules/story-review.md)（后端必选；前端 `STORY-FE` 默认轻量按需核对，见 [frontend/rules/code-review.md](frontend/rules/code-review.md) §七） | 按对应线规则完成分级核对与确认 |
| 阶段工件：JSD / HLD / DD / TS | [backend/rules/artifact-review.md](backend/rules/artifact-review.md)（后端必选；前端 `DD-FE` 默认轻量按需核对，见 [frontend/rules/execution-cadence.md](frontend/rules/execution-cadence.md)「执行节奏」第 4 条） | 后端按 §四、§六、§七 送审并分别确认 |
| 工作流接入 | [ONBOARDING.md](ONBOARDING.md) 第 3、4 步 | 脚本自检后按第 4 步确定独立审查范围并收尾 |

- 先跑自动门禁（受影响模块单测与定点 IT / 前端测试 / 校验器 / 链接检查），不过不送审。
- 代码定档、提交与送审、结论复用和差量复审以对应线的 `code-review.md` 为准（后端 §二、§三第 6 项、§五，前端 §一、§二、§五）。
- 目标项目的 `AGENTS.md` 由 `scripts/onboard.py` 从 `templates/AGENTS.template.md` 生成，不要直接复制本文件。

## 常用命令

```bash
bash backend/scripts/validate-skills.sh    # 后端线校验
bash frontend/scripts/validate-skills.sh   # 前端线校验
python3 scripts/onboard.py --target <dir>   # 把模板接入一个项目（改接入脚本后用临时目录试跑存量 / 新项目两种形态）
python3 tests/onboarding/run.py           # 接入回归（含检查脚本 workflow_checks.py 的用例；改脚本后跑，加 --python python3.9 验旧版本）
```
