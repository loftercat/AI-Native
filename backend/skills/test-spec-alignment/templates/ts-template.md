# TS-STORY-{Epic编号}-{序号}-{slug}

| 字段 | 值 |
|------|-----|
| Epic | {Epic编号} |
| 状态 | 草稿 / 评审中 / 已确认 |
| 来源 | `STORY-{Epic编号}-{序号}-{slug}.md` · `DD-STORY-{Epic编号}-{序号}-{slug}.md` §9 · OpenAPI |
<!-- arch:microservices -->
| 服务/模块 | {如 {project}-bff-app / {project}-{domain-a} / {project}-{domain-b}} |
<!-- arch:monolith -->
| 服务/模块 | {如 {project}-module-{domain-a} / {project}-module-{domain-b}} |
<!-- arch:end -->
| 复杂度 | 简单 / 中等 / 高复杂 |

> **模板说明**：由 `test-spec-alignment` Skill 在编码前根据 Story + 详设 §9 生成。删除本说明块。命名与落盘：`docs/test-spec/{Epic编号}/TS-STORY-{Epic编号}-{序号}-{slug}.md`（见 [card-naming-conventions.md](../../../AI-Native/backend/docs/agile/card-naming-conventions.md)）。

## 1. 定位

一句话：本 Story 要测哪些行为、分几层、Mock 边界是什么、AC 是否都有测试计划。

## 2. AC → 用例追溯表

> 每条 AC（含成功与失败）至少一行。失败 AC 断言须写具体 `code` / `message`，与 Story/详设一致，禁止「提示错误」这类空话。

> 「用例」一栏写成 `测试类#方法`，编码时方法名照此固定；验收用例里「已被自动化覆盖」的部分由 `workflow_checks.py covered` 从这一栏汇总，改了方法名要同步改这里。
> 详设 §1.4 的每条不变量 `INV-xx` 至少有一行负向用例：AC 列写 `INV-xx`（或 `AC-03 / INV-02`），「成败」写「失败」。`workflow_checks.py inv` 只认这样的行，写在说明或变更记录里不算。
> 「证明」一栏只对集成用例填：本项目 / 基座 / 两者（见 [integration-testing.md](../../../AI-Native/backend/standards/integration-testing.md)「证明的是谁的逻辑」）。

| AC | 用例（测试类#方法） | 层 | 成败 | 断言（`code` / `message` / 关键字段） | 证明 | 备注 |
|----|--------------------|----|------|---------------------------------------|------|------|
| AC-01 | | | 成功 | | | |
| AC-02 | | | 失败 | | | |

### 2.1 反证表

> 标「本项目」的鉴权、权限、钱、幂等相关用例，以及详设 §1.4 守护点在本项目的不变量，各写一行（见 [integration-testing.md](../../../AI-Native/backend/standards/integration-testing.md)「证明的是谁的逻辑」）。写测试规格时填前三栏；「结果」由编码时填：临时改坏那一处，跑这条用例，写「红」或「未红」，再恢复。「未红」的要改断言或测试数据，直到改坏会红为止。**改坏的必须是生产代码**（不改测试替身、测试配置、测试里的替换点，否则是循环反证），而且改完要能编译、改动要真的让那段逻辑失效（例如只换注解而框架会自动注册的，不算改坏）。代码审查核对这一栏已填。没有需要反证的用例写「无」。

| 用例（测试类#方法） | 改坏哪一处（生产代码 文件:方法，改完仍能编译） | 为什么改坏后这条会红（它和其他用例不同的断言是什么） | 结果（编码时填） |
|---------------------|------------|------------------------------------------------------|------------------|
| | | | 红 / 未红 |

## 3. 分层测试矩阵

> 对齐 `../../feature-coding/references/test-quality.md`。标注 Mock 什么 / 不 Mock 什么。

| 层 | 测试类 | 覆盖 AC / BR | Mock 什么 | 不 Mock 什么 | 备注 |
|----|--------|--------------|-----------|--------------|------|
| 单元 | `{Entity}QueryServiceTest` / `{Entity}CommandServiceTest` | | 持久化层 / 下游远程客户端 / 外部 Client | 被测 Service 自身逻辑 | 无 DB |
| 入口 API | `{Resource}ControllerTest`（`@WebMvcTest`） | | 下游远程客户端或 Service | Controller 守卫与序列化 | 无 DB |
<!-- arch:microservices -->
| 持久化（按需） | `{Entity}MapperTest` / `{Entity}RepositoryTest` | | 无 | 本服务 Testcontainers MySQL + 种子 | 按画像 §5.4 P-3 ORM 选型 |
| 单服务集成 | `{Scenario}IT`（`@SpringBootTest`） | | **进程外下游微服务（按 P-2 用 WireMock/Stub）** + 第三方外部系统（支付/外部平台/外部认证） | 本服务入口 + 业务 + 真实容器 DB | 本卡用例随卡由 `feature-coding` 写；跨卡链路归 `integration-test-design` 收尾复核 |
| 跨服务主链路 | 部署后黑盒用例（按需） | | 仅外部环境沙箱 | 多微服务真实联调 | 归 `api-blackbox-test`（及可选 E-5 契约测试） |
<!-- arch:monolith -->
| 持久化（按需） | `{Entity}MapperTest` / `{Entity}RepositoryTest` | | 无 | Testcontainers MySQL + 种子 | 按画像 §5.4 P-3 ORM 选型 |
| 集成 | `{Scenario}IT`（`@SpringBootTest`，放制品里） | | **只模拟外部系统**（支付/外部平台/外部认证）；同制品内其他模块走真实实现 | 真实入口 + 业务 + 真实容器 DB | 本卡用例随卡由 `feature-coding` 写；跨卡链路归 `integration-test-design` 收尾复核 |
| 部署后主链路 | 部署后黑盒用例（按需） | | 仅外部环境沙箱 | 连真实外部环境联调 | 归 `api-blackbox-test` |
<!-- arch:end -->

## 4. Fixture / 种子数据设计

> 给定什么输入、DB/Mapper Mock 返回什么、边界值（空串 vs `null`、多候选并列、临界阈值等）。

| 场景 | 输入 | Mock / 种子返回 | 边界值 |
|------|------|----------------|--------|
| 主成功路径 | | | |
| 失败路径 | | | |

## 5. 前端-only / N/A 标注

> 后端不测的 AC 在此标注，避免 `feature-coding` 误写。

| AC | 标注 | 原因 |
|----|------|------|
| AC-xx | 前端-only / N/A | |

## 6. 缺口与阻断项

> 阻断项解除前不得进入 `feature-coding`。

| 类别 | 内容 | 动作 |
|------|------|------|
| AC 无测试计划 | | 补用例或标 N/A |
| 详设 §9 与 OpenAPI 错误码不一致 | | 回溯 `detail-design` |
| 失败 AC 缺断言文案 | | 补 Story |

## 7. 变更记录

| 日期 | 变更 | 作者 |
|------|------|------|
| | | |
