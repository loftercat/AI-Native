---
name: test-spec-alignment
description: >-
  在编码前把 Story + 详设 §9 转化为用例级测试规格 TS（AC→用例追溯、分层测试矩阵、
  Fixture 设计、前端-only 标注、缺口阻断），并校验 AC 是否都有测试覆盖计划。
  用于测试规格设计、TS 编写、AC 对齐、测试用例拆分、Mock 边界梳理、feature-coding 前置等场景。
---

# 测试规格对齐（Story + 详设 → TS）

以 Story 需求卡 + 详设（§9 测试策略）为输入，**在写任何 Java 测试代码之前**产出用例级测试规格
`TS-STORY-*.md`，供 `feature-coding` / `integration-test-design` 与 QA 共享同一契约。

本 Skill 对齐 [test-line.md](../../docs/methodology/test-line.md) §5 的设计，是其落地执行器。

## 定位与边界

- **做什么**：把「要测什么、怎么测、测哪一层」从 Story + 详设拆出来，落盘 TS；校验 AC 覆盖；标缺口与阻断
- **不做**：写 Java 测试代码或业务实现（那是 `feature-coding` / `integration-test-design`）
- **不做**：改 Story / 详设正文（缺断言文案或错误码 → 标阻断回溯，不静默改卡）；**不按还没落到需求卡上的回写候选写断言**：详设 §10.1 有发往本卡需求卡、还没关的条目（`workflow_checks.py writebacks --target STORY-…` 报未关）时，相关 AC 的用例先标阻断，等回写落到卡上再写
- **不做**：存量测试审计、Bug 单处理（`test-quality-audit` / `bugfix` Skill）
- **不做**：改 Rule、`docs/*/_golden/` 既有范本（新 Golden 需确认）

## 输入方式

- **必备**：Story 需求卡（`@` 或按编号自动查找 `docs/requirements/{Epic编号}/STORY-*.md`）
- **必备**：详设 `DD-STORY-{Epic编号}-{序号}-*.md`（§9 测试策略；缺失则按 §6 阻断降级）
<!-- arch:microservices -->
- **强烈推荐**：OpenAPI（`docs/api/{服务标识}/openapi.yaml`，校验错误码）
<!-- arch:monolith -->
- **强烈推荐**：OpenAPI（`docs/api/{制品标识}/openapi.yaml`，校验错误码）
<!-- arch:end -->
- **可选**：指定 AC 子集；`@` 模板、Golden、词表

### 触发示例

```text
/test-spec-alignment 生成 STORY-E{nn}-001 的测试规格
@docs/requirements/E{nn}/STORY-E{nn}-001-{slug}.md
@docs/design/_golden/DD-STORY-GOLDEN-001-*.md
```

---

## 流程

### 步骤 1：加载上下文资产

按顺序读取（Selection：只加载当前 Story 相关部分）：

1. `templates/ts-template.md`（**缺失则阻断**）
2. `references/ac-to-case-guide.md`（**缺失则阻断**）
3. Golden 范本 `docs/test-spec/_golden/TS-STORY-GOLDEN-001-query-allocate-space.md`（**缺失则降级**，照模板结构自拟）
4. Story 需求卡 + 详设 + OpenAPI（用户 `@` 或自动查找）
5. 显式读取 Rule：`rules/story-ac-conventions.md`、`standards/integration-testing.md`（**先读「本项目既成做法」一节**，集成用例照已有的环境类、替身注入和清理方式写）、`architecture/system-landscape.md`（确认 §5.4 P-2 调用协议、P-3 ORM、E-5 契约测试选型；P-3 选 MyBatis 时读 `standards/persistence.md`）
6. `../feature-coding/references/test-quality.md`（分层 Mock 边界）

### 步骤 2：核对输入

- 无 Story → **阻断**，提示提供需求卡。
- 无详设或详设缺 §9 → **阻断并降级**：提示「缺详设 §9，无法确定测试层级与类归属」；如用户坚持生成，按 `ac-to-case-guide.md` §2 归属表自拟并全部标 `[AI推断]` 入 §6。
- Story 失败 AC 缺具体文案 或 详设错误码与 OpenAPI 不一致 → 记录进 TS §6 阻断项，不猜。

