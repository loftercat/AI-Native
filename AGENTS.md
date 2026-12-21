# AGENTS.md：AI-Native-template 仓库入口

本仓库是 **AI 原生开发工作流模板**（后端线 + 前端线；后端支持单体与微服务两种结构），不是一个可运行的业务项目。双线结构：`backend/` 后端线、`frontend/` 前端线（消费后端 handoff 契约）。流水线见 [README.md](README.md)；接入方法见 [ONBOARDING.md](ONBOARDING.md)（前后端、存量与新项目共用一份）。

## 在本仓库内工作时

- **修改 Skill / Rule**：遵循**纯通用模板 + 单点维护**——项目事实（仓库模式、服务名、包名、URL、公共库、号段、测试账号与两档技术选型）只写各线 `architecture/system-landscape.md`，Skill 与通用 Rule 引用画像而不复制、不硬编码具体源项目名称或业务词，接入项目时无需对 `skills/` 做全局字符串替换；改完跑对应线校验器，新增文件必须 UTF-8。
- **不要在本仓库造业务工件**：`{backend,frontend}/docs/*` 只放 `_golden/` 样例；接入项目后才会在迭代目录下产真实工件。
- **保持 Skill 自包含**：templates/ 与 references/ 随 SKILL.md 同目录；引用外部文档用相对路径且须可达（校验器管链接，tick 提及仅 WARN）。
- **修改画像模板**：`architecture/system-landscape.md` 是模板时，保留被 Skill、校验器与 `scripts/onboard.py` 引用的小节编号与表头（`§3.7` 错误码号段、`§4.3.4` 测试账号约定、`§4.7` 责任服务定位、`§5.4` 技术选型占位；`onboard.py` 按 `§二` 服务表、`§3.7` 各表与 `§5.4` P 行的行首文字定位）——Skill 按编号读画像，编号漂移锚点就断。接入后的画像变更须按 [backend/rules/system-landscape-change.md](backend/rules/system-landscape-change.md) 同步条件规则。
- **随结构变化的内容写两套**：单体和微服务写法不同的段落，用 `<!-- arch:microservices -->`、`<!-- arch:monolith -->`、`<!-- arch:end -->` 三个行级标记并排维护，接入脚本按结构只装一套并去掉标记；frontmatter 里不能放标记。改了其中一套要同步看另一套，校验器会查标记是否成对。
- **一条规则只写一处**：规则正文只在 `rules/` 或 `standards/` 的一个文件里写全，AGENTS、USAGE、技能里只写一句指向它（「以 xx.md §x 为准」），不复述条件。改一条规则前先按关键词搜一遍，把找到的复述改成指向，不一次性大改。
- **不写死具体 Agent 的工具名**：写「读文件」「发消息给子代理」「问用户」，不写某个 Agent 的工具名；两条线的 `validate-skills.sh` 第 1b 步会拦。
- **改了要已接入项目额外处理的东西**（新列、新状态、新检查从哪版生效、在途文档要补什么），在 [UPGRADE.md](UPGRADE.md) 按日期加一节；`onboard.py upgrade` 会打印给升级的人。
- **流程规则与技术规范分开放**：`backend/rules/` 只放流程规则；技术规范放 `backend/standards/`，文件名固定（见 [standards/README.md](backend/standards/README.md) 与 `slots.json`），Skill 只按文件名引用。
- **通用层与 `_golden/` 分离**：`skills/`、`rules/`、`standards/`、`reference/`、`templates/` 一律使用纯抽象占位符（`{project}`、`{service}`、`{domain}`、`{Entity}` 等），不夹带源项目/源公司专属标识；`_golden/` 保留完整端到端示范样例，接入时按本项目业务重写。

## 接入引导（AI 代接入）

接入只有一条路：用户说一句话，AI 代做，只有拿不准的才问用户。用户表达接入意图（如「帮我接入这套工作流」）时，按 [ONBOARDING.md](ONBOARDING.md)「AI 执行步骤」执行，不要自己另编步骤，也不要让用户自己去跑命令：

