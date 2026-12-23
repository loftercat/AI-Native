#!/usr/bin/env python3
"""卡片杂活脚本：翻状态、预留基座事实编号、按卡号归集改动文件（纯标准库，Python 3.9+）。

    python AI-Native/backend/scripts/card_ops.py confirm STORY-E01-003 --what dd,ts --note "DD/TS 审查闭环，P0/P1 已清"
    python AI-Native/backend/scripts/card_ops.py confirm docs/requirements/epics/EPIC-E01-x.md docs/requirements/epics/JSD-EPIC-E01-x.md --note "JSD 审查通过，用户确认"
    python AI-Native/backend/scripts/card_ops.py finish STORY-E01-003 --note "代码审查 L2 闭环，无未关 P0/P1，全仓构建通过"
    python AI-Native/backend/scripts/card_ops.py reserve-bf STORY-E01-003 [STORY-E01-004 ...] [--size 10] [--more]
    python AI-Native/backend/scripts/card_ops.py files STORY-E01-003 [--stage]

confirm：把卡的需求卡 / 详设 / 测试规格（--what 选，默认全部已存在的）或直接给出的文件的表头「状态」改为「已确认」，并在变更记录追加一行；
         增量卡写「已确认（增量卡免需求卡审查，按 change-intake §四）」。
finish：代码审查闭环后用。先核对需求卡已确认、普通卡的详设和测试规格也已确认，指向本卡的到期回写及本卡发往全局工件或已完成卡的回写已关，
        测试规格 §2（增量卡是卡内「测试用例」一节）和 §2.1 反证表里写的每个「测试类#方法」在代码里都找得到；都满足才把需求卡改为「已完成」并记一行。
reserve-bf：在基座事实表下的「编号预留」表里给本卡预留一段 BF 编号（给几张卡就逐张预留，号段依次往后排），从现有最大编号（事实行和全部预留号段）之后开始，号段用不完留空号也没关系；
            号段用完加 --more 再追加一段。几个代理同时预留时按文件锁排队，不会撞号。不要手工往预留表里加行。
files：按文件名里的卡号把未提交的改动分成「本卡的」「别的卡的」「归属不明」三组；加 --stage 只暂存本卡的。从不提交、不推送。
--note 必填：写审查闭环记录的一句话摘要，脚本照抄进变更记录，便于事后核对。
通用参数：--root 项目根（默认按本脚本位置推算：AI-Native/backend/scripts 往上三级）。
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

STORY_RE = re.compile(r"STORY-(E\d{2,})-(\d{3})")
STATE_ROW = re.compile(r"^(\|\s*状态\s*\|)([^|\n]*)(\|)", re.M)
AREAS = {"story": ("requirements", "STORY"), "dd": ("design", "DD-STORY"), "ts": ("test-spec", "TS-STORY")}
BF_RE = re.compile(r"\bBF-(\d+)\b")


def default_root() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parents[3]


def rd(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")


def wr(p: pathlib.Path, text: str) -> None:
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def card_files(root: pathlib.Path, sid: str) -> dict[str, pathlib.Path]:
    m = STORY_RE.fullmatch(sid)
    if not m:
        raise SystemExit(f"卡号要写成 STORY-E01-003 这样：{sid}")
    out = {}
    for k, (area, head) in AREAS.items():
        hits = sorted((root / "docs" / area / m.group(1)).glob(f"{head}-{m.group(1)}-{m.group(2)}-*.md"))
        if hits:
            out[k] = hits[0]
    return out


def get_state(p: pathlib.Path) -> str:
    m = STATE_ROW.search(rd(p).split("\n## ", 1)[0])
    return m.group(2).strip().strip("*`").strip() if m else ""


def set_state(p: pathlib.Path, value: str, note: str) -> str:
    text = rd(p)
    head, sep, rest = text.partition("\n## ")
    m = STATE_ROW.search(head)
    if not m:
        return f"[FAIL] {p.name} 表头没有「| 状态 |」行"
    old = m.group(2).strip()
    head = head[:m.start()] + f"{m.group(1)} {value} {m.group(3)}" + head[m.end():]
    text = append_change(head + sep + rest, f"状态 {old or '（空）'} → {value}：{note}")
    wr(p, text)
    return f"[OK] {p.name}：{old or '（空）'} → {value}"


def append_change(text: str, line: str) -> str:
    """在「变更记录」节的表格末尾追加一行；没有这一节就在文末补一节。"""
    today = dt.date.today().isoformat()
    row = f"| {today} | {line} | AI |"
    m = re.search(r"^##\s+[\d.]*\s*变更记录.*$", text, re.M)
    if not m:
        return text.rstrip("\n") + f"\n\n## 变更记录\n\n| 日期 | 变更 | 作者 |\n|------|------|------|\n{row}\n"
    start = m.end()
    nxt = re.search(r"^##\s", text[start:], re.M)
    end = start + nxt.start() if nxt else len(text)
    body = text[start:end]
    lines = body.rstrip("\n").split("\n")
    # 去掉模板留下的空行「| | | |」
    lines = [l for l in lines if not re.fullmatch(r"\|(\s*\|)+", l.strip())]
    if not any(l.strip().startswith("|") for l in lines):
        lines += ["", "| 日期 | 变更 | 作者 |", "|------|------|------|"]
    lines.append(row)
    return text[:start] + "\n".join(lines) + "\n" + ("\n" if nxt else "") + text[end:]


INCR_SUFFIX = "（增量卡免需求卡审查，按 change-intake §四）"


def is_increment_card(p: pathlib.Path) -> bool:
    """需求卡目录下的增量卡（表头「来源」写「变更：…」）：状态写「已确认」加后缀，说明这次确认代替需求卡审查；判定仍按以「已确认」开头。"""
    if not p.name.startswith("STORY-") or "requirements" not in p.parts:
        return False
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from workflow_checks import is_increment
    return is_increment(rd(p))


def cmd_confirm(root: pathlib.Path, targets: list[str], what: str | None, note: str) -> int:
    files: list[pathlib.Path] = []
    for t in targets:
        if STORY_RE.fullmatch(t):
            cf = card_files(root, t)
            keys = [k.strip() for k in what.split(",")] if what else list(cf)
            for k in keys:
                if k not in AREAS:
                    print(f"[FAIL] --what 只能是 story、dd、ts：{k}")
                    return 2
                if k not in cf:
                    print(f"[FAIL] {t} 没有{ {'story': '需求卡', 'dd': '详设', 'ts': '测试规格'}[k] }")
                    return 1
                files.append(cf[k])
        else:
            p = (root / t) if not pathlib.Path(t).is_absolute() else pathlib.Path(t)
            if not p.is_file():
                print(f"[FAIL] 文件不存在：{t}")
                return 1
            files.append(p)
    bad = 0
    for p in files:
        msg = set_state(p, "已确认" + (INCR_SUFFIX if is_increment_card(p) else ""), note)
        bad += msg.startswith("[FAIL]")
        print(msg)
    return 1 if bad else 0


def cmd_finish(root: pathlib.Path, sid: str, note: str) -> int:
    cf = card_files(root, sid)
    if "story" not in cf:
        print(f"[FAIL] 找不到 {sid} 的需求卡")
        return 1
    problems = []
    state = get_state(cf["story"])
    if not state.startswith(("已确认", "已完成")):
        problems.append(f"{cf['story'].name} 状态是「{state}」，需求卡尚未确认")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    from workflow_checks import wb_items, wb_open, wb_deferred, wb_due_at_source, wb_invalid, WB_RE, case_table, is_increment
    incr = is_increment(rd(cf["story"]))
    for k in ("dd", "ts"):
        if k in cf and not get_state(cf[k]).startswith("已确认"):
            problems.append(f"{cf[k].name} 状态是「{get_state(cf[k])}」，不是「已确认」")
        elif k not in cf and not incr:
            problems.append(f"没有{'详设' if k == 'dd' else '测试规格'}（增量卡除外）")
    m = STORY_RE.fullmatch(sid)
    for it in wb_items(root):
        w = WB_RE.match(it["id"])
        outgoing = w.group(1, 2) == m.group(1, 2)
        target = STORY_RE.search(it["target_card"])
        incoming = target is not None and target.group(0) == sid
        if not (outgoing or incoming) or not wb_open(root, it):
            continue
        if not outgoing and wb_deferred(root, it, by_target=False):
            continue
        why = wb_invalid(root, it)
        if why:
            problems.append(f"回写候选 {it['id']} 永远关不掉：{why}")
        elif incoming or wb_due_at_source(root, it):
            problems.append(f"回写候选 {it['id']}（{it['target_card']} {it['kind']}）还没关，来源 {it['source']}")
    ct = case_table(root, sid)
    if ct is not None:
        text = ct[1]                              # 只查 §2（含 §2.1 反证表）/ 增量卡「测试用例」一节；变更记录里的旧方法名不算
        lost = missing_cases(root, text)
        if lost:
            problems.append(f"{ct[0].name} 里写的这些用例在代码里找不到（改了方法名要同步改文档）：" + "、".join(lost))
    if problems:
        print("[FAIL] 还不能标「已完成」：\n  " + "\n  ".join(problems))
        return 1
    print(set_state(cf["story"], "已完成", note))
    return 0


CASE_RE = re.compile(r"`?([A-Z][A-Za-z0-9_]*(?:\.[A-Z][A-Za-z0-9_]*)*)#([a-z_][A-Za-z0-9_]*)`?")
SKIP_DIRS = {".git", "target", "build", "node_modules", "AI-Native", "docs", ".idea", ".gradle", "out"}


def missing_cases(root: pathlib.Path, text: str) -> list[str]:
    """文档表格里写的「测试类#方法」，在项目源码里找不到同名类文件、或类文件里没有这个方法的。"""
    cases = []
    cols: list[int] | None = None                 # 当前表格里「用例 / 测试类」那几列；表头没有这类列时整行都看
    for line in text.split("\n"):
        t = line.strip()
        if not t.startswith("|"):
            cols = None
            continue
        cells = [c.strip() for c in t.strip("|").split("|")]
        if cols is None:                          # 表头行：只认以「用例」「测试类」开头的列（「为什么会红（…和其他用例不同…）」不算）
            hit = [i for i, c in enumerate(cells) if c.startswith(("用例", "测试类"))]
            cols = hit or list(range(len(cells)))
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        for i in cols:                            # 只看用例列：预期、说明里的「类#成员」是属性引用，不是测试方法
            for c, meth in CASE_RE.findall(cells[i] if i < len(cells) else ""):
                if f"{c}#{meth}" not in cases:
                    cases.append(f"{c}#{meth}")
    if not cases:
        return []
    files: dict[str, list[pathlib.Path]] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            stem, ext = os.path.splitext(fn)
            if ext in (".java", ".kt", ".groovy", ".scala"):
                files.setdefault(stem, []).append(pathlib.Path(dirpath) / fn)
    lost = []
    for case in cases:
        c, meth = case.split("#")
        srcs = files.get(c.split(".")[0], [])     # 嵌套测试类 OrderIT.Dup#x 到外层类文件 OrderIT 里找
        if not any(re.search(rf"\b{re.escape(meth)}\s*\(", rd(f)) for f in srcs):
            lost.append(case)
    return lost


