# 修复报告模板（fix-report-template）

> bugfix Skill Step 7 使用。

## 模板

```markdown
## 修复报告 — {Bug 编号/标题}

| 字段 | 值 |
|------|-----|
| Bug | {bugId / 标题} |
| 根因 | {一句话} |
| 修复 | {一句话} |
| 改动文件 | {清单} |
| 复现测试 | {测试方法名}（RED→GREEN） |
| 影响范围 | {Step 5"影响范围"摘要} |
| 验证 | {Step 6 测试命令与结果} |
| 代码审查 | {L1/L2/L3} / {通过/不通过}（对话闭环，不落盘） |
| 未覆盖风险 | {Step 5"未覆盖风险"，无则"无"} |
| 建议跟进 | {是否需补测试/补 OpenAPI/补文档} |
| 循环轮次 | {Step 6 实际循环轮次} |
```

## 落盘规则

| 场景 | 落盘 | 路径 |
|------|------|------|
| 日常修 bug | 否，仅对话输出 | — |
| 试点 | 是 | `docs/qa/{Epic编号}/FIX-{Epic编号}-{序号}-{slug}.md` |
| 线上 bug | 是 | 同上 |
| 公共代码 bug（人确认后修） | 是 | 同上 |

## 命名规范

- 复现测试：`test_bugfix_{bugId}_{现象}`
- 修复报告：`FIX-{Epic编号}-{序号}-{slug}.md`（与 AC/DP 同目录 `docs/qa/{Epic编号}/`）

## 示例

```markdown
## 修复报告 — BUG-{YYYY}-001 {实体}搜索返回空

| 字段 | 值 |
|------|-----|
| Bug | BUG-{YYYY}-001 {实体}搜索返回空 |
| 根因 | {Entity}QueryService.searchByKeyword 未过滤 status=ENABLED，DISABLED 记录也被返回导致过滤异常 |
| 修复 | 在 searchByKeyword 的 SQL where 加 status = 'ENABLED' |
<!-- arch:microservices -->
| 改动文件 | {domain-a}-impl/.../{Entity}QueryService.java:45 |
<!-- arch:monolith -->
| 改动文件 | {project}-module-{domain-a}/.../service/{Entity}QueryService.java:45 |
<!-- arch:end -->
| 复现测试 | test_bugfix_bug_001_search_return_empty（RED→GREEN） |
| 影响范围 | 直接影响：App {实体}搜索接口；间接影响：核心业务流程首步；已有测试覆盖：{Entity}QueryServiceTest 5 条；未覆盖风险：无 |
<!-- arch:microservices -->
| 验证 | mvn -B -o test -pl {project}-{domain-a}/{domain-a}-impl → 通过（12 条） |
<!-- arch:monolith -->
| 验证 | mvn -B -o test -pl {project}-module-{domain-a} → 通过（12 条） |
<!-- arch:end -->
| 代码审查 | L1 / 通过（对话内独立只读审查闭环，不落盘） |
| 未覆盖风险 | 无 |
| 建议跟进 | 无 |
| 循环轮次 | 1 |
```
