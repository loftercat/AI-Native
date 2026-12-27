#!/usr/bin/env bash
# 校验前端工作流资产完整性（模板版，自源项目 scripts/validate-skills.sh 改造）：
#   1. 每个 SKILL.md 有 YAML frontmatter（name + description）
#   2. 文中引用的相对路径 / 模板根路径均可解析（已接入项目暂缺领域词表时仅提醒）
#   3. 未闭合方括号坏链检测（[text(url) 形态，防批量替换丢 ] 回归）
#   4. 前端轻治理门禁：禁落盘 docs/reviews/、拦截旧迭代号 20xx-Sxx、检查 STORY-FE/DD-FE 状态与 handoff 契约漂移、汇总收尾进度
# 用法：bash scripts/validate-skills.sh [--quiet-tick]   （退出码非 0 = 存在错误）
#   --quiet-tick：仅折叠路径/tick 提示为计数；治理门禁 WARN（契约漂移、流程跳跃、正文旧迭代号等）始终逐条展示
# 扫描范围：skills/ rules/ architecture/ glossary/ docs/methodology/ 与前端工程根 docs/{requirements,design,reviews}/
# （docs/**/_golden 为样例目录、docs/training 为课件，正文链接已按样例约定豁免，不扫）
# 与源项目的差异：无 symlink 镜像检查、无 docs/skills 历史残留检查（模板无迁移历史）。
set -uo pipefail
cd "$(dirname "$0")/.."

FAIL=0
QUIET_TICK=0
[ "${1:-}" = "--quiet-tick" ] && QUIET_TICK=1
export QUIET_TICK

