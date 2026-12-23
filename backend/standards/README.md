# 技术规范层（standards）

这个目录放**本项目写代码要守的技术规范**。它和 `rules/` 的分工：

| 目录 | 放什么 | 谁来定 |
|------|--------|--------|
| `rules/` | 工作流自己的流程规则：怎么审查、怎么拆卡、怎么编号、怎么改画像 | 模板定，项目一般不改 |
| `standards/` | 技术规范：架构边界、工程结构、编码、数据库、响应与错误码、依赖、测试、基座接入 | **项目定**。有现成规范就用项目的，没有就用模板带的默认内容 |
| `architecture/system-landscape.md`（画像） | 项目事实与技术选型的结论（有哪些模块、用什么 ORM、返回什么格式） | 项目定，接入时确认 |

画像回答「选了什么」，规范回答「选了之后怎么写」。两者冲突时先停下来问人，再把两边改一致。

## 规范槽位

每个槽位是一个固定文件名，Skill 只认文件名，不关心内容是模板默认的还是项目自己的。机器可读清单见 [slots.json](slots.json)。

| 槽位（文件） | 管什么 | 不填时的默认内容 | 主要读它的 Skill |
|--------------|--------|----------------|------------------|
| [architecture-boundary.md](architecture-boundary.md) | 谁对外、业务规则写在哪、服务或模块之间怎么调用 | 单体：对外只在各模块 controller，业务规则只在 service，模块间只经 api 包进程内调用；微服务：BFF 对外，业务规则只在领域服务，服务间只经 *-api 远程契约调用 | 概设、拆卡、详设、编码、修缺陷 |
| [project-layout.md](project-layout.md) | 代码仓目录、模块划分、工件放哪 | 单体按画像 §二 划分制品，每个业务模块内分 api / controller / service / dal；微服务：单仓多服务，每个领域服务分 *-api 与 *-impl | 详设、编码、集成测试 |
| [coding.md](coding.md) | 分层依赖、注入与 Lombok、构建命令 | Java + Spring Boot + Maven；分层单向依赖，构造器注入，不用字段注入 | 详设、编码、修缺陷 |
| [persistence.md](persistence.md) | ORM 写法、主键、删除、迁移脚本 | MyBatis / MyBatis-Plus（Mapper 接口 + XML）；主键和删除方式没有默认，按第一部分「数据访问」的答案，没写就第一次用到时问 | 详设、编码 |
| [response-and-errors.md](response-and-errors.md) | 返回格式、异常纪律、错误码归口 | 统一包装体 + 业务异常，入口层不 catch，交给全局异常处理器；包装体和异常类按第一部分的答案 | 详设、编码、交接前端 |
| [dependency-location.md](dependency-location.md) | 依赖版本、找不到类时怎么查 | Maven；找不到类时按 mvn 命令分两级定位，不全盘搜 jar | 编码、修缺陷 |
| [unit-testing.md](unit-testing.md) | 测试栈、各层测什么 | JUnit 5 + Mockito | 测试规格、编码 |
| [integration-testing.md](integration-testing.md) | 测试库、入口形态、模拟边界 | Testcontainers + WireMock | 测试规格、集成测试 |
| [base-integration.md](base-integration.md) | 公司基座提供了什么、怎么扩展、不许做什么 | 不适用（不依赖基座）；依赖基座时由接入的 AI 读基座文档填写 | 概设、详设、编码、集成测试 |

模板里前两类文件写了微服务与单体两套条款，接入时按识别出的架构形态只安装对应的一套，项目里看到的就是适用于自己的内容。

## 怎么接管

每个槽位按适用范围选择一种方式。没有现成规范时使用与画像兼容的默认内容。

1. 完整接管用 `python AI-Native/scripts/onboard.py adopt --standard "槽位=项目内文档路径"`。脚本生成来源链接与必答项对照表。
2. AI 读来源文档，把对照表逐行填上结论（一句话）和出处（章节名）。文档没写到的项保留 `[TBD]`，不要用模板默认内容去补。
3. 局部覆盖用 `python AI-Native/scripts/onboard.py adopt --supplement "槽位=文档路径#章节"`，章节可省略。文档相对项目根定位，跨仓引用须保证协作者可访问。只引用适用条款，不复制来源正文。来源优先，其余使用兼容的默认条款。与强制约束存在实质冲突时暂停相关工作。

接管后的读法：Skill 读到槽位文件，先取对照表里的结论；需要细节时去读来源文档；命中仍是 `[TBD]` 的必答项时停下来问人，问到后回写对照表。

多个槽位可在一次命令中分别指定。完成后按接入指南确认或复验。恢复默认时从模板仓重跑接入并加 `--reset-standard <槽位>`。

## 写给模板维护者

- 改默认规范时，随架构形态变化的段落用 `<!-- arch:microservices -->`、`<!-- arch:monolith -->`、`<!-- arch:end -->` 三个标记并排维护两套，接入脚本按形态取其一并去掉标记。
- 新增槽位：加文件、在 [slots.json](slots.json) 登记必答项与读它的 Skill，并在上表加一行。
- Skill 与 Rule 引用规范时只写槽位文件名，不要抄规范里的具体条款。

## 从早期版本升级：旧文件名对照

早期版本把技术规范放在 `rules/` 下。已经接入的项目升级时按下表搬到 `standards/`，项目里改过的内容原样带过来；搬完后把项目里指向旧路径的引用一并改掉，再运行 `onboard.py check`。

| 旧路径（`rules/`） | 新路径（`standards/`） |
|--------------------|------------------------|
| `bff-domain-boundary.md` | `architecture-boundary.md` |
| `project-layout.md` | `project-layout.md` |
| `java-project.md` | `coding.md` |
| `mybatis-conventions.md` | `persistence.md` |
| `exception-and-result.md` | `response-and-errors.md` |
| `maven-dependency-location.md` | `dependency-location.md` |
| `tdd-project-conventions.md` | `unit-testing.md` |
| `integration-test-conventions.md` | `integration-testing.md` |
| （无） | `base-integration.md`（新增，默认不适用） |
