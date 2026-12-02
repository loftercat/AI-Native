#!/usr/bin/env python3
"""Epic 卡解析、版本总览生成、Epic 编号门禁与进度指引（AI-Native 通用模板版）。

Epic 卡（docs/requirements/epics/EPIC-E{nn}-{slug}.md）是工件编号与目标版本的唯一事实源；
「是否已发布」直接以 git tag（v{目标版本}）为准，不手填 commit SHA，避免二次提交死循环。

用法：
    python AI-Native/backend/scripts/epic_registry.py --status  # 查看当前进度与下一步命令（新人入口）
    python AI-Native/backend/scripts/epic_registry.py --write   # 重新生成 docs/requirements/epics/README.md
    python AI-Native/backend/scripts/epic_registry.py --check   # 只校验（等价于 validate-skills.sh §4）
"""
from __future__ import annotations

import pathlib
import re
import subprocess
import sys
from dataclasses import dataclass, field

EPIC_ID = r"E\d{2}"
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
EPIC_FILE_RE = re.compile(rf"^EPIC-({EPIC_ID})-({SLUG})\.md$")
DELIVERY_STATES = ("规划中", "进行中", "已完成")
REQUIRED_FIELDS = ("编号", "名称", "slug", "状态", "交付状态", "前置 Epic", "目标版本")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
LEGACY_ID_RE = re.compile(r"\b20\d\d-S\d\d\b")
INDEX_NAME = "README.md"
INDEX_BANNER = "<!-- 自动生成：python AI-Native/backend/scripts/epic_registry.py --write；禁止手改 -->"

# 各工件目录内允许的文件名（{E} 会替换为目录对应的 Epic 编号）
DIR_PATTERNS = {
    "requirements": [
        rf"STORY-{{E}}-\d{{3}}-{SLUG}\.md",
        rf"STORY-FE-(?:{{E}}-)?\d{{3}}-{SLUG}\.md",
        r"README-{E}-交付计划\.md",
    ],
    "design": [
        rf"DD-STORY-{{E}}-\d{{3}}-{SLUG}\.md",
        rf"DD-FE-(?:{{E}}-)?\d{{3}}-{SLUG}\.md",
    ],
    "test-spec": [rf"TS-STORY-{{E}}-\d{{3}}-{SLUG}\.md"],
    "qa": [
        rf"AC-STORY-{{E}}-\d{{3}}-{SLUG}\.md",
        rf"tc-traceability-STORY-{{E}}-\d{{3}}\.csv",
        rf"FIX-{{E}}-\d{{3}}-{SLUG}\.md",
    ],
}
DP_PATTERN = rf"^DP-STORY-{{E}}-\d{{3}}-{SLUG}\.ya?ml$"
SUMMARY_PATTERN = re.compile(rf"^SUMMARY-STORY-({EPIC_ID})-\d{{3}}-{SLUG}\.md$")
SKIP_DIR_NAMES = {"epics", "_golden", "legacy", ".gitkeep"}


@dataclass
class Epic:
    path: pathlib.Path
    file_id: str
    file_slug: str
    fields: dict = field(default_factory=dict)
    releases: list = field(default_factory=list)

    def get(self, key: str) -> str:
        return clean(self.fields.get(key, ""))


def clean(value: str) -> str:
    return value.replace("`", "").replace("**", "").strip()


def semver(value: str) -> tuple:
    return tuple(int(x) for x in value.split("."))


def parse_epic(path: pathlib.Path) -> Epic | None:
    m = EPIC_FILE_RE.match(path.name)
    if not m:
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    epic = Epic(path=path, file_id=m.group(1), file_slug=m.group(2))
    head = text.split("\n## ", 1)[0]
    for line in head.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0] and cells[0] not in ("字段", "------"):
            epic.fields.setdefault(cells[0], "|".join(cells[1:]).strip())
    # 可选「发布记录 / 版本说明」小节（兼容 3 列「版本|标签/说明|摘要」与旧 5 列）
    sec = re.search(r"^##\s+\d+\.\s*(?:发布记录|版本说明)\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if sec:
        for line in sec.group(1).splitlines():
            if not line.strip().startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) < 3 or cells[0] in ("版本",) or set(cells[0]) <= set("-: "):
                continue
            if not any(cells):
                continue
            if len(cells) >= 5:
                epic.releases.append({"version": clean(cells[0]), "note": clean(cells[1]), "summary": cells[4]})
            else:
                epic.releases.append({"version": clean(cells[0]), "note": clean(cells[1]), "summary": cells[2]})
    return epic