echo "== 1) frontmatter 检查 =="
for f in skills/*/SKILL.md; do
  if ! head -1 "$f" | grep -q '^---$'; then
    echo "  [FAIL] $f 缺 YAML frontmatter"; FAIL=1
  elif ! sed -n '2,10p' "$f" | grep -q '^name:'; then
    echo "  [FAIL] $f frontmatter 缺 name:"; FAIL=1
  fi
done
echo "  done"

echo "== 1b) 不写死具体 Agent 的工具名 =="
# 规则写「读文件」「发消息给子代理」「问用户」，不写某个 Agent 的工具名，换 Agent 不用改规则
TOOL_HITS=$(grep -rnE 'send_message|read_file|write_file|edit_file|AskQuestion|invoke_subagent|Prompt Cache|计划模式|`glob`|glob docs/' --include='*.md' . 2>/dev/null | grep -v '/_golden/' || true)
if [ -n "$TOOL_HITS" ]; then
  echo "$TOOL_HITS" | sed 's/^/  [FAIL] 写死了工具名：/' | cut -c1-200; FAIL=1
fi
echo "  done"

echo "== 2) 引用路径解析检查 =="
# Windows 下 python3 常为 Store stub，优先找真实解释器
PY=python3
python3 -c pass 2>/dev/null || PY=python
$PY - <<'PYEOF'
import pathlib, re, sys

ROOT = pathlib.Path(".").resolve()
SCAN_ROOTS = [ROOT / d for d in
              ("skills", "rules", "architecture", "glossary", "docs/methodology")]
EXT = r"\.(md|mdc|ya?ml|csv|sql|py|java|sh|ts|xml|json|txt)$"
errors, tick_warnings, gate_warnings = [], [], []

link_re = re.compile(r"\]\(([^)\s]+?)(?:#[^)\s]*)?\)")
tick_re = re.compile(r"`([^`\s]+)`")
# [text(url)：方括号与括号之间缺 ]，多由批量替换事故产生
broken_re = re.compile(r"\[([^\]\[\n]+)\((?!http)[^)\s]*\)")

def candidates(text):
    for m in link_re.finditer(text):
        yield m.group(1), "link"
    for m in tick_re.finditer(text):
        yield m.group(1), "tick"

SKIP_TOKENS = {"N/A", "-", "—"}

def check_path(raw, src, kind):
    if raw in SKIP_TOKENS or raw.startswith(("http://", "https://", "mailto:", "/", "@")):
        return
    if re.fullmatch(r"\.[a-z0-9]+", raw):
        return  # 纯扩展名提及（.java / .py / .mdc），非路径
    # 注意：源版把 "..." 写进字符集导致 '.' 也在集合内，所有带扩展名链接被静默跳过；
    # 模板版只跳字面省略号与通配字符，路径中的点和 ../ 前缀正常校验。
    if "..." in raw or any(c in raw for c in "{}*<>()|="):
        return  # 模式占位符 / 代码片段 / 枚举，跳过
    if not re.search(EXT + "|/", raw):
        return  # 非路径标识符
    # 严格解析：相对链接只按文件自身目录解析；模板根相对写法（docs/、rules/…）按模板根解析。
    # 含 ../ 的链接不允许回退到 ROOT 解析——否则越界到线外/根的断链会被误判可达。
    bases = [src.parent] + ([] if raw.startswith("../") else [ROOT])
    has_sep = "/" in raw
    is_dir_ref = raw.endswith("/")
    if not has_sep or is_dir_ref:
        # 裸文件名 / 目录引用：可能是描述性提及，宽松解析，找不到仅告警
        bases += [ROOT / "rules", ROOT / "reference", ROOT / "architecture",
                  ROOT / "docs/agile", ROOT / "docs/methodology"] \
                 + list((ROOT / "skills").glob("*/templates")) \
                 + list((ROOT / "skills").glob("*/references"))
    for base in bases:
        cand = (base / raw)
        try:
            if cand.exists():
                return
        except OSError:
            continue
    hard = bool(re.search(EXT, raw)) and kind == "link"
    # 已接入项目允许暂缺领域词表。模板仓仍校验词表文件及所有引用。
    if (hard and (ROOT.parent.parent / ".ai-native/onboard.json").is_file()
            and any((base / raw).resolve() == ROOT / "glossary/domain-glossary.md" for base in bases)):
        hard = False
    # 其余 markdown 链接 ](path) 是显式引用，缺失即 FAIL；
    # 反引号 tick 多为「描述性提及项目文件」（pom.xml、schema.sql 等运行时产物），
    # 模板中不存在属正常，降为 WARN 提示人工确认。
    msg = f"  [{'FAIL' if hard else 'WARN'}] {src.relative_to(ROOT)} -> {raw} ({kind})"
    (errors if hard else tick_warnings).append(msg)

for scan_root in SCAN_ROOTS:
    if not scan_root.exists():
        continue
    for src in scan_root.rglob("*"):
        if src.suffix not in (".md", ".csv", ".yaml"):
            continue
        text = src.read_text(encoding="utf-8", errors="replace")
        for m in broken_re.finditer(text):
            errors.append(f"  [FAIL] {src.relative_to(ROOT)} 未闭合方括号坏链: {m.group(0)[:80]}")
        for raw, kind in candidates(text):
            check_path(raw, src, kind)

# 禁止在前端线根或前端工程根 docs/reviews/ 落盘审查报告（审查全部在对话/消息内闭环）
def _fe_project_root():
    cand = (ROOT.parent.parent).resolve()
    try:
        import subprocess
        out = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--show-toplevel"],
                             capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=5)
        if out.returncode == 0 and out.stdout.strip():
            top = pathlib.Path(out.stdout.strip()).resolve()
            try:
                cand.relative_to(top)
                return cand
            except ValueError:
                return None
    except Exception:
        pass
    # 无 git 仓库时：仅当嵌在 AI-Native/frontend 且上层具备项目根特征文件时才视作项目根，防止越界扫父工作区
    if ROOT.parent.name == "AI-Native" and any(
        (cand / m).exists() for m in ("AGENTS.md", "package.json", "app.json", "project.config.json")
    ):
        return cand
    return None