### 步骤 3：展开 AC → 用例追溯表（TS §2）

对每条 AC（含成功与失败）按 `ac-to-case-guide.md` §2 落层：

- 行字段：`测试类#方法`、层、成败、断言（`code`/`message`/关键字段）、备注（关联 BR）
- 失败 AC 断言文案：Story `Then` 优先，其次详设错误码表
- 一条 AC 可多行（跨层），成功/失败分行
- 装配卡「对真实测试环境跑通一次最小调用」那条 AC：「层」写「外部冒烟」（默认不跑、按开关启用，不进默认 IT），「备注」留给编码时填运行结果和日期；需求卡写了延后验证的，这一行「用例」写「—」（测试类由承接的卡写），「备注」写「留到 STORY-xxx」或「留到部署：BF-xx」；承接延后验证的卡照抄这一行并由自己跑
- **不变量负向用例**：详设 §1.4 每条 `INV-xx`（写了「不适用：原因」的除外）至少一行负向用例：喂非法输入或制造违规状态，断言被拒绝；AC 列写 `INV-xx`（同时对应某条 AC 的写成 `AC-03 / INV-02`），「成败」写「失败」；`workflow_checks.py inv` 按这一行核对。可以是单元测试，不强制集成测试。负向用例写在哪一层看详设 §1.4 守护点的前缀：`本项目：` 的写在本项目能触到的最低一层；`基座：BF-xx` 的写成集成用例、「证明」填「基座」；`库：` 的可以写「不适用：数据库约束，迁移测试覆盖」。这和集成测试规范里的「反证」（把实现改坏看测试会不会红）是两回事，两样都要
- **反证表（TS §2.1）**：标「本项目」的鉴权、权限、钱、幂等相关用例，以及守护点前缀是 `本项目：` 的不变量的负向用例，各写一行：用例、改坏哪一处（**生产代码**的文件和方法，不改测试替身或测试配置；改完要能编译，而且真的让那段逻辑失效）、为什么改坏后这条会红。第三栏要写出这条用例和其他用例**不同的那个断言**；写不出来的，说明改坏后别的条件也能让它通过，要先改断言或测试数据。「结果」一栏留给编码时填

### 步骤 4：填分层测试矩阵（TS §3）

- 以详设 §9 测试类清单为骨架，补 Mock 什么 / 不 Mock 什么
<!-- arch:microservices -->
- 对齐 `test-quality.md` 与 `standards/integration-testing.md`（微服务分层）：
  - **单元测试**：Mock 持久化层、下游远程客户端与外部 Client（无 DB）；
  - **入口 API 测试**：`@WebMvcTest` / MockMvc，Mock 下游远程客户端或 Service（无 DB）；
  - **持久化层测试**：按画像 §5.4 P-3（ORM）走本服务 Testcontainers MySQL 容器；
  - **单服务集成测试（`*IT`）**：随卡由 `feature-coding` 写（跨卡链路归 `integration-test-design` 收尾复核），每条填「证明」一栏（本项目 / 基座 / 两者），本服务内真实 DB 与代码，**进程外下游微服务必须做模拟隔离**（按画像 P-2 选 WireMock 或 RPC Stub）；若画像 §5.4 E-5 选定了自动化契约测试工具（Spring Cloud Contract / Pact），标明契约校验用例；
  - **跨服务主链路验证**：涉及多微服务真实联动验收的 AC，标明归部署后 `api-blackbox-test`（单服务 `*IT` 仅验证各服务自身边界与契约）。
