# 持久化规范（默认内容：MyBatis）

> 规范槽位 `persistence`（见 [README.md](README.md)）：数据归属红线、ORM 写法、主键与删除策略。画像 P-3 选了别的 ORM、或项目有自己的数据库规范时，由项目规范接管本文件。

> **生效条件**：本规则仅当项目画像 [system-landscape.md](../architecture/system-landscape.md) §5.4 **P-3（数据库访问框架）** 选定 **MyBatis / MyBatis-Plus** 时生效。
> - 若画像 P-3 仍为 `[TBD]`：详设与编码前须阻断请用户拍板 ORM 选型。
> - 若画像 P-3 选定 JPA / jOOQ 等其他 ORM：本文件须由项目的持久化规范接管（见 [README.md](README.md)「怎么接管」），接管后仍须保留下方「通用数据红线」。

读代码或改数据访问层前，先扫 [AGENTS.md](../../AGENTS.md) 与画像 §5.4 P-3。

## 执行口径（单点：画像 §5.4 P-3）

主键方式与删除方式**只写在画像 §5.4 P-3 的「当前结论」**（`ORM / 主键 / 删除` 三项），本文件不重复登记。`detail-design` 与 `feature-coding` 先读画像 P-3，只执行已定的那一支；主键或删除任一仍为 `[TBD]` / `[待确认]` 时阻断，不得自行选择分支，也不得把下文未选中的示例当成必守。

## 通用数据红线（无论选用何种 ORM 均必守）

<!-- arch:microservices -->
1. **每服务独立数据库**：每个领域微服务只访问自身独占的表（见画像 §二 数据归属列）；**严禁跨服务 SQL JOIN**、**严禁跨服务建数据库外键**。
2. **禁止跨服务直连他库**：需要其他微服务数据时，一律通过服务间远程接口（画像 §5.4 P-2）或本服务异步冗余副本获取。
3. **BFF 无业务库**：BFF 服务不直接访问领域数据库或依赖持久化 Mapper/Repository。

<!-- arch:monolith -->
1. **表归属唯一**：每个业务模块只访问自身独占的表（见画像 §二 数据归属列）；**严禁跨模块 SQL JOIN**、**严禁跨模块建数据库外键**。
2. **禁止直接读写其他模块的表**：需要其他模块的数据时，一律调用对方模块 `api/` 的接口。
3. **Controller 不碰持久层**：`controller/` 不直接依赖 Mapper/Repository。

<!-- arch:end -->
4. **比较语义写明白**：按名称查重、按编码精确查询这类比较，大小写、全角半角、首尾空白算不算同一个，由需求卡 BR 定，不由数据库的排序规则（collation）替你定。库的排序规则和 BR 不一致时（比如排序规则把全角当半角、不区分大小写，而 BR 要区分），详设里写明怎么处理（改列的排序规则、查询时指定 `COLLATE`、或在应用层先规范化再比），并有一条只差大小写或全半角的测试。

## MyBatis ORM 基线（当画像 P-3 选定 MyBatis 时）

- **ORM**：MyBatis 3.x；**主键 CRUD** 允许 MyBatis Plus `BaseMapper`
<!-- arch:microservices -->
- **落点**：各领域服务 `*-impl/.../infrastructure/dataobject/`、`mapper/` 接口、`resources/mapper/**/*.xml`
<!-- arch:monolith -->
- **落点**：各业务模块 `dal/dataobject/`、`dal/mapper/` 接口、`resources/mapper/**/*.xml`
<!-- arch:end -->

## 必守（与主键、删除分支无关）

1. **主键查询**：Mapper 可继承 `BaseMapper<DO>`，仅用内置方法（`selectById`、`selectBatchIds` 等）。是否排除已删除行，按下方删除分支。
2. **其余 SQL**：**仅** 写在 XML；Mapper 接口只声明方法签名，与 XML `id` 一一对应。
3. **禁止**：`@Select` / `@Update` / `@Insert` / `@Delete` 写 SQL。
4. **禁止**：`QueryWrapper` / `LambdaQueryWrapper` 等业务条件查询。
<!-- arch:microservices -->
5. **禁止**：BFF 或 `*-api` 依赖 Mapper；BFF 不生成业务主键。
<!-- arch:monolith -->
5. **禁止**：`controller/` 或模块 `api/` 依赖 Mapper；Controller 不生成业务主键。
<!-- arch:end -->
6. **新建写入与业务删除**按画像 §5.4 P-3 的适用范围逐表选定。特殊资源有单独约定时在详设中标明。

## 主键分支（按画像 §5.4 P-3 择一）

### 应用侧分布式 ID 或 UUID

