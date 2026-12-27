#!/usr/bin/env python3
"""工作流机械检查：把审查里「逐条对编号」这类活交给脚本（纯标准库，Python 3.9+）。

    python AI-Native/backend/scripts/workflow_checks.py all                 # 跑下面能跑的全部检查
    python AI-Native/backend/scripts/workflow_checks.py links               # 项目 docs/ 下的相对链接是否都能打开
    python AI-Native/backend/scripts/workflow_checks.py topology [--epic E01]   # 需求卡阻塞依赖：存在、序号更小、无环
    python AI-Native/backend/scripts/workflow_checks.py topology --workspace <父目录> --target STORY-E01-002
    python AI-Native/backend/scripts/workflow_checks.py coverage --epic E01     # 每张需求卡的 AC 是否都出现在它的测试规格里（增量卡读卡内「测试用例」一节）
    python AI-Native/backend/scripts/workflow_checks.py coverage --source PRD.md --target JSD.md   # 上游编号是否都被下游引用
    python AI-Native/backend/scripts/workflow_checks.py handoff [--handoff DIR] # 前端 handoff 快照是否与源契约一致
    python AI-Native/backend/scripts/workflow_checks.py covered --epic E01 [--out FILE]   # 汇总已完成的卡里已被自动化测试覆盖的用例（含 INV 行、增量卡和跨卡测试清单）
    python AI-Native/backend/scripts/workflow_checks.py writebacks [--target STORY-E01-008 | --source STORY-E01-002] [--epic E01]  # 关口用：回写候选未关的报失败（目标卡没展开 / 草稿未开工、来源详设还在审查的延后只提示；--target 不延后目标）
    python AI-Native/backend/scripts/workflow_checks.py stale [--epic E01]     # 需求卡引用的 ADR 那一行在卡之后改过（已完成的卡不查）
    python AI-Native/backend/scripts/workflow_checks.py inv [--epic E01]       # 详设 §1.4 每条不变量在测试规格 §2 表里有一行失败用例
    python AI-Native/backend/scripts/workflow_checks.py ledger [--epic E01]    # Epic 收尾前：运行台账的排队待修为空、要你定的都有答复
    python AI-Native/backend/scripts/workflow_checks.py tbd                     # 列出画像和规范里还是 [TBD] 的行（卡收尾时看代码是否已定下）
    python AI-Native/backend/scripts/workflow_checks.py facts                   # 基座事实表：一行里混着几种验证方式的提示拆行
    python AI-Native/backend/scripts/workflow_checks.py changes --old PRD旧版.md --new PRD新版.md  # 需求变更入口：按标题列出 PRD 改了什么

通用参数：--root 项目根（默认按本脚本位置推算：AI-Native/backend/scripts 往上三级）。
输出每项一行：[PASS] / [FAIL] / [WARN] / [SKIP]。SKIP 表示没找到检查对象，**不算检查过**；WARN 是提示，不影响退出码；有 FAIL 时退出码为 1。
all 对已过关口的未关回写报失败（含发往已有详设或已完成卡的条目），未到期的只提示。运行台账只输出一行计数。
详设开工前跑 writebacks --target。卡收尾构建前逐卡分开跑 writebacks --source 和 writebacks --target。Epic 收尾跑 writebacks --epic 和 ledger --epic。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import re
import subprocess
import sys
from urllib.parse import unquote

STORY_RE = re.compile(r"STORY-(E\d{2,})-(\d{3})")
STORY_FILE_RE = re.compile(r"^STORY-(E\d{2,})-(\d{3})-.+\.md$")
MISPLACED_MEMBER = "外仓卡请单列跨仓依赖"
DEFAULT_IDS = r"\b(?:BR|EX|SC|FR|NFR|AC|US|UC)(?:-[A-Z]{0,3}\d+(?:\.\d+)*)+\b"   # BR-01、SC-J1-2、UC-3.1
REV_RE = re.compile(r"(修订|变更|修改|版本)(记录|历史)|文档历史|change ?log|revision history", re.I)
LINK_RE = re.compile(r"\]\(([^)\s]+?)(?:\s+\"[^\"]*\")?\)")


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str]] = []

    def add(self, level: str, name: str, detail: str = "") -> None:
        self.rows.append((level, name, detail))
        print(f"[{level}] {name}" + (f"：{detail}" if detail else ""))

    @property
    def failed(self) -> bool:
        return any(r[0] == "FAIL" for r in self.rows)

    def summary(self) -> None:
        n = {k: sum(1 for r in self.rows if r[0] == k) for k in ("PASS", "FAIL", "SKIP", "WARN")}
        print(f"\n检查 {n['PASS'] + n['FAIL'] + n['WARN']} 项：通过 {n['PASS']}，失败 {n['FAIL']}，提示 {n['WARN']}；跳过 {n['SKIP']} 项（没找到检查对象，不算检查过）")


def read(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")


def default_root() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parents[3]


def md_rows(text: str) -> list[list[str]]:
    rows = []
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("|") and s.endswith("|") and not re.match(r"^\|[\s:|-]+\|$", s):
            cells = re.split(r"(?<!\\)\|", s.strip("|"))          # 单元格里转义的 \| 不是列分隔
            rows.append([c.strip().replace("\\|", "|") for c in cells])
    return rows


def section(text: str, title_re: str) -> str:
    """截取标题匹配 title_re 的二级节（到下一个二级标题为止）。"""
    m = re.search(rf"^##\s+{title_re}.*$", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    n = re.search(r"^##\s", rest, re.M)
    return rest[: n.start()] if n else rest


# ── links ─────────────────────────────────────────────
def check_links(root: pathlib.Path, rep: Report) -> None:
    docs = root / "docs"
    files = [p for p in sorted(docs.rglob("*.md")) if "_golden" not in p.parts] if docs.is_dir() else []
    if not files:
        rep.add("SKIP", "项目内相对链接", f"{docs} 下没有 Markdown 文件")
        return
    broken = []
    for f in files:
        text = re.sub(r"```.*?```", "", read(f), flags=re.S)
        for m in LINK_RE.finditer(text):
            target = m.group(1).split("#", 1)[0]
            if not target or re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith(("/", "{", "<")):
                continue
            if "{" in target:                      # 模板占位符
                continue
            if not (f.parent / target).exists():
                broken.append(f"{f.relative_to(root)} → {target}")
    if broken:
        rep.add("FAIL", f"项目内相对链接（{len(files)} 个文件）", f"{len(broken)} 处打不开：\n  " + "\n  ".join(broken[:30]))
    else:
        rep.add("PASS", f"项目内相对链接（{len(files)} 个文件）")


# ── stories ───────────────────────────────────────────
def load_stories(root: pathlib.Path, epic: str | None) -> dict[str, pathlib.Path]:
    req = root / "docs" / "requirements"
    out: dict[str, pathlib.Path] = {}
    if not req.is_dir():
        return out
    for p in sorted(req.glob("E*/STORY-*.md")):
        m = STORY_FILE_RE.match(p.name)
        if m and (epic is None or m.group(1) == epic):
            out[f"STORY-{m.group(1)}-{m.group(2)}"] = p
    return out


def dependency_rows(text: str) -> list[list[str]]:
    rows = []
    for line in section(text, r"\d*\.?\s*依赖与追溯").splitlines():
        # Markdown 允许省略首尾竖线，字段缺值时也要保留该行。
        cells = re.split(r"(?<!\\)\|", line.strip().removeprefix("|").removesuffix("|"))
        if "|" in line and ("阻塞依赖" in cells[0] or "跨仓" in cells[0]):
            rows.append([c.strip() for c in cells])
    return rows


def misplaced_member(cell: str, story: pathlib.Path | None = None) -> bool:
    if story:
        for link in re.findall(r"\]\(([^)]+)\)", cell):
            target = unquote(link.partition("#")[0].strip("<>")).replace("\\", "/")
            if not target:
                continue
            if target.startswith("/") or ":" in target:
                return True
            # 同号卡的链接也必须在当前项目的 docs/requirements 下。
            if not (story.parent / target).resolve().is_relative_to(story.parents[1].resolve()):
                return True
    label = re.sub(r"\]\([^)]+\)", "]", cell).replace("\x60", "")
    label = re.sub(r"(\bSTORY-E\d{2,}-\d{3}[\w.-]*\]?)\s*/\s*(?=\[?STORY-)", r"\1、", label)
    return bool(re.search(r"[/\\#@:：]\s*\[?STORY-|跨仓", label))


def blocking_cells(text: str) -> list[str]:
    return [cell for row in dependency_rows(text) if "阻塞依赖" in row[0] and "跨仓" not in row[0]
            for cell in (row[1:] or [""])]


def local_blockers(text: str, story: pathlib.Path | None = None) -> tuple[list[str], str]:
    cells = blocking_cells(text)
    if any(misplaced_member(c, story) for c in cells):
        return [], MISPLACED_MEMBER
    deps = list(dict.fromkeys(m.group() for cell in cells for m in STORY_RE.finditer(cell)))
    # 一个已完成的卡号不能掩盖同一格里尚未确定的其他依赖。
    for c in cells:
        if re.search(r"待定|待确认|待补|\bTBD\b|STORY-(?!E\d{2,}-\d{3}(?!\d))", c, re.I):
            return deps, "核对阻塞依赖"
        if not STORY_RE.search(c) and c.strip("*\x60 ") not in ("无", "—", "-", "N/A"):
            return deps, "核对阻塞依赖"
    return deps, "" if cells else "核对阻塞依赖"


def blocking_deps(text: str) -> list[str]:
    return local_blockers(text)[0]


def external_refs(text: str) -> list[str]:
    """每条跨仓依赖独占一行。格式错误也保留，不能按本仓卡或无依赖处理。"""
    return [row[1].strip("\x60").strip() if len(row) == 2 else ""
            for row in dependency_rows(text) if "跨仓" in row[0] and "依赖" in row[0]]


def split_ref(ref: str) -> tuple[str, str]:
    key, _, sid = ref.partition("#")
    if (not STORY_RE.fullmatch(sid) or any(c in key for c in "\\:|")
            or any(not part or part in (".", "..") for part in key.split("/"))):
        raise ValueError(f"跨仓依赖应为 工作区相对目录#STORY-E01-001，每行一个：{ref!r}")
    return key, sid


def local_order_error(sid: str, dep: str) -> str:
    e, n = STORY_RE.fullmatch(sid).groups()
    de, dn = STORY_RE.fullmatch(dep).groups()
    if sid == dep:
        return f"{sid} 把自己写成了阻塞依赖"
    if de == e and int(dn) >= int(n):
        return f"{sid} 的阻塞依赖 {dep} 序号不小于本卡（上游序号必须更小）"
    if int(de[1:]) > int(e[1:]):
        return f"{sid} 依赖了更晚的 Epic 的 {dep}"
    return ""


def dependency_chain(root: pathlib.Path, workspace: pathlib.Path, targets: list[str]) -> tuple[dict[str, str], set[str]]:
    """按 (项目根, 卡号) 递归读取实际依赖，不导入其他项目的脚本。"""
    if root == workspace or workspace not in root.parents:
        raise ValueError("本项目必须在指定工作区内")
    states: dict[str, str] = {}
    stack: list[str] = []
    checked = set()
    upstream_keys = set()

    def visit(project: pathlib.Path, sid: str) -> None:
        key = f"{project.relative_to(workspace).as_posix()}#{sid}"
        if stack:
            upstream_keys.add(key)
        if key in stack:
            raise ValueError("依赖成环：" + " → ".join(stack[stack.index(key):] + [key]))
        if key in states:
            return
        if project not in checked:
            record = project / ".ai-native/onboard.json"
            if (record.resolve() != record or not record.is_file()
                    or not (project / "AGENTS.md").is_file()
                    or not (project / "AI-Native/backend/architecture/system-landscape.md").is_file()):
                raise ValueError(f"{key} 项目未接入或路径经过链接")
            data = json.loads(read(record))
            if (not isinstance(data, dict) or not isinstance(data.get("lines"), list)
                    or "backend" not in data["lines"] or not data.get("confirmed")
                    or data.get("pending") or data.get("standard_errors")):
                raise ValueError(f"{key} 后端接入状态待核实")
            checked.add(project)
        folder = project / "docs/requirements" / sid.split("-")[1]
        if folder.resolve() != folder:
            raise ValueError(f"{key} 需求目录经过链接")
        hits = list(folder.glob(f"{sid}-*.md"))
        if len(hits) != 1 or hits[0].resolve() != hits[0] or not hits[0].is_file():
            raise ValueError(f"{key} 需求卡缺失、重名或经过链接")
        path = hits[0]
        text = read(path)
        stack.append(key)
        deps, issue = local_blockers(text, path)
        if issue:
            raise ValueError(f"{key} {issue}")
        for dep in deps:
            problem = local_order_error(sid, dep)
            if problem:
                raise ValueError(f"{key} {problem}")
            visit(project, dep)
        for ref in external_refs(text):
            member, upstream = split_ref(ref)
            other = workspace / member
            if other == project:
                raise ValueError(f"{key} 本仓卡请写入阻塞依赖 Story")
            visit(other, upstream)
        stack.pop()
        states[key] = header_state(path)

    for target in targets:
        if not STORY_RE.fullmatch(target):
            raise ValueError(f"目标卡号无效：{target}")
        visit(root, target)
    return states, upstream_keys


def check_topology(root: pathlib.Path, epic: str | None, rep: Report,
                   workspace: pathlib.Path | None = None, targets: list[str] | None = None) -> None:
    if targets:
        if not workspace:
            rep.add("FAIL", "定点依赖检查", "--target 需要 --workspace")
            return
        check_chain(root, workspace, targets, rep)
        return
    stories = load_stories(root, epic)
    name = f"需求卡依赖拓扑（{epic or '全部 Epic'}）"
    if not stories:
        rep.add("SKIP", name, "docs/requirements/E*/ 下没有 STORY-*.md")
        return
    every = load_stories(root, None)
    graph: dict[str, list[str]] = {}
    problems = []
    external = []
    for sid, p in stories.items():
        text = read(p)
        deps, issue = local_blockers(text, p)
        if issue == MISPLACED_MEMBER:
            problems.append(f"{sid} {issue}")
        for ref in external_refs(text):
            try:
                split_ref(ref)
                external.append(sid)
            except ValueError as exc:
                problems.append(f"{sid} {exc}")
        graph[sid] = deps
        for d in deps:
            if d not in every:
                problems.append(f"{sid} 的阻塞依赖 {d} 不存在")
            elif error := local_order_error(sid, d):
                problems.append(error)
    # 环（只在本次检查范围内找）
    state: dict[str, int] = {}
    def dfs(u: str, path: list[str]) -> None:
        state[u] = 1
        for v in graph.get(u, []):
            if v not in graph:
                continue
            if state.get(v) == 1:
                cyc = path[path.index(v):] + [v] if v in path else [u, v]
                problems.append("依赖成环：" + " → ".join(cyc))
            elif v not in state:
                dfs(v, path + [v])
        state[u] = 2
    for s in graph:
        if s not in state:
            dfs(s, [s])
    if problems:
        rep.add("FAIL", f"{name}，{len(stories)} 张卡", "\n  " + "\n  ".join(problems))
    else:
        rep.add("PASS", f"{name}，{len(stories)} 张卡")
    if external:
        if workspace:
            check_chain(root, workspace, external, rep)
        else:
            rep.add("WARN", "跨仓依赖未核实", "开工前用 topology --workspace <父目录> 核对")


def check_chain(root: pathlib.Path, workspace: pathlib.Path, targets: list[str], rep: Report) -> None:
    try:
        states, upstream_keys = dependency_chain(root, workspace, targets)
    except (OSError, ValueError, RuntimeError) as exc:
        rep.add("FAIL", "跨仓依赖", str(exc))
        return
    rep.add("PASS", "依赖链存在且无环", "、".join(f"{k}（{v or '状态未知'}）" for k, v in states.items()))
    waiting = [k for k, v in states.items() if k in upstream_keys and not v.startswith("已完成")]
    if waiting:
        rep.add("WARN", "上游未完成或状态未知", "、".join(waiting))


# ── coverage ──────────────────────────────────────────
def ids_in(text: str, pattern: str) -> list[str]:
    seen: list[str] = []
    for m in re.finditer(pattern, text):
        if re.search(r"[A-Za-z]+[:：]$", text[max(0, m.start() - 12):m.start()]):   # 「PRD:SC-01」是引用别的文档的编号
            continue
        if m.group(0) not in seen:
            seen.append(m.group(0))
    return seen


RANGE_RE = re.compile(r"(?<![A-Za-z0-9])([A-Z][A-Za-z0-9]*(?:-[A-Z]+\d*)*-)(\d+)\s*[～~至]\s*(?:\1)?(\d+)(?!\d)")   # 不用 \b：中文紧贴编号时 \b 不成立


def expand_ranges(text: str) -> str:
    """「SC-J1-01～08」「SC-J1-01～SC-J1-08」这类范围写法展开成逐个编号，追加在文末供覆盖检查用。"""
    extra = []
    for m in RANGE_RE.finditer(text):
        pre, a, b = m.group(1), m.group(2), m.group(3)
        if int(b) >= int(a) and int(b) - int(a) <= 200:
            extra += [f"{pre}{n:0{len(a)}d}" for n in range(int(a), int(b) + 1)]
    return text + ("\n" + " ".join(extra) if extra else "")


def check_coverage_files(source: pathlib.Path, targets: list[pathlib.Path], pattern: str, rep: Report) -> None:
    name = f"编号覆盖 {source.name} → {', '.join(t.name for t in targets)}"
    missing_files = [str(p) for p in [source, *targets] if not p.is_file()]
    if missing_files:
        rep.add("SKIP", name, "文件不存在：" + ", ".join(missing_files))
        return
    ids = ids_in(without_revision(read(source)), pattern)   # 只在修订记录里出现的编号不算
    if not ids:
        rep.add("SKIP", name, f"源文件里没有匹配 {pattern} 的编号")
        return
    raw = "\n".join(read(t) for t in targets)
    joined = expand_ranges(raw)
    # 下游表格首列也出现同形编号：可能是下游自己的编号（假覆盖），也可能是追溯表，脚本分不清，只提示
    own = set()
    for line in raw.split("\n"):
        t = line.strip()
        if t.startswith("|"):
            own.update(re.findall(pattern, t.strip("|").split("|")[0]))
    cited = lambda i: re.search(rf"(?<![\w-]){re.escape(i)}(?:\.\d+)*(?![\w]|[-.]\w)", joined)   # 引用子编号 BR-04.1 也算引用了 BR-04
    prefixed = lambda i: re.search(rf"[A-Za-z]+[:：]\s*{re.escape(i)}(?:\.\d+)*(?![\w]|[-.]\w)", joined)
    missing = [i for i in ids if not cited(i)]
    clash = [i for i in ids if i not in missing and i in own and not prefixed(i)]
    if missing:
        rep.add("FAIL", f"{name}（{len(ids)} 个编号）", "未被引用：" + ", ".join(missing))
    else:
        rep.add("PASS", f"{name}（{len(ids)} 个编号）")
    if clash:
        rep.add("WARN", f"{name}：同形编号", "下游表格首列也有这些编号、又没有带来源前缀的引用：" + ", ".join(clash)
                + "（是追溯表就忽略；是下游自己的编号，覆盖可能是假的，引用来源时写成「PRD:BR-01」）")


def ts_for(root: pathlib.Path, sid: str) -> pathlib.Path | None:
    e = STORY_RE.match(sid).group(1)
    hits = sorted((root / "docs" / "test-spec" / e).glob(f"TS-{sid}-*.md"))
    return hits[0] if hits else None


INCR_RE = re.compile(r"^\|\s*\**来源\**\s*\|\s*[*`]*变更[*`]*\s*[:：]", re.M)


def is_increment(text: str) -> bool:
    """增量卡：表头「来源」写「变更：…」（change-intake 小变更）。表头在第一个二级标题前；没有表头表时看全文第一张「来源」行，
    并要求卡里有「测试用例」一节（普通需求卡来源写 JSD，不会误判）。"""
    if INCR_RE.search(text.split("\n## ", 1)[0]):
        return True
    m = re.search(r"^\|\s*\**来源\**\s*\|.*$", text, re.M)
    return bool(m and INCR_RE.match(m.group(0)) and heading_block(text, r"测试用例") is not None)


CASE_ID_RE = re.compile(r"(AC|INV)-(\d+)")


def split_ids(cell: str) -> list[str]:
    """AC 列归一拆分：「AC-05、06」「AC-05/06」→ AC-05、AC-06；「AC-02/INV-03」「AC-01 / INV-01」→ AC-02、INV-03。
    省略前缀的数字沿用前一个编号的前缀和位数。"""
    out: list[str] = []
    prefix, width = "", 2
    for tok in re.findall(r"(?:AC|INV)-\d+|(?<![\w.-])\d{1,3}(?![\w.])", cell):
        m = CASE_ID_RE.fullmatch(tok)
        if m:
            prefix, width = m.group(1), len(m.group(2))
            i = tok
        elif prefix:
            i = f"{prefix}-{int(tok):0{width}d}"
        else:
            continue
        if i not in out:
            out.append(i)
    return out


def normalized_ids_text(block: str) -> str:
    """表格每行首列（AC 列）拆分后的编号，追加在文末供覆盖检查用（「AC-05、06」里的 AC-06 也算写到）。"""
    extra = []
    for r in md_rows(block):
        if r:
            extra += [i for i in split_ids(r[0]) if i not in r[0]]
    return block + ("\n" + " ".join(extra) if extra else "")


def case_table(root: pathlib.Path, sid: str) -> tuple[pathlib.Path, str] | None:
    """本卡的「AC → 用例」表所在文件和那一节：有测试规格读测试规格 §2；没有而本卡是增量卡，读卡里的「测试用例」一节。"""
    ts = ts_for(root, sid)
    if ts is not None:
        text = read(ts)
        return ts, heading_block(text, r"AC\s*→\s*用例") or section(text, r"\d*\.?\s*AC\s*→\s*用例") or text
    m = STORY_RE.match(sid)
    hits = sorted((root / "docs/requirements" / m.group(1)).glob(f"{sid}-*.md"))
    if hits and is_increment(read(hits[0])):
        block = heading_block(read(hits[0]), r"测试用例")
        if block is not None:
            return hits[0], block
    return None


def story_acs(text: str) -> list[str]:
    """本卡定义的 AC：只认「验收标准」一节里的 AC 标题（正文里引用别卡的 AC 不算）；一个标题都没有时退回全文匹配。"""
    sec = section(text, r"\d*\.?\s*验收标准")
    heads = []
    for a in re.findall(r"^#{3,4}\s+\**(AC-\d+)\b", sec, re.M):
        if a not in heads:
            heads.append(a)
    return heads or ids_in(sec, r"\bAC-\d+\b")


def check_coverage_epic(root: pathlib.Path, epic: str | None, rep: Report) -> None:
    stories = load_stories(root, epic)
    if not stories:
        rep.add("SKIP", f"AC → 测试规格覆盖（{epic or '全部 Epic'}）", "没有需求卡")
        return
    checked = 0
    for sid, p in stories.items():
        ct = case_table(root, sid)
        if ct is None:
            rep.add("SKIP", f"AC → 测试规格 {sid}", "增量卡缺「测试用例」一节" if is_increment(read(p)) else "还没有测试规格")
            continue
        ts, ts_text = ct
        if not ts.name.startswith("STORY-"):      # 测试规格：§5 标了 N/A 的 AC 也算写到
            ts_text += "\n" + (heading_block(read(ts), r"前端-only") or "")
        acs = story_acs(read(p))
        if not acs:
            rep.add("SKIP", f"AC → 测试规格 {sid}", "需求卡里没有 AC-编号")
            continue
        ts_text = normalized_ids_text(ts_text)
        missing = [a for a in acs if not re.search(rf"\b{re.escape(a)}\b", ts_text)]
        checked += 1
        if missing:
            where = "「测试用例」一节" if ts.name.startswith("STORY-") else ""
            rep.add("FAIL", f"AC → 测试规格 {sid}（{len(acs)} 条 AC）", f"{ts.name}{where} 没有写到：" + ", ".join(missing) + "（不测的也要在 §5 标 N/A）")
        else:
            rep.add("PASS", f"AC → 测试规格 {sid}（{len(acs)} 条 AC）")
        if not ts.name.startswith("STORY-") and not story_state(root, sid).startswith("已完成"):   # 测试规格领先需求卡：发往本卡需求卡的回写候选还没落到卡上
            ahead = [it["id"] for it in wb_items(root)
                     if sid in it["target_card"] and "需求卡" in it["kind"] and wb_open(root, it)]
            if ahead:
                rep.add("WARN", f"测试规格领先需求卡 {sid}", "发往本卡需求卡的回写候选还没落到卡上：" + "、".join(ahead)
                        + "（测试规格只按卡上已有的口径写断言，先回写需求卡）")


# ── handoff ───────────────────────────────────────────
def handoff_dirs(root: pathlib.Path, override: str | None) -> list[pathlib.Path]:
    if override:
        return [pathlib.Path(override)]
    cands = [root / "frontend" / "docs" / "handoff", root / "AI-Native" / "frontend" / "docs" / "handoff",
             root / "docs" / "handoff"]
    return [c for c in cands if c.is_dir()]


def check_handoff(root: pathlib.Path, override: str | None, rep: Report) -> None:
    dirs = handoff_dirs(root, override)
    if override and not pathlib.Path(override).is_dir():
        rep.add("FAIL", "handoff 快照", f"{override} 不存在")
        return
    snaps = [(d, s) for d in dirs for s in sorted((d / "openapi").glob("*.yaml"))] if dirs else []
    if not snaps:
        rep.add("SKIP", "handoff 快照与源契约比对", "没有找到 docs/handoff/openapi/*.yaml（还没发布 handoff）")
        return
    for d, snap in snaps:
        src = root / "docs" / "api" / snap.stem / "openapi.yaml"
        name = f"handoff 快照 {snap.relative_to(root) if root in snap.parents else snap}"
        if not src.is_file():
            rep.add("FAIL", name, f"找不到源契约 docs/api/{snap.stem}/openapi.yaml")
        elif read(snap) != read(src):
            a, b = read(snap).split("\n"), read(src).split("\n")
            line = next((i + 1 for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)) + 1)
            rep.add("FAIL", name, f"与 docs/api/{snap.stem}/openapi.yaml 不一致（第 {line} 行起），契约改了但 handoff 没重发")
        else:
            rep.add("PASS", name)


# ── covered ───────────────────────────────────────────
def covered_rows(root: pathlib.Path, epic: str | None) -> list[tuple[str, str, str, str, str]]:
    """只收需求卡状态为「已完成」的卡（含增量卡）；AC 列为 AC-xx 或 INV-xx 的行都收，「AC-05、06」「AC-02/INV-03」拆成逐个编号各一行。"""
    out = []
    sids = sorted(load_stories(root, epic))
    for sid in sids:
        if not story_state(root, sid).startswith("已完成"):
            continue
        ct = case_table(root, sid)
        if ct is None:
            continue
        src, block = ct
        ci, li = 1, 2
        for row in md_rows(block):
            if not row or not re.match(r"^\**`?(AC|INV)-\d+", row[0].strip()):
                if any("用例" in c for c in row):    # 表头：按列名找「用例」「层」两列
                    ci = next(i for i, c in enumerate(row) if "用例" in c)
                    li = next((i for i, c in enumerate(row) if c.strip() == "层"), ci + 1)
                continue
            if len(row) <= max(ci, li):
                continue
            case = row[ci].strip("` ")
            if "#" not in case:                   # 没写到「测试类#方法」的不算已覆盖
                continue
            for i in split_ids(row[0]):
                out.append((sid, i, case, row[li], src.name))
    base = root / "docs" / "test-spec"
    for cross in sorted(base.glob(f"{epic or 'E*'}/IT-CROSS-E*.md")) if base.is_dir() else []:
        for row in md_rows(read(cross)):
            if len(row) < 3 or "#" not in row[1] or row[1].strip().startswith("用例"):
                continue
            out.append(("跨卡", row[0], row[1].strip("` "), row[2], cross.name))
    return out


def cmd_covered(root: pathlib.Path, epic: str | None, out: str | None, rep: Report) -> None:
    rows = covered_rows(root, epic)
    name = f"已被自动化覆盖的用例（{epic or '全部 Epic'}）"
    if not rows:
        rep.add("SKIP", name, "已完成的卡的测试规格 §2（增量卡：「测试用例」一节）和跨卡测试清单里没有写成「测试类#方法」的用例")
        return
    lines = ["<!-- 自动生成：workflow_checks.py covered；禁止手改，改测试规格后重新生成 -->",
             "", "| 需求卡 | AC / INV | 用例（测试类#方法） | 层 | 来源 |", "|---|---|---|---|---|"]
    lines += [f"| {a} | {b} | `{c}` | {d} | {e} |" for a, b, c, d, e in rows]
    text = "\n".join(lines) + "\n"
    if out:
        p = pathlib.Path(out)
        p.parent.mkdir(parents=True, exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        rep.add("PASS", name, f"{len(rows)} 行，已写入 {out}")
    else:
        print(text)
        rep.add("PASS", name, f"{len(rows)} 行")


# ── writebacks ────────────────────────────────────────
WB_RE = re.compile(r"^WB-(E\d{2,})-([A-Z0-9]+)-(\d{2,})$")
GLOBAL_KINDS = ("概设", "画像", "词表")


def wb_items(root: pathlib.Path) -> list[dict[str, str]]:
    """扫描项目 docs 下所有回写候选表的行（首列是 WB-编号）。"""
    out = []
    docs = root / "docs"
    if not docs.is_dir():
        return out
    cols = {"target_card": "目标卡", "kind": "目标工件", "what": "要改什么", "basis": "依据"}
    for f in sorted(docs.rglob("*.md")):
        if "_golden" in f.parts:
            continue
        idx = {"target_card": 1, "kind": 2, "what": 3, "basis": 4}
        for row in md_rows(read(f)):
            heads = [c.strip() for c in row]
            if "目标卡" in heads and "目标工件" in heads:   # 表头：按列名取，多出来的列（如「状态」）不读也不要求
                idx = {k: next((i for i, h in enumerate(heads) if h.startswith(v)), d) for (k, v), d in zip(cols.items(), (1, 2, 3, 4))}
                continue
            if not row or not WB_RE.match(row[0].strip("` ")) or len(row) <= max(idx.values()):
                continue
            wid = row[0].strip("` ")
            if "{" in wid:
                continue
            item = {k: row[i] for k, i in idx.items()}
            item.update(id=wid, source=str(f.relative_to(root)))
            out.append(item)
    return out


def wb_target_files(root: pathlib.Path, item: dict[str, str]) -> list[pathlib.Path]:
    kind, card = item["kind"], item["target_card"]
    m = STORY_RE.search(card)
    e = WB_RE.match(item["id"]).group(1)
    path = re.search(r"`([^`]+\.md)`", kind) or re.search(r"([\w./\u4e00-\u9fff-]+\.md)\b", kind)
    if path:
        p = root / path.group(1)
        if p.is_file():
            return [p]
        name = pathlib.Path(path.group(1)).name           # 只写了文件名：在 docs 和 AI-Native/backend 里按名字找，找到唯一一个才算
        hits = sorted(f for d in (root / "docs", root / "AI-Native" / "backend") if d.is_dir() for f in d.rglob(name))
        return hits if len(hits) == 1 else []
    if "画像" in kind:
        return [root / "AI-Native/backend/architecture/system-landscape.md"]
    if "词表" in kind:
        return [root / "AI-Native/backend/glossary/domain-glossary.md"]
    if "概设" in kind:
        return sorted((root / "docs/design/hld").glob(f"HLD-EPIC-{e}-*.md"))
    if "JSD" in kind.upper():
        return sorted((root / "docs/requirements/epics").glob(f"JSD-EPIC-{e}-*.md"))
    if not m:
        return []
    area, head = wb_card_area(kind)
    if area:                                  # 只认这一种工件的文件：目标是需求卡时不把同卡号的详设、测试规格也算进来
        return sorted((root / "docs" / area / m.group(1)).glob(f"{head}-{m.group(1)}-{m.group(2)}-*.md"))
    return []


WB_CARD_KINDS = (("需求卡", "requirements", "STORY"), ("详设", "design", "DD-STORY"), ("测试规格", "test-spec", "TS-STORY"))


def wb_card_area(kind: str) -> tuple[str, str]:
    """「目标工件」写的是哪一种卡内工件：需求卡 / 详设 / 测试规格（也认 Story、DD、TS），返回（docs 下目录，文件名前缀）。"""
    alias = {"需求卡": r"需求卡|\bstory\b", "详设": r"详设|\bDD\b", "测试规格": r"测试规格|\bTS\b"}
    for k, area, head in WB_CARD_KINDS:
        if re.search(alias[k], kind, re.I):
            return area, head
    return "", ""


def wb_invalid(root: pathlib.Path, item: dict[str, str]) -> str:
    """目标写法让这一条永远关不掉的，返回原因；目标卡还没展开（卡文件还没建）不算。"""
    kind = item["kind"]
    if "台账" in kind:
        return "目标是运行台账：台账事项（要用户定的、AI 自己定的）直接记台账，不进回写候选表"
    if wb_target_files(root, item):
        return ""
    if wb_to_card(item):
        return ""                                         # 目标卡还没展开或还没写详设，到时候再关
    return "找不到目标工件（或只写了文件名、同名文件不止一个）：「目标工件」写 需求卡 / 详设 / 测试规格 / 概设 / 画像 / 词表 / JSD，别的文档写反引号完整路径"


def wb_to_card(item: dict[str, str]) -> bool:
    """发往某张卡自己的需求卡 / 详设 / 测试规格（其余：概设、画像、词表、JSD、别的文档，都算发往全局工件）。"""
    return bool(STORY_RE.search(item["target_card"])) and bool(wb_card_area(item["kind"])[0])


def wb_due_at_source(root: pathlib.Path, item: dict[str, str]) -> bool:
    """来源卡收尾时，发往全局工件及已完成卡的条目须关闭。"""
    if not wb_to_card(item):
        return True
    sid = STORY_RE.search(item["target_card"]).group(0)
    return story_state(root, sid).startswith("已完成")


def change_log(text: str) -> str:
    """取文件里所有「变更记录 / 修订记录 / 版本记录」节的内容（任意级别标题）。"""
    out = []
    for m in re.finditer(r"^(#{1,4})\s+[\d.]*\s*.*(?:(?:变更|修订|版本)记录|change ?log).*$", text, re.M | re.I):
        rest = text[m.end():]
        n = re.search(rf"^#{{1,{len(m.group(1))}}}\s", rest, re.M)
        out.append(rest[: n.start()] if n else rest)
    return "\n".join(out)


def wb_open(root: pathlib.Path, item: dict[str, str]) -> bool:
    """已关 = 目标工件的「变更记录」一节里写了这个编号；写在正文、说明或别的表里不算。"""
    files = [f for f in wb_target_files(root, item) if f.is_file()]
    return not any(re.search(rf"(?<![\w-]){re.escape(item['id'])}(?![\w-])", change_log(read(f))) for f in files)


NOT_STARTED_RE = re.compile(r"^(草稿|未开工|待开工|未开始)")
DRAFT_SRC_RE = re.compile(r"^(草稿|评审中|审查中|待审查)")


def header_state(p: pathlib.Path) -> str:
    """文件表头（第一个二级标题之前）「状态」一行的值；没有返回空串。"""
    if not p.is_file():
        return ""
    ms = re.search(r"^\|\s*\**状态\**\s*\|\s*([^|]+)\|", read(p).split("\n## ", 1)[0], re.M)
    return ms.group(1).strip().strip("*`").strip() if ms else ""


def wb_deferred(root: pathlib.Path, item: dict[str, str], by_target: bool = True) -> str:
    """延后（只提示、不算失败）的原因；不延后返回空串。
    来源详设（或概设）还在草稿 / 评审中：条目可能还会改，先不追。
    by_target 时，目标卡尚未展开、尚未开工或缺目标工件可延后。
    发往已完成卡的条目由来源卡负责，缺目标工件也不能延后。"""
    src = header_state(root / item["source"])
    if DRAFT_SRC_RE.match(src):
        return f"来源 {pathlib.Path(item['source']).name} 还是「{src[:6]}」"
    if not by_target or not wb_to_card(item):
        return ""
    m = STORY_RE.search(item["target_card"])
    e, n = m.group(1), m.group(2)
    sid = f"STORY-{e}-{n}"
    cards = sorted((root / "docs/requirements" / e).glob(f"{sid}-*.md"))
    if not cards:
        return f"目标卡 {sid} 还没展开"
    has_dd = any((root / "docs/design" / e).glob(f"DD-{sid}-*.md"))
    state = story_state(root, sid)
    if state.startswith("已完成"):
        return ""
    if NOT_STARTED_RE.match(state) and not has_dd:
        return f"目标卡 {sid} 状态「{state[:6]}」，还没开工"
    area, _ = wb_card_area(item["kind"])
    if area != "requirements" and not wb_target_files(root, item):
        return f"目标卡 {sid} 的{'详设' if area == 'design' else '测试规格'}还没写"
    return ""


def wb_overdue(root: pathlib.Path, item: dict[str, str]) -> bool:
    """卡间回写看目标卡是否已有详设或已完成。全局回写看来源卡是否完成，概设的看处理卡或本 Epic 是否已开始详设。"""
    m = STORY_RE.search(item["target_card"])
    started = lambda e, n="*": any((root / "docs/design" / e).glob(f"DD-STORY-{e}-{n}-*.md"))
    if wb_to_card(item):
        return started(m.group(1), m.group(2)) or wb_due_at_source(root, item)
    w = WB_RE.match(item["id"])
    if w.group(2).isdigit():
        return story_state(root, f"STORY-{w.group(1)}-{w.group(2)}").startswith("已完成")
    if m:                                         # 概设条目写明了由哪张卡处理：按那张卡开没开工
        return started(m.group(1), m.group(2))
    # 概设自己的回写候选：本 Epic 第一张卡开始写详设时就该关了（概设收口时漏关的，这里补上提醒）
    return started(w.group(1))


def cmd_writebacks(root: pathlib.Path, target: str | None, source: str | None, epic: str | None, rep: Report,
                   strict: bool = True) -> None:
    items = wb_items(root)
    name = "回写候选"
    if not items:
        rep.add("SKIP", name, "docs 下没有回写候选表（WB-编号的行）")
        return
    sel = []
    for it in items:
        if epic and WB_RE.match(it["id"]).group(1) != epic:
            continue
        if target and target not in it["target_card"]:
            continue
        if source:
            s = STORY_RE.search(source)
            if not s or WB_RE.match(it["id"]).group(1) != s.group(1) or WB_RE.match(it["id"]).group(2) != s.group(2):
                continue
            if not wb_due_at_source(root, it):
                continue
        sel.append(it)
    scope = "，".join(x for x in (f"目标 {target}" if target else "", f"来源 {source} 发往全局工件或已完成卡" if source else "", epic or "") if x) or "全部"
    opened = [it for it in sel if wb_open(root, it)]
    line = lambda it: f"{it['id']} → {it['target_card']} {it['kind']}：{it['what'][:40]}（来源 {it['source']}）"
    bad = [(it, wb_invalid(root, it)) for it in opened]
    bad = [(it, why) for it, why in bad if why]
    if bad:
        rep.add("FAIL", f"{name}写法（{scope}）", f"{len(bad)} 条永远关不掉，改写目标或移走：\n  "
                + "\n  ".join(f"{it['id']}（来源 {it['source']}）：{why}" for it, why in bad))
        opened = [it for it in opened if it not in [b[0] for b in bad]]
        sel = [it for it in sel if it not in [b[0] for b in bad]]
    deferred = [(it, wb_deferred(root, it, by_target=not (target or source))) for it in opened]
    deferred = [(it, why) for it, why in deferred if why]
    if deferred:
        rep.add("WARN", f"{name}延后（{scope}）", f"{len(deferred)} 条未关，延后：目标未开工或来源还在审查，不算失败，到目标卡开工时（writebacks --target）再查：\n  "
                + "\n  ".join(f"{line(it)}——{why}" for it, why in deferred))
        opened = [it for it in opened if it not in [d[0] for d in deferred]]
    if strict:
        if opened:
            rep.add("FAIL", f"{name}（{scope}）", f"{len(opened)} 条未关（目标工件的变更记录里还没写这个编号）：\n  " + "\n  ".join(map(line, opened)))
        elif not deferred:
            rep.add("PASS", f"{name}（{scope}）", f"{len(sel)} 条都已关" if sel else "没有相关条目")
        elif len(sel) > len(deferred):
            rep.add("PASS", f"{name}（{scope}）", f"延后之外的 {len(sel) - len(deferred)} 条都已关")
        return
    late = [it for it in opened if wb_overdue(root, it)]
    early = [it for it in opened if it not in late]
    if late:
        rep.add("FAIL", f"{name}（{scope}）", f"{len(late)} 条已过关口还没关，请在目标工件的变更记录中登记对应编号：\n  " + "\n  ".join(map(line, late)))
    if early:
        rep.add("WARN", f"{name}（{scope}）", f"{len(early)} 条未关，目标卡还没开工或来源卡还没完成，到关口再处理：\n  " + "\n  ".join(map(line, early)))
    if not late and not early and not deferred:
        rep.add("PASS", f"{name}（{scope}）", f"{len(sel)} 条都已关" if sel else "没有相关条目")


def wb_open_count(root: pathlib.Path) -> int:
    return sum(1 for it in wb_items(root) if wb_open(root, it))


# ── stale ─────────────────────────────────────────────
def git_time(root: pathlib.Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(root), "log", "-1", "--format=%cI", *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.strip() if r.returncode == 0 else ""


def git_out(root: pathlib.Path, *args: str) -> str:
    r = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout if r.returncode == 0 else ""


NOT_ADR_BODY_RE = re.compile(r"回写候选|(?:变更|修订|版本)记录|change ?log", re.I)


def drop_sections(text: str, title_re: re.Pattern) -> str:
    """去掉标题匹配 title_re 的节（任意级别，含其子节）。"""
    out, skip, in_code = [], 0, False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
        m = None if in_code else re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if m:
            if skip and len(m.group(1)) <= skip:
                skip = 0
            if not skip and title_re.search(m.group(2)):
                skip = len(m.group(1))
        if not skip:
            out.append(line)
    return "\n".join(out)


def adr_entry(text: str, adr: str) -> str:
    """ADR 自己的那一条：首列是该编号的表格行，或以该编号开头的标题及其正文。别处提到这个编号不算；
    「回写候选」「变更记录 / 修订记录」两类节先整节去掉——在 §11.1 回写候选里加一行、在变更记录里记一笔都不是改了 ADR。"""
    text = drop_sections(text, NOT_ADR_BODY_RE)
    pat = rf"{re.escape(adr)}(?!\d)"
    out = []
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("|") and re.match(rf"^\|\s*\**`?{pat}", s):
            out.append(re.sub(r"\s+", " ", s))
    for m in re.finditer(rf"^(#{{2,5}})\s+[\d.]*\s*{pat}.*$", text, re.M):
        rest = text[m.end():]
        n = re.search(rf"^#{{1,{len(m.group(1))}}}\s", rest, re.M)
        out.append(m.group(0) + re.sub(r"\s+", " ", rest[: n.start()] if n else rest))
    return "\n".join(out)


def cmd_stale(root: pathlib.Path, epic: str | None, rep: Report) -> None:
    name = f"需求卡引用的 ADR 那一条是否在卡之后改过（{epic or '全部 Epic'}）"
    if not (root / ".git").exists():
        rep.add("SKIP", name, "不是 git 仓库，取不到修改时间")
        return
    stories = load_stories(root, epic)
    if not stories:
        rep.add("SKIP", name, "没有需求卡")
        return
    warn = []
    for sid, p in stories.items():
        if story_state(root, sid).startswith("已完成"):
            continue                              # 已完成的卡不追溯；要改走 change-intake
        e = STORY_RE.match(sid).group(1)
        hlds = sorted((root / "docs/design/hld").glob(f"HLD-EPIC-{e}-*.md"))
        adrs = sorted(set(re.findall(r"\bADR-\d+\b", read(p))))
        sha = git_out(root, "log", "-1", "--format=%H", "--", str(p.relative_to(root))).strip()
        if not hlds or not adrs or not sha:
            continue
        for h in hlds:
            rel = h.relative_to(root).as_posix()
            old = git_out(root, "show", f"{sha}:{rel}")
            if not old:
                continue                          # 卡最后提交时还没有这份概设
            now = read(h)
            for adr in adrs:
                a, b = adr_entry(old.replace("\r\n", "\n"), adr), adr_entry(now, adr)
                if b and a != b:
                    at = git_time(root, "--", rel)
                    warn.append(f"{sid} 引用 {adr}：概设里 {adr} 这一条在卡最后一次提交（{sha[:7]}）之后改过"
                                f"（概设最近提交 {at[:16] or '未提交'}），卡里的写法可能过期")
    if warn:
        rep.add("WARN", name, "\n  " + "\n  ".join(warn))
    else:
        rep.add("PASS", name)


# ── inv ───────────────────────────────────────────────
def heading_block(text: str, title_re: str) -> str | None:
    """取标题（任意级别）匹配 title_re 的一节，到同级或更高级标题为止；没有这一节返回 None。"""
    m = re.search(rf"^(#{{2,4}})\s+[\d.]*\s*{title_re}.*$", text, re.M)
    if not m:
        return None
    level = len(m.group(1))
    rest = text[m.end():]
    n = re.search(rf"^#{{1,{level}}}\s", rest, re.M)
    return rest[: n.start()] if n else rest


def says_none(block: str) -> bool:
    """节里明确写了「无」（说明块 > 里的不算）。"""
    for line in block.split("\n"):
        s = line.strip()
        if not s or s.startswith(">"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")] if s.startswith("|") else [s]
        cells = [re.sub(r"^[-*+]\s+|\*\*|__|`", "", c).strip() for c in cells]
        if any(re.fullmatch(r"无[。.]?|无（.*）|无：.*|无\s*[—-].*", c) for c in cells):
            return True
    return False


def story_state(root: pathlib.Path, sid: str) -> str:
    m = STORY_RE.match(sid)
    hits = sorted((root / "docs/requirements" / m.group(1)).glob(f"{sid}-*.md"))
    if not hits:
        return ""
    return header_state(hits[0])


NEG_COL = ("成败", "正负", "正向/负向", "用例类型", "类型")
NEG_RE = re.compile(r"失败|负向|反向|异常|拒绝")


def neg_rows(block: str) -> list[list[str]]:
    """「AC → 用例」表里失败 / 负向类的行：按表头找「AC」列和「成败」列（也认「正负」「用例类型」「类型」），该列写失败、负向、反向、异常、拒绝之一；
    没有表头时按第 1 列、第 4 列。返回的每行首元素是 AC 列（已归一拆分成「AC-01 INV-03」这样的编号串）。"""
    rows = md_rows(block)
    out, ac_i, ok_i = [], 0, 3
    for r in rows:
        heads = [c.strip() for c in r]
        if any(h in NEG_COL for h in heads) and not CASE_ID_RE.search(r[0] if r else ""):
            ac_i = next((i for i, h in enumerate(heads) if re.match(r"^AC\b", h)), 0)
            ok_i = next(i for i, h in enumerate(heads) if h in NEG_COL)
            continue
        if len(r) > max(ac_i, ok_i) and NEG_RE.search(r[ok_i]):
            out.append(r)
    return [[" ".join(split_ids(r[ac_i])) or r[ac_i]] + r for r in out]


def check_inv(root: pathlib.Path, epic: str | None, rep: Report) -> None:
    dds = sorted((root / "docs" / "design").glob(f"{epic or 'E*'}/DD-STORY-*.md")) if (root / "docs" / "design").is_dir() else []
    incs = [p for sid, p in load_stories(root, epic).items() if is_increment(read(p)) and not any(STORY_RE.search(d.name).group(0) == sid for d in dds)]
    if not dds and not incs:
        rep.add("SKIP", f"不变量 → 负向用例（{epic or '全部 Epic'}）", "没有详设")
        return
    for dd in dds + incs:
        m = STORY_RE.search(dd.name)
        sid = f"STORY-{m.group(1)}-{m.group(2)}"
        text = read(dd)
        if dd in incs:                            # 增量卡：不查详设两节，INV 在「不变量」一节（4 列），用例在「测试用例」一节
            check_inv_rows(root, sid, heading_block(text, r"不变量") or "", rep, min_cols=4)
            continue
        done = story_state(root, sid).startswith("已完成")
        miss_level = "WARN" if done else "FAIL"
        tail = "（卡已完成，只提示）" if done else ""
        # 两节必须在：有条目，或明确写「无」
        for title, idre, what in ((r".*不变量", r"^INV-\d+$", "§1.4 不变量与约束"), (r".*回写候选", r"^WB-E\d{2,}-[A-Z0-9]+-\d{2,}$", "§10.1 回写候选")):
            block = heading_block(text, title)
            has = block is not None and any(r and re.match(idre, r[0].strip("` ")) and len(r) > 1 and any(c.strip() for c in r[1:]) for r in md_rows(block))
            if block is None:
                rep.add(miss_level, f"详设结构 {sid}", f"{dd.name} 缺「{what}」一节；没有就写「无」{tail}")
            elif not has and not says_none(block):
                rep.add(miss_level, f"详设结构 {sid}", f"{dd.name} 的「{what}」既没有条目也没写「无」{tail}")
        wb_block = heading_block(text, r".*回写候选") or ""
        wb_rows = [r for r in md_rows(wb_block) if r and re.match(r"^WB-E\d{2,}-[A-Z0-9]+-\d{2,}$", r[0].strip("` "))]
        body = text.replace(wb_block, "")
        body = re.sub(r"^#{2,4}\s+.*$", "", body, flags=re.M)
        if not wb_rows and re.search(r"回写候选|另案修订", body):
            rep.add("WARN", f"详设结构 {sid}", f"{dd.name} 正文提到「回写候选 / 另案修订」，但 §10.1 表里没有条目，请搬进表里")
        check_inv_rows(root, sid, text, rep)


def check_inv_rows(root: pathlib.Path, sid: str, text: str, rep: Report, min_cols: int = 5) -> None:
    invs = {}
    for r in md_rows(text):
        if r and re.match(r"^INV-\d+$", r[0].strip("` ")) and len(r) >= min_cols and r[1].strip() and r[0].strip("` ") not in invs:
            invs[r[0].strip("` ")] = r[-1]
    if not invs:
        return
    ct = case_table(root, sid)
    name = f"不变量 → 负向用例 {sid}（{len(invs)} 条）"
    if ct is None:
        rep.add("SKIP", name, "还没有测试规格")
        return
    ts, block = ct
    negs = neg_rows(block)
    missing, loose = [], []
    for inv, neg in invs.items():
        if neg.strip().startswith("不适用") and re.search(r"不适用[:：]\s*\S", neg):
            continue
        pat = rf"(?<![\w-]){inv}(?!\d)"
        if not any(re.search(pat, r[0]) for r in negs):
            (loose if re.search(pat, read(ts)) else missing).append(inv)
    if missing or loose:
        parts = []
        if missing:
            parts.append(f"{ts.name} 没有引用：" + ", ".join(missing))
        if loose:
            parts.append("只在说明、变更记录或成功用例里提到，用例表里没有「AC 列写该编号、成败为失败（负向）」的行：" + ", ".join(loose))
        rep.add("FAIL", name, "；".join(parts) + "（每条要有负向用例，或在详设 §1.4 写「不适用：原因」）")
    else:
        rep.add("PASS", name)


# ── ledger ────────────────────────────────────────────
def cmd_ledger(root: pathlib.Path, epic: str | None, rep: Report, strict: bool = True) -> None:
    req = root / "docs" / "requirements"
    epics = [epic] if epic else sorted({p.parent.name for p in req.glob("E*/STORY-*.md")}) if req.is_dir() else []
    if not epics:
        rep.add("SKIP", "运行台账", "没有需求卡")
        return
    for e in epics:
        p = req / e / f"RUN-{e}.md"
        name = f"运行台账 {e}"
        if not p.is_file():
            has_story = any((req / e).glob("STORY-*.md"))
            level = ("FAIL" if strict else "WARN") if has_story else "SKIP"
            rep.add(level, name, f"缺 docs/requirements/{e}/RUN-{e}.md（模板 skills/story-splitting/templates/run-ledger-template.md）")
            continue
        text = read(p)
        problems = []
        queue = heading_block(text, r"排队待修")
        rows = [r for r in md_rows(queue or "")[1:] if any(c for c in r)]
        loose = [l.strip() for l in (queue or "").split("\n") if l.strip() and not l.strip().startswith(("|", ">"))]
        if rows or loose:
            items = [f"{r[0]} {r[1][:30]}" if len(r) > 1 else r[0] for r in rows] + [l[:40] for l in loose]
            problems.append(f"「排队待修」还有 {len(items)} 条：" + "；".join(items))
        ask = heading_block(text, r"要你定的")
        arows = [r for r in md_rows(ask or "")[1:] if any(c for c in r)]
        pending = [r for r in arows if len(r) < 4 or not r[3].strip() or r[3].strip() in ("—", "-", "待答复")]
        if pending:
            problems.append(f"「要你定的」有 {len(pending)} 项没有用户答复：" + "、".join(r[0] for r in pending))
        if not strict:                            # all 里只给一行计数：Epic 进行中排队非空是常态
            nq = len(rows) + len(loose)
            if nq or pending:
                rep.add("WARN", name, f"排队待修 {nq} 条，要你定的未答复 {len(pending)} 项（Epic 收尾时单独跑 ledger --epic {e}，必须清零）")
            else:
                rep.add("PASS", name, "排队待修和要你定的都已清")
            continue
        n_lines = text.count("\n")
        if n_lines > 100:
            rep.add("WARN", name, f"台账 {n_lines} 行，超过一百行：处理完的排队项和已执行的决定可以删掉（「只是告知的」等用户看过再删）")
        if problems:
            rep.add("FAIL", name, "\n  " + "\n  ".join(problems))
        else:
            rep.add("PASS", name)


# ── facts ─────────────────────────────────────────────
MIXED_RE = re.compile(r"读源码|仍为|推论|部分|未逐一|其余|未探|未运行")


def cmd_facts(root: pathlib.Path, rep: Report) -> None:
    p = root / "AI-Native" / "backend" / "standards" / "base-integration.md"
    name = "基座事实表：一行一个结论、一种验证方式"
    if not p.is_file():
        rep.add("SKIP", name, "没有 base-integration.md")
        return
    block = heading_block(read(p), r"基座事实表") or ""
    rows = md_rows(block)
    head = next((r for r in rows if "验证方式" in r), None)
    facts = [r for r in rows if r and re.match(r"^BF-\d+$", r[0].strip("` "))]
    if head is None or not facts:
        rep.add("SKIP", name, "事实表还没有行")
        return
    vi = head.index("验证方式")
    bad = []
    for r in facts:
        v = r[vi] if len(r) > vi else ""
        if "已运行" in v and MIXED_RE.search(v):
            bad.append(f"{r[0]}：验证方式里同时有「已运行」和「{MIXED_RE.search(v).group(0)}」")
        elif not re.match(r"^\s*(读源码|已运行|推论|留到编码|留到部署)", v):
            bad.append(f"{r[0]}：验证方式「{v[:20]}」不是 读源码 / 已运行 / 推论（由 BF-xx 推出）/ 留到编码 / 留到部署 之一")
        elif v.strip().startswith("推论") and not re.search(r"BF-\d+", v):
            bad.append(f"{r[0]}：推论没写由哪一行推出（BF-xx）")
    if bad:
        rep.add("WARN", f"{name}（{len(facts)} 行）", "请拆行或补全：\n  " + "\n  ".join(bad))
    else:
        rep.add("PASS", f"{name}（{len(facts)} 行）")


# ── tbd ───────────────────────────────────────────────
def cmd_tbd(root: pathlib.Path, rep: Report) -> None:
    base = root / "AI-Native" / "backend"
    files = [base / "architecture" / "system-landscape.md"] + sorted((base / "standards").glob("*.md"))
    files = [f for f in files if f.is_file()]
    name = "画像和规范里的 [TBD]"
    if not files:
        rep.add("SKIP", name, f"{base} 下没有画像和规范文件")
        return
    hits = []
    for f in files:
        in_code = False
        for n, line in enumerate(read(f).split("\n"), 1):
            if line.strip().startswith("```"):
                in_code = not in_code
            if in_code or "[TBD]" not in line:
                continue
            label = line.strip().strip("|").split("|")[0].strip() if line.strip().startswith("|") else line.strip()
            hits.append(f"{f.relative_to(root)}:{n}  {label[:60]}")
    if hits:
        print("\n".join(hits))
        rep.add("PASS", name, f"{len(hits)} 行仍是 [TBD]；逐行看本卡代码是否已经定下，定下了就按 system-landscape-change 回写")
    else:
        rep.add("PASS", name, "没有 [TBD]")


# ── changes ───────────────────────────────────────────
def md_sections(text: str) -> dict[str, str]:
    """按标题切段：键为「上级标题 / 本级标题」路径，值为本段正文（不含子段）。"""
    out: dict[str, str] = {}
    stack: list[tuple[int, str]] = []
    key, buf = "（文首）", []
    in_code = False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
        m = None if in_code else re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", line)
        if m:
            out[key] = "\n".join(buf).strip()
            level, title = len(m.group(1)), m.group(2).strip()
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            key, buf = " / ".join(s[1] for s in stack), []
            while key in out:
                key += " ′"
        else:
            buf.append(line)
    out[key] = "\n".join(buf).strip()
    return out


def without_revision(text: str) -> str:
    """去掉修订记录一节（含其子节）和没有标题的修订记录表（表头同时有「版本」「日期」和「修订 / 变更 / 说明」类列），
    修订记录里提到的编号不算新编号。"""
    text = drop_sections(text, REV_RE)
    out, in_rev = [], False
    for line in text.split("\n"):
        s = line.strip()
        if s.startswith("|"):
            if not in_rev and is_rev_header(md_rows(s)[0] if md_rows(s) else []):
                in_rev = True
            if in_rev:
                continue
        else:
            in_rev = False
        out.append(line)
    return "\n".join(out)


def is_rev_header(cells: list[str]) -> bool:
    j = "|".join(cells)
    return "版本" in j and "日期" in j and bool(re.search(r"修订|变更|修改|说明|摘要|内容", j))


def revision_last_row(text: str) -> str:
    sec = md_sections(text)
    for k, v in sec.items():
        if REV_RE.search(k.split(" / ")[-1]):
            rows = [r for r in md_rows(v) if any(c for c in r)]
            if len(rows) >= 2:
                return " | ".join(rows[-1])
    last, in_rev = "", False                      # 没有标题的修订记录表：按表头认
    for line in text.split("\n"):
        r = md_rows(line)
        if not r:
            in_rev = in_rev and line.strip().startswith("|")     # 表头下的分隔行不打断
        elif is_rev_header(r[0]):
            in_rev = True
        elif in_rev and any(c for c in r[0]):
            last = " | ".join(r[0])
    return last


def cmd_changes(old: str | None, new: str | None, pattern: str, rep: Report) -> None:
    name = "PRD 变更比对"
    if not old or not new:
        rep.add("FAIL", name, "需要 --old 和 --new 两个文件")
        return
    po, pn = pathlib.Path(old), pathlib.Path(new)
    missing = [str(p) for p in (po, pn) if not p.is_file()]
    if missing:
        rep.add("SKIP", name, "文件不存在：" + ", ".join(missing))
        return
    so, sn = md_sections(read(po)), md_sections(read(pn))
    norm = lambda s: re.sub(r"\s+", " ", s).strip()
    added = [k for k in sn if k not in so]
    removed = [k for k in so if k not in sn]
    is_rev = lambda k: bool(REV_RE.search(k.split(" / ")[-1]))
    changed = [k for k in sn if k in so and norm(sn[k]) != norm(so[k]) and not is_rev(k)]
    ids_new = [i for i in ids_in(without_revision(read(pn)), pattern) if i not in set(ids_in(without_revision(read(po)), pattern))]
    lines = []
    for label, items in (("新增章节", added), ("删除章节", removed), ("改动章节", changed)):
        lines.append(f"{label}（{len(items)}）：" + ("" if items else "无"))
        lines += [f"  - {k}" for k in items]
    lines.append("新出现的编号：" + ("、".join(ids_new) if ids_new else "无"))
    last = revision_last_row(read(pn))
    lines.append("修订记录最后一行：" + (last or "没找到修订记录表（请产品补一行变更摘要）"))
    print("\n".join(lines))
    if not (added or removed or changed):
        rep.add("SKIP", name, "两版内容相同，没有改动")
    else:
        rep.add("PASS", name, f"新增 {len(added)}、删除 {len(removed)}、改动 {len(changed)} 个章节；请与修订记录核对，对不上时停下来问")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="工作流机械检查")
    ap.add_argument("cmd", choices=["all", "links", "topology", "coverage", "handoff", "covered", "changes", "tbd", "writebacks", "stale", "inv", "ledger", "facts"])
    ap.add_argument("--root", help="项目根（默认按脚本位置推算）")
    ap.add_argument("--workspace", type=pathlib.Path, help="topology：跨仓依赖相对路径的起点，可用 --target 限定本仓卡")
    ap.add_argument("--epic", help="只查这个 Epic，如 E01")
    ap.add_argument("--source", help="coverage：上游文件（如 PRD）；writebacks：来源卡，检查它发往全局工件或已完成卡的条目")
    ap.add_argument("--target", nargs="+", help="coverage：下游文件（如 JSD）；writebacks：目标卡，如 STORY-E01-008")
    ap.add_argument("--ids", default=DEFAULT_IDS, help=f"coverage：编号的正则（默认 {DEFAULT_IDS}）")
    ap.add_argument("--handoff", help="handoff：handoff 目录（默认按标准布局找）")
    ap.add_argument("--out", help="covered：写到这个文件（默认打印）")
    ap.add_argument("--old", help="changes：PRD 旧版文件")
    ap.add_argument("--new", help="changes：PRD 新版文件")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root).resolve() if a.root else default_root()
    rep = Report()
    if a.cmd in ("links", "all"):
        check_links(root, rep)
    if a.cmd in ("topology", "all"):
        check_topology(root, a.epic, rep, a.workspace.resolve() if a.workspace else None,
                       a.target if a.cmd == "topology" else None)
    if a.cmd == "coverage" and a.source:
        if not a.target:
            ap.error("coverage --source 需要同时给 --target")
        check_coverage_files(pathlib.Path(a.source), [pathlib.Path(t) for t in a.target], a.ids, rep)
    elif a.cmd in ("coverage", "all"):
        check_coverage_epic(root, a.epic, rep)
    if a.cmd in ("handoff", "all"):
        check_handoff(root, a.handoff, rep)
    if a.cmd == "covered":
        cmd_covered(root, a.epic, a.out, rep)
    if a.cmd in ("writebacks", "all"):
        cmd_writebacks(root, (a.target or [None])[0] if a.cmd == "writebacks" else None, a.source if a.cmd == "writebacks" else None, a.epic, rep,
                       strict=a.cmd == "writebacks")
    if a.cmd in ("stale", "all"):
        cmd_stale(root, a.epic, rep)
    if a.cmd in ("inv", "all"):
        check_inv(root, a.epic, rep)
    if a.cmd in ("facts", "all"):
        cmd_facts(root, rep)
    if a.cmd in ("ledger", "all"):
        cmd_ledger(root, a.epic, rep, strict=a.cmd == "ledger")
    if a.cmd == "tbd":
        cmd_tbd(root, rep)
    if a.cmd == "changes":
        cmd_changes(a.old, a.new, a.ids, rep)
    rep.summary()
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
