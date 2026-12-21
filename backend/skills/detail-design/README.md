# 详设配套

执行 Skill：`skills/detail-design/SKILL.md`  
核心思想：[docs/methodology/detail-design.md](../../docs/methodology/detail-design.md)

## 文档清单

| 文档 | 用途 | 缺失时 |
|------|------|--------|
| [design-template.md](templates/design-template.md) | DD 落盘模板 | **阻断** |
| [ac-to-contract-guide.md](references/ac-to-contract-guide.md) | AC → OpenAPI / `{Domain}Api` | **阻断** |
| [code-skeleton-guide.md](references/code-skeleton-guide.md) | §8 Java 类/方法推导 | **阻断** |
| [domain-model-guide.md](references/domain-model-guide.md) | §4 领域模型；务实领域（贫血 + SQL 条件更新）；§4.4 代码落点 | **阻断** |
<!-- arch:microservices -->
| [schema-conventions.md](references/schema-conventions.md) | `docs/schema/{服务标识}/schema.md` 字段表 + DDL；**§1.2** 标准列，主键与删除按画像 §5.4 P-3 分支 | 含持久化 **阻断** |
| [guard-domain-boundary-guide.md](references/guard-domain-boundary-guide.md) | BFF guard vs 域规则、§8 单点归属 | 含 BFF + 域 **阻断** |
<!-- arch:monolith -->
| [schema-conventions.md](references/schema-conventions.md) | `docs/schema/{模块标识}/schema.md` 字段表 + DDL；**§1.2** 标准列，主键与删除按画像 §5.4 P-3 分支 | 含持久化 **阻断** |
| [guard-domain-boundary-guide.md](references/guard-domain-boundary-guide.md) | Controller guard vs 域规则、§8 单点归属 | 含 Controller + Service **阻断** |
<!-- arch:end -->
| [openapi-conventions.md](references/openapi-conventions.md) | OpenAPI / Swagger / 自动化测试 | 含 HTTP **阻断** |
| [special-scenarios.md](references/special-scenarios.md) | 外部回调/资源锁定/第三方适配/定时任务/大文件 IO | 降级 |
| [../../reference/memory-safe-io-guide.md](../../reference/memory-safe-io-guide.md) | 上传/导出/ZIP 流式 IO | 命中大文件 IO 时加载 |
| [../../reference/idempotency-guide.md](../../reference/idempotency-guide.md) | 幂等性详设 | 降级 |
| [../../reference/scheduled-task-guide.md](../../reference/scheduled-task-guide.md) | 定时任务详设 | 降级 |
| [../high-level-design/hld-dd-boundary-guide.md](../high-level-design/references/hld-dd-boundary-guide.md) | 概设 vs 详设 | 降级 |
| [DD-STORY-GOLDEN-001 范本](../../docs/design/_golden/DD-STORY-GOLDEN-001-booking-order-create.md) | DD 范本 | 降级 |

## 十一步流程摘要

```text
 1. 加载模板、指南、Golden、画像、Rule
 2. 解析 Story（AC/BR、自动查找）
<!-- arch:microservices -->
 3. 架构上下文（双 BFF + 域模块、存量契约/代码）
<!-- arch:monolith -->
 3. 架构上下文（归属模块与协同模块、存量契约/代码）
<!-- arch:end -->
 4. 缺口评估（阻断 / 可补充）
<!-- arch:microservices -->
 5. 接口设计 + OpenAPI（BFF paths）
<!-- arch:monolith -->
 5. 接口设计 + OpenAPI（对外 paths）
<!-- arch:end -->
 6. 专项场景识别
 7. schema + 持久化分工 §6.2
 8. 时序图 §7
 9. Java 代码骨架 §8
10. 落盘（OpenAPI diff 须确认）
11. 对话汇总 → 提示 feature-coding
```

## 六类产出

| 产出 | 路径 |
|------|------|
| 详设 | `docs/design/{Epic编号}/DD-STORY-{Epic编号}-{序号}-{slug}.md` |
| 领域模型 | 详设 §4 |
<!-- arch:microservices -->
| OpenAPI | `docs/api/{服务标识}/`（如 `{project}-bff-app/`、`{project}-bff-admin/`） |
| schema | `docs/schema/{服务标识}/schema.md`（字段表 + **DDL**） |
<!-- arch:monolith -->
| OpenAPI | `docs/api/{制品标识}/`（一个制品一份） |
| schema | `docs/schema/{模块标识}/schema.md`（字段表 + **DDL**） |
<!-- arch:end -->
| 时序图 | 详设 §7 |
| Java 骨架 | 详设 §8 |

## 与公司级 Skill 的映射

| 公司级（Python Demo） | 本仓库（Java） |
|----------------------|----------------|
<!-- arch:microservices -->
| `app/modules/{module}/` | `*-api`/`*-impl`、`{project}-bff-*` |
| `api.py`（公司级示例）/ Schema | BFF Controller + `*-api` DTO |
| `app/core/db/{module}/` | `*-impl/infrastructure/` DO + Mapper |
<!-- arch:monolith -->
| `app/modules/{module}/` | `{project}-module-{domain}`（内含 `api/ controller/ service/ dal/`） |
| `api.py`（公司级示例）/ Schema | Controller + VO；给其他模块用的 DTO 放模块 `api/` |
| `app/core/db/{module}/` | 模块 `dal/` 下的 DO + Mapper |
<!-- arch:end -->
| 公司级 rules/architecture | `standards/coding.md` |
| 公司级 rules/database-model | `standards/persistence.md` + [schema-conventions.md](references/schema-conventions.md) |
| 公司级 rules/exception-handling | `standards/response-and-errors.md` |
| `product-overview`（公司级示例） | `architecture/system-landscape.md` + Epic/HLD |
<!-- arch:microservices -->
| `docs/api/openapi.yaml`（单体） | `docs/api/{服务标识}/openapi.yaml` 等 |
<!-- arch:monolith -->
| `docs/api/openapi.yaml`（单体） | `docs/api/{制品标识}/openapi.yaml` |
<!-- arch:end -->
| `tests/_golden/` | `docs/design/_golden/` DD 范本 |

## 边界

- 不做 story-splitting、feature-coding
- 不改 Story、Rule、system-landscape
- OpenAPI 业务变更须用户确认 diff 后合并