def cmd_reserve_bf(root: pathlib.Path, sid: str, size: int, more: bool = False) -> int:
    if not STORY_RE.fullmatch(sid):
        print(f"[FAIL] 卡号要写成 STORY-E{{nn}}-{{序号}}，收到「{sid}」")
        return 1
    if size < 1:
        print("[FAIL] --size 必须是正整数")
        return 1
    p = root / "AI-Native" / "backend" / "standards" / "base-integration.md"
    if not p.is_file():
        print(f"[FAIL] 找不到 {p.relative_to(root)}")
        return 1
    # 锁独立文件，原子替换事实表时锁仍有效。关闭句柄释放锁，不能删除仍有等待者的锁文件。
    key = hashlib.sha1(os.path.normcase(str(p.resolve())).encode()).hexdigest()[:12]
    lock_path = pathlib.Path(tempfile.gettempdir()) / f"ai-native-bf-{key}.lock"
    try:
        with lock_path.open("a+b") as lock:
            if os.name == "nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX)
            return _reserve_bf(p.resolve(), sid, size, more)
    except OSError as exc:
        print(f"[FAIL] {sid} 无法锁定或更新事实表，请核对预留记录后重试：{exc}")
        return 1


def _reserve_bf(p: pathlib.Path, sid: str, size: int, more: bool) -> int:
    text = rd(p)
    if "## 基座事实表" not in text:
        print("[FAIL] base-integration.md 里没有「基座事实表」一节（基座接入规范不适用时不用预留）")
        return 1
    used = [int(x) for x in BF_RE.findall(text)]
    ranges = [(int(a), int(b)) for a, b in re.findall(r"^\|\s*BF-(\d+)\s*[～~]\s*BF-(\d+)\s*\|", text, re.M)]
    for a, b in ranges:
        used.append(b)
    mine = re.findall(rf"^\|\s*BF-(\d+)\s*[～~]\s*BF-(\d+)\s*\|\s*{sid}(?!\d)[^|\n]*\|", text, re.M)
    if mine and not more:
        got = "、".join(f"BF-{a}～BF-{b}" for a, b in mine)
        print(f"[OK] {sid} 已经预留过 {got}，不重复预留（号段用完加 --more 再追加一段）")
        return 0
    start = (max(used) if used else 0) + 1
    end = start + size - 1
    row = f"| BF-{start:02d}～BF-{end:02d} | {sid}{'（追加）' if mine else ''} | {dt.date.today().isoformat()} |"
    if "### 编号预留" not in text:
        anchor = text.find("<!-- /project:reserve -->")       # 放在项目段落里，模板升级时原样保留
        if anchor < 0:
            anchor = text.find("## 基座接入冒烟")
        if anchor < 0:      # 改名前接入的项目，这一节还叫「行走骨架」
            anchor = text.find("## 行走骨架")
        block = ("### 编号预留\n\n> 几张卡并行时，每张卡开工前用 `card_ops.py reserve-bf` 预留一段编号，本卡新事实只用自己号段里的号，"
                 "用不完留空号，号段用完加 `--more` 追加；不手工往这张表加行。\n\n"
                 "| 号段 | 卡 | 预留日期 |\n|------|----|----------|\n" + row + "\n\n")
        text = text[:anchor] + block + text[anchor:] if anchor >= 0 else text.rstrip("\n") + "\n\n" + block
    else:
        i = text.find("### 编号预留")
        nxt = re.search(r"^#{2,3}\s|^<!-- /project:", text[i + 5:], re.M)
        end_i = i + 5 + nxt.start() if nxt else len(text)
        seg = text[i:end_i].rstrip("\n") + "\n" + row + "\n\n"
        text = text[:i] + seg + text[end_i:]
    # 同目录临时文件写完再替换，进程中断或写满磁盘时原表仍完整。
    fh = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=p.parent, delete=False)
    pending = pathlib.Path(fh.name)
    try:
        with fh:
            fh.write(text)
        shutil.copymode(p, pending)
        # Windows 上短暂的读句柄也可能阻止替换。只重试替换，不能重跑 --more。
        for attempt in range(6):
            try:
                os.replace(pending, p)
                break
            except PermissionError as exc:
                if getattr(exc, "winerror", None) not in (5, 32) or attempt == 5:
                    raise
                time.sleep(0.02 * 2 ** attempt)
    finally:
        pending.unlink(missing_ok=True)
    print(f"[OK] 给 {sid} 预留 BF-{start:02d}～BF-{end:02d}")
    return 0


