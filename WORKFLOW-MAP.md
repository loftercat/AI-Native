# AI-Native 工作流地图

## 使用步骤

1. 指定技能和任务，例如「用 journey-scenario-design 把 docs/prd.md 展开成 JSD」。续跑时可说「看一下现在的进度和下一步」。
2. 确认 JSD、Epic 范围、拆卡概览、接口变更和发布。架构变更、越过基座或安全约束、与 PRD 冲突、需外部团队配合时，由主会话提请用户决定。
3. Epic 收尾前复核运行台账 `RUN-E{nn}.md` 中「要你定的」和「只是告知的」两栏。

## 怎么读这份地图

- **图里的颜色**：橙色是和基座有关的步骤，蓝色是需要你确认或回答的地方，灰色是审查或检查关口。菱形是判断分支。
- 按图中编号查阅[对照表](#对照表)中的规则位置和检查命令。
- 文件路径都相对模板仓根目录；接入到项目后在 `<项目根>/AI-Native/` 下。表里 `wc` 指 `backend/scripts/workflow_checks.py`，`co` 指 `backend/scripts/card_ops.py`。

## 目录

- [使用步骤](#使用步骤)
- [图一：接入到拆卡](#图一)
- [图二：每张卡到收尾](#图二)
- [图三：旁路](#图三)
- [图四：工作区协作](#图四)
- [对照表](#对照表)
- [脚本速查](#脚本速查)

<a id="图一"></a>

## 图一：接入，然后一个 Epic 从需求走到第一波「已确认」的需求卡

```mermaid
flowchart TD
  A1["1 接入：onboard.py --target --agent<br/>ONBOARDING §1"] --> A2{"有待决项？"}
  A2 -- 有 --> A3["2 先查依据，按需集中询问<br/>ONBOARDING §2；有规范就 adopt"]
  A3 --> A4(["3 按项确认并自检<br/>ONBOARDING §3"])
  A2 -- 没有，脚本自己确认 --> A5
  A4 --> A5["4 接入验收 RESULT: PASSED<br/>ONBOARDING §4"]
  A1 -. 找到基座 .-> B0["基座规范切「适用」<br/>填必答项，事实表起头（读源码）"]
  A5 -. 模板以后有新版 .-> UP["5 升级：onboard.py upgrade --target<br/>先预演，加 --apply 才写 · UPGRADE.md"]
  A5 --> N["开新会话"]
  N --> E0{"6 手上有什么？<br/>USAGE「工作流环节选择」"}
  E0 -- 原始需求 / PRD --> J["7 JSD<br/>journey-scenario-design §6 步 1-7"]
  E0 -- Epic 卡旅程已写清 --> SK
  J --> J8{"Epic 卡已存在？"}
  J8 -- 否 --> J9["8 同步起草 Epic 卡（§6 步 8）<br/>epic_registry.py --write"]
  J8 -- 是 --> JR
  J9 --> JR["9 JSD 审查<br/>coverage --source PRD --target JSD<br/>artifact-review §二"]
  JR --> JU(["用户确认 JSD 和 Epic 范围<br/>card_ops confirm JSD Epic卡"])
  JU --> SK{"基座「适用」或有关键外部依赖<br/>并且是首个 Epic？"}
  SK -- 是 --> WS["10 基座接入冒烟<br/>verification/base-smoke/ 里跑真实测试<br/>留下基座事实验证环境，按 L2 审"]
  SK -- 否 --> H
  WS --> H["11 HLD：high-level-design §7<br/>步 8 横切决定上提，含宿主部署与装配"]
  H --> HR["12 HLD 审查 artifact-review §二<br/>冒烟没做完不得「已确认」"]
  HR --> SS["13 拆卡 story-splitting §6 步 4<br/>概设建议卡只当候选，按快查表能合就合<br/>风险 R1-R7 · 装配卡两条固定 AC"]
  SS --> U(["用户确认概览<br/>范围、成本、测试环境、风险、合并候选"])
  U --> LG["14 交付计划（覆盖场景、已展开两列）<br/>+ 运行台账 RUN-Enn<br/>coverage --source JSD --target 交付计划"]
  LG --> RX["15 滚动展开：只给第一波（W0 + W1）写需求卡<br/>后面的卡在交付计划里只留一行"]
  RX --> SR{"这张卡的风险？"}
  SR -- 高 / 抽检 --> SR1["16 story-review 10 条，独立只读审查"]
  SR -- 低 --> SR2["16 独立轻审，短清单 A"]
  SR1 --> CF["topology --epic<br/>card_ops confirm --what story"]
  SR2 --> CF
  CF --> NX(["已确认的卡进入图二"])
  classDef base fill:#ffe0cc,stroke:#ff4f00,stroke-width:2px,color:#111
  classDef human fill:#dce8ff,stroke:#2f6fdb,stroke-width:2px,color:#111
  classDef gate fill:#eceef0,stroke:#6b7178,stroke-width:1.5px,color:#111
  class B0,WS,SK base
  class A4,JU,U,A2 human
  class JR,HR,SR1,SR2,CF,A5 gate
```

> 项目依赖基座或关键外部系统时，在首个 Epic 的 HLD 定稿前完成接入冒烟。拆卡时先核对合并候选，再按 R1–R7 分级。滚动展开见图二及对照表第 15 步。

<a id="图二"></a>

## 图二：每张卡从详设到「已完成」，再到 Epic 收尾

```mermaid
flowchart TD
  S["17 详设开工前<br/>writebacks --target · stale --epic<br/>读台账里涉及本卡的决定，对照事实表<br/>并行详设时 reserve-bf（用完加 --more）"] --> UQ{"18 阻塞上游里有装配卡，<br/>或会改公共类、接口的卡？"}
  UQ -- 有 --> WT["等这些上游编码完成"]
  WT --> D
  UQ -- 没有，可以并行写 --> D["19 DD：detail-design 步骤 1-10<br/>OpenAPI diff 请用户确认 · merge_openapi_delta"]
  D -. 发现要改别的卡 .-> CHG["29 改动已确认的卡<br/>改 AC 含义或范围：退回「评审中」只审改动<br/>已完成的卡：追加「由 STORY-xxx 变更」"]
  D --> P{"本卡新拟了只依赖基座、<br/>承载设计决定的事实？"}
  P -- 是 --> PR["20 基座事实验证：在基座冒烟工程串行跑<br/>事实改「已运行」"]
  P -- 否 --> T
  PR -. 详设阶段跑不了 .-> EX["例外写进 DD §1.3<br/>留到编码 → 24 先补验证<br/>留到部署 → 33 出黑盒或人工验收"]
  PR --> T["21 TS：test-spec-alignment<br/>每条 INV 有负向用例 · inv --epic<br/>装配卡加一行「外部冒烟」"]
  T --> AR{"这张卡的风险？"}
  AR -- 高 / 抽检 --> AR1["22 DD、TS 独立联审<br/>artifact-review §六、七"]
  AR -- 低 --> AR2["22 一次轻审<br/>links / coverage / inv + 短清单 B、C"]
  AR1 --> C2["分别通过后确认 DD、TS<br/>card_ops confirm --what dd,ts"]
  AR2 --> C2
  C2 --> CK["23 编码前对照上游实际代码核一遍<br/>有出入先改受影响工件并复核"]
  CK --> FC["24 编码：feature-coding 步骤 1-7<br/>先写测试 · 定点 IT · 偏差清单<br/>装配卡打开开关跑一次外部冒烟"]
  FC --> CM["本地提交（带卡号）"]
  CM --> CR["25 代码审查 code-review §二至六<br/>需求符合性和工程质量"]
  CR -- 有必修项 --> FIX["集中修复、局部验证并提交"]
  FIX --> CHECK{"核对证据和实际影响"}
  CHECK -- 须复审 --> RE["独立差量复审"]
  RE -- 仍有阻塞 --> TW2(["26 停止自动循环，交人工处理"])
  RE -- 通过 --> FN
  CHECK -- 无需复审且已闭环 --> FN
  CR -- 通过 --> FN["27 卡收尾<br/>逐卡分开运行 writebacks --source 和 writebacks --target<br/>tbd · 收尾验证 · validate-skills<br/>card_ops finish"]
  FN --> W{"本 Epic 还有卡没做？"}
  W -- 有，已展开 --> S
  W -- 有，未展开且阻塞上游都编码完 --> EXP["28 story-splitting 展开这张卡<br/>读上游实际产出、回写候选、ADR 修订<br/>判风险、审查后进入 17"]
  EXP --> S
  W -- 没有 --> IT["30 集成缺口复核<br/>integration-test-design · covered --epic<br/>每波可选，全部完成后必须"]
  IT --> EC["31 收尾清账<br/>ledger / writebacks / stale --epic"]
  EC --> RL(["32 用户确认后发布<br/>epic_registry --status 给命令 · 核验发布范围 · git tag"])
  FN -. 单卡完成后 .-> QA["33 QA 线<br/>qa-acceptance → api-blackbox → test-data"]
  classDef base fill:#ffe0cc,stroke:#ff4f00,stroke-width:2px,color:#111
  classDef human fill:#dce8ff,stroke:#2f6fdb,stroke-width:2px,color:#111
  classDef gate fill:#eceef0,stroke:#6b7178,stroke-width:1.5px,color:#111
  class P,PR,EX base
  class RL,TW2 human
  class S,AR1,AR2,C2,CR,FN,IT,EC,CK gate
```

> 上游为装配卡或会新增、修改公共类和接口时，等其编码完成再写详设。其他卡可并行起草，编码前核对上游实际实现。联审与确认见 `artifact-review.md` §四、六，差量复审见 `code-review.md` §五。

<a id="图三"></a>

## 图三：旁路，需求变更、修缺陷、前端交接

```mermaid
flowchart TD
  C0["对 AI 说：PRD 改了，按 change-intake 处理<br/>给出旧版和新版（USAGE「需求变更」）"] --> C1["36 change-intake §一<br/>workflow_checks changes --old --new"]
  C1 --> C1a{"脚本结果和修订记录对得上？"}
  C1a -- 对不上 --> C1b(["停下来问用户"])
  C1a -- 对得上 --> C2{"命中 C1-C7 任一条？<br/>change-intake §二"}
  C2 -- 否：小变更 --> C3(["37 增量卡 + 影响分析，用户一次确认<br/>card_ops confirm --what story"])
  C3 --> C4["编码 → 代码审查 → card_ops finish<br/>跳过 HLD、拆卡、DD、TS 和文档审查"]
  C2 -- 是：大变更 --> C5{"原 Epic 还在进行中？"}
  C5 -- 是 --> C6["38 原 JSD 追加场景，拆卡追加，走图二"]
  C5 -- 否 --> C7["38 开新 Epic，从 JSD 或 HLD 进入"]
  F0["线上或联调缺陷"] --> F1["39 bugfix 前置判断：五要素澄清<br/>超 2 轮阻断"]
  F1 --> F2["Step 1 写复现测试（必须先红）<br/>Step 2 根因定位"]
  F2 --> F3{"根因在基座、公共库或外部系统？"}
  F3 -- 是 --> F4(["停下来问人，禁止在业务模块绕过"])
  F3 -- 否 --> F5["Step 3-6 最小修复、自述 diff、分级验证<br/>Hooks：保护公共代码、diff 超限、提醒跑测试"]
  F5 --> F6["6.5 独立代码审查 → Step 7 修复报告"]
  H0["前端要开工，或接口语义变了"] --> H1["35 api-handoff<br/>openapi_ops --check · workflow_checks handoff"]
  classDef base fill:#ffe0cc,stroke:#ff4f00,stroke-width:2px,color:#111
  classDef human fill:#dce8ff,stroke:#2f6fdb,stroke-width:2px,color:#111
  classDef gate fill:#eceef0,stroke:#6b7178,stroke-width:1.5px,color:#111
  class F3,F4 base
  class C1b,C3 human
  class C1,F6,H1 gate
```

> PRD 变更或 Epic 追加需求按 `change-intake.md` 分流。小变更走增量卡，大变更回到主流程。线上缺陷走 `bugfix`。

<a id="图四"></a>

## 图四：从父目录发起需求

```mermaid
flowchart TD
  A[工作区主会话] --> B[定位交付仓与只读依据]
  B --> C{交付项目数}
  C -->|一个| D[加载该项目入口与技能]
  C -->|多个| E[共享旅程与整体设计]
  E --> F[按仓分配任务并核对阻塞依赖]
  F --> G[各仓按本仓技能执行与审查]
  G --> H[核对跨仓契约与联合验证结果]
  H --> I[按仓汇总进度与交付]
```

接入见 [工作区接入](ONBOARDING.md#工作区接入)。单项目按对应线流程推进，后端跨仓卡的检查见 `backend/rules/execution-cadence.md` 调度第 5 条。

<a id="对照表"></a>

## 对照表：步骤 → 触发位置 → 检查脚本

| # | 步骤 | 触发位置（文件 · 章节） | 检查脚本 / 子命令 | 条件与要点 |
|---|---|---|---|---|
| | **接入与升级** | | | |
| 1 | 安装并起草 | `AGENTS.md`「接入引导」；`ONBOARDING.md` §1 | `scripts/onboard.py --target <项目根> --agent <名>`，按需加 `--conventions` `--base` `--arch` | 没有要问的事时脚本自己做完第 3 步；接入时记下模板提交号和文件校验值 |
| 2 | 🟧 先找答案，再一次问用户 | `ONBOARDING.md` §2 | `onboard.py adopt --standard "槽位=路径"` | 找到基座时基座规范切「适用」，事实表起头，验证方式写「读源码」 |
| 3 | 确认与自检 | `ONBOARDING.md` §3 | `onboard.py confirm --set "键=值" / --accept 键` |  |
| 4 | 验收与收尾 | `ONBOARDING.md` §4；`AGENTS.md` | `onboard.py check` | 之后开新会话（`AGENTS.template.md`） |
| 5 | 升级模板 | `UPGRADE.md` 开头和按日期的升级说明 | `onboard.py upgrade --target <项目根>`，确认后加 `--apply` | 没改过的模板文件直接换新，改过的列出来手工对照；项目写的段落用 `<!-- project:… -->` 包住，升级时原样保留 |
| | **Epic 级** | | | |
| 6 | 选入口 | `backend/USAGE.md`「工作流环节选择」；`README.md`「工作流全景」 | — | Epic §4 旅程已详尽可跳过 JSD（USAGE「Epic 开始」） |
| 7 | JSD | `skills/journey-scenario-design/SKILL.md` §2、§6 步 1–7 | — |  |
| 8 | Epic 卡补齐（条件） | 同上 §6 步 8；`USAGE.md`「Epic 开始」；`backend/docs/agile/card-naming-conventions.md`「版本与发布」 | `epic_registry.py --write` | 编号、目标版本、能否并行「进行中」都按「版本与发布」 |
| 9 | JSD 审查 | journey §6 步 9；`rules/artifact-review.md` §二 | `wc coverage --source PRD --target JSD`；`co confirm <JSD> <Epic卡>` |  |
| 10 | 🟧 基座接入冒烟（条件） | `standards/base-integration.md`「基座接入冒烟」；`high-level-design/SKILL.md` §4 第 4b 行 | 冒烟测试；按代码审查 L2 审四件事 | 默认放 `verification/base-smoke/`，独立构建，不进主工程模块列表；同时留下基座事实验证环境 |
| 11 | HLD | `high-level-design/SKILL.md` §7，步 8 | — | 在横切决定中明确宿主部署与装配，未定项指定装配卡 |
| 12 | 🟧 HLD 审查 | high-level-design 步 10；`artifact-review.md` §二 | — | 冒烟没做完时 HLD 不能标「已确认」 |
| 13 | 🟧 拆卡与风险分级 | `skills/story-splitting/SKILL.md` §6 步 3.5、步 4；`references/granularity-guide.md` §5；`artifact-review.md` §7.1、§7.3 | — | 概设 §10 建议卡只当候选，「查看 + 编辑」默认合并，概览列出「合并候选 / 不合并理由」；装配卡两条固定 AC：部署任务失败可重跑、外部系统真实最小调用；只命中 R1 也按高风险审 |
| 14 | 交付计划与运行台账 | story-splitting §6 步 8.5；`templates/epic-plan-template.md`；`templates/run-ledger-template.md` | `wc coverage --source JSD --target 交付计划 --ids 'SC-J\d+-\d+'` | 交付计划填写「覆盖场景」「已展开」，台账两栏填写「依赖的事实」 |
| 15 | 滚动展开 | story-splitting §6 步 7；`USAGE.md` | — | 只给第一波（W0 加 W1）写需求卡；只有一波或总共不超过 4 张卡时一次展开 |
| 16 | Story 审查 | story-splitting §6 步 8.8；`rules/story-review.md` §二（第 10 条查装配卡固定 AC）；`artifact-review.md` §7.2、§7.3 | `wc topology --epic Enn`；`co confirm STORY-… --what story` | 从第一波的低风险卡里抽一张，后面每波第一次展开出低风险卡时再抽 |
| | **每张卡** | | | |
| 17 | 🟧 详设开工前 | `detail-design/SKILL.md` 步骤 1；`base-integration.md`「新事实的编号」 | `wc writebacks --target STORY-…`；`wc stale --epic`；`co reserve-bf STORY-… [--more]` | 还要读运行台账里涉及本卡的决定，逐条对照事实表；被证伪的写进「要你定的」 |
| 18 | 详设不超前 | `detail-design/SKILL.md`「详设不超前」；story-splitting 步 9 | — | 只有阻塞上游是装配卡、或会新增修改公共类和接口时才等上游编码完；其余并行写 |
| 19 | DD | `detail-design/SKILL.md` 步骤 1–10（含 OpenAPI 合并） | `gen_code_map.py --stdout --service`；`merge_openapi_delta.py` | OpenAPI diff 要用户确认 |
| 20 | 🟧 基座事实验证（条件） | `detail-design/SKILL.md`「基座事实」；`base-integration.md`「详设阶段的基座事实验证」（含验证方式与两种例外） | 基座冒烟工程里的验证测试，串行跑 | 详设标「已确认」的条件：承载设计决定的事实已是「已运行」，或属于两种例外并写了原因 |
| 21 | TS | `test-spec-alignment/SKILL.md` 步骤 3、步骤 8 | `wc inv --epic` | 装配卡的真实最小调用那条 AC，「层」写「外部冒烟」，默认不跑、按开关启用 |
| 22 | DD / TS 联审 | detail-design 步骤 10 第 8 项、test-spec 步骤 9、`artifact-review.md` §四、六、七 | `wc links`、`wc coverage --epic`、`wc inv --epic` | 按各自结论确认 |
| 23 | 编码前核对 | `detail-design/SKILL.md`「详设不超前」 | — | 并行写的详设，编码开工前对照上游实际代码核一遍，有出入先更新并复核受影响工件 |
| 24 | 🟧 编码 | `skills/feature-coding/SKILL.md` 步骤 1–7（含基座、偏差清单）；`USAGE.md` 第 7 步；`rules/execution-cadence.md` 第 5 条 | `mvn -pl <模块>` 定点 `-Dtest` / `-Dit.test` | 「留到编码」的事实先补验证；装配卡打开开关跑一次外部冒烟，结果和日期写进测试规格备注 |
| 25 | 代码审查 | feature-coding 步骤 8、`rules/code-review.md` §一至六 | 单测、定点 IT | 需求符合性与工程质量分别给结论 |
| 26 | 连续两轮不通过 | `code-review.md` §五 | — | 主会话分析根因，交人工处理 |
| 27 | 卡收尾 | feature-coding 步骤 8 第 2、3 项 | `wc writebacks --source STORY-…`；`wc writebacks --target STORY-…`；`wc tbd`；[收尾验证](backend/rules/execution-cadence.md)；`validate-skills.sh --quiet-tick`；`co finish STORY-…` | 核对需求卡及适用的 DD、TS 已确认、双向到期回写已关闭、测试方法存在。无效回写条目须先修正。 |
| 28 | 展开下一张卡 | story-splitting §6 步 7；`USAGE.md` | 展开后照第 16 步审查 | 一张卡的阻塞上游都编码完就能展开，不必等整个波次；读上游实际产出、回写候选和 ADR 修订再写 |
| 29 | 改动已确认的卡 | `detail-design/SKILL.md`「改动已确认的卡」 | `co confirm STORY-… --what <已通过的工件> --note "<摘要>"` | 仅退回并复核结论失效的工件。已完成的卡按原状态追加「由 STORY-xxx 变更」记录。 |
| 30 | 集成缺口复核 | `skills/integration-test-design/SKILL.md` §0；`USAGE.md` 第 9 步 | `wc covered --epic` | 每波可选，Epic 全部编码完成后必须 |
| | **Epic 收尾** | | | |
| 31 | 收尾前清账 | `USAGE.md`「Epic 收尾与发布」 | `wc ledger --epic`；`wc writebacks --epic`；`wc stale --epic` | 「排队待修」为空，「要你定的」都有答复 |
| 32 | 发布 | `USAGE.md`；`card-naming-conventions.md`「版本与发布」 | `epic_registry.py --write` / `--status`（直接给出本项目的提交和 tag 命令） | 按画像 §5.4 P-1 发布模式 |
| | **旁路** | | | |
| 33 | 🟧 QA 验收用例 | `skills/qa-acceptance-case-design/SKILL.md`；`USAGE.md` 第 10 步 | `wc covered --epic --out docs/qa/Enn/CI-COVERED-Enn.md` | 「留到部署」的 BF 行每行至少一条黑盒或人工验收；装配卡没有部署态增量时只写一行 |
| 34 | 黑盒与造数 | `skills/api-blackbox-test`、`skills/test-data-design`；`USAGE.md` | — | 部署后做 |
| 35 | 前端交接 | `skills/api-handoff/SKILL.md`；`USAGE.md` 第 11 步 | `openapi_ops.py --check`；`wc handoff`；`validate-skills.sh` 第 5 段 |  |
| 36 | 需求变更入口 | `USAGE.md`「需求变更」；`rules/change-intake.md` §一、§二、§三 | `wc changes --old 旧PRD --new 新PRD` | 提供新旧 PRD，按影响范围分流 |
| 37 | 小变更 | `change-intake.md` §四 | `co confirm STORY-… --what story`，之后 `finish` | 增量卡序号接着交付计划和现有卡文件里的最大序号排 |
| 38 | 大变更 | `change-intake.md` §五 | — |  |
| 39 | 🟧 修缺陷 | `skills/bugfix/SKILL.md` 前置判断、七步、6.5、硬性禁令 | `hooks/bugfix-*.sh` 三个 | 根因在基座、公共库或外部系统就停下来问人 |
| | **一直生效** | | | |
| 40 | 🟧 停下来问人 | `templates/AGENTS.template.md`「什么时候必须停下来问人」 | — | 四类：架构级变更、越过基座或安全约束、和 PRD 冲突、需要外部团队 |
| 41 | 门禁与执行节奏 | `AGENTS.template.md`「审查与门禁」；`AGENTS.md`「代码与工件审查」；`backend/rules/execution-cadence.md` | `wc all`；`validate-skills.sh` | 输出 SKIP 的项没检查过 |
| 42 | 请重点看与一次授权 | `backend/rules/review-focus.md`；各设计技能产出汇总；`execution-cadence.md` 第 8 条 | `wc ledger --epic`（复核清单最迟在收尾前出） | 每个设计环节收尾列出要人工看的章节，其余可略读；一次授权期间只有列明的确认点可不停，阻断和四类必问照停，跑完给一份复核清单 |

<a id="脚本速查"></a>

## 脚本速查

| 脚本 | 子命令 | 在哪一步用 |
|---|---|---|
| `scripts/onboard.py` | 默认（安装起草）、`adopt`、`confirm`、`check`、`upgrade`、`draft`、`distribute`、`presets`、`template` | 1–5 |
| `backend/scripts/workflow_checks.py` | `coverage`（9、14、22）、`topology`（16）、`writebacks`（17、27、31）、`stale`（17、31）、`inv`（21、22）、`links`（22）、`tbd`（27）、`covered`（30、33）、`ledger`（31、42）、`handoff`（35）、`changes`（36）、`facts`、`all`（41） | 见括号 |
| `backend/scripts/card_ops.py` | `confirm`（9、16、22、29、37）、`finish`（27）、`reserve-bf [--more]`（17）、`files` | 见括号 |
| `backend/scripts/epic_registry.py` | `--write`（8、32）、`--status`（断点续跑和 32） | 也被 `validate-skills.sh` Epic 编号门禁调用 |
| `backend/scripts/validate-skills.sh` | frontmatter、引用路径、需求卡布局、Epic 编号门禁、handoff 一致性、Lombok 白名单 | 3、24、27、32、35、41 |
| `gen_code_map.py` / `merge_openapi_delta.py` / `openapi_ops.py` | 取代码坐标 / 合并 OpenAPI 增量 / 校验 OpenAPI | 19、24 / 19 / 35 |
