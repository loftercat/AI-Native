# Story 审查规则（拆卡后、进详设前的质量门禁）

> 拆卡流程见 [story-splitting](../skills/story-splitting/SKILL.md)。

## 一、何时送审

- 常规卡在拆卡后、详设前审查。已确认卡的变更按 [detail-design](../skills/detail-design/SKILL.md)「改动已确认的卡」处理，增量卡按 [change-intake.md](change-intake.md) §四处理。
- Story 状态依次为 `草稿 → 评审中 → 已确认 → 已完成`。按本卡适用的审查方式闭环后确认，代码与测试审查闭环、收尾门禁全绿后完成。
- **只有高风险卡和抽检卡走本规则的完整审查**；低风险卡按 [artifact-review.md](artifact-review.md) §七 轻审（脚本 + 短清单 A）。风险级别写在表头「风险」一栏，由用户在拆卡概览里确认。
- 多张 Story 可按波次分批并行派发只读审查子代理（要求首轮批量并行读文件），不复用起草会话。

## 二、审什么（10 条清单）

独立只读审查人逐项核对以下 10 项并给出证据。以 JSD、HLD 为依据，检查本卡是否遗漏依赖。

1. AC 语义可验收：Given/When/Then 完整，断言对用户可见结果
2. 粒度：一个角色 × 一个完整业务意图 × 一个风险域；也查过细：按 granularity-guide §5 可合并而没合、又没在交付计划「合并候选」里写理由的，记 Major
3. 依赖拓扑无环、上游 Story 序号正确（跑 `workflow_checks.py topology --epic E{nn}`，引用输出，不再人工逐条比对）
4. 失败路径 AC 有具体业务码/文案
5. BR → AC 映射完整，无孤儿 BR
6. `affected_modules` 与画像（`architecture/system-landscape.md` §二）模块表一致
7. 抽查既有代码、配置和数据行为的断言，每项须附文件及行号或命令输出
8. 核对 `[AI推断]` 是否只用于资料缺失处，推断是否合理
9. 无范围外内容（夹带的实现细节、越界模块改动）
10. 与交付计划一致（波次；依赖部分已由第 3 条的脚本覆盖）；装配卡带上了 story-splitting 第 4 步的两条固定 AC（部署任务失败可重跑、外部系统骨架真实最小调用），缺了记 Major

## 三、问题分级与放行

- **Blocker**：AC 不可验收、拓扑成环、模块归属错误、事实断言无证据且影响方案 —— 必须清零
- **Major**：粒度失衡、失败路径缺失、BR 孤儿 —— 修复或在回复中写明接受理由
- Minor/Nit 仅作对话建议。
- **通过条件**：Blocker = 0。Major 允许带书面接受理由通过。

## 四、输出格式（仅对话 / 消息内闭环，不落盘）

- **严禁落盘**：不在 `docs/reviews/` 下创建任何文件。
- 提供卡号、所审版本与范围，问题证据和去重按 [code-review.md](code-review.md) §六。消息末尾给出三行摘要。

```text
- Blocker：{n}
- Major：{n}
- 结论：通过 / 不通过
```

- 修复 Blocker 必须独立差量复审。Major 按 §三 处置，修复引入新风险也按 [code-review.md](code-review.md) §五 办理。闭环前保持「评审中」，通过后由主会话用 `card_ops.py confirm STORY-E{nn}-{序号} --what story --note "<结论摘要>"` 确认。

## 五、校验口径（validate-skills.sh 自动检查）

| 情形 | 结果 |
|------|------|
| 存在 DD/TS 引用某 Story（按去 slug 前缀匹配），而该 Story 状态既非「已确认」也非「已完成」 | **WARN**（流程跳跃提示） |
| 项目根 `docs/reviews/` 下存在 `REVIEW-*.md` | **FAIL** |
| `_golden/` 样例目录 | 豁免不查 |