def load_epics(docs: pathlib.Path) -> list[Epic]:
    epics_dir = docs / "requirements" / "epics"
    if not epics_dir.is_dir():
        return []
    out = []
    for p in sorted(epics_dir.glob("EPIC-*.md")):
        e = parse_epic(p)
        if e:
            out.append(e)
    return sorted(out, key=lambda e: e.file_id)


def render_index(epics: list[Epic]) -> str:
    """纯函数：仅由 Epic 卡内容决定，不混入动态 git tag（避免一打 tag 就导致 README 校验失败）。"""
    lines = [
        INDEX_BANNER,
        "",
        "# Epic 版本总览",
        "",
        "> 由各 Epic 卡自动生成，是只读视图；事实源是 `EPIC-E{nn}-*.md`，是否已发布以 `git tag v{目标版本}` 为准。",
        "> 查看实时发布状态与下一步操作：`python AI-Native/backend/scripts/epic_registry.py --status`。",
        "> 修改 Epic 卡后运行 `python AI-Native/backend/scripts/epic_registry.py --write` 重新生成；`validate-skills.sh` 比对不一致即 FAIL。",
        "",
        "| 编号 | 名称 | 交付状态 | 前置 Epic | 目标版本 | 版本说明 | Epic 卡 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for e in epics:
        latest = e.releases[-1] if e.releases else None
        note = latest["note"] if (latest and latest["note"]) else f"tag `v{e.get('目标版本')}`"
        lines.append(f"| `{e.file_id}` | {e.get('名称')} | {e.get('交付状态')} | "
                     f"{e.get('前置 Epic') or '—'} | `{e.get('目标版本')}` | {note} | [{e.path.name}](./{e.path.name}) |")
    rows = [(e, r) for e in epics for r in e.releases]
    if rows:
        lines += ["", "## 版本与补丁说明", "", "| Epic | 版本 | 标签 / 说明 | 摘要 |", "| --- | --- | --- | --- |"]
        for e, r in rows:
            lines.append(f"| `{e.file_id}` | `{r['version']}` | {r['note'] or '—'} | {r['summary'] or '—'} |")
    return "\n".join(lines) + "\n"


def _git(repo: pathlib.Path, *args: str) -> str | None:
    try:
        out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=10)
        if out.returncode == 0:
            return out.stdout
    except Exception:
        pass
    return None


def git_tags(repo: pathlib.Path) -> set[str]:
    out = _git(repo, "tag", "-l", "v*")
    return {line.strip() for line in out.splitlines() if line.strip()} if out else set()


def git_branch(repo: pathlib.Path) -> str:
    out = _git(repo, "branch", "--show-current")
    return out.strip() if (out and out.strip()) else "main"


def git_has_changes(repo: pathlib.Path) -> bool:
    out = _git(repo, "status", "--porcelain")
    return bool(out and out.strip())


def epic_story_progress(docs: pathlib.Path, eid: str) -> tuple[list[str], list[str]]:
    """返回 (所有后端 Story 编号列表, 表头状态为「已完成」的 Story 编号列表)。"""
    req_dir = docs / "requirements" / eid
    if not req_dir.is_dir():
        return [], []
    story_ids = []
    done = []
    for p in sorted(req_dir.glob(f"STORY-{eid}-*.md")):
        m = re.match(rf"^(STORY-{eid}-\d{{3}})-", p.name)
        if not m:
            continue
        sid = m.group(1)
        story_ids.append(sid)
        head = p.read_text(encoding="utf-8", errors="replace").split("\n## ", 1)[0]
        ms = re.search(r"^\|\s*状态\s*\|\s*([^|]+)\|", head, re.M)
        if ms and clean(ms.group(1)).startswith("已完成"):
            done.append(sid)
    return story_ids, done


def merged_into_other_release(epic: Epic) -> bool:
    return any("并入" in r.get("note", "") for r in epic.releases)