| 项 | 约定 |
|----|------|
| DDL | `id BIGINT NOT NULL`，**无** `AUTO_INCREMENT` |
<!-- arch:microservices -->
| 写入 | `*-impl` 写路径在 `INSERT` 前赋值。分布式 ID 示例：注入 `{IdGenerator}`，`do.setId(idGenerator.nextId())` |
<!-- arch:monolith -->
| 写入 | `service/` 写路径在 `INSERT` 前赋值。分布式 ID 示例：注入 `{IdGenerator}`，`do.setId(idGenerator.nextId())` |
<!-- arch:end -->
| 生成器 | `{basePackage}.common.core.util.{IdGenerator}`（`{company-common}` → `common-core`）；版本与 `{company-common}` 根 POM 对齐 |
| 落点 | `{Entity}CommandService` / `{Entity}Facade`（编排层） |
| 多实例 | 雪花一类生成器默认 `workerId=1` 仅适合单机；多实例须在详设 §1.3 说明 `workerId` |
| 测试种子 | 验收 `INSERT` 可用固定小 ID（如 `1`、`101`）；单测可 mock `{IdGenerator}` |

### 数据库自增

| 项 | 约定 |
|----|------|
| DDL | `id BIGINT NOT NULL AUTO_INCREMENT` |
| 写入 | 应用不调用 `setId`，不引入 `{IdGenerator}` 填主键 |
<!-- arch:microservices -->
| 禁止 | 与应用侧生成器混用；BFF 仍不生成业务主键 |
<!-- arch:monolith -->
| 禁止 | 与应用侧生成器混用；Controller 仍不生成业务主键 |
<!-- arch:end -->

## 删除分支（按画像 §5.4 P-3 逐表确定）

### 软删

| 项 | 约定 |
|----|------|
| 列 | 按 P-3 确定删除列、标记类型及审计字段。使用本行主键作删除标记时，列类型和取值范围须覆盖主键 |
| 业务删除 | 在未删除条件下原子写入 P-3 指定的删除标记及审计字段。需要释放唯一值时验证同一业务键可反复创建和删除。禁止物理删除业务数据 |
| 业务查询 | 条件/列表 XML 默认加 `AND deleted = 0` |
| 主键查询 | `selectById` 若需排除已删行，详设 §6.2 写明（XML 封装或 Service 校验 `deleted`） |
| 状态迁移 | 条件 `UPDATE` 带 `AND deleted = 0` |
| 唯一索引 | 详设写明唯一值能否释放、索引组成与并发约束。历史记录保留时须验证重复删除不冲突 |
| 技术表 | 日志、幂等记录等可省略软删列，详设 §6.1 注明 |

### 状态作废

| 项 | 约定 |
|----|------|
| 列 | 业务表不建 `deleted`、`deleted_at`。作废语义用画像规定的状态列（如 `CANCELLED`） |
| 业务删除 | 按该状态列做条件 `UPDATE`；**禁止**把 `deleteById` 当作业务删除 |
| 业务查询 | 按有效状态过滤，**不**追加 `deleted = 0` |
| 状态迁移 | `WHERE id=? AND status=?`，不带 `deleted` 条件；`affected_rows=0` 抛业务异常 |
| DO | 不生成 `deleted` / `deletedAt` 字段 |

## 抽象示意

软删支：

```java
// 应用侧主键分支才在 INSERT 前赋值；自增分支不调用 setId
entity.setId(idGenerator.nextId());
{entity}Mapper.insert(entity);

// 条件查询 → XML（软删支：XML 内 AND deleted = 0）
List<{Entity}DO> list = {entity}Mapper.selectByOwnerAndStatus(ownerId, status);

// 软删 → XML
{entity}Mapper.softDeleteById(id);
```

```xml
<select id="selectByOwnerAndStatus" resultType="{basePackage}.infrastructure.dataobject.{Entity}DO">
  SELECT id, owner_id, status FROM {table_name}
  WHERE owner_id = #{ownerId} AND status = #{status} AND deleted = 0
</select>

<!-- 删除标记、有效条件和审计字段按 P-3 与本表 DDL 展开 -->
<update id="softDeleteById">
  UPDATE {table_name}
  SET {删除标记赋值与审计字段}
  WHERE id = #{id} AND {未删除条件}
</update>
```

状态作废支：

```xml
<select id="selectByOwnerAndStatus" resultType="{basePackage}.infrastructure.dataobject.{Entity}DO">
  SELECT id, owner_id, status FROM {table_name}
  WHERE owner_id = #{ownerId} AND status = #{status}
</select>

<update id="markCancelled">
  UPDATE {table_name}
  SET status = 'CANCELLED', updated_at = NOW()
  WHERE id = #{id} AND status = #{expectedStatus}
</update>
```

```java
// 禁止：未选中的分支、Wrapper 条件查询、业务路径物理删、跨归属表 JOIN
```

## 详设追溯

DD §6 写表/索引 + **可执行 DDL**（见 `skills/detail-design/references/schema-conventions.md` §1.2；列集合与画像 §5.4 P-3 同一分支）；§8 写持久化方法与写路径主键策略；`feature-coding` 按此实现。
