#!/usr/bin/env python3
"""Epic 卡解析、版本总览生成、Epic 编号门禁与进度指引（AI-Native 通用模板版）。

Epic 卡（docs/requirements/epics/EPIC-E{nn}-{slug}.md）是工件编号与目标版本的唯一事实源；
「是否已发布」直接以 git tag 为准，不手填 commit SHA，避免二次提交死循环。

支持三种发布模式（在 architecture/system-landscape.md §5.4 P-1 声明，缺省 unified）：
- unified       : 全仓统一版本（底座库 / 单体仓 / 一服务一仓），根 POM <revision> 随 Epic 推进，
                  全局最多 1 个「进行中」Epic，tag 为 v{x.y.z}
- per-service   : 多服务混仓独立版本，严禁随业务 Epic 改根/共享父 POM 或 BOM 版本（改动直接 FAIL 阻断），
                  服务集合互不相交时允许多个 Epic 并行「进行中」（同服务冲突或涉及父 POM 升级 FAIL），
                  仅按各活跃 Epic「发布服务版本」校验受影响服务及子模块 POM 与服务级 tag（{service}/v{x.y.z}）
- milestone-only: 多服务混仓固定 POM 版本（纯镜像发布），严禁随业务 Epic 改根/共享父 POM 或 BOM 版本（改动直接 FAIL 阻断），
                  显式声明且服务集合互不相交时允许多个 Epic 并行，跳过全部 POM <revision> 校验，打里程碑 tag（v{x.y.z}）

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
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field

EPIC_ID = r"E\d{2}"
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
EPIC_FILE_RE = re.compile(rf"^EPIC-({EPIC_ID})-({SLUG})\.md$")
DELIVERY_STATES = ("规划中", "进行中", "已完成")
REQUIRED_FIELDS = ("编号", "名称", "slug", "状态", "交付状态", "前置 Epic", "目标版本")
RELEASE_MODES = ("unified", "per-service", "milestone-only")
SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")
SNAPSHOT_RE = re.compile(r"^(\d+\.\d+\.\d+)-SNAPSHOT$")
SERVICE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
LEGACY_ID_RE = re.compile(r"\b20\d\d-S\d\d\b")
INDEX_NAME = "README.md"
INDEX_BANNER = "<!-- 自动生成：python AI-Native/backend/scripts/epic_registry.py --write；禁止手改 -->"

# 各工件目录内允许的文件名（{E} 会替换为目录对应的 Epic 编号）
DIR_PATTERNS = {
    "requirements": [
        rf"STORY-{{E}}-\d{{3}}-{SLUG}\.md",
        rf"STORY-FE-(?:{{E}}-)?\d{{3}}-{SLUG}\.md",
        r"README-{E}-交付计划\.md",
        r"RUN-{E}\.md",                 # 运行台账（主会话续跑记录）
    ],
    "design": [
        rf"DD-STORY-{{E}}-\d{{3}}-{SLUG}\.md",
        rf"DD-FE-(?:{{E}}-)?\d{{3}}-{SLUG}\.md",
    ],
    "test-spec": [
        rf"TS-STORY-{{E}}-\d{{3}}-{SLUG}\.md",
        r"IT-CROSS-{E}\.md",            # 跨卡测试清单（integration-test-design 复核时登记）
    ],
    "qa": [
        rf"AC-STORY-{{E}}-\d{{3}}-{SLUG}\.md",
        rf"tc-traceability-STORY-{{E}}-\d{{3}}\.csv",
        rf"FIX-{{E}}-\d{{3}}-{SLUG}\.md",
        r"CI-COVERED-{E}\.md",          # workflow_checks.py covered 生成的自动化覆盖汇总
        r"QA-SUMMARY-{E}\.md",          # Epic 级验收汇总（qa-acceptance-case-design）
    ],
}
DP_PATTERN = rf"^DP-STORY-{{E}}-\d{{3}}-{SLUG}\.ya?ml$"
SUMMARY_PATTERN = re.compile(rf"^SUMMARY-STORY-({EPIC_ID})-\d{{3}}-{SLUG}\.md$")
SKIP_DIR_NAMES = {"_golden", "legacy", ".gitkeep"}
EMPTY_SVC_TOKENS = {"", "—", "-", "无", "n/a", "[tbd]", "tbd", "待定"}
EXPLICIT_NONE_TOKENS = {"无", "—", "-", "n/a"}
SHARED_POM_SUFFIXES = ("-parent", "-bom", "-dependencies")


@dataclass
class Epic:
    path: pathlib.Path
    file_id: str
    file_slug: str
    fields: dict = field(default_factory=dict)
    releases: list = field(default_factory=list)

    def get(self, key: str) -> str:
        return clean(self.fields.get(key, ""))


@dataclass
class PomInfo:
    proj_ver: str | None = None
    rev_prop: str | None = None
    parent_ver: str | None = None
    parent_artifact_id: str | None = None
    artifact_id: str | None = None
    packaging: str | None = None
    modules: list[str] = field(default_factory=list)
    parse_err: str | None = None


def clean(value: str) -> str:
    return value.replace("`", "").replace("**", "").strip()


def semver(value: str) -> tuple:
    return tuple(int(x) for x in value.split("."))


def _split_md_row(line: str) -> list[str]:
    """按未转义的 `|` 切分 Markdown 表格行，保留单元格内 `\\|` 转义符。"""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith(r"\|"):
        s = s[:-1]
    return [c.replace(r"\|", "|").strip() for c in re.split(r"(?<!\\)\|", s)]


def detect_release_mode(line_root: pathlib.Path | None) -> tuple[str, str | None]:
    """从 architecture/system-landscape.md §5.4 P-1 的「当前结论」列解析发布模式。

    返回 (mode, error_msg)。未声明或 [TBD] 时默认 unified（100% 兼容现有项目）。
    """
    if line_root is None:
        return "unified", None
    landscape = line_root / "architecture" / "system-landscape.md"
    if not landscape.is_file():
        return "unified", None
    text = landscape.read_text(encoding="utf-8", errors="replace")
    sec_m = re.search(r"^###\s+5\.4\b.*?(?=^##\s|^###\s+5\.[5-9]|\Z)", text, re.M | re.S)
    scope = sec_m.group(0) if sec_m else text
    for line in scope.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = _split_md_row(line)
        # 兼容模板 4 列（含备选方案提纲）与接入后精简的 3 列（编号 | 选型项 | 当前结论）
        if len(cells) < 3:
            continue
        if clean(cells[0]) != "P-1":
            continue
        conclusion = clean(cells[-1])
        m = re.search(r"发布模式\s*[:：]\s*([^\s，。；,;（）()]+)", conclusion)
        if not m:
            return "unified", None
        raw = clean(m.group(1))
        if raw.upper() in ("[TBD]", "TBD"):
            return "unified", None
        val = raw.lower()
        if val in RELEASE_MODES:
            return val, None
        return "unified", (
            f"  [FAIL] architecture/system-landscape.md §5.4 P-1 发布模式「{raw}」无效"
            f"（仅允许：{' / '.join(RELEASE_MODES)}）"
        )
    return "unified", None


def parse_service_versions(raw: str) -> tuple[list[tuple[str, str]], list[str]]:
    """解析「发布服务版本」字段，如 'order-service@1.2.0, bff-admin@0.5.0'。"""
    val = clean(raw)
    if val.lower() in EMPTY_SVC_TOKENS:
        return [], []
    pairs: list[tuple[str, str]] = []
    bad: list[str] = []
    seen: set[str] = set()
    parts = [clean(tok) for tok in re.split(r"[,，、;；]+", val) if clean(tok)]
    if not parts:
        return [], [val]
    for item in parts:
        if "@" not in item:
            bad.append(item)
            continue
        svc, ver = [x.strip() for x in item.split("@", 1)]
        if not SERVICE_NAME_RE.match(svc) or not SEMVER_RE.match(ver):
            bad.append(item)
            continue
        if svc in seen:
            bad.append(f"{item}(服务重复)")
            continue
        seen.add(svc)
        pairs.append((svc, ver))
    return pairs, bad


def parse_service_list(raw: str) -> tuple[list[str], list[str]]:
    """解析 milestone-only 模式的「涉及服务」字段，如 'order-service, bff-admin'。"""
    val = clean(raw)
    if val.lower() in EMPTY_SVC_TOKENS:
        return [], []
    svcs: list[str] = []
    bad: list[str] = []
    seen: set[str] = set()
    parts = [clean(tok) for tok in re.split(r"[,，、;；]+", val) if clean(tok)]
    if not parts:
        return [], [val]
    for item in parts:
        if not SERVICE_NAME_RE.match(item):
            bad.append(item)
            continue
        if item in seen:
            continue
        seen.add(item)
        svcs.append(item)
    return svcs, bad


def allow_parent_pom_bump(epic: Epic | None) -> bool:
    if epic is None:
        return False
    val = epic.get("允许升级父POM") or epic.get("允许升级父 POM")
    return val.lower() in ("是", "yes", "true", "y")


def extract_pom_info(xml_text: str) -> PomInfo:
    """精准提取 pom.xml 顶层 <version>、<properties>/<revision>、<parent>、<artifactId>、<packaging> 与 <modules>。

    不读取 <dependencies>、<dependencyManagement> 或 <plugins> 中的 <version>，
    避免升级第三方依赖版本时误触发共享父 POM 防误改阻断；XML 语法损坏时显式返回 parse_err。
    """
    info = PomInfo()
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        info.parse_err = str(exc)
        return info
    for child in root:
        tag = child.tag.split("}", 1)[-1]
        if tag == "version" and child.text and child.text.strip():
            info.proj_ver = child.text.strip()
        elif tag == "artifactId" and child.text and child.text.strip():
            info.artifact_id = child.text.strip()
        elif tag == "packaging" and child.text and child.text.strip():
            info.packaging = child.text.strip()
        elif tag == "parent":
            for pchild in child:
                ptag = pchild.tag.split("}", 1)[-1]
                if ptag == "version" and pchild.text and pchild.text.strip():
                    info.parent_ver = pchild.text.strip()
                elif ptag == "artifactId" and pchild.text and pchild.text.strip():
                    info.parent_artifact_id = pchild.text.strip()
        elif tag == "properties":
            for prop in child:
                ptag = prop.tag.split("}", 1)[-1]
                if ptag == "revision" and prop.text and prop.text.strip():
                    info.rev_prop = prop.text.strip()
        elif tag == "modules":
            for mod in child:
                mtag = mod.tag.split("}", 1)[-1]
                if mtag == "module" and mod.text and mod.text.strip():
                    info.modules.append(mod.text.strip())
    return info


def _walk_repo_poms(repo: pathlib.Path) -> list[tuple[pathlib.Path, PomInfo]]:
    """沿根 pom.xml <modules> 递归（加一级目录兜底）枚举仓内所有 POM 与解析信息。"""
    found: list[tuple[pathlib.Path, PomInfo]] = []
    visited: set[pathlib.Path] = set()

    def _visit(pom_path: pathlib.Path, depth: int = 0):
        if depth > 4 or not pom_path.is_file():
            return
        try:
            rp = pom_path.resolve()
        except OSError:
            return
        if rp in visited:
            return
        visited.add(rp)
        info = extract_pom_info(pom_path.read_text(encoding="utf-8", errors="replace"))
        found.append((pom_path, info))
        for mod in info.modules:
            _visit(pom_path.parent / mod / "pom.xml", depth + 1)

    root_pom = repo / "pom.xml"
    if root_pom.is_file():
        _visit(root_pom, 0)
    for child_pom in sorted(repo.glob("*/pom.xml")):
        _visit(child_pom, 1)
    return found


def discover_service_poms(repo: pathlib.Path, svc: str) -> list[pathlib.Path]:
    """从根 pom.xml 的 <modules> 递归定位匹配目录名或 <artifactId> 的服务 POM，并兜底常见布局。"""
    matched: list[pathlib.Path] = []
    seen_paths: set[pathlib.Path] = set()
    root_resolved = (repo / "pom.xml").resolve() if (repo / "pom.xml").is_file() else None

    for pom_path, info in _walk_repo_poms(repo):
        rp = pom_path.resolve()
        if root_resolved is not None and rp == root_resolved:
            continue
        if pom_path.parent.name == svc or info.artifact_id == svc:
            if rp not in seen_paths:
                seen_paths.add(rp)
                matched.append(pom_path)

    if not matched:
        for cand in (
            repo / svc / "pom.xml",
            repo / "services" / svc / "pom.xml",
            repo / "modules" / svc / "pom.xml",
            repo / "apps" / svc / "pom.xml",
        ):
            if cand.is_file():
                rp = cand.resolve()
                if rp not in seen_paths:
                    seen_paths.add(rp)
                    matched.append(cand)
    return matched


def discover_shared_poms(repo: pathlib.Path, declared_services: set[str]) -> list[pathlib.Path]:
    """识别仓库内需防误改的共享父 POM / BOM：

    1) 根 repo/pom.xml；
    2) 一级子目录中 packaging=pom 且目录名或 artifactId 以 -parent / -bom / -dependencies 结尾的 POM；
    3) 仓内被 >=2 个其他不同业务模块共同作为 <parent> 引用的共享父 POM（排除本 Epic 声明的业务服务自身 POM）。
    """
    shared: list[pathlib.Path] = []
    seen: set[pathlib.Path] = set()

    def _add(p: pathlib.Path):
        if not p.is_file():
            return
        rp = p.resolve()
        if rp not in seen:
            seen.add(rp)
            shared.append(p)

    root_pom = repo / "pom.xml"
    if root_pom.is_file():
        _add(root_pom)

    all_poms = _walk_repo_poms(repo)
    aid_to_pom: dict[str, tuple[pathlib.Path, PomInfo]] = {}
    parent_ref_count: dict[str, int] = {}
    for pom_path, info in all_poms:
        if info.artifact_id:
            aid_to_pom.setdefault(info.artifact_id, (pom_path, info))
        if info.parent_artifact_id:
            parent_ref_count[info.parent_artifact_id] = parent_ref_count.get(info.parent_artifact_id, 0) + 1

    # 2) 一级共享父 POM / BOM（例如 *-parent/pom.xml、*-dependencies/pom.xml、*-bom/pom.xml）
    for pom_path, info in all_poms:
        try:
            rel_parts = pom_path.relative_to(repo).parts
        except ValueError:
            continue
        if len(rel_parts) != 2:  # 一级子目录 <dir>/pom.xml
            continue
        dir_name = rel_parts[0]
        aid = info.artifact_id or ""
        if dir_name in declared_services or aid in declared_services:
            continue
        if (info.packaging == "pom" or info.parse_err) and (
            dir_name.endswith(SHARED_POM_SUFFIXES) or aid.endswith(SHARED_POM_SUFFIXES)
        ):
            _add(pom_path)

    # 3) 被 >=2 个模块共同作为 <parent> 引用且非业务服务自身聚合 POM 的共享父 POM
    for p_aid, cnt in parent_ref_count.items():
        if cnt < 2 or p_aid not in aid_to_pom:
            continue
        pom_path, info = aid_to_pom[p_aid]
        dir_name = pom_path.parent.name
        if dir_name in declared_services or p_aid in declared_services:
            continue
        # 若其自身 <modules> 包含全部引用它的子模块，说明它只是单个业务服务的内部聚合父 POM，而非跨服务共享父 POM
        try:
            rel_parts = pom_path.relative_to(repo).parts
        except ValueError:
            continue
        if len(rel_parts) == 1:
            _add(pom_path)
            continue
        # 统计引用该父 POM 的子模块中有多少位于其子目录之外
        external_children = 0
        pom_dir = pom_path.parent.resolve()
        for other_path, other_info in all_poms:
            if other_info.parent_artifact_id != p_aid:
                continue
            try:
                other_path.resolve().relative_to(pom_dir)
            except ValueError:
                external_children += 1
        if external_children >= 1:
            _add(pom_path)

    return shared


def expected_tags(epic: Epic, mode: str) -> list[str]:
    """返回该 Epic 完成发布所需的全部 git tag 列表。"""
    ver = epic.get("目标版本")
    if mode == "per-service":
        pairs, _ = parse_service_versions(epic.get("发布服务版本"))
        if pairs:
            return [f"{svc}/v{sver}" for svc, sver in pairs]
        return [f"v{ver}"] if SEMVER_RE.match(ver) else []
    return [f"v{ver}"] if SEMVER_RE.match(ver) else []


def epic_release_status(epic: Epic, mode: str, tags: set[str]) -> tuple[bool, list[str], list[str]]:
    """返回 (是否全部已打 tag, 缺失 tag 列表, 已有 tag 列表)。"""
    need = expected_tags(epic, mode)
    if not need:
        return True, [], []
    present = [t for t in need if t in tags]
    missing = [t for t in need if t not in tags]
    return len(missing) == 0, missing, present


def parse_epic(path: pathlib.Path) -> Epic | None:
    m = EPIC_FILE_RE.match(path.name)
    if not m:
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    epic = Epic(path=path, file_id=m.group(1), file_slug=m.group(2))
    head = text.split("\n## ", 1)[0]
    for line in head.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = _split_md_row(line)
        key = clean(cells[0]) if cells else ""
        if len(cells) >= 2 and key and key != "字段" and not (set(key) <= set("-: ")):
            epic.fields.setdefault(key, "|".join(cells[1:]).strip())
    sec = re.search(r"^##\s+\d+\.\s*(?:发布记录|版本说明)\s*$(.*?)(?=^##\s|\Z)", text, re.M | re.S)
    if sec:
        for line in sec.group(1).splitlines():
            if not line.strip().startswith("|"):
                continue
            cells = _split_md_row(line)
            if len(cells) < 3 or clean(cells[0]) in ("版本",) or set(cells[0]) <= set("-: "):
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


def render_index(epics: list[Epic], mode: str = "unified") -> str:
    """纯函数：仅由 Epic 卡内容与发布模式决定，不混入动态 git tag（避免一打 tag 就导致 README 校验失败）。"""
    if mode == "unified":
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
    elif mode == "per-service":
        lines = [
            INDEX_BANNER,
            "",
            "# Epic 版本总览",
            "",
            "> 发布模式：`per-service`（多服务混仓独立版本；严禁随业务 Epic 修改根/共享父 `pom.xml` 或 BOM 版本，按服务打 `{service}/v{x.y.z}` tag）。",
            "> 由各 Epic 卡自动生成，是只读视图；查看实时发布状态与下一步操作：`python AI-Native/backend/scripts/epic_registry.py --status`。",
            "> 修改 Epic 卡后运行 `python AI-Native/backend/scripts/epic_registry.py --write` 重新生成；`validate-skills.sh` 比对不一致即 FAIL。",
            "",
            "| 编号 | 名称 | 交付状态 | 前置 Epic | 目标版本 | 发布服务版本 | 版本说明 | Epic 卡 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for e in epics:
            latest = e.releases[-1] if e.releases else None
            need = expected_tags(e, mode)
            default_note = ", ".join(f"`{t}`" for t in need) if need else "—"
            note = latest["note"] if (latest and latest["note"]) else default_note
            svc_cell = e.get("发布服务版本") or "—"
            lines.append(
                f"| `{e.file_id}` | {e.get('名称')} | {e.get('交付状态')} | "
                f"{e.get('前置 Epic') or '—'} | `{e.get('目标版本')}` | {svc_cell} | {note} | [{e.path.name}](./{e.path.name}) |"
            )
    else:  # milestone-only
        lines = [
            INDEX_BANNER,
            "",
            "# Epic 版本总览",
            "",
            "> 发布模式：`milestone-only`（多服务混仓固定 POM 版本，纯镜像发布；严禁随业务 Epic 修改根/共享父 `pom.xml` 或 BOM 版本）。",
            "> 由各 Epic 卡自动生成，是只读视图；查看实时发布状态与下一步操作：`python AI-Native/backend/scripts/epic_registry.py --status`。",
            "> 修改 Epic 卡后运行 `python AI-Native/backend/scripts/epic_registry.py --write` 重新生成；`validate-skills.sh` 比对不一致即 FAIL。",
            "",
            "| 编号 | 名称 | 交付状态 | 前置 Epic | 里程碑版本 | 涉及服务 | 版本说明 | Epic 卡 |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |",
        ]
        for e in epics:
            latest = e.releases[-1] if e.releases else None
            note = latest["note"] if (latest and latest["note"]) else f"tag `v{e.get('目标版本')}`"
            svc_cell = e.get("涉及服务") or "—"
            lines.append(
                f"| `{e.file_id}` | {e.get('名称')} | {e.get('交付状态')} | "
                f"{e.get('前置 Epic') or '—'} | `{e.get('目标版本')}` | {svc_cell} | {note} | [{e.path.name}](./{e.path.name}) |"
            )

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
    out = _git(repo, "tag", "-l")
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


def unexpanded_cards(docs: pathlib.Path, eid: str) -> list[str]:
    """交付计划 §一 里「已展开」一栏写「否」的卡序号（滚动拆卡：后面波次只留一行，还没写成需求卡）。"""
    plan = docs / "requirements" / eid / f"README-{eid}-交付计划.md"
    if not plan.is_file():
        return []
    col, out = None, []
    for line in plan.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not (s.startswith("|") and s.endswith("|")):
            col = None if not s else col
            continue
        cells = [clean(c) for c in s.strip("|").split("|")]
        if "已展开" in cells:
            col = cells.index("已展开")
            continue
        if col is None or re.match(r"^[\s:|-]+$", s.strip("|")) or len(cells) <= col:
            continue
        if cells[col].startswith("否") and re.match(r"^\d{3}$", cells[0]):
            out.append(cells[0])
    return out


def merged_into_other_release(epic: Epic) -> bool:
    return any("并入" in r.get("note", "") for r in epic.releases)


def check_shared_pom_guard(
    repo: pathlib.Path,
    mode: str,
    auth_epics: list[Epic],
    declared_services: set[str],
) -> tuple[list[str], list[str]]:
    """多服务混仓模式（per-service / milestone-only）下，拦截对根 pom.xml 及共享父 POM / BOM 版本或 <revision> 的误改。

    同时比对 HEAD:./<rel>（兼容 monorepo 子目录）与 merge-base(HEAD, @{upstream}):./<rel>（拦截未 push 的本地提交且不误报远端领先）。
    """
    errs: list[str] = []
    warns: list[str] = []
    if mode not in ("per-service", "milestone-only"):
        return errs, warns

    shared_poms = discover_shared_poms(repo, declared_services)
    if not shared_poms:
        return errs, warns

    refs = ["HEAD"]
    head_sha = (_git(repo, "rev-parse", "--verify", "HEAD") or "").strip()
    mb_sha = (_git(repo, "merge-base", "HEAD", "@{upstream}") or "").strip()
    if mb_sha and mb_sha != head_sha:
        refs.append(mb_sha)

    bumper_epic = next((e for e in auth_epics if allow_parent_pom_bump(e)), None)
    epic_hint = auth_epics[0].path.name if auth_epics else "当前 EPIC-E{nn}-*.md"

    for pom_path in shared_poms:
        rel_pom = str(pom_path.relative_to(repo)).replace("\\", "/")
        work_info = extract_pom_info(pom_path.read_text(encoding="utf-8", errors="replace"))
        if work_info.parse_err:
            errs.append(f"  [FAIL] {rel_pom} XML 语法解析失败（{work_info.parse_err}），请先修复 POM 语法")
            continue

        detected_changes: list[str] = []
        for ref in refs:
            base_xml = _git(repo, "show", f"{ref}:./{rel_pom}")
            if base_xml is None:
                continue
            base_info = extract_pom_info(base_xml)
            if base_info.parse_err:
                continue
            diff_items = []
            if base_info.proj_ver != work_info.proj_ver:
                diff_items.append(f"<version>: {base_info.proj_ver or '(无)'} → {work_info.proj_ver or '(无)'}")
            if base_info.rev_prop != work_info.rev_prop:
                diff_items.append(f"<revision>: {base_info.rev_prop or '(无)'} → {work_info.rev_prop or '(无)'}")
            if diff_items:
                prefix = "" if ref == "HEAD" else "[相对 @{upstream} 未推送提交] "
                detected_changes.append(prefix + "；".join(diff_items))
                break

        if not detected_changes:
            continue

        summary = "；".join(detected_changes)
        if bumper_epic is not None:
            warns.append(
                f"  [WARN] 共享父 POM/BOM（{rel_pom}）版本已变更（{summary}），因 {bumper_epic.file_id} 已声明「允许升级父POM: 是」而放行——"
                "请确认本次确属全仓基线升级并同步回归受影响服务"
            )
        else:
            if mode == "milestone-only":
                rollback_hint = f"① 回滚 {rel_pom} 版本改动（milestone-only 模式下共享父 POM 与业务服务 POM 版本均固定不升版）"
            else:
                rollback_hint = f"① 回滚 {rel_pom} 版本改动（仅修改本 Epic 受影响服务自身 POM）"
            errs.append(
                f"  [FAIL] 多服务混仓模式（{mode}）严禁随业务 Epic 修改共享父 POM/BOM（{rel_pom}）版本（{summary}），"
                f"否则会导致全仓所有服务版本联动变动！请停下交由用户决策：{rollback_hint}；"
                f"② 若确属有意的全仓基线升级，请在 {epic_hint} 表头补充「| 允许升级父POM | 是 |」后重试"
            )
    return errs, warns


def _check_service_pom_and_children(
    repo: pathlib.Path,
    epic: Epic,
    svc: str,
    sver: str,
    rel,
) -> tuple[list[str], list[str]]:
    """校验 per-service 模式下指定受影响服务自身 POM 及直接子模块（-api / -impl）版本。"""
    errs: list[str] = []
    warns: list[str] = []
    expected = f"{sver}-SNAPSHOT"
    svc_poms = discover_service_poms(repo, svc)
    if not svc_poms:
        if (repo / "pom.xml").is_file():
            warns.append(
                f"  [WARN] {epic.file_id} 声明了 {svc}@{sver}，但在仓库中未找到对应服务的 pom.xml"
                "（若为非 Maven 服务可忽略；否则请核对服务目录名或 artifactId）"
            )
        return errs, warns

    for cand in svc_poms:
        s_info = extract_pom_info(cand.read_text(encoding="utf-8", errors="replace"))
        if s_info.parse_err:
            errs.append(f"  [FAIL] {rel(cand)} XML 语法解析失败（{s_info.parse_err}），请先修复 POM 语法")
            continue
        if s_info.rev_prop is not None:
            if s_info.rev_prop != expected:
                errs.append(
                    f"  [FAIL] {rel(cand)} <revision>={s_info.rev_prop}，应为 {expected}"
                    f"（当前 Epic {epic.file_id} 声明 {svc}@{sver}；严禁改动共享父 POM 或其他无关服务 POM）"
                )
            if s_info.proj_ver and s_info.proj_ver not in ("${revision}", expected):
                errs.append(
                    f"  [FAIL] {rel(cand)} <version>={s_info.proj_ver} 与 <revision>={s_info.rev_prop} 不一致，应为 {expected} 或 ${{revision}}"
                )
        elif s_info.proj_ver is not None:
            if s_info.proj_ver == "${revision}":
                errs.append(
                    f"  [FAIL] {rel(cand)} 使用了 <version>${{revision}}</version> 但未在自身声明 <revision>{expected}</revision>，"
                    "会耦合继承根/共享父 POM 版本！请在服务自身 POM 独立声明版本"
                )
            elif s_info.proj_ver != expected:
                errs.append(
                    f"  [FAIL] {rel(cand)} <version>={s_info.proj_ver}，应为 {expected}"
                    f"（当前 Epic {epic.file_id} 声明 {svc}@{sver}；严禁改动共享父 POM 或其他无关服务 POM）"
                )
        else:
            errs.append(
                f"  [FAIL] {rel(cand)} 未独立声明 <version> 或 <revision>（默认继承父 POM 版本），"
                f"在 per-service 模式下须在服务自身 POM 独立声明 {expected}"
            )

        # 连带校验直接子模块（如 {svc}/{domain}-api、{svc}/{domain}-impl）：
        # 区分「三层继承（parent == 本服务 POM）」与「扁平直连全仓共享父 POM（parent != 本服务 POM）」避免误杀
        for sub_mod in s_info.modules:
            sub_pom = cand.parent / sub_mod / "pom.xml"
            if not sub_pom.is_file():
                continue
            sub_info = extract_pom_info(sub_pom.read_text(encoding="utf-8", errors="replace"))
            if sub_info.parse_err:
                errs.append(f"  [FAIL] {rel(sub_pom)} XML 语法解析失败（{sub_info.parse_err}）")
                continue
            inherits_service_pom = bool(s_info.artifact_id and sub_info.parent_artifact_id == s_info.artifact_id)
            if inherits_service_pom:
                if sub_info.parent_ver and sub_info.parent_ver not in ("${revision}", expected):
                    errs.append(
                        f"  [FAIL] {rel(sub_pom)} <parent>/<version>={sub_info.parent_ver}，应与服务父 POM 一致（{expected}）"
                    )
                if sub_info.proj_ver and sub_info.proj_ver not in ("${revision}", expected):
                    errs.append(
                        f"  [FAIL] {rel(sub_pom)} <version>={sub_info.proj_ver}，应为 {expected}"
                    )
            else:
                # 扁平直连全仓共享父 POM（如 *-parent）：不强求 parent/version 等于服务版本，
                # 但子模块自身必须显式声明版本（<version> 或 <revision> == expected），防回退继承共享父 POM 版本
                if sub_info.rev_prop is not None:
                    if sub_info.rev_prop != expected:
                        errs.append(f"  [FAIL] {rel(sub_pom)} <revision>={sub_info.rev_prop}，应为 {expected}")
                    if sub_info.proj_ver and sub_info.proj_ver not in ("${revision}", expected):
                        errs.append(f"  [FAIL] {rel(sub_pom)} <version>={sub_info.proj_ver}，应为 {expected} 或 ${{revision}}")
                elif sub_info.proj_ver is not None:
                    if sub_info.proj_ver == "${revision}":
                        errs.append(
                            f"  [FAIL] {rel(sub_pom)} 直连共享父 POM 却使用 <version>${{revision}}</version> 而未自带 <revision>，"
                            f"会继承共享父 POM 版本！请显式声明 <version>{expected}</version>"
                        )
                    elif sub_info.proj_ver != expected:
                        errs.append(f"  [FAIL] {rel(sub_pom)} <version>={sub_info.proj_ver}，应为 {expected}")
                else:
                    errs.append(
                        f"  [FAIL] {rel(sub_pom)} 直连共享父 POM（{sub_info.parent_artifact_id or '无'}）且未独立声明 <version>，"
                        f"会继承共享父 POM 版本！请显式声明 <version>{expected}</version>"
                    )
    return errs, warns


def gate(docs: pathlib.Path, repo: pathlib.Path, line_root: pathlib.Path | None = None):
    """返回 (errors, warnings)。docs = 项目根 docs/，repo = 项目根，line_root = AI-Native/backend。"""
    errs, warns = [], []
    rel = lambda p: str(p.relative_to(repo)).replace("\\", "/") if p.is_relative_to(repo) else str(p)

    mode, mode_err = detect_release_mode(line_root)
    if mode_err:
        errs.append(mode_err)

    if not docs.is_dir():
        p_errs, p_warns = check_shared_pom_guard(repo, mode, [], set())
        errs.extend(p_errs)
        warns.extend(p_warns)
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

    in_progress: list[str] = []
    epic_svc_versions: dict[str, list[tuple[str, str]]] = {}
    epic_milestone_svcs: dict[str, list[str]] = {}
    all_declared_services: set[str] = set()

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
        if ver:
            if mode == "per-service":
                if ver.lower() != "per-service" and not SEMVER_RE.match(ver):
                    errs.append(f"  [FAIL] {rel(e.path)} 目标版本「{ver}」应为 x.y.z（业务里程碑）或 per-service")
            elif not SEMVER_RE.match(ver):
                errs.append(f"  [FAIL] {rel(e.path)} 目标版本「{ver}」不是 x.y.z")
        if mode == "per-service":
            raw_sv = e.get("发布服务版本")
            pairs, bad = parse_service_versions(raw_sv)
            epic_svc_versions[e.file_id] = pairs
            all_declared_services.update(s for s, _ in pairs)
            if bad:
                errs.append(f"  [FAIL] {rel(e.path)} 发布服务版本格式错误：{', '.join(bad)}（应为 service@x.y.z，逗号分隔）")
            elif state in ("进行中", "已完成") and not pairs and clean(raw_sv).lower() not in EXPLICIT_NONE_TOKENS:
                errs.append(f"  [FAIL] {rel(e.path)} 在 per-service 模式下须填实「发布服务版本」（如 order-service@1.2.0；纯基线/文档 Epic 填「无」）")
        elif mode == "milestone-only":
            raw_ms = e.get("涉及服务")
            msvcs, bad_ms = parse_service_list(raw_ms)
            epic_milestone_svcs[e.file_id] = msvcs
            all_declared_services.update(msvcs)
            if bad_ms:
                errs.append(f"  [FAIL] {rel(e.path)} 涉及服务格式错误：{', '.join(bad_ms)}（应为服务标识名，逗号分隔）")
        pre = e.get("前置 Epic")
        for ref in re.findall(EPIC_ID, pre):
            if ref not in ids or ref >= e.file_id:
                errs.append(f"  [FAIL] {rel(e.path)} 前置 Epic {ref} 不存在或不早于本 Epic")

    by_id = {e.file_id: e for e in epics}

    # 2a) 并发「进行中」Epic 约束（选项 1：unified 全局最多 1 个；多服务混仓服务不相交可并行，服务重叠或涉父 POM 升级 FAIL）
    if len(in_progress) > 1:
        if mode == "unified":
            errs.append(f"  [FAIL] 同时有多个「进行中」Epic：{', '.join(in_progress)}（unified 模式同一时刻最多 1 个「进行中」Epic）")
        else:
            # 若任一进行中 Epic 涉及全仓父 POM 升级，不得与其他进行中 Epic 并行
            bumpers = [eid for eid in in_progress if allow_parent_pom_bump(by_id[eid])]
            if bumpers:
                errs.append(
                    f"  [FAIL] 进行中 Epic {', '.join(bumpers)} 声明了「允许升级父POM: 是」（全仓基线变更），"
                    f"不得与其他进行中 Epic（{', '.join(in_progress)}）并行"
                )
            svc_owners: dict[str, list[str]] = {}
            unscoped: list[str] = []
            for eid in in_progress:
                if mode == "per-service":
                    svcs = [s for s, _ in epic_svc_versions.get(eid, [])]
                else:
                    svcs = epic_milestone_svcs.get(eid, [])
                if not svcs:
                    unscoped.append(eid)
                for s in svcs:
                    svc_owners.setdefault(s, []).append(eid)
            if unscoped:
                field_name = "发布服务版本" if mode == "per-service" else "涉及服务"
                errs.append(
                    f"  [FAIL] 多服务混仓（{mode}）并行推进多个「进行中」Epic（{', '.join(in_progress)}）时，"
                    f"每个进行中 Epic 必须明确「{field_name}」以确保服务范围不相交；缺失项：{', '.join(unscoped)}"
                )
            for s, owners in svc_owners.items():
                if len(owners) > 1:
                    errs.append(
                        f"  [FAIL] 服务 {s} 同时出现在多个「进行中」Epic（{', '.join(owners)}）中（同一服务同一时刻最多 1 个「进行中」Epic）"
                    )

    # 2b) 目标版本判重与递增校验
    by_ver: dict[str, list[str]] = {}
    for e in epics:
        ver = e.get("目标版本")
        if SEMVER_RE.match(ver):
            by_ver.setdefault(ver, []).append(e.file_id)
    for ver, owners in by_ver.items():
        if len(owners) > 1:
            errs.append(f"  [FAIL] 目标版本 {ver} 被多个 Epic 重复使用：{', '.join(owners)}（一个 Epic 对应一个目标版本）")
    versioned = [(e.file_id, semver(e.get("目标版本"))) for e in epics if SEMVER_RE.match(e.get("目标版本"))]
    for (a, va), (b, vb) in zip(versioned, versioned[1:]):
        if vb <= va:
            warns.append(f"  [WARN] 目标版本未随编号递增：{a}={'.'.join(map(str, va))} → {b}={'.'.join(map(str, vb))}（如属有意调整执行顺序请忽略）")

    svc_history: dict[str, list[tuple[str, tuple]]] = {}
    if mode == "per-service":
        by_svc_ver: dict[tuple[str, str], list[str]] = {}
        for e in epics:
            for svc, sver in epic_svc_versions.get(e.file_id, []):
                by_svc_ver.setdefault((svc, sver), []).append(e.file_id)
                svc_history.setdefault(svc, []).append((e.file_id, semver(sver)))
        for (svc, sver), owners in by_svc_ver.items():
            if len(owners) > 1:
                errs.append(f"  [FAIL] 服务 {svc} 的版本 {sver} 被多个 Epic 重复使用：{', '.join(owners)}")
        for svc, seq in svc_history.items():
            for (a, va), (b, vb) in zip(seq, seq[1:]):
                if vb <= va:
                    warns.append(
                        f"  [WARN] 服务 {svc} 版本未随 Epic 编号递增：{a}={'.'.join(map(str, va))} → {b}={'.'.join(map(str, vb))}（如属有意调整执行顺序请忽略）"
                    )

    # 2c) 前置 Epic 状态 / tag 提醒 + 进行中 Epic 收尾提醒（均 WARN，不阻断）
    for eid in in_progress:
        cur_epic = by_id[eid]
        for ref in re.findall(EPIC_ID, cur_epic.get("前置 Epic")):
            if ref not in by_id:
                continue
            pre_epic = by_id[ref]
            pre_state = pre_epic.get("交付状态")
            ok_rel, missing_tags, _ = epic_release_status(pre_epic, mode, tags)
            if pre_state != "已完成":
                warns.append(f"  [WARN] {eid} 已进行中，但前置 Epic {ref} 交付状态={pre_state}")
            elif not ok_rel and not merged_into_other_release(pre_epic):
                warns.append(
                    f"  [WARN] {eid} 已进行中，但前置 Epic {ref} 尚未打 tag {' / '.join(missing_tags)}"
                    "（建议先提交并打 tag；如已并入他版可忽略）"
                )
        all_stories, passed_stories = epic_story_progress(docs, eid)
        pending = unexpanded_cards(docs, eid)
        if pending and all_stories and len(passed_stories) == len(all_stories):
            warns.append(f"  [WARN] {eid} 已建的 {len(all_stories)} 张 Story 都已完成，但交付计划还有 {len(pending)} 张卡没展开"
                         f"（序号 {'、'.join(pending)}）：回 story-splitting 展开下一波，不是收尾")
        elif all_stories and len(passed_stories) == len(all_stories):
            need_tags = expected_tags(cur_epic, mode)
            extra = "（严禁修改共享父 POM/BOM 版本）" if mode in ("per-service", "milestone-only") else ""
            tail = f"提交并打 tag {'、'.join(need_tags)}" if need_tags else "直接提交推送（无需打 tag）"
            warns.append(
                f"  [WARN] {eid} 全部 {len(all_stories)} 张 Story 均已完成，可收尾{extra}："
                f"将交付状态改为「已完成」→ epic_registry.py --write → {tail}"
            )

    # 2c') 已标「已完成」的 Epic 不能还有没展开的卡
    for e in epics:
        if e.get("交付状态") == "已完成":
            pending = unexpanded_cards(docs, e.file_id)
            if pending:
                errs.append(f"  [FAIL] {e.file_id} 交付状态是「已完成」，但交付计划还有没展开的卡：{'、'.join(pending)}（做完或在交付计划里改成推迟）")

    # 2d) Maven 版本校验（按发布模式分流）
    active_epics: list[Epic] = [by_id[i] for i in in_progress]
    if not active_epics:
        done = [e for e in epics if e.get("交付状态") == "已完成"]
        if done:
            active_epics = [done[-1]]

    # 仅「进行中」或「已完成但尚未打齐 tag（处于收尾提交前窗口）」的 Epic 可授权允许升级父 POM
    pom_auth_epics: list[Epic] = []
    if in_progress:
        pom_auth_epics = [by_id[i] for i in in_progress]
    elif active_epics:
        last_done = active_epics[-1]
        ok_rel, _, present_tags = epic_release_status(last_done, mode, tags)
        if not ok_rel or (not present_tags and git_has_changes(repo)):
            pom_auth_epics = [last_done]

    if mode == "unified":
        current = active_epics[0] if active_epics else None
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
    else:
        # 多服务混仓（per-service / milestone-only）：拦截根 POM + 共享父 POM / BOM 版本误改
        p_errs, p_warns = check_shared_pom_guard(repo, mode, pom_auth_epics, all_declared_services)
        errs.extend(p_errs)
        warns.extend(p_warns)
        # per-service 对所有进行中 Epic 以及「已完成但尚未打齐 tag、且未被进行中 Epic 接手」的服务逐一校验 POM
        if mode == "per-service":
            checked_svcs: set[str] = set()
            for act in [by_id[i] for i in in_progress]:
                for svc, sver in epic_svc_versions.get(act.file_id, []):
                    checked_svcs.add(svc)
                    s_errs, s_warns = _check_service_pom_and_children(repo, act, svc, sver, rel)
                    errs.extend(s_errs)
                    warns.extend(s_warns)
            # 倒序扫描已完成且未打齐 tag（且未并入他版）的 Epic，确保并行收尾窗口内先完成的服务仍受 POM 校验
            untagged_done = [
                e for e in reversed(epics)
                if e.get("交付状态") == "已完成"
                and not epic_release_status(e, mode, tags)[0]
                and not merged_into_other_release(e)
            ]
            for ud in untagged_done:
                for svc, sver in epic_svc_versions.get(ud.file_id, []):
                    if svc in checked_svcs:
                        continue
                    checked_svcs.add(svc)
                    s_errs, s_warns = _check_service_pom_and_children(repo, ud, svc, sver, rel)
                    errs.extend(s_errs)
                    warns.extend(s_warns)
            # 若既无进行中又无未打 tag 已完成 Epic，对最近一个已完成 Epic 兜底校验（兼容单 Epic 已打 tag 稳态）
            if not checked_svcs and active_epics:
                for svc, sver in epic_svc_versions.get(active_epics[-1].file_id, []):
                    s_errs, s_warns = _check_service_pom_and_children(repo, active_epics[-1], svc, sver, rel)
                    errs.extend(s_errs)
                    warns.extend(s_warns)

    # 2e) OpenAPI 契约 info.version 须为干净的 x.y.z，且不高于对应最大目标版本
    api_dir = docs / "api"
    max_ver = max((semver(e.get("目标版本")) for e in epics if SEMVER_RE.match(e.get("目标版本"))), default=None)
    max_svc_ver = {svc: max(v for _, v in seq) for svc, seq in svc_history.items() if seq}
    if api_dir.is_dir():
        for spec in sorted(api_dir.glob("*/openapi.yaml")):
            svc_name = spec.parent.name
            head = "\n".join(spec.read_text(encoding="utf-8", errors="replace").splitlines()[:30])
            m = re.search(r"^\s+version:\s*[\"']?([^\"'\s#]+)", head, re.M)
            if not m:
                errs.append(f"  [FAIL] {rel(spec)} 缺 info.version")
            elif not SEMVER_RE.match(m.group(1)):
                errs.append(f"  [FAIL] {rel(spec)} info.version={m.group(1)} 不是干净的 x.y.z（禁止带 -Snn 等后缀；见 openapi-conventions.md）")
            elif mode == "per-service":
                svc_cap = max_svc_ver.get(svc_name)
                if svc_cap is not None and semver(m.group(1)) > svc_cap:
                    errs.append(
                        f"  [FAIL] {rel(spec)} info.version={m.group(1)} 高于服务 {svc_name} 当前最大目标版本 {'.'.join(map(str, svc_cap))}"
                    )
            elif max_ver is not None and semver(m.group(1)) > max_ver:
                errs.append(f"  [FAIL] {rel(spec)} info.version={m.group(1)} 高于当前最大 Epic 目标版本 {'.'.join(map(str, max_ver))}")

    # 3) HLD 命名（平铺于 docs/design/hld/；旧项目 docs/design/epics/ 给 WARN 迁移提示并继续校验命名）
    hld_dirs = [docs / "design" / "hld"]
    legacy_hld_dir = docs / "design" / "epics"
    if legacy_hld_dir.is_dir():
        warns.append(f"  [WARN] {rel(legacy_hld_dir)}/ 旧 HLD 目录名已更名，建议迁移至 docs/design/hld/ 并同步更新引用链接")
        hld_dirs.append(legacy_hld_dir)
    for hld_dir in hld_dirs:
        if not hld_dir.is_dir():
            continue
        for p in sorted(hld_dir.iterdir()):
            if p.is_dir():
                errs.append(f"  [FAIL] {rel(p)}/ {rel(hld_dir)}/ 下不允许子目录（平铺存放 HLD-EPIC-E{{nn}}-{{slug}}.md）")
                continue
            if p.name == ".gitkeep":
                continue
            m = re.match(rf"^HLD-EPIC-({EPIC_ID})-({SLUG})\.md$", p.name)
            if not m:
                errs.append(f"  [FAIL] {rel(p)} 命名应为 HLD-EPIC-E{{nn}}-{{slug}}.md")
            elif not any(e.file_id == m.group(1) and e.file_slug == m.group(2) for e in epics):
                errs.append(f"  [FAIL] {rel(p)} 找不到同编号同 slug 的 Epic 卡")
            else:
                hit = LEGACY_ID_RE.search(p.read_text(encoding="utf-8", errors="replace"))
                if hit:
                    warns.append(f"  [WARN] {rel(p)} 仍含旧迭代号 {hit.group(0)}（已改用 Epic 编号）")

    # 3b) 禁止在 docs/reviews/ 落盘任何审查报告文件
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
                or (area == "requirements" and d.name == "epics")
                or (area == "qa" and d.name == "data-profiles")
                or (area == "design" and d.name in ("hld", "summaries", "epics"))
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
    # 4c) docs/design/summaries/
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
        expected = render_index(epics, mode)
        if not idx.exists():
            errs.append(f"  [FAIL] 缺 {rel(idx)}（运行 python AI-Native/backend/scripts/epic_registry.py --write 生成）")
        elif idx.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n") != expected:
            errs.append(f"  [FAIL] {rel(idx)} 与 Epic 卡不一致（运行 epic_registry.py --write 重新生成，禁止手改）")
    return errs, warns


def _format_tag_commands(tags_list: list[str], branch: str) -> str:
    if not tags_list:
        return f"git push origin {branch}"
    tag_cmds = " ; ".join(f"git tag {t}" for t in tags_list)
    return f"{tag_cmds} ; git push origin {branch} --tags"


def dispatch_hints(root: pathlib.Path, todo: list[str]) -> list[str]:
    """只读建议。只从工件推断下一步，不推断是否已派发、已测试或已通过审查。"""
    sys.dont_write_bytecode = True
    from card_ops import card_files
    from workflow_checks import blocking_cells, blocking_deps, header_state, is_increment, read, story_state

    groups: dict[str, list[str]] = {}
    for sid in todo:
        files = card_files(root, sid)
        story = files["story"]
        text = read(story)
        cells = blocking_cells(text)
        deps = blocking_deps(text)
        # 一个已完成的卡号不能掩盖同一格里尚未确定的其他依赖。
        unresolved = any(re.search(r"待定|待确认|待补|\bTBD\b|STORY-(?!E\d{2,}-\d{3}(?!\d))", c, re.I)
                         for c in cells)
        waiting = [d for d in deps if not clean(story_state(root, d)).startswith("已完成")]
        if not clean(header_state(story)).startswith("已确认"):
            step = "待确认需求"
        elif not cells or unresolved or (not deps and any(clean(c) not in ("无", "—", "-", "N/A") for c in cells)):
            step = "核对阻塞依赖"
        elif waiting:
            step = "核对上游（未完成或缺卡）"
            sid += " ← " + "、".join(waiting)
        elif not is_increment(text) and any(
                k not in files or not clean(header_state(files[k])).startswith("已确认") for k in ("dd", "ts")):
            step = "详设或测试规格待完成/确认"
        else:
            step = "编码或续修候选"
        groups.setdefault(step, []).append(sid)
    return [f"  {step}：{'，'.join(ids)}" for step, ids in groups.items()]


def format_status(docs: pathlib.Path, repo: pathlib.Path, line_root: pathlib.Path | None = None) -> str:
    """实时汇总 Epic 进度、git tag 状态与下一步建议（新人/Agent 入口）。"""
    mode, mode_err = detect_release_mode(line_root)
    epics = load_epics(docs)
    tags = git_tags(repo)
    dirty = git_has_changes(repo)
    branch = git_branch(repo)
    lines = [f"=== Epic 进度与发布状态（发布模式：{mode}）==="]
    if mode_err:
        lines.append(mode_err.strip())
    if mode == "per-service":
        lines.append("⚠️ 多服务混仓（per-service）：严禁随业务 Epic 修改根/共享父 pom.xml 或 BOM 版本；仅按本 Epic 受影响服务升版并打 {service}/v{x.y.z} tag（不同服务 Epic 可并行）。")
    elif mode == "milestone-only":
        lines.append("⚠️ 多服务混仓（milestone-only）：POM 固定不随 Epic 升版，严禁修改共享父 POM/BOM 或业务服务 POM 版本；仅打里程碑 tag。")
    if not epics:
        if mode == "per-service":
            lines.append("尚无 Epic 卡。下一步：起草 docs/requirements/epics/EPIC-E01-{slug}.md（目标版本填 per-service，并在「发布服务版本」填 {service}@0.1.0）。")
        else:
            lines.append("尚无 Epic 卡。下一步：起草 docs/requirements/epics/EPIC-E01-{slug}.md（目标版本 0.1.0）。")
        return "\n".join(lines)

    svc_max: dict[str, tuple] = {}
    for e in epics:
        ver = e.get("目标版本")
        if mode == "per-service":
            for svc, sver in parse_service_versions(e.get("发布服务版本"))[0]:
                sv = semver(sver)
                if svc not in svc_max or sv > svc_max[svc]:
                    svc_max[svc] = sv
        all_s, passed_s = epic_story_progress(docs, e.file_id)
        story_txt = f"Story {len(passed_s)}/{len(all_s)} 已完成" if all_s else "未拆 Story"
        ok_rel, missing_tags, present_tags = epic_release_status(e, mode, tags)
        if merged_into_other_release(e):
            rel_txt = "已并入他版发布"
        elif ok_rel and present_tags:
            rel_txt = f"已打 tag {', '.join(present_tags)}"
        elif not present_tags and not missing_tags:
            rel_txt = "无需打 tag"
        elif present_tags:
            rel_txt = f"部分打 tag {len(present_tags)}/{len(present_tags) + len(missing_tags)}（缺 {', '.join(missing_tags)}）"
        else:
            rel_txt = f"未打 tag {', '.join(missing_tags)}"
        ver_col = f"服务 {e.get('发布服务版本') or ver}" if mode == "per-service" else f"目标 {ver}"
        lines.append(f"  {e.file_id} | {e.get('交付状态'):3s} | {ver_col} | {story_txt} | {rel_txt} | {e.get('名称')}")

    lines.append("")
    lines.append("=== 下一步建议 ===")
    in_prog = [e for e in epics if e.get("交付状态") == "进行中"]
    untagged = [
        e for e in epics
        if e.get("交付状态") == "已完成"
        and not epic_release_status(e, mode, tags)[0]
        and not merged_into_other_release(e)
    ]

    def _append_untagged_hint(e: Epic):
        _, missing_tags, _ = epic_release_status(e, mode, tags)
        tag_cmd = _format_tag_commands(missing_tags, branch)
        lines.append(f"- {e.file_id} 已完成，但 git tag {', '.join(missing_tags)} 尚未创建" + ("（工作区有未提交改动）" if dirty else "") + "：")
        lines.append(f"  1) 确认门禁全绿后提交：git add -A ; git commit -m \"feat({e.file_id.lower()}): 完成 {e.get('名称') or e.file_slug}\"")
        lines.append(f"  2) 打 tag 并推送：{tag_cmd}")
        ver_hint = missing_tags[0] if len(missing_tags) == 1 else "对应服务的 {service}/v{x.y.z}"
        lines.append(f"  3) 若涉及前端 OpenAPI 契约且前端已接入工作流，推送后按需重发 api-handoff（VERSION 填 {ver_hint}）；无需再回改本仓文档。")

    def _append_in_prog_hint(e: Epic):
        all_s, passed_s = epic_story_progress(docs, e.file_id)
        if not all_s:
            lines.append(f"- {e.file_id} 进行中，尚未拆 Story：按需跑 JSD → HLD → story-splitting。")
        elif len(passed_s) < len(all_s):
            todo = [s for s in all_s if s not in passed_s]
            lines.append(f"- {e.file_id} 进行中（{len(passed_s)}/{len(all_s)} 已完成）。派发前核对台账、在办任务和工作区。")
            lines.extend(dispatch_hints(docs.parent, todo))
            pending = unexpanded_cards(docs, e.file_id)
            if pending:
                lines.append(f"  交付计划尚未展开：{'、'.join(pending)}，按阻塞依赖滚动展开。")
        elif unexpanded_cards(docs, e.file_id):
            pending = unexpanded_cards(docs, e.file_id)
            lines.append(f"- {e.file_id} 已建的 {len(all_s)} 张 Story 都已完成，交付计划还有 {len(pending)} 张卡没展开（序号 {'、'.join(pending)}）："
                         f"对 Agent 说「用 story-splitting 展开 {e.file_id} 下一波」，不是收尾。")
        else:
            need_tags = expected_tags(e, mode)
            tag_cmd = _format_tag_commands(need_tags, branch)
            lines.append(f"- {e.file_id} 全部 {len(all_s)} 张 Story 已完成，可以收尾发版（一次提交即可完成）：")
            lines.append(f"  1) 将 {e.path.name} 的「交付状态」改为「已完成」，运行：python AI-Native/backend/scripts/epic_registry.py --write")
            if mode in ("per-service", "milestone-only"):
                lines.append("  2) 确认未改动根/共享父 pom.xml 或 BOM 版本（误改会触发门禁阻断）；验证受影响服务闭环（改公共库/父 POM 时全仓）且 validate-skills.sh --quiet-tick 全绿")
            else:
                lines.append("  2) 确认全量构建/测试与 bash AI-Native/backend/scripts/validate-skills.sh --quiet-tick 全绿")
            if need_tags:
                lines.append(f"  3) 人工确认后一次提交并打 tag：git commit -m \"feat({e.file_id.lower()}): ...\" ; {tag_cmd}")
            else:
                lines.append(f"  3) 人工确认后直接提交推送（无需打 tag）：git commit -m \"feat({e.file_id.lower()}): ...\" ; {tag_cmd}")

    if mode in ("per-service", "milestone-only") and (untagged or in_prog):
        # 多服务混仓支持并行：先逐条列出所有已完成待打 tag 收尾的 Epic，再逐条列出进行中 Epic
        for e in untagged:
            _append_untagged_hint(e)
        for e in in_prog:
            _append_in_prog_hint(e)
    elif in_prog:
        for e in in_prog:
            _append_in_prog_hint(e)
    elif untagged:
        _append_untagged_hint(untagged[-1])
    else:
        planned = [e for e in epics if e.get("交付状态") == "规划中"]
        if planned:
            e = planned[0]
            lines.append(f"- 下一个已规划 Epic：{e.file_id}（{e.get('名称')}，目标版本 {e.get('目标版本')}）")
            if mode == "unified":
                lines.append(f"  将其交付状态改为「进行中」，运行 epic_registry.py --write（若使用 Maven ${{revision}}，同步推进到 {e.get('目标版本')}-SNAPSHOT）。")
            elif mode == "per-service":
                lines.append(f"  将其交付状态改为「进行中」并填实「发布服务版本」，运行 epic_registry.py --write（严禁改动根/共享父 pom.xml 或 BOM，仅按需推进受影响服务自身 POM）。")
            else:
                lines.append("  将其交付状态改为「进行中」，运行 epic_registry.py --write（固定 POM 模式，无需修改任何 pom.xml 版本）。")
        else:
            next_num = len(epics) + 1
            if mode == "per-service":
                ref_txt = "；各服务当前最高版本：" + ", ".join(
                    f"{s}@{'.'.join(map(str, v))}" for s, v in sorted(svc_max.items())
                ) if svc_max else ""
                lines.append(
                    f"- 当前所有 Epic 已完成并打 tag，可开启新 Epic：E{next_num:02d}（目标版本填 per-service，并在「发布服务版本」按受影响服务递增{ref_txt}）："
                )
            else:
                last_ver = max((semver(e.get("目标版本")) for e in epics if SEMVER_RE.match(e.get("目标版本"))), default=(0, 0, 0))
                next_ver = f"{last_ver[0]}.{last_ver[1] + 1}.0"
                lines.append(f"- 当前所有 Epic 已完成并打 tag，可开启新 Epic：E{next_num:02d}（建议目标版本 {next_ver}）：")
            lines.append(f"  用 journey-scenario-design / high-level-design 起草 EPIC-E{next_num:02d}-{{slug}}.md，确认后运行 --write。")
    try:
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
        from workflow_checks import wb_open_count
        n_wb = wb_open_count(repo)
        if n_wb:
            lines.append(f"- 回写候选未关 {n_wb} 条：python AI-Native/backend/scripts/workflow_checks.py writebacks 查看；目标卡开工前、Epic 收尾前要清掉。")
    except Exception:       # 统计失败不影响进度输出
        pass
    return "\n".join(lines)


def _project_paths():
    line_root = pathlib.Path(__file__).resolve().parent.parent  # AI-Native/backend
    repo = line_root.parent.parent
    return line_root, repo, repo / "docs"


def main(argv):
    line_root, repo, docs = _project_paths()
    if "--status" in argv:
        print(format_status(docs, repo, line_root))
        return 0
    if "--write" in argv:
        mode, mode_err = detect_release_mode(line_root)
        if mode_err:
            print(mode_err)
            return 1
        epics = load_epics(docs)
        out = docs / "requirements" / "epics" / INDEX_NAME
        out.parent.mkdir(parents=True, exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as fh:      # 兼容 Python 3.9（write_text 的 newline 参数要 3.10）
            fh.write(render_index(epics, mode))
        print(f"written {out.relative_to(repo)} ({len(epics)} epics, mode={mode})")
        return 0
    errs, warns = gate(docs, repo, line_root)
    for m in errs + warns:
        print(m)
    print("FAILED" if errs else "PASSED")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
