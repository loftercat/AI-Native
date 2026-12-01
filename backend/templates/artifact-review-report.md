# REVIEW-{JSD|HLD}-{Epic编号}-{slug} / REVIEW-{DD|TS}-STORY-{Epic编号}-{序号}-{slug}

> 复制本模板到 `docs/reviews/{Epic编号}/REVIEW-{JSD|HLD}-{Epic编号}-{slug} / REVIEW-{DD|TS}-STORY-{Epic编号}-{序号}-{slug}.md` 后填写。规则见 [artifact-review.md](../rules/artifact-review.md) §二 / §三。  
> **单对象原则**：本报告只审一个工件；依据材料只用于核对，不单独出 findings。

| 字段 | 值 |
|------|-----|
| 审查对象 | {单一路径，如 `HLD-EPIC-meeting-room-booking.md`} |
| 审查对象版本 / 日期 | {版本或状态 + 日期} |
| 依据材料 | {Epic / JSD / PRD / 画像 / 词表 / 关联 DD / TS 等路径；只读，仅用于核对} |
| 审查人 | {独立 AI 会话 / 人名} |
| 档位 | {JSD / HLD / DD / TS 三项必查；时限 15–20 min} |
| 轮次 | {n} |
| 日期 | {YYYY-MM-DD} |

## Findings（≤5 条，按 P0–P3 排序）

| # | 级别 | 位置 | 问题 | 建议 |
|---|------|------|------|------|
| 1 | P? | {章节 / 表格行 / 场景编号} | {只针对审查对象} | {可执行修改} |

> **依据材料自身的问题不另立 finding**：在对应 finding 的「问题/建议」中注明「依据材料问题：…」，并建议上游另案修订；不把依据材料当作第二审查对象。

## 结论

- 结论：{通过 / 不通过}
- 说明：{P0/P1 是否清零；不通过时审查对象保持「评审中」}