def gate(docs: pathlib.Path, repo: pathlib.Path, line_root: pathlib.Path | None = None):
    """返回 (errors, warnings)。docs = 项目根 docs/，repo = 项目根，line_root = AI-Native/backend。"""
    errs, warns = [], []
    rel = lambda p: str(p.relative_to(repo)).replace("\\", "/") if p.is_relative_to(repo) else str(p)

    # 1) 已废弃的全局迭代指针不得复活
    if line_root is not None:
        for legacy in (line_root / "config" / "current-sprint", line_root / "docs" / "agile" / "sprint-registry.yaml"):
            if legacy.exists():
                errs.append(f"  [FAIL] {rel(legacy)} 已废弃（工件编号以 Epic 卡为唯一事实源），请删除")

    if not docs.is_dir():
        return errs, warns
    epics = load_epics(docs)
    epics_dir = docs / "requirements" / "epics"
    tags = git_tags(repo)

    # 2) Epic 卡命名与表头
    if epics_dir.is_dir():
        for p in sorted(epics_dir.glob("*.md")):
            if p.name == INDEX_NAME:
                continue
            if p.name.startswith("EPIC-") and not EPIC_FILE_RE.match(p.name):
                errs.append(f"  [FAIL] {rel(p)} 命名应为 EPIC-E{{nn}}-{{slug}}.md")
            if p.name.startswith("JSD-"):
                m = re.match(rf"^JSD-EPIC-({EPIC_ID})-({SLUG})\.md$", p.name)
                if not m:
                    errs.append(f"  [FAIL] {rel(p)} 命名应为 JSD-EPIC-E{{nn}}-{{slug}}.md")
                elif not any(e.file_id == m.group(1) and e.file_slug == m.group(2) for e in epics):
                    errs.append(f"  [FAIL] {rel(p)} 找不到同编号同 slug 的 Epic 卡")
    ids = [e.file_id for e in epics]
    for i, eid in enumerate(ids, start=1):
        if eid != f"E{i:02d}":
            errs.append(f"  [FAIL] Epic 编号须从 E01 连续递增且不重复：实际序列 {', '.join(ids)}")
            break
    in_progress = []
    for e in epics:
        missing = [k for k in REQUIRED_FIELDS if not e.get(k)]
        if missing:
            errs.append(f"  [FAIL] {rel(e.path)} 表头缺字段：{'、'.join(missing)}")
        if e.get("编号") and e.get("编号") != e.file_id:
            errs.append(f"  [FAIL] {rel(e.path)} 表头编号 {e.get('编号')} ≠ 文件名编号 {e.file_id}")
        if e.get("slug") and e.get("slug") != e.file_slug:
            errs.append(f"  [FAIL] {rel(e.path)} 表头 slug {e.get('slug')} ≠ 文件名 slug {e.file_slug}")
        state = e.get("交付状态")
        if state and state not in DELIVERY_STATES:
            errs.append(f"  [FAIL] {rel(e.path)} 交付状态「{state}」不在 {'/'.join(DELIVERY_STATES)} 内（发布状态由 git tag 判定，不再维护「已发布」）")
        if state == "进行中":
            in_progress.append(e.file_id)
        ver = e.get("目标版本")
        if ver and not SEMVER_RE.match(ver):
            errs.append(f"  [FAIL] {rel(e.path)} 目标版本「{ver}」不是 x.y.z")
        pre = e.get("前置 Epic")
        for ref in re.findall(EPIC_ID, pre):
            if ref not in ids or ref >= e.file_id:
                errs.append(f"  [FAIL] {rel(e.path)} 前置 Epic {ref} 不存在或不早于本 Epic")
    if len(in_progress) > 1:
        errs.append(f"  [FAIL] 同时有多个「进行中」Epic：{', '.join(in_progress)}（同一时刻最多 1 个「进行中」Epic）")

    # 2b) 目标版本：重复 FAIL；不随编号递增 WARN（「规划中」Epic 允许调整执行顺序）
    by_ver = {}
    for e in epics:
        if SEMVER_RE.match(e.get("目标版本")):
            by_ver.setdefault(e.get("目标版本"), []).append(e.file_id)
    for ver, owners in by_ver.items():
        if len(owners) > 1:
            errs.append(f"  [FAIL] 目标版本 {ver} 被多个 Epic 重复使用：{', '.join(owners)}（一个 Epic 对应一个目标版本）")
    versioned = [(e.file_id, semver(e.get("目标版本"))) for e in epics if SEMVER_RE.match(e.get("目标版本"))]
    for (a, va), (b, vb) in zip(versioned, versioned[1:]):
        if vb <= va:
            warns.append(f"  [WARN] 目标版本未随编号递增：{a}={'.'.join(map(str, va))} → {b}={'.'.join(map(str, vb))}（如属有意调整执行顺序请忽略）")

    # 2c) 前置 Epic 状态 / tag 提醒 + 进行中 Epic 收尾提醒（均 WARN，不阻断）
    by_id = {e.file_id: e for e in epics}
    for eid in in_progress:
        cur_epic = by_id[eid]
        for ref in re.findall(EPIC_ID, cur_epic.get("前置 Epic")):
            if ref not in by_id:
                continue
            pre_epic = by_id[ref]
            pre_state = pre_epic.get("交付状态")
            pre_ver = pre_epic.get("目标版本")
            if pre_state != "已完成":
                warns.append(f"  [WARN] {eid} 已进行中，但前置 Epic {ref} 交付状态={pre_state}")
            elif pre_ver and f"v{pre_ver}" not in tags and not merged_into_other_release(pre_epic):
                warns.append(f"  [WARN] {eid} 已进行中，但前置 Epic {ref} 尚未打 tag v{pre_ver}（建议先提交并打 tag；如已并入他版可忽略）")
        all_stories, passed_stories = epic_story_progress(docs, eid)
        if all_stories and len(passed_stories) == len(all_stories):
            warns.append(
                f"  [WARN] {eid} 全部 {len(all_stories)} 张 Story 均已完成，可收尾："
                f"将交付状态改为「已完成」→ epic_registry.py --write → 提交并打 tag v{cur_epic.get('目标版本')}"
            )

    # 2d) 自适应 Maven <revision> 校验：仅当根/一级 POM 声明了 <revision>x.y.z-SNAPSHOT</revision> 时校验
    current = next((by_id[i] for i in in_progress), None)
    if current is None:
        done = [e for e in epics if e.get("交付状态") == "已完成"]
        current = done[-1] if done else None
    if current is not None and SEMVER_RE.match(current.get("目标版本")):
        expected = f"{current.get('目标版本')}-SNAPSHOT"
        for pom in [repo / "pom.xml"] + sorted(repo.glob("*/pom.xml")):
            if not pom.exists():
                continue
            m = re.search(r"<revision>\s*(\d+\.\d+\.\d+-SNAPSHOT)\s*</revision>",
                          pom.read_text(encoding="utf-8", errors="replace"))
            if m and m.group(1) != expected:
                errs.append(f"  [FAIL] {rel(pom)} <revision>={m.group(1)}，应为 {expected}（当前 Epic {current.file_id} 的目标版本；"
                            f"Epic 开始时推进 revision，发布由 CI/Tag 流水线按 {current.get('目标版本')} 执行）")

    # 2e) OpenAPI 契约 info.version 须为干净的 x.y.z，且不高于当前最大 Epic 目标版本
    api_dir = docs / "api"
    max_ver = max((semver(e.get("目标版本")) for e in epics if SEMVER_RE.match(e.get("目标版本"))), default=None)
    if api_dir.is_dir():
        for spec in sorted(api_dir.glob("*/openapi.yaml")):
            head = "\n".join(spec.read_text(encoding="utf-8", errors="replace").splitlines()[:30])
            m = re.search(r"^\s+version:\s*[\"']?([^\"'\s#]+)", head, re.M)
            if not m:
                errs.append(f"  [FAIL] {rel(spec)} 缺 info.version")
            elif not SEMVER_RE.match(m.group(1)):
                errs.append(f"  [FAIL] {rel(spec)} info.version={m.group(1)} 不是干净的 x.y.z（禁止带 -Snn 等后缀；见 openapi-conventions.md）")
            elif max_ver is not None and semver(m.group(1)) > max_ver:
                errs.append(f"  [FAIL] {rel(spec)} info.version={m.group(1)} 高于当前最大 Epic 目标版本 {'.'.join(map(str, max_ver))}")

    # 3) HLD 命名
    hld_dir = docs / "design" / "epics"
    if hld_dir.is_dir():
        for p in sorted(hld_dir.glob("*.md")):
            m = re.match(rf"^HLD-EPIC-({EPIC_ID})-({SLUG})\.md$", p.name)
            if not m:
                errs.append(f"  [FAIL] {rel(p)} 命名应为 HLD-EPIC-E{{nn}}-{{slug}}.md")
            elif not any(e.file_id == m.group(1) and e.file_slug == m.group(2) for e in epics):
                errs.append(f"  [FAIL] {rel(p)} 找不到同编号同 slug 的 Epic 卡")

    # 3b) 禁止在 docs/reviews/ 落盘任何审查报告文件（审查全部在对话/消息内闭环）
    rev_root = docs / "reviews"
    if rev_root.is_dir():
        for f in sorted(rev_root.rglob("*")):
            if f.is_file() and f.name != ".gitkeep" and "_golden" not in f.parts:
                errs.append(f"  [FAIL] {rel(f)} 禁止落盘审查报告（审查已在对话/消息内闭环，请删除 docs/reviews/ 下的文件）")

    # 4) 工件目录 / 文件命名 / Story 表头
    stories = set()
    req = docs / "requirements"
    for d in sorted(req.iterdir()) if req.is_dir() else []:
        if d.is_dir() and re.fullmatch(EPIC_ID, d.name):
            stories.update(m.group(1) for p in d.glob("STORY-*.md")
                           if (m := re.match(rf"^(STORY-{EPIC_ID}-\d{{3}})-", p.name)))
    for area in ("requirements", "design", "test-spec", "qa"):
        base = docs / area
        if not base.is_dir():
            continue
        for d in sorted(base.iterdir()):
            if (
                not d.is_dir()
                or d.name in SKIP_DIR_NAMES
                or (area == "qa" and d.name == "data-profiles")
                or (area == "design" and d.name == "summaries")
            ):
                continue
            if not re.fullmatch(EPIC_ID, d.name):
                errs.append(f"  [FAIL] {rel(d)}/ 目录名应为 Epic 编号 E{{nn}}")
                continue
            if d.name not in ids:
                errs.append(f"  [FAIL] {rel(d)}/ 没有对应的 Epic 卡 EPIC-{d.name}-*.md")
            pats = [re.compile("^" + p.replace("{E}", d.name) + "$") for p in DIR_PATTERNS.get(area, [])]
            for f in sorted(d.rglob("*")):
                if not f.is_file() or f.name == ".gitkeep":
                    continue
                if pats and not any(p.match(f.name) for p in pats):
                    errs.append(f"  [FAIL] {rel(f)} 命名不符合 {area}/{d.name}/ 约定（见 rules/card-naming-conventions.md）")
                for other in set(re.findall(rf"(?:STORY|FIX)-({EPIC_ID})-", f.name)):
                    if other != d.name:
                        errs.append(f"  [FAIL] {rel(f)} 文件名编号 {other} 与所在目录 {d.name} 不一致")
                ref = re.search(rf"(STORY-{EPIC_ID}-\d{{3}})(?:-|\.)", f.name)
                if ref and area != "requirements" and ref.group(1) not in stories:
                    errs.append(f"  [FAIL] {rel(f)} 引用的 {ref.group(1)} 在 docs/requirements/{d.name}/ 中不存在")
                if area == "requirements" and f.name.startswith("STORY-") and not f.name.startswith("STORY-FE-"):
                    head = f.read_text(encoding="utf-8", errors="replace").split("\n## ", 1)[0]
                    m = re.search(r"^\|\s*Epic\s*\|\s*([^|]+)\|", head, re.M)
                    if not m:
                        errs.append(f"  [FAIL] {rel(f)} 表头缺「| Epic | E{{nn}} |」")
                    elif clean(m.group(1)) != d.name:
                        errs.append(f"  [FAIL] {rel(f)} 表头 Epic={clean(m.group(1))} 与所在目录 {d.name} 不一致")
                if area in ("requirements", "design", "test-spec", "qa") and f.suffix == ".md":
                    hit = LEGACY_ID_RE.search(f.read_text(encoding="utf-8", errors="replace"))
                    if hit:
                        warns.append(f"  [WARN] {rel(f)} 仍含旧迭代号 {hit.group(0)}（已改用 Epic 编号）")
    # 4b) docs/qa/data-profiles/E{nn}/
    dp_root = docs / "qa" / "data-profiles"
    if dp_root.is_dir():
        for d in sorted(dp_root.iterdir()):
            if not d.is_dir() or d.name in SKIP_DIR_NAMES:
                continue
            if not re.fullmatch(EPIC_ID, d.name):
                errs.append(f"  [FAIL] {rel(d)}/ 目录名应为 Epic 编号 E{{nn}}")
                continue
            if d.name not in ids:
                errs.append(f"  [FAIL] {rel(d)}/ 没有对应的 Epic 卡 EPIC-{d.name}-*.md")
            dp_re = re.compile(DP_PATTERN.replace("{E}", d.name))
            for f in sorted(d.rglob("*")):
                if f.is_file() and f.name != ".gitkeep" and not dp_re.match(f.name):
                    errs.append(f"  [FAIL] {rel(f)} 命名不符合 qa/data-profiles/{d.name}/ 约定")
    # 4c) docs/design/summaries/（可选实现汇总：仅允许 SUMMARY-STORY-E{nn}-xxx-{slug}.md，严禁塞入 DD/REVIEW/杂项）
    sum_root = docs / "design" / "summaries"
    if sum_root.is_dir():
        for p in sorted(sum_root.rglob("*")):
            if p.is_dir():
                errs.append(f"  [FAIL] {rel(p)}/ docs/design/summaries/ 下不允许子目录（平铺存放 SUMMARY-STORY-E{{nn}}-xxx-{{slug}}.md）")
                continue
            if p.name == ".gitkeep":
                continue
            m = SUMMARY_PATTERN.match(p.name)
            if not m:
                errs.append(f"  [FAIL] {rel(p)} 命名须为 SUMMARY-STORY-E{{nn}}-{{序号}}-{{slug}}.md（严禁向 summaries/ 放入 DD、审查报告或杂项文件）")
                continue
            eid = m.group(1)
            if eid not in ids:
                errs.append(f"  [FAIL] {rel(p)} 引用的 Epic {eid} 没有对应的 Epic 卡 EPIC-{eid}-*.md")
            ref = re.match(rf"^SUMMARY-(STORY-{EPIC_ID}-\d{{3}})-", p.name)
            if ref and ref.group(1) not in stories:
                errs.append(f"  [FAIL] {rel(p)} 引用的 {ref.group(1)} 在 docs/requirements/{eid}/ 中不存在")
            hit = LEGACY_ID_RE.search(p.read_text(encoding="utf-8", errors="replace"))
            if hit:
                warns.append(f"  [WARN] {rel(p)} 仍含旧迭代号 {hit.group(0)}（已改用 Epic 编号）")
    for p in docs.rglob("*"):
        if "_golden" not in p.parts and LEGACY_ID_RE.search(p.name):
            errs.append(f"  [FAIL] {rel(p)} 文件/目录名仍含旧迭代号（应改为 Epic 编号）")
    arch = docs / "archive"
    if arch.is_dir():
        for p in arch.glob("*.md"):
            m = re.match(rf"^ARCHIVE-({EPIC_ID})-summary\.md$", p.name)
            if not m or m.group(1) not in ids:
                errs.append(f"  [FAIL] {rel(p)} 命名应为 ARCHIVE-E{{nn}}-summary.md 且 Epic 卡存在")

    # 5) 版本总览一致
    if epics:
        idx = epics_dir / INDEX_NAME
        expected = render_index(epics)
        if not idx.exists():
            errs.append(f"  [FAIL] 缺 {rel(idx)}（运行 python AI-Native/backend/scripts/epic_registry.py --write 生成）")
        elif idx.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") != expected:
            errs.append(f"  [FAIL] {rel(idx)} 与 Epic 卡不一致（运行 epic_registry.py --write 重新生成，禁止手改）")
    return errs, warns