<!-- arch:monolith -->
- 对齐 `test-quality.md` 与 `standards/integration-testing.md`：
  - **单元测试**：Mock 持久化层、其他模块的 `api/` 接口与外部 Client（无 DB）；
  - **入口 API 测试**：`@WebMvcTest` / MockMvc，Mock 本模块 Service（无 DB）；
  - **持久化层测试**：按画像 §5.4 P-3（ORM）走 Testcontainers 容器；
  - **集成测试（`*IT`）**：随卡由 `feature-coding` 写（跨卡链路归 `integration-test-design` 收尾复核），每条填「证明」一栏（本项目 / 基座 / 两者），放在制品测试目录；被测模块与同制品内其他模块走真实代码与真实 DB，**外部系统必须做模拟隔离**（WireMock 或 `@MockBean`）；跨模块写入的 AC 标明要验证同一事务内的提交与回滚；
  - **部署后主链路验证**：需要真实环境（鉴权链、真实第三方、配置）才能验收的 AC，标明归部署后 `api-blackbox-test`。
<!-- arch:end -->

### 步骤 5：Fixture / 种子数据设计（TS §4）

- 每个场景给 `输入 → Mock/种子返回 → 边界值`
- 必查边界见 `ac-to-case-guide.md` §4（空串 vs null、恰好阈值、多候选并列、跨日、空配置）

### 步骤 6：前端-only / N/A 标注（TS §5）

- Story §2.2「前端另仓」、纯 UI 展示、无法后端单独验收的 AC → 标 `前端-only` / `N/A` + 原因
- 防止 `feature-coding` 误写 Java 测试

### 步骤 7：缺口与阻断项（TS §6）

逐项检查后汇总：

| 类别 | 处置 |
|------|------|
| AC 无对应测试计划 | 补用例或标 N/A |
| 详设 §1.4 的 INV 没有负向用例 | 补用例；确实不需要的回详设写「不适用：原因」。跑 `workflow_checks.py inv --epic {Epic编号}` 核对 |
| 详设 §9 与 OpenAPI 错误码不一致 | 标阻断，回溯 `detail-design` |
| 失败 AC 缺具体断言文案 | 标阻断，补 Story |
| 无详设 §9 降级生成 | 全部测试类标 `[AI推断]`，阻断解除前不得进 `feature-coding` |

### 步骤 8：落盘

- 路径：`docs/test-spec/{Epic编号}/TS-STORY-{Epic编号}-{序号}-{slug}.md`（Epic 编号取自 Story 所在目录）
- 命名见 `rules/card-naming-conventions.md`；**不静默覆盖**已存在文件（有则先读差异再确认）
- 使用模板结构，删除模板说明块

### 步骤 9：送审与产出汇总

- **送审**：按需求卡表头「风险」分级（[rules/artifact-review.md](../../rules/artifact-review.md) §七）：**低风险**由主会话跑 `scripts/workflow_checks.py coverage --epic E{nn}` 后按短清单 C 轻审；**高风险和抽检卡**按 §二 的 TS 三项必查派独立只读审查人（可与 DD 并行送审；要求首轮并行读 6–10 个文件），在对话 / 子代理消息内闭环（**严禁落盘 `docs/reviews/` 报告文件**）；通过后状态改「已确认」
- TS 落盘路径 + AC 覆盖统计（N 条 AC → N 行映射）
- 缺口与阻断项清单
- 下游提示：`feature-coding` 以本 TS 为用例来源；集成层用例也由 `feature-coding` 随卡写；`integration-test-design` 只在 Epic 收尾复核时用

---

## 边界（再次强调）

- **只产出 TS 文档**，不写 Java、不改 Story/详设、不做存量审计
- TS 是研发与 QA 的**共同契约**，二者都以需求卡为源头，本 Skill 只负责对齐
- 需求小变更：先增量更新 TS（变更记录），再让 `feature-coding` 按变更改测改实现

## 延伸阅读

- [test-line.md](../../docs/methodology/test-line.md) §5（设计源头）
- [ts-template.md](templates/ts-template.md)
- [ac-to-case-guide.md](references/ac-to-case-guide.md)
- [docs/test-spec/_golden/TS-STORY-GOLDEN-001-query-allocate-space.md](../../docs/test-spec/_golden/TS-STORY-GOLDEN-001-query-allocate-space.md)
