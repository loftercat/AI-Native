# Hooks：机制化强制（不依赖 AI 自觉）

源项目验证过的三个 bugfix 配套 Hook。**理念**：质量约束写在 Rule/Skill 里靠 AI 自觉遵守，Hook 在工具层强制——「公共代码写入必须人确认」「diff 超限提示」「漏跑测试提醒」。全部 fail-open（依赖缺失时放行，不阻断开发）。`bugfix-protect-common.sh` 与 `bugfix-test-reminder.sh` 优先用 `jq` 解析输入，没有 `jq` 时用 `python` 或 `python3`；都没有才放行。

| Hook | 触发时机 | 作用 | 强度 |
|------|----------|------|------|
| `bugfix-protect-common.sh` | preToolUse（Write/Edit 前） | 公共代码路径写入 → `permission: ask` 强制人确认（BR-05） | 阻断待确认 |
| `bugfix-diff-size.sh` | afterFileEdit | `.java` 累计改动 >30 行 → 提示最小修改原则（BR-03） | 提示 |
| `bugfix-test-reminder.sh` | stop（会话结束） | 改动模块未跑对应 `mvn test` → 提示补跑（BR-06） | 提示 |

## 接入

<!-- arch:microservices -->
1. **保护路径默认零配置**：`bugfix-protect-common.sh` 内置通用 glob（`*-common/src/main/*`、`*-api/src/main/*`），接入时不用改脚本。项目另有要保护的路径（如公司级公共包）时，在项目根新建 `.ai-native/protected-paths`，每行一个 glob；该文件属于项目，模板升级不覆盖。启用 Hook 后用一个公共库或 `*-api` 路径试触一次确认被拦。
<!-- arch:monolith -->
1. **保护路径默认零配置**：`bugfix-protect-common.sh` 内置通用 glob（`*-common/src/main/*`、`*-api/src/main/*`），单体工程通常匹配不到，需要保护共享模块或各模块 `api/` 时，在项目根新建 `.ai-native/protected-paths`，每行一个 glob（如 `*/src/main/java/**/api/*`）；该文件属于项目，模板升级不覆盖。启用 Hook 后用一个共享模块路径试触一次，确认拦截生效。
<!-- arch:end -->
2. **注册到 agent**：这些脚本遵循 Cursor hooks 的 JSON 协议（stdin 收 JSON、stdout 回 JSON）。Cursor 在 `.cursor/hooks.json` 注册；其他 Agent（Claude Code、ZCode 等）用各自等价机制挂载同一脚本，协议字段（`permission` / `additional_context` / `followup_message`）按目标平台语义适配。
<!-- arch:microservices -->
3. `bugfix-test-reminder.sh` 默认解析单仓库多服务的 Maven 模块路径（`mvn -pl <service-module> test`）；一服务一独立仓库（画像 §5.4 P-1）改为仓库根 `mvn test`，Gradle 项目改 `gradle :module:test` 的解析逻辑。
<!-- arch:monolith -->
3. `bugfix-test-reminder.sh` 默认解析多模块工程的 Maven 模块路径（`mvn -pl <模块> test`）；单模块工程改为仓库根 `mvn test`，Gradle 项目改 `gradle :module:test` 的解析逻辑。
<!-- arch:end -->

> Hook 不是质量保障的唯一层：它们只覆盖 bugfix 流程的三个高发违规点；工件层校验见 `scripts/validate-skills.sh`，流程约束见 `skills/bugfix/SKILL.md`。