def cmd_files(root: pathlib.Path, sid: str, stage: bool) -> int:
    r = subprocess.run(["git", "-C", str(root), "status", "--porcelain", "-uall"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("[FAIL] 不是 git 仓库")
        return 1
    m = STORY_RE.fullmatch(sid)
    if not m:
        print(f"[FAIL] 卡号要写成 STORY-E01-003 这样：{sid}")
        return 2
    mine, other, unknown = [], [], []
    for line in r.stdout.splitlines():
        path = line[3:].split(" -> ")[-1].strip('"')
        ids = {f"STORY-{a}-{b}" for a, b in STORY_RE.findall(pathlib.Path(path).name)}
        (mine if sid in ids else other if ids else unknown).append(path)
    for title, items in (("本卡的", mine), ("别的卡的", other), ("归属不明（代码、共享契约、事实表等，请自己判断）", unknown)):
        print(f"{title}（{len(items)}）：")
        for x in items:
            print(f"  {x}")
    if stage and mine:
        subprocess.run(["git", "-C", str(root), "add", "--", *mine], check=True)
        print(f"[OK] 已暂存本卡的 {len(mine)} 个文件（没有提交）")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="卡片杂活脚本")
    ap.add_argument("cmd", choices=["confirm", "finish", "reserve-bf", "files"])
    ap.add_argument("targets", nargs="+", help="卡号（STORY-E01-003）；confirm 也可以直接给文件路径")
    ap.add_argument("--root", help="项目根（默认按脚本位置推算）")
    ap.add_argument("--what", help="confirm：story,dd,ts 里选，逗号分隔（默认全部已存在的）")
    ap.add_argument("--note", help="confirm / finish：审查闭环记录的一句话摘要（必填）")
    ap.add_argument("--size", type=int, default=10, help="reserve-bf：预留几个号（默认 10）")
    ap.add_argument("--more", action="store_true", help="reserve-bf：本卡已有号段用完时再追加一段")
    ap.add_argument("--stage", action="store_true", help="files：暂存本卡的文件（默认只打印）")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root).resolve() if a.root else default_root()
    if a.cmd in ("confirm", "finish") and not a.note:
        ap.error(f"{a.cmd} 需要 --note（审查闭环记录摘要）")
    if a.cmd == "confirm":
        return cmd_confirm(root, a.targets, a.what, a.note)
    if a.cmd == "finish":
        return cmd_finish(root, a.targets[0], a.note)
    if a.cmd == "reserve-bf":                    # 给了几张卡就逐张预留，号段依次往后排；有一张失败退出码为 1
        return max([cmd_reserve_bf(root, t, a.size, a.more) for t in a.targets])
    return cmd_files(root, a.targets[0], a.stage)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