_fe_proj = _fe_project_root()
if (
    _fe_proj is None
    and ROOT.parent.name == "AI-Native"
    and (ROOT.parent.parent / "AGENTS.md").exists()
    and (ROOT.parent.parent / "docs").is_dir()
):
    gate_warnings.append(
        "  [WARN] 项目根 docs 存在但被跳过——AI-Native/ 可能自带 .git（或位于仓库外）；请移除 AI-Native/.git 后重跑，否则前端门禁只看线根"
    )

for rev_base in [ROOT / "docs" / "reviews"] + ([_fe_proj / "docs" / "reviews"] if _fe_proj else []):
    if rev_base.is_dir():
        for f in sorted(rev_base.rglob("*")):
            if f.is_file() and f.name != ".gitkeep" and "_golden" not in f.parts:
                errors.append(f"  [FAIL] {f} 禁止落盘审查报告（审查已在对话/消息内闭环，请删除 docs/reviews/ 下的文件）")

# ── 3) 前端工件状态、旧迭代号与契约版本漂移轻门禁 ─────────────────────
def clean_md(val):
    return val.replace("`", "").replace("**", "").strip()

LEGACY_ID_RE = re.compile(r"\b20\d\d-S\d\d\b")
FE_STORY_PREFIX_RE = re.compile(r"^(STORY-FE-(?:E\d{2}-)?\d{3})(?:-|$)")
PLACEHOLDER_VERS = {"", "TBD", "N/A", "NONE", "无", "不适用", "-", "—"}

def extract_meta_block(txt):
    """仅提取表头区（首个 ## 之前）+ 紧随其后的 `## 元信息` / `## 1. 元信息` 节，避免误匹配正文状态机表格。"""
    parts = re.split(r"\n(?=##\s)", txt, maxsplit=2)
    block = parts[0]
    if len(parts) > 1 and re.match(r"^##\s*(?:1\.\s*)?元信息\b", parts[1].strip()):
        block = block + "\n" + parts[1]
    return block

def read_handoff_versions():
    """解析 docs/handoff/VERSION 为 ({service: ver}, default_ver)，支持多服务、@ tag 前缀与注释行。"""
    cands = [ROOT / "docs" / "handoff" / "VERSION"]
    if _fe_proj is not None:
        cands.append(_fe_proj / "docs" / "handoff" / "VERSION")
    for p in cands:
        if not p.is_file():
            continue
        by_svc = {}
        default_ver = None
        for raw_ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            ln = raw_ln.strip()
            if not ln or ln.startswith(("#", ">", "<!--")):
                continue
            if "{" in ln or "TBD" in ln.upper():
                continue
            m = re.match(r"^([^\s@#]+)\s*@\s*(?:tag\s+)?([^\s（(]+)", ln, re.I)
            if m:
                svc, ver = clean_md(m.group(1)), clean_md(m.group(2))
                if ver and "TBD" not in ver.upper() and "{" not in ver:
                    by_svc[svc] = ver
                    if default_ver is None:
                        default_ver = ver
            elif default_ver is None:
                m_plain = re.match(r"^(?:tag\s+)?([A-Za-z0-9][A-Za-z0-9._/-]{2,})(?:$|\s|[（(])", ln, re.I)
                if m_plain:
                    ver = clean_md(m_plain.group(1))
                    if ver and "TBD" not in ver.upper() and "{" not in ver:
                        default_ver = ver
        if by_svc or default_ver:
            return by_svc, (default_ver if len(by_svc) <= 1 else None)
    return {}, None

def strip_paren_note(val):
    return re.split(r"[（(]", val, maxsplit=1)[0].strip()

def version_matches(expected_ver, card_ver):
    primary = strip_paren_note(card_ver)
    return bool(re.search(rf"(?<![A-Za-z0-9._/-]){re.escape(expected_ver)}(?![A-Za-z0-9._/-])", primary))

def resolve_expected_ver(txt, by_svc, default_ver):
    m_api = re.search(r"docs/handoff/openapi/([^/\s`'\"]+)\.ya?ml", txt)
    if m_api and m_api.group(1) in by_svc:
        return by_svc[m_api.group(1)]
    if default_ver:
        return default_ver
    if len(by_svc) == 1:
        return next(iter(by_svc.values()))
    return None