def format_status(docs: pathlib.Path, repo: pathlib.Path) -> str:
    """实时汇总 Epic 进度、git tag 状态与下一步建议（新人/Agent 入口）。"""
    epics = load_epics(docs)
    tags = git_tags(repo)
    dirty = git_has_changes(repo)
    branch = git_branch(repo)
    lines = ["=== Epic 进度与发布状态 ==="]
    if not epics:
        lines.append("尚无 Epic 卡。下一步：起草 docs/requirements/epics/EPIC-E01-{slug}.md（目标版本 0.1.0）。")
        return "\n".join(lines)

    for e in epics:
        ver = e.get("目标版本")
        tag = f"v{ver}"
        all_s, passed_s = epic_story_progress(docs, e.file_id)
        story_txt = f"Story {len(passed_s)}/{len(all_s)} 已完成" if all_s else "未拆 Story"
        if tag in tags:
            rel_txt = f"已打 tag {tag}"
        elif merged_into_other_release(e):
            rel_txt = "已并入他版发布"
        else:
            rel_txt = f"未打 tag {tag}"
        lines.append(f"  {e.file_id} | {e.get('交付状态'):3s} | 目标 {ver} | {story_txt} | {rel_txt} | {e.get('名称')}")

    lines.append("")
    lines.append("=== 下一步建议 ===")
    in_prog = [e for e in epics if e.get("交付状态") == "进行中"]
    if in_prog:
        e = in_prog[0]
        ver = e.get("目标版本")
        all_s, passed_s = epic_story_progress(docs, e.file_id)
        if not all_s:
            lines.append(f"- {e.file_id} 进行中，尚未拆 Story：按需跑 JSD → HLD → story-splitting。")
        elif len(passed_s) < len(all_s):
            todo = [s for s in all_s if s not in passed_s]
            lines.append(f"- {e.file_id} 进行中（{len(passed_s)}/{len(all_s)} 已完成），下一张待推进：{todo[0]}。")
        else:
            lines.append(f"- {e.file_id} 全部 {len(all_s)} 张 Story 已完成，可以收尾发版（一次提交即可完成）：")
            lines.append(f"  1) 将 {e.path.name} 的「交付状态」改为「已完成」，运行：python AI-Native/backend/scripts/epic_registry.py --write")
            lines.append("  2) 确认全量构建/测试与 bash AI-Native/backend/scripts/validate-skills.sh --quiet-tick 全绿")
            lines.append(f"  3) 人工确认后一次提交并打 tag：git commit -m \"feat({e.file_id.lower()}): ...\" ; git tag v{ver} ; git push origin {branch} --tags")
    else:
        untagged = [e for e in epics if e.get("交付状态") == "已完成"
                    and f"v{e.get('目标版本')}" not in tags and not merged_into_other_release(e)]
        if untagged:
            e = untagged[-1]
            ver = e.get("目标版本")
            lines.append(f"- {e.file_id} 已完成，但 git tag v{ver} 尚未创建" + ("（工作区有未提交改动）" if dirty else "") + "：")
            lines.append(f"  1) 确认门禁全绿后提交：git add -A ; git commit -m \"feat({e.file_id.lower()}): 完成 {e.get('名称') or e.file_slug}\"")
            lines.append(f"  2) 打 tag 并推送（触发发版 {ver}）：git tag v{ver} ; git push origin {branch} --tags")
            lines.append(f"  3) 若涉及前端 OpenAPI 契约且前端已接入工作流，推送后按需重发 api-handoff（VERSION 填 v{ver}）；无需再回改本仓文档。")
        else:
            planned = [e for e in epics if e.get("交付状态") == "规划中"]
            if planned:
                e = planned[0]
                lines.append(f"- 下一个已规划 Epic：{e.file_id}（{e.get('名称')}，目标版本 {e.get('目标版本')}）")
                lines.append(f"  将其交付状态改为「进行中」，运行 epic_registry.py --write（若使用 Maven ${{revision}}，同步推进到 {e.get('目标版本')}-SNAPSHOT）。")
            else:
                next_num = len(epics) + 1
                last_ver = max((semver(e.get("目标版本")) for e in epics if SEMVER_RE.match(e.get("目标版本"))), default=(0, 0, 0))
                next_ver = f"{last_ver[0]}.{last_ver[1] + 1}.0"
                lines.append(f"- 当前所有 Epic 已完成并打 tag，可开启新 Epic：E{next_num:02d}（建议目标版本 {next_ver}）：")
                lines.append(f"  用 journey-scenario-design / high-level-design 起草 EPIC-E{next_num:02d}-{{slug}}.md，确认后运行 --write。")
    return "\n".join(lines)


def _project_paths():
    line_root = pathlib.Path(__file__).resolve().parent.parent  # AI-Native/backend
    repo = line_root.parent.parent
    return line_root, repo, repo / "docs"


def main(argv):
    line_root, repo, docs = _project_paths()
    if "--status" in argv:
        print(format_status(docs, repo))
        return 0
    if "--write" in argv:
        epics = load_epics(docs)
        out = docs / "requirements" / "epics" / INDEX_NAME
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_index(epics), encoding="utf-8", newline="\n")
        print(f"written {out.relative_to(repo)} ({len(epics)} epics)")
        return 0
    errs, warns = gate(docs, repo, line_root)
    for m in errs + warns:
        print(m)
    print("FAILED" if errs else "PASSED")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