1. **安装并起草**：取得目标项目根路径（用户没给才问），运行 `python3 scripts/onboard.py --target <项目根> --agent <你自己>`。项目形态、系统结构（单体或微服务）、基座仓、要接的线都由脚本探测；新项目用户已说明结构时加 `--arch`，只有探测明显不对才用 `--form` / `--arch` / `--lines` / `--base` / `--preset` 纠正。
2. **先找答案再问用户**：脚本输出分【给用户看】和【给 AI】两段。没有要问的事时脚本已经自己确认并自检完，直接跳到第 4 步。有的话，开放题先到项目 README、docs、基座文档里找答案，找到的写明出处；用你自己的话转述给用户，只问推断的、对不上的、找不到的，不让用户回「对」，不替用户选。顺带问一句有没有现成的技术规范文档，有就用 `onboard.py adopt --standard "<槽位>=<文档路径>"` 接管并填完对照表。
3. **一条命令确认**：用户答复后运行 `onboard.py confirm [--set "键=值" ...]`，它回填答案、去掉 `[待确认]`、跑自检和校验器。
4. **验收与收尾**：`PASSED` 后输出的「接入验收」清单就是验收结果，不需要先写 Epic 或 Story 试跑；【对用户说】只转述四件事（结果、要不要提交、下一步怎么开口、开新会话再开始）；FAIL 按提示修，WARN 原样转告。

不要在接入期主动展开第二档选型、Hook、Golden、词表等「按需补全」事项，除非用户点名要做。

## Skill 与 Rule 的分工

**规范听 Rule（`rules/`），流程听 Skill（`skills/`）**：Rule 管跨阶段的编码与文档规范（分层、异常、测试、布局、审查），Skill 管端到端流程（触发时机、产出物、何时阻断）。冲突时对「怎么写代码」听 Rule，对「先做什么后做什么」听 Skill。项目布局见 [backend/standards/project-layout.md](backend/standards/project-layout.md)。

## 代码与工件审查（对话内闭环，不落盘报告）

> **无文件落盘约定**：以下 3 道独立只读审查**过程全部保留、不可跳过**，但**严禁创建或落盘 `docs/reviews/` 下的任何 `REVIEW-*.md` 文件**；审查结论与修复闭环全部在对话 / 子代理消息内完成，Story 交付进度以 Story 表头「已完成」为准。

| 对象 | 规则 | 闭环方式 |
|------|------|----------|
| 代码：`feature-coding` / `bugfix` / `frontend-feature-coding` / IT / 黑盒 / 造数脚本 | [backend/rules/code-review.md](backend/rules/code-review.md)（前端见 [frontend/rules/code-review.md](frontend/rules/code-review.md)） | 对话/消息内输出 findings，发消息交原实现代理修复闭环，通过后标 Story「已完成」 |
| Story：拆卡后、进详设前 | [backend/rules/story-review.md](backend/rules/story-review.md)（后端必选；前端 `STORY-FE` 默认轻量按需核对，见 [frontend/rules/code-review.md](frontend/rules/code-review.md) §七） | 后端 10 条清单 Blocker=0 后置「已确认」；前端简单卡人工确认、复杂卡轻量只读闭环后置「已确认」 |
| 阶段工件：JSD / HLD / DD / TS | [backend/rules/artifact-review.md](backend/rules/artifact-review.md)（后端必选；前端 `DD-FE` 默认轻量按需核对，见 [frontend/rules/execution-cadence.md](frontend/rules/execution-cadence.md)「执行节奏」第 4 条） | 独立只读审查（DD/TS 可并行），修完回复闭环记录后置「已确认」，仅例外情形复审 |
| 接入自检（脚本，非审查） | [ONBOARDING.md](ONBOARDING.md) 第 3 步 | `onboard.py confirm`（或 `check`）结果为 PASSED |

- 先跑自动门禁（受影响模块单测与定点 IT / 前端测试 / 校验器 / 链接检查），不过不送审。
- 档位 L0–L3、P0–P3 闭环、审查首轮批量并行读文件与例外复审策略以 `code-review.md` 为准；L0 文档/路径/机械改动不派 agent，在回复或提交说明写自动门禁结果。
- 提交与送审的先后两条线同一口径：编码完成先本地提交再送审，审查通过前不推送、不合并、不标已完成；正文后端以 `backend/rules/code-review.md` §三第 6 项、前端以 `frontend/rules/code-review.md` 开头一条为准；审查人只读，可为独立 AI 会话 / 审查 agent / 人，不绑定具体 Agent。
- 目标项目的 `AGENTS.md` 由 `scripts/onboard.py` 从 `templates/AGENTS.template.md` 生成，不要直接复制本文件。

## 常用命令

```bash
bash backend/scripts/validate-skills.sh    # 后端线校验
bash frontend/scripts/validate-skills.sh   # 前端线校验
python3 scripts/onboard.py --target <dir>   # 把模板接入一个项目（改接入脚本后用临时目录试跑存量 / 新项目两种形态）
python3 tests/onboarding/run.py           # 接入回归（含检查脚本 workflow_checks.py 的用例；改脚本后跑，加 --python python3.9 验旧版本）
```