def is_skipped_ver(card_ver):
    up = strip_paren_note(card_ver).upper()
    return (not up) or (up in PLACEHOLDER_VERS) or ("TBD" in up) or ("N/A" in up) or ("{" in card_ver)

handoff_by_svc, handoff_default_ver = read_handoff_versions()
fe_doc_roots = []
for cand in ([_fe_proj / "docs"] if _fe_proj else []) + [ROOT / "docs"]:
    try:
        rc = cand.resolve()
    except OSError:
        continue
    if rc.is_dir() and rc not in fe_doc_roots:
        fe_doc_roots.append(rc)

fe_stories = {}       # stem_prefix -> [(path, status, epic_id)]
epic_progress = {}    # E{nn} -> [total, done]

# 第一轮：全根扫描 requirements/ 建立完整 STORY-FE 索引
for droot in fe_doc_roots:
    req_dir = droot / "requirements"
    if not req_dir.is_dir():
        continue
    for p in sorted(req_dir.rglob("STORY-FE-*.md")):
        if "_golden" in p.parts:
            continue
        rel_parts = p.relative_to(droot).parts
        if any(LEGACY_ID_RE.search(pt) for pt in rel_parts):
            errors.append(f"  [FAIL] {p} 路径/文件名仍含旧迭代号（应改用后端 handoff Epic 编号 E{{nn}}）")
        txt = p.read_text(encoding="utf-8", errors="replace")
        meta = extract_meta_block(txt)
        ms = re.search(r"^\|\s*状态\s*\|\s*([^|]+)\|\s*$", meta, re.M)
        status = clean_md(ms.group(1)) if ms else ""
        me = re.search(r"^\|\s*Epic\s*\|\s*([^|]+)\|\s*$", meta, re.M)
        raw_epic = clean_md(me.group(1)) if me else ""
        m_eid = re.search(r"\b(E\d{2,})\b", raw_epic) or re.search(r"^(E\d{2,})$", p.parent.name) or re.search(r"-(E\d{2,})-", p.stem)
        epic_id = m_eid.group(1) if m_eid else ""
        if epic_id:
            stat = epic_progress.setdefault(epic_id, [0, 0])
            stat[0] += 1
            if status.startswith("已完成"):
                stat[1] += 1
        mpre = FE_STORY_PREFIX_RE.match(p.stem)
        fe_stories.setdefault(mpre.group(1) if mpre else p.stem, []).append((p, status, epic_id))
        hit = LEGACY_ID_RE.search(txt)
        if hit:
            gate_warnings.append(f"  [WARN] {p.name} 正文仍含旧迭代号 {hit.group(0)}（已改用 Epic 编号）")
        expected_ver = resolve_expected_ver(txt, handoff_by_svc, handoff_default_ver)
        if expected_ver and not status.startswith("已完成"):
            mv = re.search(r"^\|\s*契约版本\s*\|\s*([^|]+)\|\s*$", txt, re.M)
            if mv:
                card_ver = clean_md(mv.group(1))
                if not is_skipped_ver(card_ver) and not version_matches(expected_ver, card_ver):
                    gate_warnings.append(f"  [WARN] {p.name} 契约版本({card_ver}) 落后于当前 handoff({expected_ver})，请核对是否需同步")

