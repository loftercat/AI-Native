#!/bin/bash
# bugfix Hook 1: 公共代码保护（preToolUse，写操作前触发）
# 命中「公共代码」路径 → permission: ask 强制人确认（bugfix BR-05）
# fail open: jq、python、python3 都缺失时不阻断
#
# ── 保护路径（默认零配置）──────────────────────────────────
# 内置通用 glob 已覆盖「横切公共库 *-common」与「各微服务对外契约 *-api」，接入时无需修改本文件。
# 项目另有需要保护的路径（如公司级公共包）时，在**项目根**新建 `.ai-native/protected-paths`，
# 每行一个 glob（`#` 开头为注释）；该文件属于项目，模板升级不会覆盖。
PROTECTED=(
  "*-common/src/main/*"
  "*-api/src/main/*"
)
_root=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
if [[ -f "$_root/.ai-native/protected-paths" ]]; then
  while IFS= read -r _line || [[ -n "$_line" ]]; do
    _line="${_line%$'\r'}"
    [[ -z "$_line" || "$_line" == \#* ]] && continue
    PROTECTED+=("$_line")
  done < "$_root/.ai-native/protected-paths"
fi
# ─────────────────────────────────────────────────────────

if command -v python >/dev/null 2>&1; then
  PY=python
elif command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  PY=
fi
command -v jq >/dev/null 2>&1 || [[ -n "$PY" ]] || { echo '{"permission":"allow"}'; exit 0; }

input=$(cat)
if command -v jq >/dev/null 2>&1; then
  path=$(printf '%s' "$input" | jq -r '.tool_input.path // empty')
else
  path=$(printf '%s' "$input" | "$PY" -c "import json,sys; d=json.load(sys.stdin); ti=d.get('tool_input') or {}; print(ti.get('path') or '')")
fi

# 无路径字段 → 放行
[[ -z "$path" ]] && { echo '{"permission":"allow"}'; exit 0; }

# 白名单放行：测试、文档、工作流资产目录
case "$path" in
  *src/test/*|*docs/*|.cursor/*|.claude/*|.agents/*|rules/*|skills/*)
    echo '{"permission":"allow"}'
    exit 0
    ;;
esac

# 命中公共代码
for pattern in "${PROTECTED[@]}"; do
  case "$path" in
    $pattern)
      cat <<EOF
{
  "permission": "ask",
  "user_message": "公共代码改动需确认（BR-05）。请确认后再放行。",
  "agent_message": "Hook 拦截：目标文件属于公共代码（${pattern}）。按 bugfix-conventions Rule + SKILL.md BR-05，须停下来问人确认，不擅自改。"
}
EOF
      exit 0
      ;;
  esac
done

# 默认放行
echo '{"permission":"allow"}'
exit 0