# 第二轮：全根扫描 design/ 校验 DD-FE 流程跳跃与契约版本漂移
for droot in fe_doc_roots:
    des_dir = droot / "design"
    if not des_dir.is_dir():
        continue
    for p in sorted(des_dir.rglob("DD-FE-*.md")):
        if "_golden" in p.parts:
            continue
        rel_parts = p.relative_to(droot).parts
        if any(LEGACY_ID_RE.search(pt) for pt in rel_parts):
            errors.append(f"  [FAIL] {p} 路径/文件名仍含旧迭代号（应改用后端 handoff Epic 编号 E{{nn}}）")
        txt = p.read_text(encoding="utf-8", errors="replace")
        meta = extract_meta_block(txt)
        ms = re.search(r"^\|\s*状态\s*\|\s*([^|]+)\|\s*$", meta, re.M)
        dd_status = clean_md(ms.group(1)) if ms else ""
        story_stem = p.stem.replace("DD-FE-", "STORY-FE-", 1)
        mpre = FE_STORY_PREFIX_RE.match(story_stem)
        cands = fe_stories.get(mpre.group(1) if mpre else story_stem, [])
        if len(cands) > 1:
            same_epic = [c for c in cands if c[2] == p.parent.name or c[0].parent.name == p.parent.name]
            if same_epic:
                cands = same_epic
        if len(cands) == 1 and not cands[0][1].startswith(("已确认", "已完成")):
            gate_warnings.append(f"  [WARN] {p.name} 已存在前端详设，但 {cands[0][0].name} 状态既非已确认也非已完成（流程跳跃提示）")
        hit = LEGACY_ID_RE.search(txt)
        if hit:
            gate_warnings.append(f"  [WARN] {p.name} 正文仍含旧迭代号 {hit.group(0)}（已改用 Epic 编号）")
        expected_ver = resolve_expected_ver(txt, handoff_by_svc, handoff_default_ver)
        if expected_ver and not dd_status.startswith("已完成"):
            story_done = (len(cands) == 1 and cands[0][1].startswith("已完成"))
            if not story_done:
                mv = re.search(r"^\|\s*契约版本\s*\|\s*([^|]+)\|\s*$", txt, re.M)
                if not mv:
                    mv = re.search(r"^\|\s*契约\s*\|\s*([^|]*@[^|]+)\|\s*$", txt, re.M)
                if mv:
                    raw_val = clean_md(mv.group(1))
                    if "@" in raw_val:
                        raw_val = raw_val.split("@", 1)[1].strip()
                    if not is_skipped_ver(raw_val) and not version_matches(expected_ver, raw_val):
                        gate_warnings.append(f"  [WARN] {p.name} 契约版本({raw_val}) 落后于当前 handoff({expected_ver})，请核对是否需同步")

fe_summary_lines = []
for eid in sorted(epic_progress):
    tot, done = epic_progress[eid]
    if tot > 0 and done == tot:
        fe_summary_lines.append(f"  [INFO] 前端 {eid} 全部 {done}/{tot} 张 STORY-FE 已完成，提交前按 AI-Native/frontend/rules/execution-cadence.md 核验收尾结果")
    elif tot > 0:
        fe_summary_lines.append(f"  [INFO] 前端 {eid} 进度：{done}/{tot} 张 STORY-FE 已完成")

import os
if errors:
    print("\n".join(errors))
    for gw in gate_warnings:
        print(gw)
    if tick_warnings:
        if os.environ.get("QUIET_TICK") == "1":
            print(f"  [WARN] 另有 {len(tick_warnings)} 条路径/tick 提示（quiet 模式未逐条列出；修复 FAIL 后重跑查看）")
        else:
            print("\n".join(tick_warnings))
    sys.exit(1)
for gw in gate_warnings:
    print(gw)
if tick_warnings and os.environ.get("QUIET_TICK") == "1":
    print(f"  [WARN] 路径/tick 提示共 {len(tick_warnings)} 条（--quiet-tick 模式：仅计数；去掉参数查看逐条明细）")
else:
    for w in tick_warnings:
        print(w)
for sl in fe_summary_lines:
    print(sl)
total_warns = len(gate_warnings) + len(tick_warnings)
print("  all hard links resolved + reviews/fe-story gate checked"
      + (f"（{total_warns} 个提示）" if total_warns else ""))
PYEOF
if [ $? -ne 0 ]; then FAIL=1; fi

echo
if [ $FAIL -ne 0 ]; then echo "RESULT: FAILED"; exit 1; else echo "RESULT: PASSED"; fi
