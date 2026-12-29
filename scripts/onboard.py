#!/usr/bin/env python3
"""AI-Native 接入脚本：由 AI 代用户执行（纯标准库，跨平台）。详见 AI-Native/ONBOARDING.md。

脚本负责安装、起草画像、记录已解决的选择和自检。AI 先核实项目依据，只集中询问剩余决策。

    # 在模板仓内：安装 + 起草 + 分发，一条命令
    python3 scripts/onboard.py --target <项目根> --agent <执行接入的 Agent>
    python3 scripts/onboard.py workspace --target <父目录> --agent <Agent> [--check]

    # 在项目根记录已解决项，必要项齐备后自动自检
    python3 AI-Native/scripts/onboard.py confirm --set "键=值" [--accept 键] [--source "键=文档及章节"]

    # 项目有现成的技术规范文档：让它接管对应的规范槽位（槽位见 AI-Native/backend/standards/README.md）
    python3 AI-Native/scripts/onboard.py adopt --standard "<槽位>=<项目内文档路径>" [--standard …]
    python3 AI-Native/scripts/onboard.py adopt --supplement "<槽位>=<文档路径>#<章节>"

    # 其他
    python3 AI-Native/scripts/onboard.py draft [--preset <名>] [--base <基座仓>]             # 重新起草（只覆盖未确认的格）
    python3 scripts/onboard.py --target <项目根> --arch <结构>                               # 换架构形态（在模板仓内运行，重装对应结构的内容）
    python3 AI-Native/scripts/onboard.py check                                               # 单独自检（退出码非 0 = 有 FAIL）
    python3 AI-Native/scripts/onboard.py distribute --agent <名>                              # 刷新技能指针
    python3 AI-Native/scripts/onboard.py presets                                             # 列出新项目预设
    python3 AI-Native/scripts/onboard.py pack-base [--out <zip>]                             # 在基座仓里打 AI-Native 文档包（基座发正式版时附带）
    python3 scripts/onboard.py template [--out <路径>|--check]                                # 生成《项目技术约定》填写模板（问题来自 slots.json）

    # 用户按填写模板写好了技术约定：接入时带上，AI 不再追问里面写到的项
    python3 scripts/onboard.py --target <项目根> --agent <Agent> --conventions <技术约定路径>
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import pathlib
import posixpath
import re
import shutil
import subprocess
import stat
import sys
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter

AI = pathlib.Path(__file__).resolve().parents[1]          # 本脚本所在的 AI-Native 目录
TEMPLATE_MODE = (AI / ".git").exists()                    # 模板仓自带 .git；接入后的副本不带
LINES = ("backend", "frontend")
PENDING, TBD = "[待确认]", "[TBD]"
PEND_CELL = "`[待确认]` "
COPY_IGNORE = {".git", ".idea", ".vscode", "__pycache__", "node_modules", ".DS_Store"}
# 模板仓自己用、不该进目标项目的文件（相对 AI-Native 根）
COPY_SKIP_FILES = {".gitignore"}                         # 模板仓自己的忽略规则
AGENTS_STUB = ("# AI-Native 目录说明\n\n这里放 AI-Native 工作流资产（Skill、Rule、项目画像、脚本）。"
               "**本项目的 AI 入口是项目根的 `AGENTS.md`，不是本文件**；本文件只是让各 Rule 里指向 `AGENTS.md` 的相对链接有落点。\n")
COPY_SKIP_PREFIX = ("tests/", "workspace/")               # 回归用例和父目录协调技能不装进项目
SCAN_IGNORE = {".git", ".idea", ".vscode", "target", "build", "out", "dist", "node_modules",
               "__pycache__", "AI-Native", "miniprogram_npm"}
AGENT_ENV = {  # agent 名 → 它运行命令时带的环境变量（全名或前缀）；用来识别「正在执行接入的是谁」
    "claude": ("CLAUDECODE", "CLAUDE_CODE_"),
    "cursor": ("CURSOR_AGENT", "CURSOR_TRACE_ID"),
    "codex": ("CODEX_",),
    "copilot": ("COPILOT_AGENT", "GITHUB_COPILOT_"),
}
AGENT_DIRS = {  # agent 名 → (已不用于判断，仅保留标志名, 技能目录)
    "cursor": ((".cursor",), ".cursor/skills"),
    "claude": ((".claude", "CLAUDE.md"), ".claude/skills"),
    "codex": ((".agents", ".codex"), ".agents/skills"),
    "copilot": ((".github/skills", ".github/copilot-instructions.md"), ".github/skills"),
}
NOISE_DIRS = {"verification", "example", "examples", "sample", "samples", "demo", "demos", "test", "tests",
              "benchmark", "benchmarks", "it", "e2e"}
NOISE_SUFFIX = ("-test", "-tests", "-example", "-examples", "-sample", "-samples", "-demo", "-benchmark")
ARCH_NAMES = {"microservices": "微服务", "modular-monolith": "模块化单体", "monolith": "单体"}
ARCH_ALIASES = {"微服务": "microservices", "microservices": "microservices", "单体": "modular-monolith",
                "模块化单体": "modular-monolith", "modular-monolith": "modular-monolith", "monolith": "monolith"}
MICRO_ONLY_MARKS = ("对外 HTTP 只在 BFF", "禁止假设服务同进程直调")   # 微服务版 AGENTS 约束的特征句
MONO_ONLY_MARKS = ("架构形态是单体", "模块间在进程内直接调用")          # 单体版 AGENTS 约束的特征句
# 模板里随架构形态不同的段落：<!-- arch:microservices --> … <!-- arch:monolith --> … <!-- arch:end -->
ARCH_MARK = re.compile(r"^[ \t]*<!--\s*arch:(microservices|monolith|end)\s*-->[ \t]*\n?", re.M)
ADOPT_MARK = "（项目规范接管）"
SVC_HEADERS = ("| 服务 | 服务标识（简称）", "| 类型 | 标识（简称）")   # 画像 §二 表头：微服务版 / 单体版
STUB_BANNER = "<!-- 由 AI-Native/scripts/onboard.py distribute 生成，勿手改；正文单点维护在下方路径 -->"
BLOCK_BEGIN, BLOCK_END = "<!-- AI-Native:begin -->", "<!-- AI-Native:end -->"
DRAFT_BEGIN, DRAFT_END = "<!-- onboard:draft:begin -->", "<!-- onboard:draft:end -->"


# ───────────────────────── 基础工具 ─────────────────────────
def rd(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8", errors="replace")


def wr(p: pathlib.Path, s: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:      # Path.write_text 的 newline 参数要 Python 3.10，这里要兼容 3.9
        f.write(s)


def rel(p: pathlib.Path, root: pathlib.Path) -> str:
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        return str(p)


def walk_files(root: pathlib.Path, names=None, suffixes=None, max_depth: int = 8, frontend: bool = False):
    """遍历项目文件，跳过构建产物与 AI-Native 自身。"""
    def rec(d: pathlib.Path, depth: int):
        if depth > max_depth:
            return
        try:
            children = sorted(d.iterdir(), key=lambda x: x.name)
        except OSError:
            return
        for c in children:
            if frontend and (c.is_symlink() or c.name.lower() in {"example", "examples", "docs", "test", "tests",
                                                                   "fixtures", "__fixtures__", "coverage", "storybook-static"}
                             or (c.is_dir() and (c / ".git").exists())):
                continue
            if c.is_dir():
                if c.name in SCAN_IGNORE or (c.name.startswith(".") and c.name != ".ai-native") \
                        or (d.name == ".ai-native" and c.name == CACHE_DIR[0]):     # 拉下来的基座文档包不算项目文件
                    continue
                yield from rec(c, depth + 1)
            elif (names and c.name in names) or (suffixes and c.suffix in suffixes):
                yield c
    yield from rec(root, 0)


def cell(s: str) -> str:
    """表格单元格安全化：去掉竖线与换行。"""
    return s.replace("|", "/").replace("\n", " ").strip()


def arch_pack(arch: str) -> str:
    """架构形态 → 内容包：模块化单体与单体共用「单体」一套内容。"""
    return "microservices" if arch == "microservices" else "monolith"


def render_arch(text: str, pack: str) -> str:
    """只保留对应结构的段落并去掉标记行；没有标记的文本原样返回。"""
    out, pos, cur = [], 0, None
    for m in ARCH_MARK.finditer(text):
        if cur in (None, pack):
            out.append(text[pos:m.start()])
        cur = None if m.group(1) == "end" else m.group(1)
        pos = m.end()
    if cur in (None, pack):
        out.append(text[pos:])
    return "".join(out)


LINE_NAMES = {"backend": "后端", "frontend": "前端"}
MD_LINK = re.compile(r"(?<!!)\[([^\]\n]+)\]\(([^)\s]+)\)")
LINE_ONLY = {"templates/AGENTS.template.md": "backend"}   # 只有接了这条线才装的线外文件（前端入口由脚本直接生成）


def render_lines(text: str, posix: str, lines) -> str:
    """只接一条线时，把指向另一条线目录的 Markdown 链接换成「文字（接了某线才有）」，免得装进项目后点了是死链。"""
    if all(l in lines for l in LINES):
        return text
    base = posixpath.dirname(posix)

    def sub(m: re.Match) -> str:
        tgt = m.group(2)
        if re.match(r"[a-z]+:|#", tgt):
            return m.group(0)
        path = posixpath.normpath(posixpath.join(base, tgt.split("#")[0]))
        top = path.split("/")[0]
        if top in LINES and top not in lines:
            return f"{m.group(1)}（接了{LINE_NAMES[top]}线才有）"
        return m.group(0)
    return MD_LINK.sub(sub, text)


def render_doc(text: str, posix: str, pack: str, lines) -> str:
    """装进项目的 Markdown：按架构形态取一套，再处理指向没接的那条线的链接。"""
    body = render_lines(render_arch(text, pack) if ARCH_MARK.search(text) else text, posix, lines)
    if (posix.startswith("backend/standards/") and posix.endswith(".md")
            and posix.split("/")[-1] not in ("README.md", "base-integration.md")):
        title, sep, rest = body.partition("\n")
        body = title + sep + "<!-- project:supplement -->\n<!-- /project:supplement -->\n" + rest
    return body


LOCAL_KEYS = ("template", "base_path", "base_artifact")   # 本机才有意义的位置，存 .ai-native/local.json
KNOWN_COORDS: set[str] = set()          # 本次识别出的基座坐标（groupId:artifactId），摘要里缩写成「基座」
NO_BASE = ("无", "没有", "不依赖", "否", "none", "无基座")


def parse_coord(v: str) -> tuple[str, str, str] | None:
    """「groupId:artifactId[:版本]」，groupId 和 artifactId 必填。"""
    m = re.fullmatch(r"`?([\w.\-]+):([\w.\-]+)(?::([\w.\-${}]+))?`?", (v or "").strip())
    return (m.group(1), m.group(2), m.group(3) or "") if m else None


def coord_label(c: tuple[str, str, str] | None) -> str:
    return f"{c[0]}:{c[1]}" if c else ""


class Ctx:
    """一次运行的上下文：项目根、接入后的 AI-Native 目录、状态文件。"""

    def __init__(self, project: pathlib.Path, ai: pathlib.Path):
        self.project, self.ai = project, ai
        self.fe_roots, self.fe_platform, self.frontends = [], None, None
        self.state_path = project / ".ai-native" / "onboard.json"
        self.local_path = project / ".ai-native" / "local.json"
        self.reload()
        if self.state.get("base") not in (None, "none"):    # 旧格式：基座仓位置和项目事实混在 onboard.json 里，下次保存时拆开
            self.state["base_path"] = self.state.pop("base")
        self.notes: list[str] = []
        self.base_info: dict = {}       # 起草时识别出的基座：{"path": 基座仓或 None, "label": 父 POM 坐标}
        self.base_how = ("", "")        # (基座仓怎么找到的：given / adjacent / neighbor, 坐标出处)
        self.std: dict = {}             # 起草时对规范槽位的处理结果，供 screen 输出
        self.switched = False
        self.conv: dict = {}            # 用户技术约定的解析结果（parse_conventions）
        self.mw: dict = {}              # 中间件登记结果：{added, covered, open}
        self.conflicts: set[str] = set()
        self.standard_errors: list[str] = []
        self.arch_specified = False

    def reload(self) -> None:
        self.state = json.loads(rd(self.state_path)) if self.state_path.is_file() else {}
        if self.local_path.is_file():
            self.state.update(json.loads(rd(self.local_path)))
        if self.state.get("arch_src") == "基座":
            # 旧版可能把基座的调用方式当成宿主的架构候选。
            arch = self.state.get("arch", "")
            decision = self.state.get("decisions", {}).get("架构形态", {})
            if self.state.get("arch_forced") or (arch and decision.get("value") == fingerprint(arch)):
                self.state.update({"arch_src": "指定", "arch_open": False})
            else:
                self.state.update({"arch_src": "默认", "arch_open": True})
                self.state.pop("confirmed", None)
                if self.state.get("pack") and arch_pack(arch) != self.state["pack"]:
                    self.state["arch"] = self.state["pack"]
        profile = self.landscape("backend")
        self.generated_profile = not profile.is_file() or self.state.get("generated_profile") == sha(rd(profile).encode())

    def save(self) -> None:
        """onboard.json 只放项目事实（随代码入库）；本机位置（基座仓、模板仓）放 local.json，不入库。"""
        if self.generated_profile and self.landscape("backend").is_file():
            self.state["generated_profile"] = sha(rd(self.landscape("backend")).encode())
        facts = {k: v for k, v in self.state.items() if k not in LOCAL_KEYS}
        local = {k: v for k, v in self.state.items() if k in LOCAL_KEYS}
        wr(self.state_path, json.dumps(facts, ensure_ascii=False, indent=2) + "\n")
        if local:
            wr(self.local_path, json.dumps(local, ensure_ascii=False, indent=2) + "\n")
            ign = self.state_path.parent / ".gitignore"
            cur = rd(ign) if ign.is_file() else ""
            if "local.json" not in cur.split():
                wr(ign, cur + ("" if not cur or cur.endswith("\n") else "\n") + "local.json\n")

    @property
    def lines(self) -> list[str]:
        return [l for l in LINES if (self.ai / l).is_dir()]

    def landscape(self, line: str) -> pathlib.Path:
        return self.ai / line / "architecture" / "system-landscape.md"


def resolve_ctx(args) -> Ctx:
    if args.target:
        project = pathlib.Path(args.target).expanduser().resolve()
        return Ctx(project, project / "AI-Native")
    if TEMPLATE_MODE:
        sys.exit("[ERROR] 当前在模板仓内运行：请加 --target <项目根> 指定要接入的项目。")
    return Ctx(AI.parent, AI)


# ───────────────────────── 1. 安装 ─────────────────────────
def detect_form(project: pathlib.Path) -> tuple[str, list[str]]:
    """返回 (existing|new, 依据列表)。"""
    marks = ("pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle", "app.json", "package.json",
             "go.mod", "Cargo.toml", "pyproject.toml", "requirements.txt")   # 非 Java 工程也算存量：不拿 Java 基座的约定去套
    hits = [rel(p, project) for p in walk_files(project, names=set(marks), max_depth=3)]
    if hits or (project / "src").is_dir():
        return "existing", hits[:5] or ["src/"]
    return "new", []


FRONTENDS = {"web": "Web", "miniprogram": "微信小程序"}


def frontend_json(path: pathlib.Path) -> dict:
    try:
        data = json.loads(rd(path).lstrip("\ufeff"))
        return data if isinstance(data, dict) else {}
    except (ValueError, OSError):
        return {}


def frontend_scan(project: pathlib.Path, roots: list[str] | None = None) -> dict:
    """每个应用独立取证。仅查看入口、配置和直接依赖，不执行项目脚本。"""
    selected = {project / d for d in roots or []}
    if selected:
        # 分包源码根的 project.config.json 常放在上级。只采纳指向已选应用的配置。
        dirs = selected | {p for d in selected for p in d.parents
                           if p.is_relative_to(project) and (p / "project.config.json").is_file()}
    else:
        dirs = {p.parent for p in walk_files(project, names={"app.json", "package.json", "index.html",
                                                             "project.config.json"}, max_depth=5, frontend=True)}
    apps = {}
    for root in sorted(dirs):
        pkg = frontend_json(root / "package.json")
        deps = {key for section in ("dependencies", "devDependencies")
                for key in (pkg.get(section) if isinstance(pkg.get(section), dict) else {})}
        if {"@dcloudio/uni-app", "@tarojs/taro"} & deps:
            continue  # 跨端编译产物不能证明源码使用原生框架
        config = frontend_json(root / "project.config.json")
        mini = config.get("miniprogramRoot")
        target = (root / mini).resolve() if isinstance(mini, str) and mini else root
        in_scope = not selected or root in selected or target in selected
        if (in_scope and target.is_relative_to(root) and not SCAN_IGNORE.intersection(target.relative_to(project).parts)
                and (target / "app.json").is_file()):
            app = frontend_json(target / "app.json")
            pages = app.get("pages")
            configured = config.get("compileType") == "miniprogram" or bool(isinstance(mini, str) and mini)
            if isinstance(pages, list) and pages and all(isinstance(p, str) and p for p in pages):
                native = any((target / f"app.{ext}").is_file() for ext in ("js", "ts")) and any(
                    (target / (p + ".wxml")).is_file() for p in pages[:5]
                    if (target / p).resolve().is_relative_to(target))
                if configured or native:
                    proof = rel(root / "project.config.json", project) if configured else "应用入口及页面"
                    apps.setdefault(rel(target, project), {
                        "端形态": ("微信小程序", "app.json、" + proof),
                        "框架": ("微信小程序原生", "app.json"),
                        "页面": (f"主包 {len(pages)} 页" + ("，含分包" if app.get("subpackages") or app.get("subPackages") else "")
                               + ("，有 tabBar" if app.get("tabBar") else ""), "app.json")})

        if selected and root not in selected:
            continue
        scripts = pkg.get("scripts")
        scripts = scripts if isinstance(scripts, dict) else {}
        commands = " ".join(v for k, v in scripts.items() if k in ("dev", "start", "build") and isinstance(v, str))
        html = root / "index.html"
        entry = next((f for d in ("src", ".") for name in ("main", "index", "app")
                      for ext in ("tsx", "jsx", "ts", "js", "mjs") if (f := root / d / f"{name}.{ext}").is_file()), None)
        code = rd(entry)[:32768] if entry else ""
        framework = proof = ""
        if ("vue" in deps and re.search(r"['\"]vue['\"]", code)
                and re.search(r"\b(?:createApp|createSSRApp|new\s+Vue)\s*\(", code)
                and re.search(r"\.\s*\$?mount\s*\(|\bel\s*:", code)):
            framework, proof = "Vue", rel(entry, root)
        elif "react-dom" in deps and "react-dom" in code and re.search(r"\b(?:createRoot|hydrateRoot|render)\s*\(", code):
            framework, proof = "React", rel(entry, root)
        elif "next" in deps and re.search(r"\bnext\s+(dev|build|start)\b", commands) and any(
                (root / d).is_dir() for d in ("app", "pages", "src/app", "src/pages")):
            framework, proof = "Next.js", "package.json、路由目录"
        elif "nuxt" in deps and re.search(r"\bnuxt\s+(dev|build|start)\b", commands) and any(root.glob("nuxt.config.*")):
            framework, proof = "Nuxt", "package.json、nuxt.config"
        elif html.is_file() and re.search(
                r"""<script\b(?![^>]*\btype\s*=\s*['"]?(?:application/(?:ld\+)?json|importmap|text/template)\b)"""
                r"""(?:[^>]*\bsrc\s*=\s*['"]?[^'"\s>]+|[^>]*>\s*[^<\s])""", rd(html)[:32768], re.I):
            proof = "index.html"
        if not proof:
            continue
        facts = {"端形态": ("Web", proof)}
        if framework:
            facts["框架"] = (framework, "package.json、" + proof if entry and proof == rel(entry, root) else proof)
        if entry and proof == rel(entry, root) and entry.suffix in (".ts", ".tsx"):
            facts["入口语言"] = ("TypeScript", rel(entry, root))
        if "vite" in deps and re.search(r"\bvite\b", commands):
            facts["构建"] = ("Vite", "package.json scripts")
        key = rel(root, project)
        if key in apps:
            facts = {"端形态": ("", "同目录存在多个运行端，需核实目标")}
        apps[key] = facts

    for key, facts in apps.items():
        pkg = frontend_json(project / key / "package.json")
        scripts = pkg.get("scripts")
        if isinstance(scripts, dict):
            for label, choices in (("开发", ("dev", "start")), ("构建", ("build",)), ("测试", ("test", "test:unit"))):
                script = next((k for k in choices if isinstance(scripts.get(k), str) and scripts[k].strip()
                               and "no test specified" not in scripts[k]), None)
                if script:
                    facts[label + "脚本"] = (script, "package.json scripts")
                    if label == "测试":
                        runner = re.search(r"\b(vitest|jest|node --test)\b", scripts[script])
                        if runner:
                            facts["测试"] = (runner[1], "package.json scripts." + script)
        if facts["端形态"][0] == "微信小程序":
            files = walk_files(project / key, suffixes={".js", ".ts"}, max_depth=5, frontend=True)
            callers = [rel(f, project / key) for f in files if "wx.request(" in rd(f)][:4]
            if callers:
                facts["请求调用"] = ("、".join(callers), "wx.request")
    return apps


def detect_lines(project: pathlib.Path, form: str, apps: dict | None = None) -> list[str]:
    lines = []
    if form != "new" and any(walk_files(project, names={"pom.xml", "build.gradle", "build.gradle.kts"}, max_depth=3, frontend=True)):
        lines.append("backend")
    if apps is None:
        apps = frontend_scan(project)
    if apps:
        lines.append("frontend")
    if not lines and any(walk_files(project, names={"package.json", "app.json", "index.html", "project.config.json"}, max_depth=5)):
        return []
    return lines or ["backend"]


def template_files() -> list[pathlib.Path]:
    try:
        out = subprocess.run(["git", "-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard"],
                             cwd=AI, capture_output=True, text=True, encoding="utf-8", check=True).stdout
        files = [AI / l for l in out.splitlines() if l.strip()]
        if files:
            return [f for f in files if f.is_file()]
    except (OSError, subprocess.CalledProcessError):
        pass
    return [p for p in AI.rglob("*") if p.is_file() and not (set(p.relative_to(AI).parts) & COPY_IGNORE)]


# ── 模板版本与安装文件校验值（升级时据此判断哪些文件项目没改过，可以直接替换）──
FILES_JSON = "template-files.json"        # .ai-native/ 下：每个装进项目的模板文件 → 安装时内容的 sha256
UPGRADE_DOC = "UPGRADE.md"                # 模板仓根：每版升级说明（新检查从哪版生效、在途文档要补什么）
PROJECT_ASSETS = ("backend/architecture/", "frontend/architecture/", "backend/glossary/", "frontend/glossary/",
                  "frontend/docs/handoff/", "AGENTS.md")   # 项目资产：升级不碰（另有 _golden/ 与已接管的规范）


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# 项目写的段落：模板里用 <!-- project:名字 --> … <!-- /project:名字 --> 包起来（如基座事实表、编号预留、既成做法）。
# 校验值只算标记以外的部分；升级时换掉标记以外的规则文字，标记里的项目内容原样搬到新版里。
PB_RE = re.compile(r"(<!-- project:([\w-]+) -->\n)(.*?)(<!-- /project:\2 -->)", re.S)


def norm_text(data: bytes) -> str | None:
    try:
        return data.decode("utf-8").replace("\r\n", "\n")
    except UnicodeDecodeError:
        return None


def skeleton(text: str) -> str:
    return PB_RE.sub(lambda m: m.group(1) + m.group(4), text)


def fhash(data: bytes) -> str:
    """升级比对用的校验值：换行统一成 \\n（Windows 自动转换换行不算改动），项目段落不算。"""
    t = norm_text(data)
    return sha(data) if t is None else sha(skeleton(t).encode("utf-8"))


def lost_blocks(new: bytes, cur: bytes) -> list[str]:
    """项目当前文件里有、新版模板里没有的项目段落名（模板删掉或改名了标记）：换新会丢内容，要手工合并。"""
    nt, ct = norm_text(new), norm_text(cur)
    if nt is None or ct is None:
        return []
    have = {m.group(2) for m in PB_RE.finditer(nt)}
    return [m.group(2) for m in PB_RE.finditer(ct) if m.group(2) not in have and m.group(3).strip()]


def transplant(new: bytes, cur: bytes) -> bytes:
    """新版模板文字 + 项目当前文件里各个项目段落的内容。"""
    nt, ct = norm_text(new), norm_text(cur)
    if nt is None or ct is None or "<!-- project:" not in nt:
        return new
    blocks = {m.group(2): m.group(3) for m in PB_RE.finditer(ct)}
    return PB_RE.sub(lambda m: m.group(1) + blocks.get(m.group(2), m.group(3)) + m.group(4), nt).encode("utf-8")


def template_rev() -> tuple[str, str]:
    """模板仓当前提交号和提交日期；不是 git 仓时返回空。"""
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%H %cs"], cwd=AI, capture_output=True, text=True, check=True).stdout.split()
        return (out[0], out[1]) if len(out) == 2 else ("", "")
    except (OSError, subprocess.CalledProcessError):
        return ("", "")


def load_hashes(ctx: Ctx) -> dict:
    f = ctx.state_path.parent / FILES_JSON
    try:
        return json.loads(rd(f)) if f.is_file() else {}
    except ValueError:
        return {}


def save_hashes(ctx: Ctx, hashes: dict) -> None:
    wr(ctx.state_path.parent / FILES_JSON, json.dumps(dict(sorted(hashes.items())), ensure_ascii=False, indent=1) + "\n")


def record_rev(ctx: Ctx, force: bool = False) -> None:
    rev, day = template_rev()
    if rev and (force or not ctx.state.get("template_rev")):
        ctx.state.update({"template_rev": rev, "template_date": day})


def install(ctx: Ctx, lines: list[str], form: str = "existing", pack: str = "microservices",
            reset: tuple[str, ...] = ()) -> None:
    if not TEMPLATE_MODE:
        missing = [l for l in lines if not (ctx.ai / l).is_dir()]
        if missing:
            sys.exit(f"[ERROR] AI-Native/ 下缺少 {missing}：请回到模板仓用 --target 追加该线。")
        print("[安装] AI-Native/ 已就位，跳过复制")
        return
    if ctx.ai.resolve() == AI.resolve():
        sys.exit("[ERROR] --target 不能指向模板仓自身的上级目录。")
    ctx.project.mkdir(parents=True, exist_ok=True)
    old_pack = ctx.state.get("pack")
    switching = bool(old_pack) and old_pack != pack          # 换架构形态：把随结构变化的文件换成另一套
    if switching and not ctx.generated_profile:
        sys.exit("[ERROR] 画像已有项目补充，不能整份覆盖。请先保留项目内容，按新结构迁移画像。")
    adopted = {f"backend/standards/{s['file']}" for s in template_slots() if s["id"] in ctx.state.get("standards", {})}
    resets = {f"backend/standards/{s['file']}" for s in template_slots() if s["id"] in reset}
    profile = "backend/architecture/system-landscape.md"
    copied = skipped = swapped = 0
    kept: list[str] = []
    hashes = load_hashes(ctx)
    old_present = [l for l in LINES if (ctx.ai / l).is_dir()]
    present = [l for l in LINES if l in lines or l in old_present]     # 这次装的线加上项目里已有的线
    added = [l for l in present if l not in old_present] if old_present else []   # 追加的另一条线
    ctx.added_lines = added
    refreshed = 0
    for src in template_files():
        r = src.relative_to(AI)
        if set(r.parts) & COPY_IGNORE:
            continue
        posix = r.as_posix()
        if added and src.suffix == ".md" and (ctx.ai / r).is_file() and posix not in adopted:
            # 追加另一条线：没改过的文档里「接了某线才有」的文字换回链接
            raw = rd(src)
            before, after = render_doc(raw, posix, old_pack or pack, old_present), render_doc(raw, posix, pack, present)
            if before != after and rd(ctx.ai / r) == before:
                wr(ctx.ai / r, after)
                hashes[posix] = fhash((ctx.ai / r).read_bytes())
                refreshed += 1
                continue
        if r.parts[0] in LINES and r.parts[0] not in lines:
            continue
        if posix in COPY_SKIP_FILES or posix.startswith(COPY_SKIP_PREFIX):
            continue
        if posix in LINE_ONLY and LINE_ONLY[posix] not in present:
            continue
        if any(x.startswith(".") for x in r.parts[:-1]):        # 任何点目录（编辑器 / 工具残留）
            continue
        if posix.startswith("backend/presets/") and form != "new":   # 预设只有新项目用得上
            continue
        dst = ctx.ai / r
        if posix == "AGENTS.md":    # 模板仓自己的入口不进项目（它开头写着「本仓库是模板」），放一个说明占位
            if not dst.exists():
                wr(dst, AGENTS_STUB)
                copied += 1
            continue
        raw = rd(src) if src.suffix == ".md" else ""
        has_arch = bool(raw) and bool(ARCH_MARK.search(raw))
        out = render_doc(raw, posix, pack, present) if raw else ""
        if dst.exists():
            if posix in resets:                                   # 恢复某个规范槽位的模板默认内容
                wr(dst, out)
                hashes[posix] = fhash(dst.read_bytes())
                swapped += 1
            elif switching and has_arch and posix not in adopted:
                # 画像只允许重建脚本生成且未经人工补充的版本。
                if fhash(dst.read_bytes()) == fhash(render_doc(raw, posix, old_pack, present).encode()) or posix == profile:
                    if posix == profile:
                        out = migrate_choices(ctx, rd(dst), out)
                    dst.write_bytes(transplant(out.encode(), dst.read_bytes()))
                    hashes[posix] = fhash(dst.read_bytes())
                    swapped += 1
                else:
                    kept.append(posix)
            else:                   # 重跑或追加另一条线：已有文件一律不覆盖
                skipped += 1
            continue
        if raw and out != raw:
            wr(dst, out)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        hashes[posix] = fhash(dst.read_bytes())
        copied += 1
    save_hashes(ctx, hashes)
    if copied:          # 一个文件都没复制（早期接入的项目重跑）时不记版本号，否则会把旧文件记成最新版
        record_rev(ctx)
    for sid in reset:
        ctx.state.get("standards", {}).pop(sid, None)
        ctx.state.get("supplements", {}).pop(sid, None)
    ctx.state.update({"pack": pack, "template": str(AI)})
    arch_note = f"；随架构形态变化的内容按「{'微服务' if pack == 'microservices' else '单体'}」安装" if "backend" in lines else ""
    print(f"[安装] 复制 {copied} 个文件到 {ctx.ai}（已存在跳过 {skipped} 个，不带 .git{arch_note}）")
    if swapped:
        print(f"[安装] 已换成对应结构或恢复默认的文件 {swapped} 个")
    if added:
        print(f"[安装] 追加了{'、'.join(LINE_NAMES[l] for l in added)}线：{refreshed} 个没改过的文档里「接了某线才有」的文字已换回链接；"
              "项目改过的文档没动，在模板仓里运行 upgrade 预演可以列出来")
    if kept:
        print(f"[安装] 这 {len(kept)} 个文件在项目里被改过，没有自动替换，请对照模板手工处理：" + "、".join(kept[:8]) + (" 等" if len(kept) > 8 else ""))


def template_history(posix: str, pack: str, cache: dict, lines=LINES) -> set[str]:
    """模板仓里这个文件历史上每一版（按本项目的结构渲染后）的校验值：早期接入没记校验值时，用它认出没改过的旧版。"""
    if posix in cache:
        return cache[posix]
    out: set[str] = set()
    try:
        revs = subprocess.run(["git", "log", "--format=%H", "--", posix], cwd=AI, capture_output=True, text=True).stdout.split()
        for rv in revs:
            r = subprocess.run(["git", "show", f"{rv}:{posix}"], cwd=AI, capture_output=True)
            if r.returncode != 0:
                continue
            data = r.stdout
            t = norm_text(data)
            if t is not None and posix.endswith(".md"):
                out.add(fhash(render_arch(t, pack).encode("utf-8") if ARCH_MARK.search(t) else data))   # 旧版安装脚本不处理跨线链接
                data = render_doc(t, posix, pack, lines).encode("utf-8")
            out.add(fhash(data))
    except OSError:
        pass
    cache[posix] = out
    return out


def project_dirty(project: pathlib.Path) -> list[str]:
    try:
        r = subprocess.run(["git", "-C", str(project), "status", "--porcelain"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    except OSError:
        return []
    return [l for l in r.stdout.splitlines() if l.strip()] if r.returncode == 0 else []


def upgrade(ctx: Ctx, apply: bool = False) -> int:
    """模板升级（在新版模板仓内运行）。默认只预演；加 --apply 才写入。
    项目没改过的文件换成新版（项目段落原样保留）；模板没动的不提示；项目删掉的不装回；项目资产不碰。"""
    if not TEMPLATE_MODE:
        sys.exit("[ERROR] upgrade 要在新版模板仓内运行：python3 scripts/onboard.py upgrade --target <项目根> [--apply]")
    if not ctx.ai.is_dir():
        sys.exit(f"[ERROR] {ctx.ai} 不存在：这个项目还没接入，先运行 onboard.py --target <项目根>。")
    if apply:
        dirty = project_dirty(ctx.project)
        if dirty:
            print(f"[升级] 项目工作区有 {len(dirty)} 处未提交的改动，先提交或暂存再升级，便于升级后对比和回退：\n  " + "\n  ".join(dirty[:10]))
            return 1
    lines, pack, form = ctx.lines, ctx.state.get("pack", "microservices"), ctx.state.get("form", "existing")
    adopted = {f"backend/standards/{s['file']}" for s in template_slots() if s["id"] in ctx.state.get("standards", {})}
    hashes = load_hashes(ctx)
    old_rev, old_day = ctx.state.get("template_rev", ""), ctx.state.get("template_date", "")
    # 项目整个删掉的技能目录：校验值表里有它的文件、项目里目录已不在
    cut_dirs = {"/".join(k.split("/")[:3]) for k in hashes if re.match(r"^(backend|frontend)/skills/[^/]+/", k)
                and not (ctx.ai / "/".join(k.split("/")[:3])).is_dir()}
    plan: list[tuple[str, str, bytes]] = []        # (动作, 路径, 写入内容)
    added, replaced, old_ok, conflict, unknown, removed = [], [], [], [], [], []
    same = assets = kept = 0
    seen, hist = set(), {}
    for src in template_files():
        r = src.relative_to(AI)
        posix = r.as_posix()
        if set(r.parts) & COPY_IGNORE or posix in COPY_SKIP_FILES or posix.startswith(COPY_SKIP_PREFIX):
            continue
        if any(x.startswith(".") for x in r.parts[:-1]) or (r.parts[0] in LINES and r.parts[0] not in lines):
            continue
        if posix.startswith("backend/presets/") and form != "new":
            continue
        if posix in LINE_ONLY and LINE_ONLY[posix] not in lines:
            continue
        seen.add(posix)
        if posix.startswith(PROJECT_ASSETS) or "/_golden/" in f"/{posix}" or posix in adopted:
            assets += 1
            continue
        raw = rd(src) if src.suffix == ".md" else ""
        new = render_doc(raw, posix, pack, lines).encode("utf-8") if raw else src.read_bytes()
        dst, rec, h_new = ctx.ai / r, hashes.get(posix), fhash(new)
        if not dst.exists():
            if rec or "/".join(posix.split("/")[:3]) in cut_dirs:
                removed.append(posix)               # 项目删掉的（裁剪），不装回
            else:
                plan.append(("add", posix, new))
                added.append(posix)
            continue
        cur = dst.read_bytes()
        h_cur = fhash(cur)
        if h_cur == h_new:
            hashes[posix] = h_new
            same += 1
        elif lost_blocks(new, cur):                 # 新版模板删掉或改名了项目段落标记：换新会丢项目内容
            conflict.append(f"{posix}（新版模板里没有项目段落 {'、'.join(lost_blocks(new, cur))}，自动替换会丢掉这些内容）")
        elif rec and h_cur == rec:                  # 项目没改过规则部分：换新，项目段落搬过去
            plan.append(("put", posix, transplant(new, cur)))
            replaced.append(posix)
        elif rec and h_new == rec:                  # 模板这一侧没变，是项目自己改的：不提示
            kept += 1
        elif rec:
            conflict.append(posix)
        elif h_cur in template_history(posix, pack, hist, lines):   # 早期接入没记校验值：内容等于模板某个旧版，就是没改过
            plan.append(("put", posix, transplant(new, cur)))
            old_ok.append(posix)
        else:
            unknown.append(posix)
    name = ctx.state.get("name") or ctx.project.name
    for fn in ("AGENTS.md", "AGENTS.ai-native.md"):           # 项目根入口
        f, key = ctx.project / fn, ROOT_KEY.format(fn)
        if not f.is_file() or (fn == "AGENTS.md" and (ctx.project / "AGENTS.ai-native.md").is_file()):
            continue
        new_tpl = rd(AI / "templates" / "AGENTS.template.md")       # 用新版模板仓里的入口模板，一次升到位
        cur_t, body = rd(f), render_agents(ctx, name, render_arch(new_tpl, pack) if ARCH_MARK.search(new_tpl) else new_tpl)
        if re.sub(r"\d{4}-\d{2}-\d{2}", "", cur_t) == re.sub(r"\d{4}-\d{2}-\d{2}", "", body):
            same += 1
        elif hashes.get(key) == fhash(f.read_bytes()):
            plan.append(("put", f"../{fn}", body.encode("utf-8")))
            replaced.append(fn)
        else:
            conflict.append(f"{fn}（项目根入口{'，接入时没记校验值' if key not in hashes else '，项目改过'}；对照 AI-Native/templates/AGENTS.template.md）")
    gone = sorted(k for k in hashes if not k.startswith("../") and k not in seen and (ctx.ai / k).exists())
    new_rev = template_rev()[0]
    head = "[升级]" if apply else "[升级预演]"
    print(f"{head} 模板 {old_rev[:8] or '（接入时没记版本）'} → {new_rev[:8] or '（模板仓不是 git 仓）'}")
    print(f"{head} 新增 {len(added)} 个，替换 {len(replaced) + len(old_ok)} 个项目没改过的文件，{same} 个已是新版，"
          f"项目改过而模板没变的 {kept} 个不动，项目资产 {assets} 个不碰")

    def show(title: str, items: list[str]) -> None:
        if items:
            print(f"{head} {title}（{len(items)} 个）：\n  " + "\n  ".join(items))
    show("新增", added)
    show("替换成新版（项目段落原样保留）", replaced)
    show("接入时没记校验值，内容等于模板旧版，替换成新版", old_ok)
    show("项目改过、模板也改了，请对照模板手工合并", conflict)
    show("接入时没记校验值、也不等于模板任何旧版，请对照后手工处理", unknown)
    show("项目删掉的（裁剪），不装回", removed)
    show("模板里已删除、项目里还在，确认没用后删掉", gone)
    log = ""
    if old_rev:
        try:
            log = subprocess.run(["git", "log", "--format=  %h %s", f"{old_rev}..HEAD"], cwd=AI, capture_output=True,
                                 text=True, encoding="utf-8").stdout.rstrip()
        except OSError:
            pass
    if log:
        print(f"{head} 这次跨过的模板提交：\n" + log)
    doc = rd(AI / UPGRADE_DOC)
    due = [b for b in re.split(r"(?m)^(?=## \d{4}-\d{2}-\d{2})", doc) if re.match(r"## (\d{4}-\d{2}-\d{2})", b)
           and (not old_day or re.match(r"## (\d{4}-\d{2}-\d{2})", b).group(1) >= old_day)]
    if due:
        print(f"{head} 升级说明（{UPGRADE_DOC}，{'接入或上次升级以来' if old_day else '全部'}）：\n" + "\n".join(b.rstrip() for b in due))
    coord = project_coord(ctx)[0] if "backend" in lines and ctx.state.get("base") != "none" else None
    old_c = parse_coord(ctx.state.get("base_coord", ""))
    moved = bool(coord and old_c and coord_label(coord) == coord_label(old_c) and concrete(coord[2]) and concrete(old_c[2]) and coord[2] != old_c[2])
    if moved and not apply:
        print(f"{head} 基座版本 {old_c[2]} → {coord[2]}：--apply 时按新坐标重新找基座（本机仓库或 {coord[2]} 版文档包），"
              f"并把基座事实表里不是 {coord[2]} 的行标「待复核」")
    if "frontend" in lines:
        issue = frontend_issue(ctx, rd(ctx.landscape("frontend")))
        if issue:
            print(f"{head} 前端画像需核对：{issue}。升级后运行 draft，保留项目补充。")
            if apply:
                ctx.state.pop("confirmed", None)
    if not apply:
        print(f"{head} 以上只是预演，没有改任何文件。确认后加 --apply 再跑一次（项目工作区要先提交干净）。")
        return 0
    for _, posix, data in plan:
        dst = ctx.ai / posix if not posix.startswith("../") else ctx.project / posix[3:]
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
        key = posix if not posix.startswith("../") else ROOT_KEY.format(posix[3:])
        hashes[key] = fhash(data)
    save_hashes(ctx, hashes)
    record_rev(ctx, force=True)
    for n in distribute(ctx, "auto"):
        print(n)
    if moved:
        b, note = resolve_base(ctx)
        for n in ctx.notes + ([note] if note else []):
            print(n.replace("[基座]", "[升级][基座]", 1))
        if b is not None:
            print(f"[升级][基座] 基座接入规范、画像里来自基座的结论，按 {b} 里的新版本文档核对一遍")
    ctx.save()
    print("[升级] 下一步：处理上面列出的文件，跑已接入各线的 validate-skills.sh 和 onboard.py check，按 ONBOARDING.md 第 4 步处理接入审查后提交。")
    return 0


def read_slots(root: pathlib.Path) -> list[dict]:
    """先校验槽位结构，避免把损坏的字段当作文件名或必答项使用。"""
    try:
        slots = json.loads(rd(root / "backend/standards/slots.json"))["slots"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    if not isinstance(slots, list):
        return []
    for item in slots:
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) and item[k].strip()
                                                for k in ("id", "file", "title", "plain")):
            return []
        if not re.fullmatch(r"[a-z0-9-]+", item["id"]) or item["file"] != item["id"] + ".md":
            return []
        for values in (item.get("must_answer"), item.get("keywords", [])):
            if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
                return []
        if not item["must_answer"]:
            return []
    return slots


def template_slots() -> list[dict]:
    return read_slots(AI)


def render_agents(ctx: Ctx, name: str, tpl: str | None = None) -> str:
    """tpl：入口模板原文（升级时传新版模板仓里按架构形态渲染好的那份）；不传就用项目里已装的。"""
    today = datetime.date.today().isoformat()
    if "backend" in ctx.lines:
        s = tpl if tpl is not None else rd(ctx.ai / "templates" / "AGENTS.template.md")   # 安装时已按架构形态取好对应的那一套
        arch = ctx.state.get("arch", "microservices")
        s = s.replace("架构形态：单体）", f"架构形态：{ARCH_NAMES.get(arch, '单体')}）")
        if "frontend" not in ctx.lines:     # 只接后端线：入口里不指向前端线的文件
            s = "\n".join(l for l in s.split("\n") if not (l.startswith("|") and "AI-Native/frontend/" in l))
        return s.replace("{项目名}", name).replace("{YYYY-MM-DD}", today)
    return (f"# {name} — AI 协作者入口（前端线）\n\n"
            "> 项目事实只写在 `AI-Native/frontend/architecture/system-landscape.md`；契约只认 `docs/handoff/`，前端不定义接口。\n"
            "> 日常用法见 `AI-Native/frontend/USAGE.md`；技能正文在 `AI-Native/frontend/skills/<技能名>/SKILL.md`。\n"
            "> 已有前端功能的独立缺陷用 `frontend-bugfix`。\n"
            "> 主会话怎么派子代理、什么能并行、构建跑多大范围，按 `AI-Native/frontend/rules/execution-cadence.md`。\n"
            "> 前端审查、结论复用和差量复审按 `AI-Native/frontend/rules/code-review.md`。\n"
            "> 画像里标 `[TBD]` / `[待确认]` 的项尚未定稿：命中时停下来问人，不要猜。\n\n"
            "## 常用指令\n\n"
            "| 用户说 | 怎么做 |\n|--------|--------|\n"
            "| 「升级工作流」「升级模板」「更新 AI-Native」，或只说「升级」 | 前端线不涉及基座，「升级」就是升级工作流。按 `AI-Native/ONBOARDING.md`「升级」一节的「升级工作流」："
            "拉新版模板仓，在**模板仓内**运行 `python3 scripts/onboard.py upgrade --target <项目根>` 预演，项目工作区提交干净后加 `--apply`；"
            "按输出手工合并列出的文件，跑 `validate-skills.sh` 和 `onboard.py check` 后提交 |\n\n"
            f"| 日期 | 变更 |\n|------|------|\n| {today} | 初版（由 AI-Native 模板生成） |\n")


ROOT_KEY = "../{}"                         # 项目根下由模板生成的入口文件，在校验值表里的键


def note_root(ctx: Ctx, f: pathlib.Path) -> None:
    h = load_hashes(ctx)
    h[ROOT_KEY.format(f.name)] = fhash(f.read_bytes())
    save_hashes(ctx, h)


def write_agents(ctx: Ctx, name: str) -> str:
    target = ctx.project / "AGENTS.md"
    body = render_agents(ctx, name)
    if not target.exists():
        wr(target, body)
        note_root(ctx, target)
        return "已生成项目根 AGENTS.md"
    cur = rd(target)
    rec = load_hashes(ctx).get(ROOT_KEY.format("AGENTS.md"))
    undated = lambda t: re.sub(r"\d{4}-\d{2}-\d{2}", "", t)
    if getattr(ctx, "added_lines", None) and undated(cur) != undated(body):
        if rec and rec == fhash(target.read_bytes()):
            wr(target, body)
            note_root(ctx, target)
            return "追加了另一条线：项目根 AGENTS.md 是脚本生成、没改过的，已按现在接的线重新生成"
        return ("追加了另一条线：项目根 AGENTS.md 改过，没动；对照 " +
                ("AI-Native/templates/AGENTS.template.md" if "backend" in ctx.lines else "前端入口") + " 手工补上另一条线的指向")
    if "AI-Native/" in cur and BLOCK_BEGIN not in cur and not (ctx.project / "AGENTS.ai-native.md").exists():
        wrong = MICRO_ONLY_MARKS if arch_pack(ctx.state.get("arch", "microservices")) == "monolith" else MONO_ONLY_MARKS
        if "（由 AI-Native" in cur and any(k in cur for k in wrong) and "backend" in ctx.lines:
            wr(target, body)        # 本脚本生成的入口，但编码约束是另一种结构的：整份重生成
            note_root(ctx, target)
            return "项目根 AGENTS.md 的编码约束与架构形态不符，已按当前形态重新生成"
        return "项目根 AGENTS.md 已指向 AI-Native，保持不动"
    wr(ctx.project / "AGENTS.ai-native.md", body)
    note_root(ctx, ctx.project / "AGENTS.ai-native.md")
    block = (f"{BLOCK_BEGIN}\n## AI-Native 工作流\n\n"
             "本项目已接入 AI-Native 工作流。做需求、设计、编码、测试、修缺陷前，**先读 [AGENTS.ai-native.md](AGENTS.ai-native.md)**"
             "（编码约束、流水线与审查门禁）；项目事实只写在 `AI-Native/*/architecture/system-landscape.md`。\n"
             f"{BLOCK_END}\n")
    if BLOCK_BEGIN in cur:
        cur = re.sub(re.escape(BLOCK_BEGIN) + r".*?" + re.escape(BLOCK_END) + r"\n?", block, cur, flags=re.S)
    else:
        cur = cur.rstrip("\n") + "\n\n" + block
    wr(target, cur)
    return "项目已有 AGENTS.md：原文不动，追加指针块并生成 AGENTS.ai-native.md（是否合并成一份由你决定）"


# ───────────────────────── Agent 技能指针 ─────────────────────────
def detect_agents(project: pathlib.Path) -> list[str]:
    """识别正在执行本命令的 Agent（看它注入的环境变量），不看项目里有哪些目录。
    目录只说明项目曾被哪个工具打开过，不说明现在是谁在用；识别不到时交给执行者用 --agent 自报。"""
    return [a for a, keys in AGENT_ENV.items() if any(k == e or (k.endswith("_") and e.startswith(k)) for e in os.environ for k in keys)]


def frontmatter(skill_md: pathlib.Path) -> str | None:
    m = re.match(r"---\n(.*?)\n---\n", rd(skill_md), flags=re.S)
    return m.group(1) if m else None


def distribute(ctx: Ctx, agent: str) -> list[str]:
    """在 Agent 技能目录生成指针文件：只带 name/description，正文指回 AI-Native 下的单一来源。"""
    if agent == "auto":       # 正在执行的 Agent + 以前分发过的（刷新指针用）
        agents = list(dict.fromkeys(detect_agents(ctx.project) + [a for a in ctx.state.get("agents", []) if a in AGENT_DIRS]))
    else:
        agents = [] if agent == "none" else [a.strip() for a in agent.split(",") if a.strip()]
    notes = []
    for a in agents:
        if a not in AGENT_DIRS:
            sys.exit(f"[ERROR] 未知 Agent「{a}」，可选：{' / '.join(AGENT_DIRS)} / auto / none")
        skills_dir = ctx.project / AGENT_DIRS[a][1]
        n = 0
        for line in ctx.lines:
            for sk in sorted((ctx.ai / line / "skills").glob("*/SKILL.md")):
                fm = frontmatter(sk)
                if fm is None:
                    continue
                src_rel = rel(sk, ctx.project)
                stub = skills_dir / sk.parent.name / "SKILL.md"
                if stub.exists() and STUB_BANNER not in rd(stub):
                    notes.append(f"  [跳过] {rel(stub, ctx.project)} 已存在且非本脚本生成")
                    continue
                wr(stub, f"---\n{fm}\n---\n{STUB_BANNER}\n# {sk.parent.name}（指针）\n\n"
                         f"本技能正文在 `{src_rel}`（相对项目根）。\n\n"
                         "执行前**完整读取该文件**并按其步骤执行；文中的相对路径（`references/`、`templates/`、"
                         "`../../rules/` 等）一律以该文件所在目录为基准解析。不要只凭本指针的描述行事。\n")
                n += 1
        if a == "claude" and not (ctx.project / "CLAUDE.md").exists():
            wr(ctx.project / "CLAUDE.md", "@AGENTS.md\n")
            notes.append("  已生成 CLAUDE.md（@AGENTS.md）")
        notes.insert(0, f"[分发] {a}：{n} 个技能指针 → {AGENT_DIRS[a][1]}/")
    if not agents and agent == "auto":
        notes.append("[分发] 没识别出是哪个 Agent 在执行接入，技能指针未分发。执行接入的 AI 请用自己的身份补一条："
                     "`onboard.py distribute --agent <cursor|claude|codex|copilot>`（团队里还有人用别的 Agent 就用逗号列全）。"
                     "不分发也能用：读 AGENTS.md 的 Agent 可按路径直呼 SKILL.md")
    if agent != "none":
        ctx.state["agents"] = agents
    return notes


# ───────────────────────── 画像表格读写 ─────────────────────────
def unconfirmed(value: str) -> bool:
    """单元格是否仍可被脚本覆盖：占位、[TBD] 或 [待确认]。人确认过的值一律不动。"""
    return TBD in value or PENDING in value or bool(re.search(r"(?:^|`)\{[^{}]+\}(?:`|$)", value.strip()))


def last_cell(line: str) -> tuple[str, str]:
    head, _, tail = line.rstrip().rstrip("|").rpartition("|")
    return head, tail.strip()


def set_row(text: str, prefix: str, value: str) -> tuple[str, bool]:
    """把以 prefix 开头的表格行的最后一格改成 value（仅当该格尚未确认）。"""
    lines = text.split("\n")
    for i, l in enumerate(lines):
        if l.startswith(prefix):
            head, cur = last_cell(l)
            if not unconfirmed(cur):
                return text, False
            lines[i] = f"{head}| {cell(value)} |"
            return "\n".join(lines), True
    return text, False


def get_row(text: str, prefix: str) -> str | None:
    for l in text.split("\n"):
        if l.startswith(prefix):
            return last_cell(l)[1]
    return None


def service_table(text: str, pack: str) -> tuple[int, list[list[str]]]:
    """定位画像 §二 的六列表，返回数据起始下标和解析后的行。"""
    lines = text.split("\n")
    start = next((i for i, line in enumerate(lines) if line.startswith("## 二、")), len(lines))
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    headers = [i for i in range(start, end) if lines[i].startswith(SVC_HEADERS)]
    expected = SVC_HEADERS[1 if pack == "monolith" else 0]
    if len(headers) != 1 or not lines[headers[0]].startswith(expected):
        raise ValueError(f"画像 §二 需保留与架构对应的唯一表头（{expected}…）")

    def cells(line: str) -> list[str]:
        # 仅移除外侧的管道符，保留空列与单元格里的转义管道符。
        parts = re.split(r"(?<!\\)\|", line.strip())
        if parts and not parts[0]:
            parts.pop(0)
        if parts and not parts[-1]:
            parts.pop()
        return [v.strip() for v in parts]

    h = headers[0]
    if len(cells(lines[h])) != 6:
        raise ValueError(f"画像 §二 第 {h + 1} 行表头应为 6 列")
    sep = cells(lines[h + 1]) if h + 1 < end else []
    if len(sep) != 6 or not all(re.fullmatch(r":?-+:?", v) for v in sep):
        raise ValueError(f"画像 §二 第 {h + 2} 行应为表头分隔行，请保留数据并补齐 |---|---|---|---|---|---|")
    rows, seen = [], {}
    for i in range(h + 2, end):
        line = lines[i].strip()
        if not line:
            j = i + 1
            while j < end and not lines[j].strip():
                j += 1
            if (j < end and lines[j].count("|") >= 5
                    and not (j + 1 < end and re.fullmatch(r"[ |:\t-]+", lines[j + 1]) and "|" in lines[j + 1])):
                raise ValueError(f"画像 §二 第 {i + 1} 行有空行，请将服务 / 模块数据行紧接分隔行连续填写")
            break
        if not line.startswith("|") and line.count("|") < 5:
            break
        row = cells(line)
        if len(row) != 6:
            raise ValueError(f"画像 §二 第 {i + 1} 行应为 6 列，实际 {len(row)} 列，单元格内的 | 请写成 \\|")
        key = row[1].strip("` ")
        if not key or key in ("—", "-"):
            raise ValueError(f"画像 §二 第 {i + 1} 行缺少服务 / 模块标识")
        if "{" not in key and not unconfirmed(key):
            if key in seen:
                raise ValueError(f"画像 §二 第 {i + 1} 行标识「{key}」与第 {seen[key]} 行重复")
            seen[key] = i + 1
        rows.append(row)
    return h + 2, rows


def replace_rows(text: str, header_prefix: str, rows: list[str]) -> tuple[str, bool]:
    """整表替换数据行（仅当现有行仍含 {占位}）。"""
    lines = text.split("\n")
    for i, l in enumerate(lines):
        if l.startswith(header_prefix):
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            if not rows or not any("{" in x or PENDING in x for x in lines[i + 2:j]):
                return text, False
            lines[i + 2:j] = rows
            return "\n".join(lines), True
    return text, False


def table_rows(text: str, header_prefix: str) -> list[str]:
    lines = text.split("\n")
    for i, l in enumerate(lines):
        if l.startswith(header_prefix):
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                j += 1
            return lines[i + 2:j]
    return []


def pending_rows(text: str) -> list[str]:
    return [l for l in text.split("\n") if l.startswith("|") and PENDING in l]


def row_id(line: str) -> str:
    first = line.strip().strip("|").split("|")[0]
    return re.sub(r"[*`\s]", "", first)


# ───────────────────────── 2a. 后端：存量扫码 ─────────────────────────
RESULT_NAMES = r"(?:Result|R|ApiResponse|ApiResult|CommonResult|AjaxResult|RestResult|ResponseResult)"


def pom_info(pom: pathlib.Path) -> tuple[str, set[tuple[str, str]]]:
    try:
        root = ET.fromstring(rd(pom))
    except ET.ParseError:
        return pom.parent.name, set()
    strip = lambda t: t.split("}")[-1]
    aid = next((c.text.strip() for c in root if strip(c.tag) == "artifactId" and c.text), pom.parent.name)
    deps = set()
    for el in root.iter():
        if strip(el.tag) == "dependency":
            kv = {strip(c.tag): (c.text or "").strip() for c in el}
            if kv.get("artifactId"):
                deps.add((kv.get("groupId", ""), kv["artifactId"]))
    return aid, deps


def pom_parent(pom: pathlib.Path) -> tuple[str, str, str] | None:
    try:
        root = ET.fromstring(rd(pom))
    except (ET.ParseError, OSError):
        return None
    strip = lambda t: t.split("}")[-1]
    for el in root:
        if strip(el.tag) == "parent":
            kv = {strip(c.tag): (c.text or "").strip() for c in el}
            if kv.get("artifactId"):
                return kv.get("groupId", ""), kv["artifactId"], kv.get("version", "")
    return None


def is_noise(md: pathlib.Path, project: pathlib.Path) -> bool:
    parts = [x.lower() for x in md.relative_to(project).parts]
    return any(x in NOISE_DIRS for x in parts) or (bool(parts) and parts[-1].endswith(NOISE_SUFFIX))


def adjacent_repos(project: pathlib.Path, cap: int = 300) -> list[pathlib.Path]:
    """项目同级目录、以及上一级目录下各目录的子目录里，带 pom.xml 的仓库（只列目录，读不了的跳过）。"""
    def kids(d: pathlib.Path) -> list[pathlib.Path]:
        try:
            return [x for x in sorted(d.iterdir()) if x.is_dir() and not x.name.startswith(".")][:cap]
        except OSError:
            return []
    out, seen = [], {project.resolve()}
    level1 = kids(project.parent)
    level2 = [y for x in kids(project.parent.parent) for y in kids(x)] if project.parent.parent != project.parent else []
    for d in level1 + level2[:cap]:
        try:
            r = d.resolve()
            if r not in seen and (d / "pom.xml").is_file():
                out.append(d)
            seen.add(r)
        except OSError:
            continue
    return out


def find_base_repo(project: pathlib.Path, parent: tuple[str, str, str]) -> pathlib.Path | None:
    """在相邻仓库里找定义了外部父 POM 的那个仓库（只读各仓的 pom.xml）。"""
    gid, aid = parent[0], parent[1]

    def same(pom: pathlib.Path) -> bool:
        if pom_info(pom)[0] != aid:
            return False
        c = repo_coord(pom.parent)
        return not c or ((not gid or c[0] == gid) and
                         (not (concrete(c[2]) and concrete(parent[2])) or c[2] == parent[2]))
    for d in adjacent_repos(project):
        if same(d / "pom.xml") or ((d / aid / "pom.xml").is_file() and same(d / aid / "pom.xml")):
            return d
    return None


def find_org_base(project: pathlib.Path) -> list[tuple[pathlib.Path, tuple[str, str, str], str]]:
    """新项目没有 POM 可查：看相邻仓库都继承谁。返回 [(基座仓, 父 POM 坐标, 哪个相邻项目在用)]。"""
    found: dict[pathlib.Path, tuple] = {}
    for d in adjacent_repos(project):
        par = pom_parent(d / "pom.xml")
        if not par or (d / par[1] / "pom.xml").is_file() or pom_info(d / "pom.xml")[0] == par[1]:
            continue
        b = find_base_repo(d, par)
        if b and b.resolve() != d.resolve():
            found.setdefault(b.resolve(), (b, par, d.name))
    return list(found.values())


def pom_stack(poms: list[pathlib.Path]) -> dict:
    """从 POM 读 Java 版本和 Spring Boot 版本（读不到的不填）。"""
    props: dict[str, str] = {}
    texts = [rd(p) for p in poms]
    for t in texts:
        m = re.search(r"<properties>([\s\S]*?)</properties>", t)
        for k, v in re.findall(r"<([\w.\-]+)>\s*([^<\s]+)\s*</\1>", m.group(1) if m else ""):
            props.setdefault(k, v)

    def val(v: str) -> str:
        m = re.fullmatch(r"\$\{([\w.\-]+)\}", v or "")
        return props.get(m.group(1), "") if m else v
    java = next((val(props[k]) for k in ("maven.compiler.release", "java.version", "maven.compiler.source", "maven.compiler.target") if k in props), "")
    boot = ""
    for t in texts:
        m = re.search(r"<artifactId>spring-boot-(?:dependencies|starter-parent)</artifactId>\s*<version>([^<]+)</version>", t)
        if m and val(m.group(1).strip()):
            boot = val(m.group(1).strip())
            break
    cloud = any("spring-cloud" in t for t in texts)
    return {k: v for k, v in (("java", java), ("boot", boot), ("cloud", "y" if cloud else "")) if v and "$" not in v}


def base_profile(base: pathlib.Path) -> dict:
    """从基座画像提取已有结论，只用于起草候选。"""
    f = base / "AI-Native" / "backend" / "architecture" / "system-landscape.md"
    if not f.is_file():
        return {}
    t, out = rd(f), {}
    for key, prefix in (("P-1", "| **P-1** |"), ("P-2", "| **P-2** |"), ("P-3", "| **P-3** |"), ("P-4", "| **P-4** |"),
                        ("对外响应形态", "| 对外响应形态 |"), ("内部调用响应形态", "| 内部调用响应形态 |"),
                        ("下游错误码策略", "| 下游错误码策略 |"),
                        # 旧版画像的行名
                        ("内部调用响应形态", "| 内部服务间响应形态 |"), ("下游错误码策略", "| 跨服务错误码策略 |")):
        v = get_row(t, prefix)
        if v and not unconfirmed(v):
            out.setdefault(key, cell(v))
    return out


def module_kind(name: str) -> str:
    n = name.lower()
    for key, kind in (("-api", "契约"), ("-impl", "领域服务实现"), ("gateway", "API 网关"), ("bff", "BFF"),
                      ("-common", "公共库"), ("-core", "公共库")):
        if key in n:
            return kind
    return "服务"


def scan_backend(project: pathlib.Path, base: pathlib.Path | None = None, arch_override: str | None = None,
                 base_name: str = "") -> dict:
    poms = list(walk_files(project, names={"pom.xml"}, max_depth=5))
    gradles = list(walk_files(project, names={"build.gradle", "build.gradle.kts"}, max_depth=5))
    build_text = "\n".join(rd(p) for p in poms + gradles).lower()
    deps: set[tuple[str, str]] = set()
    own_artifacts = set()
    for p in poms:
        aid, d = pom_info(p)
        own_artifacts.add(aid)
        deps |= d

    # 服务/模块：含 src/main/java 的目录
    modules = []
    all_dirs = sorted({x for x in (pp.parent for pp in poms + gradles) if (x / "src" / "main" / "java").is_dir()})
    mod_dirs = [x for x in all_dirs if not is_noise(x, project)]
    noise_n = len(all_dirs) - len(mod_dirs)
    if not mod_dirs and (project / "src" / "main" / "java").is_dir():
        mod_dirs = [project]
    root_parent = pom_parent(project / "pom.xml") if (project / "pom.xml").is_file() else None
    ext_parent = root_parent if root_parent and root_parent[1] not in own_artifacts else None

    c = Counter()
    ev: dict[str, list[str]] = {}
    found: dict[str, str] = {}
    found_mod: dict[str, pathlib.Path] = {}      # 锚点类在哪个模块里定义：用来写依赖坐标
    result_imports: Counter = Counter()
    error_codes = []

    def note(key: str, f: pathlib.Path):
        c[key] += 1
        ev.setdefault(key, []).append(rel(f, project))

    for md in mod_dirs:
        name = pom_info(md / "pom.xml")[0] if (md / "pom.xml").is_file() else md.name
        info = {"name": name, "dir": rel(md, project) or ".", "kind": module_kind(name), "boot": False,
                "tables": [], "port": "", "deps": set()}
        if (md / "pom.xml").is_file():
            info["deps"] = {a for _, a in pom_info(md / "pom.xml")[1]}
        for f in walk_files(md / "src" / "main", suffixes={".java"}, max_depth=14):
            t = rd(f)
            pkg = (re.search(r"^\s*package\s+([\w.]+)\s*;", t, re.M) or [None, ""])[1]
            if "@SpringBootApplication" in t:
                info["boot"] = True
                note("boot", f)
            for key, pat in (("feign", r"@FeignClient\b"), ("dubbo", r"@Dubbo(?:Service|Reference)\b"),
                             ("grpc", r"@GrpcService\b|extends\s+\w+ImplBase\b"), ("httpx", r"@HttpExchange\b"),
                             ("id_auto", r"IdType\.AUTO\b|GenerationType\.IDENTITY\b"),
                             ("id_app", r"IdType\.ASSIGN_(?:ID|UUID)\b|class\s+\w*(?:IdGenerator|Snowflake\w*)\b"),
                             ("logic_del", r"@TableLogic\b|@SQLDelete\b"), ("decoder", r"implements\s+ErrorDecoder\b"),
                             ("jpa_entity", r"@Entity\b"), ("anno_sql", r"@(?:Select|Update|Insert|Delete)\s*\(")):
                if re.search(pat, t):
                    note(key, f)
            for key, pat in (("result", rf"public\s+(?:final\s+)?(?:class|record)\s+({RESULT_NAMES})\s*<"),
                             ("bizex", r"class\s+(\w*(?:BizException|BusinessException|ServiceException))\s+extends"),
                             ("handler", r"@(?:Rest)?ControllerAdvice[\s\S]{0,200}?class\s+(\w+)"),
                             ("page_req", r"public\s+(?:final\s+)?(?:class|record)\s+(Page(?:Query|Request|Req|Param|Params))\b"),
                             ("page_resp", r"public\s+(?:final\s+)?(?:class|record)\s+(Page(?:Result|Response|Resp|Data|Info))\b"),
                             ("idgen", r"public\s+(?:final\s+)?class\s+(\w*IdGenerator)\b")):
                m = re.search(pat, t)
                if m:
                    if key not in found:
                        found[key], found_mod[key] = (f"{pkg}.{m.group(1)}" if pkg else m.group(1)), md
                    note(key, f)
            for m in re.finditer(rf"^\s*import\s+([\w.]+\.{RESULT_NAMES})\s*;", t, re.M):
                result_imports[m.group(1)] += 1
            m = re.search(r"\benum\s+(\w*ErrorCode)\b", t)
            if m:
                nums = [int(n) for n in re.findall(r"\(\s*(\d{3,12})\s*,", t)]
                if nums:
                    error_codes.append((min(nums), max(nums), name, f"{rel(f, project)} → {m.group(1)}"))
        res = md / "src" / "main" / "resources"
        if res.is_dir():
            for f in walk_files(res, suffixes={".sql"}, max_depth=8):
                t = rd(f)
                info["tables"] += re.findall(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`\"]?(\w+)[`\"]?", t, re.I)
                c["ddl_tables"] += len(re.findall(r"CREATE\s+TABLE", t, re.I))
                c["ddl_auto_inc"] += len(re.findall(r"AUTO_INCREMENT", t, re.I))
                if re.search(r"[`\s](?:deleted|is_deleted|del_flag|is_del)[`\s]", t, re.I):
                    note("del_col", f)
            for f in walk_files(res, suffixes={".yml", ".yaml", ".properties"}, max_depth=3):
                m = re.search(r"server:\s*\n(?:\s+.*\n)*?\s+port:\s*\$?\{?(?:[\w.]+:)?(\d{2,5})|server\.port\s*=\s*(\d{2,5})", rd(f))
                if m and not info["port"]:
                    info["port"] = m.group(1) or m.group(2)
            if any(walk_files(res, suffixes={".xml"}, max_depth=6)):
                c["mapper_xml"] += sum(1 for f in walk_files(res, suffixes={".xml"}, max_depth=6)
                                       if "<mapper" in rd(f)[:2000])
        modules.append(info)

    # ── 基座：外部父 POM 指向的仓库（选型事实常常定义在那里） ──
    bscan, bprof, base_label = None, {}, base_name
    if ext_parent:
        base_label = ":".join(x for x in ext_parent if x)
    if base is not None:
        bscan = scan_backend(base)
        bprof = base_profile(base)
        base_label = base_label or base.name
    braw = bscan["raw"] if bscan else None

    def has(*keys: str) -> bool:
        return any(k in build_text for k in keys)

    def bhas(*keys: str) -> bool:
        return bool(braw) and any(k in braw["build_text"] for k in keys)

    def first(key: str) -> str:
        return ev.get(key, ["?"])[0]

    def bfirst(key: str) -> str:
        return braw["ev"].get(key, ["?"])[0]

    out: dict = {"modules": modules, "items": {}, "unknown": [], "anchors": {}, "ranges": [], "p4": {},
                 "raw": {"c": c, "ev": ev, "found": found, "found_mod": found_mod, "build_text": build_text,
                         "result_imports": result_imports, "stack": pom_stack(poms)}}
    items, unknown = out["items"], out["unknown"]
    boot_n = sum(1 for m in modules if m["boot"])

    # ── 架构形态：制品（可独立部署的单元）与归属它的模块 ──
    names = {m["name"] for m in modules}
    by_name = {m["name"]: m for m in modules}
    for m in modules:
        m["deps"] = (m["deps"] & names) - {m["name"]}
    depended = set().union(*(m["deps"] for m in modules)) if modules else set()
    tops = [m for m in modules if m["boot"]] if boot_n else [m for m in modules if m["name"] not in depended]

    def closure(m: dict) -> set[str]:
        seen, stack = set(), list(m["deps"])
        while stack:
            x = stack.pop()
            if x not in seen:
                seen.add(x)
                stack += list(by_name[x]["deps"])
        return seen

    members = {t["name"]: closure(t) for t in tops}
    owner_count = Counter(x for ms in members.values() for x in ms)
    remote = bool(c["feign"] or c["dubbo"] or c["grpc"])
    mono_top = next((t for t in tops if sum(1 for x in members[t["name"]]
                                             if owner_count[x] == 1 and by_name[x]["kind"] not in ("契约", "公共库")) >= 2), None)
    if arch_override:
        arch = arch_override
    elif mono_top and not remote:
        arch = "modular-monolith"
    elif len(tops) >= 2 or remote:
        arch = "microservices"
    elif len(tops) == 1:
        arch = "monolith"
    else:
        arch = "microservices"
    if arch != "microservices":
        top_names = {t["name"] for t in tops}
        for m in modules:
            if m["name"] in top_names:
                m["kind"] = "制品"
            elif owner_count.get(m["name"]) == 1:
                m["kind"] = "模块（属 `%s`）" % next(t for t, ms in members.items() if m["name"] in ms)
            elif owner_count.get(m["name"], 0) > 1:
                m["kind"] = "共享模块"
        modules.sort(key=lambda m: (0 if m["kind"] == "制品" else 1, m["dir"]))
    out.update({"arch": arch, "tops": [t["name"] for t in tops], "noise_n": noise_n,
                "arch_ev": (f"`{mono_top['name']}` 依赖 {len(members[mono_top['name']])} 个仓内模块，未见 OpenFeign / Dubbo / gRPC"
                            if mono_top and arch == "modular-monolith" else
                            f"{len(tops)} 个制品" + ("，有远程调用注解" if remote else ""))})
    top_list = "、".join(f"`{t['name']}`" for t in tops[:6])

    # P-1 仓库形态与发布模式（两个子项分开判断）
    rev = "${revision}" in build_text
    mode_ev = "根 POM 使用 ${revision}" if rev else "未见按服务独立版本的迹象，按缺省；若各服务独立发版请改 per-service"
    unit_ev = (f"{boot_n} 个可启动服务（@SpringBootApplication）" if boot_n
               else f"未见启动类，按模块依赖推断 {len(tops)} 个制品（{top_list}）")
    if not tops and bprof.get("P-1"):
        items["P-1"] = (bprof["P-1"], "基座画像 §5.4 P-1（基座侧已确认）；本仓还没有可识别的制品")
    elif not tops:
        unknown.append("P-1：没有找到可作为制品的模块，仓库形态需人填" + ("；发布模式可按 unified（根 POM 使用 ${revision}）" if rev else ""))
    elif arch != "microservices":
        layout = "单仓多制品" if len(tops) > 1 else ("单仓多模块" if len(modules) > 1 else "单模块工程")
        items["P-1"] = (f"仓库形态: {layout}（{len(tops)} 个制品：{top_list}）；发布模式: unified", f"{unit_ev}；{mode_ev}")
    elif len(tops) >= 2:
        items["P-1"] = ("仓库形态: 单仓库多服务；发布模式: unified", f"{unit_ev}；{mode_ev}")
    else:
        items["P-1"] = ("仓库形态: 一服务一独立仓库；发布模式: unified", f"仓内只有 1 个制品（{top_list}）；{mode_ev}")
        unknown.append("P-1：若确为多仓模式，还要补 3 件事——跨服务文档总仓位置、`*-api` 契约发布方式、各仓校验脚本复用方式")

    # P-2 服务间调用协议
    protos = []
    if c["feign"] or has("openfeign"):
        protos.append(("Spring Cloud OpenFeign（HTTP）", f"@FeignClient × {c['feign']}" if c["feign"] else "依赖含 openfeign"))
    if c["dubbo"] or has("dubbo"):
        protos.append(("Apache Dubbo", f"@DubboService/@DubboReference × {c['dubbo']}" if c["dubbo"] else "依赖含 dubbo"))
    if c["grpc"] or has("grpc-"):
        protos.append(("gRPC", f"gRPC 服务实现 × {c['grpc']}" if c["grpc"] else "依赖含 grpc"))
    if c["httpx"]:
        protos.append(("Spring HTTP Interface（RestClient）", f"@HttpExchange × {c['httpx']}"))
    if arch != "microservices":
        cross = (protos[0][0] if len(protos) == 1 else "混合：" + " + ".join(x[0] for x in protos)) if protos else TBD
        cross_ev = [x[1] for x in protos]
        if not protos and bprof.get("P-2"):
            cross = re.split(r"跨系统\s*[:：]\s*", bprof["P-2"], maxsplit=1)[-1]
            if "进程内" in cross:
                cross = TBD
            cross_ev = ["跨系统一项取自基座画像 §5.4 P-2（基座侧已确认）"]
        items["P-2"] = (f"同一制品内模块间: 进程内调用（只经对方模块的对外接口，不走网络）；跨系统: {cross}",
                        "；".join([out["arch_ev"]] + cross_ev))
        if cross == TBD:
            unknown.append("P-2 跨系统：模块间已按进程内调用起草；调用外部系统用什么协议需人填（没有跨系统调用就写「无」）")
    elif protos:
        val = protos[0][0] if len(protos) == 1 else "混合：" + " + ".join(x[0] for x in protos)
        items["P-2"] = (val, "；".join(x[1] for x in protos))
    elif bprof.get("P-2") and "进程内" not in bprof["P-2"]:
        items["P-2"] = (bprof["P-2"], "基座画像 §5.4 P-2（基座侧已确认）；本仓未见远程调用注解")
    else:
        unknown.append("P-2：未发现 OpenFeign / Dubbo / gRPC 的依赖或注解（单服务仓可能确实没有服务间调用），协议需人填")

    # P-3 ORM / 主键 / 删除（本仓有证据用本仓的；没有再看基座）
    def orm_of(h, mapper_xml: int, jpa: int) -> list[str]:
        r = []
        if h("mybatis-plus"):
            r.append("MyBatis-Plus" + ("（业务 SQL 在 XML）" if mapper_xml else ""))
        elif h("mybatis"):
            r.append("MyBatis + XML")
        if h("spring-boot-starter-data-jpa", "spring-data-jpa") or jpa:
            r.append("Spring Data JPA")
        if h("jooq"):
            r.append("jOOQ")
        return r

    def pk_of(cc, fst) -> tuple[str, str, str]:
        auto = cc["ddl_auto_inc"] + cc["id_auto"]
        if cc["id_app"] and not auto:
            return "应用侧分布式 ID", f"发现应用侧 ID 生成（{fst('id_app')}），DDL 无 AUTO_INCREMENT", ""
        if auto and not cc["id_app"]:
            return "数据库自增", f"DDL AUTO_INCREMENT × {cc['ddl_auto_inc']}，IdType.AUTO/IDENTITY × {cc['id_auto']}", ""
        if auto and cc["id_app"]:
            return TBD, "", f"自增（{auto} 处）与应用侧生成（{cc['id_app']} 处）并存，新表用哪种需人定"
        return TBD, "", ""

    p3_from_base_profile = False
    orms = orm_of(has, c["mapper_xml"], c["jpa_entity"])
    orm_ev = ["构建文件含 " + "/".join(o.split("（")[0] for o in orms)] if orms else []
    if c["mapper_xml"]:
        orm_ev.append(f"Mapper XML × {c['mapper_xml']}")
    if c["anno_sql"]:
        orm_ev.append(f"注解 SQL × {c['anno_sql']}（与「SQL 仅 XML」约定不符，需确认）")
    pk, pk_ev, pk_q = pk_of(c, first)
    own_del = bool(c["logic_del"] or c["del_col"])
    dele, del_ev = ("软删", f"发现软删标记（{first('logic_del') if c['logic_del'] else first('del_col')}）") if own_del else (TBD, "")
    own_p3 = bool(orms or pk != TBD or pk_q or own_del)
    if not own_p3 and bprof.get("P-3"):
        # 本仓没有任何持久化证据，而基座画像已确认：整格沿用，交人确认
        p3_from_base_profile = True
        items["P-3"] = (bprof["P-3"], "基座画像 §5.4 P-3（基座侧已确认）；本仓尚无持久化代码")
    else:
        if braw:
            bc = braw["c"]
            if not orms:
                borms = orm_of(bhas, bc["mapper_xml"], bc["jpa_entity"])
                if borms:
                    orms, orm_ev = borms, [f"基座 `{base_label}` 的构建文件含 " + "/".join(o.split("（")[0] for o in borms)]
            if pk == TBD and not pk_q:
                bpk, bpk_ev, bpk_q = pk_of(bc, bfirst)
                if bpk != TBD:
                    pk, pk_ev = bpk, f"基座：{bpk_ev}"
                elif bpk_q:
                    pk_q = "基座里" + bpk_q
            if not own_del and (bc["logic_del"] or bc["del_col"]):
                dele, del_ev = "软删", f"基座发现软删标记（{bfirst('logic_del') if bc['logic_del'] else bfirst('del_col')}）"
        orm = " + ".join(orms) if orms else TBD
        if pk == TBD:
            unknown.append("P-3 主键：" + (pk_q or "DDL 与实体里都没看到主键生成方式，需人填"))
        if dele == TBD:
            unknown.append("P-3 删除：没看到 deleted 列或 @TableLogic；是「状态作废」还是「软删」需人定（状态作废无法从代码判断）")
        if orms or pk != TBD or dele != TBD:
            items["P-3"] = (f"ORM: {orm}；主键: {pk}；删除: {dele}", "；".join(x for x in orm_ev + [pk_ev, del_ev] if x))
        if not orms:
            unknown.append("P-3 ORM：构建文件里没找到 MyBatis / JPA / jOOQ，需人填")

    # P-4 / §3.7 响应、异常、公共库
    src_found, src_tag = found, ""
    result = found.get("result") or (result_imports.most_common(1)[0][0] if result_imports else "")
    if result:
        src = f"仓内定义（{first('result')}）" if found.get("result") else f"import × {result_imports[result]}（外部公共库）"
    elif braw and braw["found"].get("result"):
        result, src = braw["found"]["result"], f"基座 `{base_label}` 中定义（{bfirst('result')}）"
    if braw:
        src_found = {**braw["found"], **found}
        src_tag = "（基座）"
    for label in ("对外响应形态", "内部调用响应形态", "下游错误码策略"):
        if bprof.get(label):
            out["p4"][label] = (bprof[label], f"基座画像 §3.7「{label}」（基座侧已确认）")
    if bprof.get("P-4"):        # 旧版基座画像只有 P-4 一格：带成两行草稿，交人确认
        why = "基座画像 §5.4 P-4（基座侧已确认）"
        out["p4"].setdefault("内部调用响应形态", (f"与对外一致，沿用基座 `{base_label}`（基座 P-4：{bprof['P-4']}）", why))
        out["p4"].setdefault("下游错误码策略", (f"沿用基座 `{base_label}`（基座 P-4：{bprof['P-4']}）", why))
    if result:
        short = result.rsplit(".", 1)[-1]
        out["shape_ev"] = f"`{result}` {src}"
        out["anchors"]["| 统一响应 |"] = f"`{result}`"
        out["p4"]["对外响应形态"] = out["p4"].get("对外响应形态") or (f"统一包装体 `{short}<T>`", out["shape_ev"])
        out["p4"] = {k: out["p4"][k] for k in ("对外响应形态", "内部调用响应形态", "下游错误码策略") if k in out["p4"]}
        if len(out["p4"]) < 3:
            unknown.append("P-4：内部调用的响应形态、下游错误码「透传 / 映射」、成功判据（如 code === 200）无法从代码可靠判断，需人填"
                           + (f"（已发现统一解包层 {first('decoder')}，可据此判断）" if c["decoder"] else ""))
    elif not out["p4"]:
        unknown.append("P-4：没找到统一响应体类（Result / R / ApiResponse 等）；若用裸 DTO + HTTP 状态码请直接写明")
    if src_found.get("bizex"):
        ec = f" / `{error_codes[0][3].split(' → ')[-1]}`" if error_codes else ""
        out["anchors"]["| 错误码 / 异常 |"] = f"`{src_found['bizex']}`{ec}"
    for key, prefix in (("handler", "| 全局异常处理 |"), ("idgen", "| ID 生成器 |")):
        if src_found.get(key):
            out["anchors"][prefix] = f"`{src_found[key]}`" + ("" if found.get(key) else src_tag)
    if src_found.get("page_req") or src_found.get("page_resp"):
        out["anchors"]["| 分页 |"] = " / ".join(f"`{src_found.get(k) or TBD}`" for k in ("page_req", "page_resp")) \
            + ("" if found.get("page_req") or found.get("page_resp") else src_tag)
    ext = {f"{g}:{a}" for g, a in deps if "common" in a.lower() and a not in own_artifacts and g
           and not g.startswith(("org.apache", "org.springframework", "commons-", "com.google"))}
    if ext_parent and ext_parent[0]:
        ext |= {f"{g}:{a}" for g, a in deps if g == ext_parent[0] and a not in own_artifacts}
    if braw and not modules:        # 新项目：锚点类在基座的哪个模块里定义，那个模块就是要依赖的公共库
        for key in ("result", "bizex", "page_req", "page_resp"):
            md = braw["found_mod"].get(key)
            co = repo_coord(md) if md and key in braw["found"] and not found.get(key) else None
            if co:
                ext.add(coord_label(co))
    if ext:
        out["anchors"]["| 依赖坐标 |"] = "、".join(f"`{x}`" for x in sorted(ext)[:6])
    if ext_parent or (bscan and not modules):
        out["anchors"]["| 版本属性 |"] = f"继承父 POM `{base_label}`"
    if result and "." in result:
        out["anchors"]["| 包根 |"] = f"`{result.rsplit('.', 2)[0]}`"
    out["ranges"] = sorted(error_codes)
    stack, stack_src = out["raw"]["stack"], "本仓 POM"
    if braw and not (stack.get("java") or stack.get("boot")):
        stack, stack_src = braw["stack"], f"基座 `{base_label}` 的 POM"
    out["stack"] = dict(stack, src=stack_src) if stack.get("java") or stack.get("boot") else {}
    out["boot_n"] = boot_n
    out["ext_parent"] = base_label if ext_parent else ""
    out["base_used"] = bool(bscan)
    out["p3_from_base_profile"] = p3_from_base_profile
    if ext_parent and not bscan:
        unknown.insert(0, f"本仓继承外部父 POM `{base_label}`，ORM、响应体、公共库多半定义在那个基座仓里，本仓扫不到。"
                          "加 `--base <基座仓路径>` 重跑 `onboard.py draft` 可从基座带出")
    return out


BASELINE_RE = re.compile(r"^> \*\*架构形态：[^*\n]+\*\*（制品：[^）\n]*）", re.M)


def fill_baseline(text: str, arch: str, tops: list[str]) -> str:
    """单体版画像 §二 的架构形态行：填上识别出的形态与制品（人确认过的不动）。"""
    m = BASELINE_RE.search(text)
    if not m or not ("{" in m.group(0) or "待首个" in m.group(0)):
        return text
    names = "、".join(f"`{x}`" for x in tops) or "待首个 high-level-design 定稿后回写"
    return text[:m.start()] + f"> **架构形态：{ARCH_NAMES[arch]}**（制品：{names}）" + text[m.end():]


def decide_arch(ctx: Ctx, form: str, preset: str | None) -> tuple[str, str]:
    """安装前根据宿主项目确定内容包，基座只提供技术选型候选。"""
    if "backend" not in (ctx.state.get("lines_wanted") or ["backend"]):
        return ctx.state.get("arch", "microservices"), "默认"
    resolve_base(ctx)  # 安装前校验基座坐标
    if ctx.state.get("arch_forced"):
        return ctx.state["arch_forced"], "指定"
    if form == "existing":
        scan = scan_backend(ctx.project)
        if scan["modules"]:
            return scan["arch"], "代码"
    want = conventions_arch(ctx)
    if want:
        if ctx.state.get("pack") and arch_pack(want) != ctx.state["pack"]:
            return ctx.state.get("arch", ctx.state["pack"]), "当前画像"
        return want, "技术约定"
    if form == "new" and preset:
        return load_preset(ctx, preset).get("arch", "microservices"), "预设"
    if ctx.state.get("arch") and not ctx.state.get("arch_open"):
        return ctx.state["arch"], ctx.state.get("arch_src") or "当前画像"
    return ctx.state.get("pack") or "microservices", "默认"


def set_base(ctx: Ctx, v: str) -> None:
    """--base：none = 不依赖基座（项目事实，入库）；路径 = 基座仓在本机的位置（只存 local.json）。"""
    if v == "none":
        ctx.state["base"] = "none"
        ctx.state.pop("base_path", None)
        ctx.state.pop("base_coord_guess", None)
        ctx.state.pop("base_coord", None)
        return
    ctx.state.pop("base", None)
    b = pathlib.Path(v).expanduser()
    if not b.is_dir():
        sys.exit(f"[ERROR] 基座仓路径不存在：{b}")
    ctx.state["base_path"] = str((b if b.is_absolute() else pathlib.Path.cwd() / b).resolve())
    # 显式更换基座时，仅项目声明的坐标有约束力。
    old, src = project_coord(ctx)
    supplied = parent_coord(b)
    if src == "上次记录" and supplied and old != supplied:
        ctx.state.pop("base_coord", None)
        ctx.state.get("decisions", {}).pop("基座", None)


def project_coord(ctx: Ctx) -> tuple[tuple[str, str, str] | None, str]:
    """基座坐标与出处：根 POM 的外部父 POM > 技术约定「基座」一行 > 上次记下的。返回 (坐标, 出处)。"""
    root_pom = ctx.project / "pom.xml"
    parent = pom_parent(root_pom) if root_pom.is_file() else None
    if parent:
        own = {pom_info(x)[0] for x in walk_files(ctx.project, names={"pom.xml"}, max_depth=5)}
        return (None, "") if parent[1] in own else (parent, "根 POM")
    cv = conventions_base(ctx)
    if cv == "none":                    # 技术约定后来改成「无」：以它为准，不再用上次记下的
        return None, "技术约定无"
    if cv and parse_coord(cv):
        return parse_coord(cv), "技术约定"
    c = parse_coord(ctx.state.get("base_coord", ""))
    return (c, "上次记录") if c else (None, "")


WHO_SAYS = {"根 POM": "根 POM 继承的", "技术约定": "技术约定写的", "上次记录": "记下的"}


def remember_base(ctx: Ctx, coord: tuple[str, str, str] | None) -> None:
    if coord and coord[0]:
        ctx.state["base_coord"] = coord_label(coord) + (f":{coord[2]}" if coord[2] and "$" not in coord[2] else "")
        KNOWN_COORDS.add(coord_label(coord))


def resolve_base(ctx: Ctx) -> tuple[pathlib.Path | None, str]:
    """基座仓：认坐标，不认目录名。--base 给的位置 > 按坐标在相邻目录找 > 新项目看相邻项目继承谁。返回 (路径, 提示)。"""
    ctx.state.pop("base_coord_guess", None)
    if ctx.state.get("base") == "none":
        return None, ""
    coord, src = project_coord(ctx)
    if src == "技术约定无":
        dropped = [k for k in ("base_coord", "base_path") if ctx.state.pop(k, None)]
        return None, ("[基座] 技术约定写了不依赖基座，已去掉之前记下的基座" if dropped else "")
    bump = base_bump(ctx, coord)
    if bump:
        ctx.notes.append(bump)
    lp = ctx.state.get("base_path")
    if lp:
        b = pathlib.Path(lp).expanduser()
        if b.is_dir():
            problem = base_mismatch(ctx, b)
            if problem:
                sys.exit("[ERROR] " + problem)
            remember_base(ctx, coord or parent_coord(b))
            ctx.base_how = ("given", src or "基座仓根 POM")
            return b.resolve(), f"[基座] 使用 {b.resolve()}" + (f"（基座 `{coord_label(coord)}`）" if coord else "")
        ctx.state.pop("base_path", None)
        lost = f"[基座] 记下的基座仓位置 {lp} 不存在，已忽略；"
    else:
        lost = ""
    if coord:
        remember_base(ctx, coord)
        b = find_base_repo(ctx.project, coord)
        ctx.base_how = ("adjacent" if b else "", src)
        if b:
            return b, (lost + f"[基座] {WHO_SAYS.get(src, src)}基座 `{coord_label(coord)}`，在相邻目录找到它的仓库 {b}，已从中带出选型"
                       "（只读，不改它；不对就加 --base <路径> 或 --base none）")
        b, how = fetch_base_pack(ctx, coord)
        if b:
            ctx.base_how = ("artifact", src)
            return b, (lost + f"[基座] {WHO_SAYS.get(src, src)}基座 `{coord_label(coord)}`，本机相邻目录没有它的仓库，"
                       f"改用 {coord[2]} 版的基座文档包（制品 `{pack_name(coord)}`，{how}），解压在 "
                       f".ai-native/{'/'.join(CACHE_DIR)}/{coord[0]}/{coord[1]}/{coord[2]}/（不入库），已从中带出选型"
                       "（只读；不对就加 --base <路径> 或 --base none）")
        fail = f"[基座] 没拿到基座 `{coord_label(coord)}` 的文档包：{how}。"
        if src == "根 POM":
            return None, (lost + fail + "请加 --base <基座仓路径> 重跑，或把基座文档放进项目（比如 docs/基座/）")
        return None, (lost + fail + f"{WHO_SAYS.get(src, src)}基座 `{coord_label(coord)}` 在本机相邻目录也没找到仓库。"
                      "请加 --base <基座仓路径> 重跑接入命令，AI 会从基座仓带出选型和基座接入规范；"
                      "基座仓不在本机的，把基座文档放进项目（比如 docs/基座/），在技术约定「基座接入」一节第一行写路径。"
                      "这次先按技术约定和预设起草")
    if ctx.state.get("form") == "new" and conventions_base(ctx) != "none":
        cands = find_org_base(ctx.project)
        if cands:
            b, par, user = cands[0]
            ctx.state["base_coord_guess"] = coord_label(par) + (f":{par[2]}" if par[2] and "$" not in par[2] else "")
            KNOWN_COORDS.add(coord_label(par))
            ctx.base_how = ("neighbor", f"相邻项目 `{user}` 的根 POM")
            more = f"；另有 {len(cands) - 1} 个候选：" + "、".join(str(c[0]) for c in cands[1:3]) if len(cands) > 1 else ""
            return b, (lost + f"[基座] 新项目没有代码可扫：相邻项目 `{user}` 继承 `{coord_label(par)}`，已取该基座仓 {b} 的约定作为起点"
                       f"{more}（只读；不对就加 --base <路径>，或 --base none / --preset 改走预设；"
                       "想固定下来，在技术约定第一部分「基座」一行写上坐标）")
    return None, lost


def repo_coord(b: pathlib.Path) -> tuple[str, str, str] | None:
    """用户直接给了基座仓位置、又没有别处写坐标时，用基座仓根 POM 的坐标。"""
    pom = b / "pom.xml"
    if not pom.is_file():
        return None
    try:
        root = ET.fromstring(rd(pom))
    except ET.ParseError:
        return None
    kv = {c.tag.split("}")[-1]: (c.text or "").strip() for c in root}
    par = pom_parent(pom)
    g = kv.get("groupId") or (par[0] if par else "")
    return (g, kv.get("artifactId", ""), kv.get("version", "")) if g and kv.get("artifactId") else None


def parent_coord(b: pathlib.Path) -> tuple[str, str, str] | None:
    """用户只给了基座仓位置：基座仓根是聚合工程、下面有 *-parent 模块时，项目继承的是那个父 POM。"""
    for d in sorted(b.glob("*-parent")):
        if (d / "pom.xml").is_file() and repo_coord(d):
            return repo_coord(d)
    return repo_coord(b)

def base_mismatch(ctx: Ctx, base: pathlib.Path | None = None) -> str:
    coord, src = project_coord(ctx)
    declared = parse_coord(conventions_base(ctx))
    if src == "根 POM" and declared and (coord_label(coord) != coord_label(declared) or
                                       (concrete(coord[2]) and concrete(declared[2]) and coord[2] != declared[2])):
        return "根 POM 与技术约定指定了不同的基座，请核对坐标"
    if base is None and ctx.state.get("base_path"):
        base = pathlib.Path(ctx.state["base_path"])
    if coord and base and base.is_dir():
        provided = repo_coord(base / coord[1]) or parent_coord(base)
        if provided and coord_label(provided) != coord_label(coord):
            return f"基座仓提供 {coord_label(provided)}，{src}指定 {coord_label(coord)}，请核对 --base"
        if provided and concrete(coord[2]) and concrete(provided[2]) and coord[2] != provided[2]:
            return f"基座仓版本 {provided[2]} 与{src}指定版本 {coord[2]} 不一致"
    return ""

# ── 基座文档包：基座发正式版时附带的 classifier=ai-native 的 zip，宿主只写坐标，接入时按坐标拉 ──
PACK_CLASSIFIER = "ai-native"
PACK_MARK = ".ai-native-pack.json"           # 解压完成的标记：有它才算缓存可用
PACK_DIRS = ("docs", "AI-Native/backend/architecture", "AI-Native/backend/standards")   # 整个目录带上
PACK_FILES = ("README.md", "AGENTS.md", ".ai-native/onboard.json")                      # 单个文件，有就带
CACHE_DIR = ("cache", "base")                # 相对 .ai-native/
FETCHED: dict[str, str] = {}                 # 本次运行里拉到的文档包 → 来源（同一次运行会多次找基座，提示里写第一次的来源）


def concrete(v: str) -> bool:
    return bool(v) and "$" not in v and "{" not in v


def pack_name(coord: tuple[str, str, str]) -> str:
    return f"{coord[0]}:{coord[1]}:{coord[2]}:zip:{PACK_CLASSIFIER}"


def pack_members(base: pathlib.Path) -> list[pathlib.Path]:
    """文档包清单：各级 pom.xml（含 *-parent，读坐标、BOM、模块名）+ 基座画像与规范 + README / docs。"""
    out = [p for p in walk_files(base, names={"pom.xml"}, max_depth=4)]
    for d in PACK_DIRS:
        if (base / d).is_dir():
            out += [f for f in sorted((base / d).rglob("*")) if f.is_file() and not set(f.relative_to(base).parts) & COPY_IGNORE]
    out += [base / f for f in PACK_FILES if (base / f).is_file()]
    return sorted(set(out))


def pack_base(base: pathlib.Path, out: pathlib.Path | None) -> int:
    """pack-base：在基座仓里打文档包（基座发版流水线调用）。"""
    base = base.resolve()
    coord = parent_coord(base)
    if not (base / "pom.xml").is_file() or not coord:
        print(f"[FAIL] {base} 不是 Maven 基座仓（根目录没有可读的 pom.xml）")
        return 1
    if not (base / "AI-Native" / "backend" / "architecture" / "system-landscape.md").is_file():
        print("[WARN] 基座自己还没接入 AI-Native（没有 AI-Native/backend/architecture/system-landscape.md）：宿主只能从包里读到 POM 和文档")
    ver = coord[2] if concrete(coord[2]) else "VERSION"
    out = out or base / "target" / f"{coord[1]}-{ver}-{PACK_CLASSIFIER}.zip"
    out.parent.mkdir(parents=True, exist_ok=True)
    files = pack_members(base)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, f.relative_to(base).as_posix())
    print(f"[生成] {out}（{len(files)} 个文件；坐标 {coord[0]}:{coord[1]}:{ver}:zip:{PACK_CLASSIFIER}）")
    print("随正式版一起发布：父 POM 里用 build-helper-maven-plugin 的 attach-artifact 挂上这个 zip（type=zip，classifier="
          f"{PACK_CLASSIFIER}），mvn deploy 时一起上传；或单独 mvn deploy:deploy-file -DgroupId={coord[0]} -DartifactId={coord[1]} "
          f"-Dversion={ver} -Dpackaging=zip -Dclassifier={PACK_CLASSIFIER} -DgeneratePom=false -Dfile={out} -Durl=<私服> -DrepositoryId=<私服 id>")
    return 0


def safe_extract(zp: pathlib.Path, dest: pathlib.Path) -> str:
    """解压文档包；条目带绝对路径、盘符、..、符号链接的整包拒收（防路径穿越）。返回错误原因，成功返回空串。"""
    try:
        with zipfile.ZipFile(zp) as z:
            for i in z.infolist():
                n = i.filename.replace("\\", "/")
                if n.startswith("/") or re.match(r"^[A-Za-z]:", n) or ".." in n.split("/") \
                        or stat.S_ISLNK(i.external_attr >> 16):
                    return f"文档包里有越界路径「{i.filename}」，整包拒收"
            dest.mkdir(parents=True, exist_ok=True)
            root = dest.resolve()
            for i in z.infolist():
                t = (dest / i.filename.replace("\\", "/")).resolve()
                if root != t and root not in t.parents:
                    return f"文档包里有越界路径「{i.filename}」，整包拒收"
                if i.is_dir():
                    t.mkdir(parents=True, exist_ok=True)
                else:
                    t.parent.mkdir(parents=True, exist_ok=True)
                    with z.open(i) as src, open(t, "wb") as fo:
                        shutil.copyfileobj(src, fo)
    except (zipfile.BadZipFile, OSError) as e:
        return f"解压失败（{e}）"
    return ""


def locate_pack(src: str, coord: tuple[str, str, str]) -> pathlib.Path | None:
    """--base-artifact：zip 文件，或 Maven 仓库目录 / file:// 仓库（按坐标找 a-v-ai-native.zip）。"""
    if src.startswith("file:"):
        src = urllib.request.url2pathname(urllib.parse.urlparse(src).path)
    p = pathlib.Path(src).expanduser()
    if p.is_file():
        return p
    if p.is_dir():
        f = p.joinpath(*coord[0].split("."), coord[1], coord[2], f"{coord[1]}-{coord[2]}-{PACK_CLASSIFIER}.zip")
        return f if f.is_file() else None
    return None


def mvn_fetch(coord: tuple[str, str, str], out: pathlib.Path) -> tuple[pathlib.Path | None, str]:
    """用本机 mvn（本机 settings.xml / 私服配置）拉文档包到 out。返回 (zip, 失败原因)。"""
    exe = os.environ.get("AI_NATIVE_MVN", "")
    if exe.lower() == "none":
        return None, "已用环境变量 AI_NATIVE_MVN=none 关掉了 mvn 拉取"
    exe = shutil.which(exe or "mvn") or (exe if exe and os.path.isfile(exe) else "")
    if not exe:
        return None, "本机没有 mvn"
    cmd = [exe, "-q", "-B", "dependency:copy", f"-Dartifact={pack_name(coord)}", f"-DoutputDirectory={out}"]
    try:
        r = subprocess.run(cmd, cwd=out, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    except (OSError, subprocess.SubprocessError) as e:
        return None, f"mvn 没跑起来（{e}）"
    zips = sorted(out.glob("*.zip"))
    if r.returncode == 0 and zips:
        return zips[0], ""
    log = r.stdout + r.stderr
    if re.search(r"Could not (?:find|resolve|transfer) artifact|was not found|Could not resolve", log):
        why = "私服上没有这个文档包，或连不上私服（离线 / settings.xml 没配）"
    else:
        why = "mvn 失败：" + next((l.strip() for l in log.splitlines() if "ERROR" in l), log.strip()[-160:] or f"退出码 {r.returncode}")
    return None, why[:240]


def ignore_cache(ctx: Ctx) -> None:
    ign = ctx.state_path.parent / ".gitignore"
    cur = rd(ign) if ign.is_file() else ""
    if "cache/" not in cur.split():
        wr(ign, cur + ("" if not cur or cur.endswith("\n") else "\n") + "cache/\n")


def fetch_base_pack(ctx: Ctx, coord: tuple[str, str, str]) -> tuple[pathlib.Path | None, str]:
    """按坐标拿基座文档包：缓存 > --base-artifact / AI_NATIVE_BASE_ARTIFACT > mvn。返回 (解压目录, 来源说明或失败原因)；不抛异常。"""
    g, a, v = coord
    if not concrete(v):
        return None, "坐标没有具体版本（技术约定「基座」一行写成 groupId:artifactId:版本 才能按坐标拉）"
    if v.upper().endswith("SNAPSHOT"):
        return None, f"基座是 SNAPSHOT（{v}），不按坐标拉文档包：先发正式版本，或用 --base 指本机基座源码"
    dest = ctx.project / ".ai-native" / pathlib.Path(*CACHE_DIR) / g / a / v
    if (dest / PACK_MARK).is_file():
        ignore_cache(ctx)
        return dest, FETCHED.get(str(dest), "本机缓存")
    src = os.environ.get("AI_NATIVE_BASE_ARTIFACT") or ctx.state.get("base_artifact", "")
    try:
        with tempfile.TemporaryDirectory(prefix="ai-native-pack-") as tmp:
            tmp_p = pathlib.Path(tmp)
            if src:
                zp, why = locate_pack(src, coord), ""
                if not zp:
                    why = f"--base-artifact 给的 {src} 里没有 {a}-{v}-{PACK_CLASSIFIER}.zip"
                how = f"本机文档包 {src}"
            else:
                zp, why = mvn_fetch(coord, tmp_p)
                how = "mvn 从私服拉取"
            if not zp:
                return None, why
            if dest.exists():
                shutil.rmtree(dest, ignore_errors=True)
            stage = dest.parent / f".{v}.partial"
            shutil.rmtree(stage, ignore_errors=True)
            err = safe_extract(zp, stage)
            if not err:
                got = parent_coord(stage)
                if not (stage / "pom.xml").is_file():
                    err = "文档包根目录没有 pom.xml，不是按约定打的包"
                elif got and concrete(got[2]) and got[2] != v:
                    err = f"文档包是 {got[2]} 版的，项目要的是 {v}"
            if err:
                shutil.rmtree(stage, ignore_errors=True)
                return None, err
            wr(stage / PACK_MARK, json.dumps({"coord": f"{g}:{a}:{v}", "from": how}, ensure_ascii=False) + "\n")
            stage.rename(dest)
    except OSError as e:
        return None, f"写缓存失败（{e}）"
    ignore_cache(ctx)
    FETCHED[str(dest)] = how
    return dest, how


def mark_facts_bump(ctx: Ctx, new_v: str) -> int:
    """基座升版本：事实表里「基座版本 / 提交」不是新版本的行，在「发现环节」追加「待复核（基座升至 x）」。不重写表。"""
    f = ctx.ai / "backend" / "standards" / "base-integration.md"
    text = rd(f)
    i, j = text.find("<!-- project:facts -->"), text.find("<!-- /project:facts -->")
    if i < 0 or j < i:
        return 0
    lines = text[i:j].split("\n")
    head = next((l for l in lines if l.startswith("|") and "验证方式" in l), "")
    hc = [c.strip() for c in head.strip().strip("|").split("|")]
    if "发现环节" not in hc:
        return 0
    vi = next((k for k, c in enumerate(hc) if c.startswith("基座版本")), -1)
    fi = hc.index("发现环节")
    tag, n = f"待复核（基座升至 {new_v}）", 0
    for k, l in enumerate(lines):
        if not re.match(r"^\|\s*`?BF-\d+", l):
            continue
        cells = l.strip().strip("|").split("|")
        if len(cells) != len(hc) or tag in l:
            continue
        ver = cells[vi] if vi >= 0 else ""
        if re.search(r"(?<![\w.\-])" + re.escape(new_v) + r"(?![\w.\-])", ver):
            continue
        cur = cells[fi].strip()
        cells[fi] = f" {cur}；{tag} " if cur else f" {tag} "
        lines[k] = "|" + "|".join(cells) + "|"
        n += 1
    if n:
        wr(f, text[:i] + "\n".join(lines) + text[j:])
    return n


def base_bump(ctx: Ctx, coord: tuple[str, str, str] | None) -> str:
    """POM 里的基座版本和上次记下的不同：标事实表。返回给用户的一行提示。"""
    old = parse_coord(ctx.state.get("base_coord", ""))
    if not (coord and old and coord_label(coord) == coord_label(old) and concrete(coord[2]) and concrete(old[2]) and coord[2] != old[2]):
        return ""
    n = mark_facts_bump(ctx, coord[2])
    return (f"[基座] 基座版本 {old[2]} → {coord[2]}" + (f"：基座事实表里 {n} 行标了「待复核（基座升至 {coord[2]}）」，用到时先按新版本复核" if n else "")
            + "；基座接入规范和画像里来自基座的结论也要按新版本文档包核对一遍")


def base_label(ctx: Ctx, base: pathlib.Path | None) -> str:
    c = parse_coord(ctx.state.get("base_coord", "")) or parse_coord(ctx.state.get("base_coord_guess", ""))
    return coord_label(c) if c else (base.name if base else "")


def apply_backend(ctx: Ctx, name: str, preset: str | None) -> tuple[list, list]:
    """返回 (已起草项 [(编号, 结论, 依据)], 需人补项 [str])。"""
    path = ctx.landscape("backend")
    text = rd(path)
    text = text.replace("# 系统画像：{项目名}", f"# 系统画像：{name}", 1)
    drafted, unknown = [], []
    form = ctx.state.get("form", "existing")
    arch = ctx.state.get("arch_forced") or ctx.state.get("arch") or ctx.state.get("pack", "microservices")
    pack = ctx.state.get("pack", arch_pack(arch))
    if arch_pack(arch) != pack:
        sys.exit("[ERROR] 架构形态与已安装内容不符，请在模板仓按宿主架构用 --arch 重新接入")
    if ctx.state.get("arch_open") and conventions_arch(ctx) == arch:
        ctx.state.update({"arch_open": False, "arch_src": "技术约定"})
    try:
        start, services = service_table(text, pack)
    except ValueError as exc:
        sys.exit(f"[ERROR] {exc}")
    base, base_note = resolve_base(ctx)
    ctx.base_info = {"path": base, "label": base_label(ctx, base)}
    use_base = form == "new" and base is not None and not preset and bool(base_profile(base).get("P-3"))
    if use_base:
        ctx.state.pop("preset", None)      # 上次没找到基座时走的预设，这次改由基座带出
    if form == "new" and not use_base and base_note and base is not None:
        base_note += "（基座画像还没有已确认的结论，改走预设）"

    if form == "new" and not use_base:
        if base_note and base is None:
            ctx.notes.append(base_note)
        pre = load_preset(ctx, preset or ("feign-mybatis" if pack == "microservices" else "monolith-mybatis"), pack)
        ctx.state["preset"] = pre["name"]
        text = fill_baseline(text, arch, [])
        for pid in ("P-1", "P-2", "P-3"):
            text, ok = set_row(text, f"| **{pid}** |", f"{PEND_CELL}{pre[pid]}（预设：{pre['name']}）")
            if ok:
                drafted.append((pid, pre[pid], f"预设「{pre['title']}」"))
        for label, val in pre.get("3.7", {}).items():
            text, ok = set_row(text, f"| {label} |", f"{PEND_CELL}{val}")
            if ok:
                drafted.append(("P-4", f"{label}: {val}", f"预设「{pre['title']}」"))
        unknown += ["§二 服务清单：登记已知边界，未定部分在首个概设定稿后回写",
                    "§3.7 公共基础库锚点与错误码号段：建好公共库后回写（首次 `detail-design` 命中时会阻断提问）"]
        others = [p["name"] for p in list_presets(ctx) if p["name"] != pre["name"] and arch_pack(p.get("arch", "microservices")) == arch_pack(ctx.state["arch"])]
        if others:
            unknown.append(f"预设不合适可换：`onboard.py draft --preset <名>`（同结构的其他预设：{' / '.join(others)}；例外项直接改画像）")
    else:
        scan = scan_backend(ctx.project, base, arch, base_label(ctx, base))
        if base_note:
            ctx.notes.append(base_note)
        if arch != "microservices":
            text = fill_baseline(text, arch, scan["tops"])
        for pid in ("P-1", "P-2", "P-3"):
            if pid in scan["items"]:
                val, why = scan["items"][pid]
                text, ok = set_row(text, f"| **{pid}** |", f"{PEND_CELL}{val}（依据：{why}）")
                if ok:
                    drafted.append((pid, val, why))
        for label, (val, why) in scan["p4"].items():
            text, ok = set_row(text, f"| {label} |", f"{PEND_CELL}{val}")
            if ok:
                drafted.append(("P-4", f"{label}: {val}（写在 §3.7 选型结论）", why))
        n_anchor = 0
        for prefix, val in scan["anchors"].items():
            text, ok = set_row(text, prefix, f"{PEND_CELL}{val}")
            n_anchor += ok
        if n_anchor:
            drafted.append(("§3.7", f"公共库锚点 {n_anchor} 行", ("基座仓" if form == "new" and base else "") + "源码中的类定义 / import / 依赖坐标"))
        rows = []
        for m in scan["modules"]:
            tables = "、".join(f"`{t}`" for t in sorted(set(m["tables"]))[:8]) or "—"
            if arch != "microservices":
                contract = f"`docs/api/{m['name']}/openapi.yaml`" if m["kind"] == "制品" else "同所属制品"
            else:
                spec = f"docs/api/{m['name']}/openapi.yaml"
                contract = f"`{spec}`" if (ctx.project / spec).is_file() or m["kind"] == "BFF" else (TBD if m["boot"] else "—")
            rows.append(f"| {m['kind']} | `{m['name']}` | `{m['dir']}/` | {PEND_CELL}独占表：{tables}；职责：`{TBD}` | "
                        f"{('`' + m['port'] + '`') if m['port'] else '—'} | {contract} |")
        if rows and ctx.generated_profile and any("{" in r[1] or PENDING in r[3] for r in services):
            lines = text.split("\n")
            lines[start:start + len(services)] = rows
            text = "\n".join(lines)
            what = (f"{len(scan['tops'])} 个制品 + {len(rows) - len(scan['tops'])} 个模块" if arch != "microservices"
                    else f"服务清单 {len(rows)} 行（{scan['boot_n']} 个可启动）")
            drafted.append(("§二", what, "含 src/main/java 的模块 + 模块间依赖 + 迁移脚本中的 CREATE TABLE"
                            + (f"；已排除 {scan['noise_n']} 个验证 / 示例 / 测试工程" if scan["noise_n"] else "")))
            unknown.append("§二：按项目依据补充各服务 / 模块职责，暂缺不挡接入，拆卡前补齐")
        st5 = scan.get("stack") or {}
        filled = []
        if st5.get("java"):
            text, ok = fill_stack_row(text, "| 开发语言 |", "Java", st5["java"], st5["src"])
            filled += ["Java " + st5["java"]] if ok else []
        if st5.get("boot"):
            fw = "Spring Boot + Spring Cloud" if st5.get("cloud") and arch == "microservices" else "Spring Boot"
            text, ok = fill_stack_row(text, "| 核心框架 |", fw, st5["boot"], st5["src"])
            filled += [f"{fw} {st5['boot']}"] if ok else []
        if filled:
            drafted.append(("§5.1", "；".join(filled), st5["src"]))
        rrows = [f"| {PEND_CELL}`{lo}`–`{hi}` | `{svc}` | `{where}` |" for lo, hi, svc, where in scan["ranges"]]
        text, ok = replace_rows(text, "| 区间 / 前缀 | 责任服务 |", rrows)
        if ok:
            drafted.append(("§3.7", f"错误码号段 {len(rrows)} 行", "`*ErrorCode` 枚举中的数值范围"))
        elif not scan["ranges"]:
            unknown.append("§3.7 错误码号段：没找到带数值的 `*ErrorCode` 枚举，需人填")
        unknown += scan["unknown"]
        if form == "new":
            unknown += ["§二 服务清单：登记已知边界，未定部分在首个概设定稿后回写",
                        "§3.7 错误码号段：宿主号段在首个需要业务错误码的 Story 前登记"]
        if not scan["modules"] and base is None:
            unknown[:] = ["没找到任何含 src/main/java 的模块：本脚本目前只会扫 Java（Maven / Gradle）工程。"
                          "其他技术栈请手填最小画像三块——§二 服务 / 模块清单、§5.4 P-1~P-3、§3.7 选型结论与公共库锚点；"
                          "`standards/` 里 Java 专属的默认规范也不适用，需由项目自己的规范接管"]
        ctx.base_info = {"path": base, "label": scan.get("ext_parent") or base_label(ctx, base)}
    source = ctx.state.get("arch_src", "默认")
    why = {"默认": "仅暂用当前模板，按宿主依据确定架构", "预设": f"预设 {ctx.state.get('preset', '')}"}.get(source, source)
    if source == "代码" and form == "existing":
        why = scan["arch_ev"]
    drafted.insert(0, ("形态", f"架构形态: {ARCH_NAMES[arch]}", why))
    wr(path, text)
    return drafted, unknown


ANCHOR_ROWS = ("依赖坐标", "包根", "成功判据", "统一响应", "错误码 / 异常", "分页", "ID 生成器", "全局异常处理")
STACK_ROWS = ("开发语言", "核心框架", "数据库", "测试")


def open_profile_rows(text: str) -> list[str]:
    """画像里仍是占位或 [TBD] 的 §3.7 公共库锚点行与 §5.1 核心栈行（三行「…API / 构造器」首次详设时再登记，不算）。"""
    out = []
    for label in ANCHOR_ROWS:
        v = get_row(text, f"| {label} |")
        if v is not None and ("{" in v or TBD in v):
            out.append(label)
    for l in text.split("\n"):
        for label in STACK_ROWS:
            if l.startswith(f"| {label} |") and ("{" in l or TBD in l):
                out.append(f"核心栈·{label}")
    return out


def fill_stack_row(text: str, prefix: str, tech: str, ver: str, src: str) -> tuple[str, bool]:
    """§5.1 核心栈一行（分类 | 技术 | 版本 | 说明）：仍是模板占位时填上读到的技术与版本。"""
    lines = text.split("\n")
    for i, l in enumerate(lines):
        if l.startswith(prefix) and "{" in l:
            c = _cells(l)
            note = re.sub(r"^如 [^；]*；?", "", c[3]) if len(c) > 3 else ""
            lines[i] = f"| {c[0]} | `{tech}` | `{ver}` | 读自{src}" + (f"；{note}" if note else "") + " |"
            return "\n".join(lines), True
    return text, False


def list_presets(ctx: Ctx) -> list[dict]:
    d = ctx.ai / "backend" / "presets"
    if not d.is_dir():              # 安装前先定架构形态时，项目里还没有预设：读模板仓的
        d = AI / "backend" / "presets"
    return [json.loads(rd(p)) for p in sorted(d.glob("*.json"))] if d.is_dir() else []


def load_preset(ctx: Ctx, name: str, pack: str | None = None) -> dict:
    for p in list_presets(ctx):
        if p["name"] == name:
            if pack and arch_pack(p.get("arch", "microservices")) != pack:
                sys.exit("[ERROR] 预设与宿主架构不符，请选择同一结构的预设")
            return p
    sys.exit(f"[ERROR] 没有预设「{name}」，可用：{' / '.join(p['name'] for p in list_presets(ctx)) or '（无）'}")


# ───────────────────────── 2b. 前端：起草 ─────────────────────────
FE_ROW = re.compile(r"^\| 端形态 \| ([^|]+?) \| `([^`]+)`([^|]*)\|$", re.M)
FE_TABLE = re.compile(r"^### 3\.1 [^\n]*\n\n((?:\|[^\n]*\n)+)", re.M)


def frontend_roots(project: pathlib.Path, roots: list[str]) -> list[str]:
    paths = []
    for d in roots:
        path = (project / d).resolve()
        if (not path.is_relative_to(project) or not path.is_dir() or re.search(r"[`|\r\n]", d)
                or SCAN_IGNORE.intersection(path.relative_to(project).parts)):
            raise ValueError(f"前端工程目录无效或超出项目范围：{d}")
        paths.append(rel(path, project))
    return list(dict.fromkeys(paths))


def frontend_apps(ctx: Ctx) -> dict:
    if ctx.frontends is None:
        scope = ctx.fe_roots
        path = ctx.landscape("frontend")
        if not scope and path.is_file():
            table = FE_TABLE.search(rd(path))
            saved = [d for plat, d, _ in FE_ROW.findall(table[1]) if plat in FRONTENDS.values()] if table else []
            try:
                scope = frontend_roots(ctx.project, saved)
            except ValueError:
                return {}  # 由画像校验报告无效目录
        ctx.frontends = frontend_scan(ctx.project, scope)
        # 选中的是工程根时，按项目配置定位其小程序源码根。
        for i, d in enumerate(ctx.fe_roots):
            config = frontend_json(ctx.project / d / "project.config.json")
            mini = config.get("miniprogramRoot")
            if d not in ctx.frontends and isinstance(mini, str):
                child = rel((ctx.project / d / mini).resolve(), ctx.project)
                if child in ctx.frontends:
                    ctx.fe_roots[i] = child
    return ctx.frontends


def frontend_declarations(ctx: Ctx, rows: list) -> dict:
    saved = ctx.state.get("frontend_declared")
    if isinstance(saved, dict):
        return saved
    # 旧接入仅在画像的来源栏记录指定选型，允许附加说明。
    return {d: plat for plat, d, source in rows if plat in FRONTENDS.values()
            and re.match(r"\s*·\s*指定(?=[（(\s]|$)", source)}


def frontend_issue(ctx: Ctx, text: str, declarations: dict | None = None) -> str:
    """自检、确认和升级共用。技术细节可延后，当前作用范围和端形态必须可判定。"""
    if ctx.state.get("frontend_pending"):
        return ctx.state["frontend_pending"]
    head = text.partition("\n")[0]
    table = FE_TABLE.search(text)
    body = table[1] if table else ""
    rows = FE_ROW.findall(body)
    if not rows or len(rows) != len(re.findall(r"^\|\s*端形态\s*\|", body, re.M)):
        return "请核对前端画像 §3.1 的端形态和工程目录，旧版画像运行 draft 补齐"
    title = rows[0][0] if len(rows) == 1 else "多应用"
    roots = [d for _, d, _ in rows]
    if not head.endswith(f"（{title}）") or len(set(roots)) != len(roots):
        return "前端画像标题与 §3.1 不一致或工程目录重复"
    try:
        if frontend_roots(ctx.project, roots) != roots:
            return "§3.1 的应用目录须使用规范的项目相对路径"
    except ValueError as exc:
        return str(exc)
    apps = frontend_apps(ctx)
    sections = re.split(r"(?m)^\| 端形态 \|", body)[1:]
    if declarations is None:
        declarations = frontend_declarations(ctx, rows)
    for (platform, d, _), section in zip(rows, sections):
        if platform not in FRONTENDS.values():
            return f"{d} 的端形态待核实"
        rules = ("web-project.md",) if platform == "Web" else ("miniprogram-project.md", "miniprogram-performance.md")
        for rule in rules:
            if not (ctx.ai / "frontend/rules" / rule).is_file():
                return f"缺少 {platform} 工程规则 {rule}"
        found = apps.get(d, {})
        actual, evidence = found.get("端形态", ("", ""))
        declared = declarations.get(d)
        if declared and platform != declared:
            return f"{d} 的端形态 {platform} 与指定的 {declared} 冲突"
        if not actual and not declared:
            return f"{d} 缺少原端形态依据，请核对工程目录或指定平台"
        if actual and platform != actual:
            return f"{d} 的端形态 {platform} 与 {evidence} 显示的 {actual} 冲突"
        old = re.search(r"^\| 框架 \| ([^|]+)", section, re.M)
        if old:
            framework, why = found.get("框架", ("", ""))
            known = old[1].lower()
            if ((platform == "Web" and "微信小程序" in known) or
                    (platform == "微信小程序" and re.search("react|vue|next\\.js|nuxt", known)) or
                    (framework in ("Vue", "Nuxt") and "react" in known) or
                    (framework in ("React", "Next.js") and "vue" in known)):
                return f"{d} 的框架与 {why or '端形态'} 显示的 {framework or platform} 冲突"
    return ""


def apply_frontend(ctx: Ctx, name: str) -> tuple[list, list]:
    path = ctx.landscape("frontend")
    text = rd(path)
    apps = frontend_apps(ctx)
    table = FE_TABLE.search(text)
    header = text.partition("\n")[0]
    platform = ctx.fe_platform
    drafted, unknown = [], []
    ctx.state.pop("frontend_pending", None)

    def pending(reason):
        ctx.state["frontend_pending"] = reason
        return [], []

    if not table:
        return pending("前端画像 §3.1 表格缺失，请核对后重新运行 draft")
    old = table[1]
    entries = FE_ROW.findall(old)
    previous = {d: plat for plat, d, _ in entries if plat in FRONTENDS.values()}
    saved = frontend_declarations(ctx, entries)
    declarations = {}
    selected = ctx.fe_roots or list(previous) or list(apps) or ["."]
    if not ctx.fe_roots and not previous and len(apps) > 1:
        return pending("发现多个应用，请用 draft --frontend-root 指明范围（可重复）：" +
                       "、".join(f"{d}（{a['端形态'][0] or '多端'}）" for d, a in apps.items()))
    try:
        selected = frontend_roots(ctx.project, selected)
    except ValueError as exc:
        return pending(str(exc))
    fresh = "{端形态}" in header and "{端形态}" in old
    managed = ctx.state.get("frontend_generated") == sha((header + "\n" + old).encode())
    legacy = not fresh and not previous
    rows = []
    for d in selected:
        facts = apps.get(d, {})
        actual, why = facts.get("端形态", ("", ""))
        prior = previous.get(d)
        # 已指定的端形态不能因一次重探而静默切换。
        declared = platform or saved.get(d)
        if declared:
            declarations[d] = declared
        if declared and actual and declared != actual:
            return pending(f"{d} 指定的 {declared} 与 {why} 显示的 {actual} 冲突，请核对工程范围")
        chosen = declared or actual or prior
        if chosen not in FRONTENDS.values():
            return pending(f"{d} 前端端形态未确定，请核实后运行 draft --frontend-platform web 或 miniprogram")
        if not (actual or declared):
            return pending(f"{d} 缺少原端形态依据，请核对工程目录或指定平台")
        source = "指定" if declared else why
        rows.append(f"| 端形态 | {chosen} | `{d}` · {source} |\n")
        drafted.append(("端形态", f"{d} → {chosen}", source))
        for label, (value, evidence) in facts.items():
            if label != "端形态":
                rows.append(f"| {label} | {cell(value)} | {cell(evidence)} |\n")
    title = chosen if len(selected) == 1 else "多应用"
    new_head = f"# 系统画像：{name} 前端（{title}）"
    if fresh or managed:
        body = "| 分类 | 技术 | 工程范围与依据 |\n|---|---|---|\n" + "".join(rows)
        if fresh and load_hashes(ctx).get(rel(path, ctx.ai)) != fhash(path.read_bytes()):
            return pending("画像已有补充，请核对并填写标题及 §3.1 的端形态行，保留已有依据")
        text = new_head + text[len(header):table.start(1)] + body + text[table.end(1):]
    elif legacy:
        if not header.endswith(f"（{title}）") or len(selected) != 1 or "本线当前唯一覆盖的栈" in old:
            return pending("旧画像的端形态或框架未经证实，请保留项目内容，按实际工程核对标题和 §3.1 后运行 draft")
        lines = old.splitlines(keepends=True)
        text = text[:table.start(1)] + "".join(lines[:2] + rows[:1] + lines[2:]) + text[table.end(1):]
    elif list(previous) != selected or any(platform and p != platform for p in previous.values()):
        return pending("前端画像有项目补充，请先按所选范围核对标题和 §3.1，再运行 draft")
    issue = frontend_issue(ctx, text, declarations)
    if issue:
        return pending(issue)
    ctx.state["frontend_declared"] = declarations
    if fresh or managed:
        ctx.state["frontend_generated"] = sha((new_head + "\n" + body).encode())
    if text != rd(path):
        wr(path, text)
    version = ctx.ai / "frontend/docs/handoff/VERSION"
    if not version.is_file():
        wr(version, "TBD\n")
    if rd(version).strip() in ("", "TBD"):
        unknown.append("§四 等 handoff 包到位后再填，纯 UI 不受影响")
    else:
        drafted.append(("handoff", rd(version).strip().splitlines()[0][:60], "docs/handoff/VERSION"))
    return drafted, unknown


# ───────────────────────── 2c. 技术规范槽位 ─────────────────────────
def load_slots(ctx: Ctx) -> list[dict]:
    return read_slots(ctx.ai)


def missing_adoption(slot: dict) -> str:
    return f"已接管规范 {slot['file']} 缺少对照表，请恢复原文件或使用 adopt --standard 重新接管"


def slot_status(ctx: Ctx, slot: dict) -> tuple[str, int]:
    """返回 (missing | default | adopted | na | base, 仍是 [TBD] 的必答项行数)。"""
    f = ctx.ai / "backend" / "standards" / slot["file"]
    if not f.is_file():
        return "missing", 0
    text = rd(f)
    tbd = sum(1 for l in text.split("\n") if l.startswith("|") and TBD in l)
    if ctx.state.get("standards", {}).get(slot["id"], {}).get("source"):
        if not re.search(r"^\|\s*必答项\s*\|\s*本项目结论\s*\|\s*出处（章节）\s*\|", text, re.M):
            return "missing", 0
        return "adopted", tbd
    if text.split("\n", 1)[0].rstrip().endswith(ADOPT_MARK):
        return "adopted", tbd
    if slot["id"] == "base-integration":
        return ("na", 0) if "**状态：不适用**" in text else ("base", tbd)
    return "default", 0


def find_standard_docs(ctx: Ctx, slots: list[dict]) -> dict[str, list[str]]:
    """在项目里按文件名找可能是现成规范的文档（只看名字，是不是规范由执行接入的 AI 读了再判断）。"""
    skip = {"requirements", "design", "test-spec", "qa", "archive", "_golden", "handoff", "prototype"}
    found: dict[str, list[str]] = {}
    for f in walk_files(ctx.project, suffixes={".md", ".adoc", ".docx", ".pdf", ".txt"}, max_depth=5):
        parts = f.relative_to(ctx.project).parts
        if set(parts[:-1]) & skip or f.name.upper().startswith(("README", "CHANGELOG", "AGENTS", "CLAUDE")):
            continue
        low = f.stem.lower()
        for s in slots:
            if any(k.lower() in low for k in s.get("keywords", [])):
                found.setdefault(s["id"], []).append(rel(f, ctx.project))
    return {k: v[:3] for k, v in found.items()}


def base_facts_section() -> str:
    """基座事实表与基座接入冒烟两节：与模板的 standards/base-integration.md 同文，从模板文件里取，不在脚本里抄一份。"""
    t = rd(AI / "backend" / "standards" / "base-integration.md") if (AI / "backend" / "standards" / "base-integration.md").is_file() else ""
    i = t.find("## 基座事实表")
    return t[i:] if i >= 0 else ""


def apply_standards(ctx: Ctx) -> None:
    """起草时处理规范槽位：依赖基座就把基座接入规范切到「适用」，并列出项目里疑似现成规范的文档。"""
    slots = load_slots(ctx)
    if not slots:
        return
    info = ctx.base_info or {}
    label, bpath = info.get("label", ""), info.get("path")
    slot = next((s for s in slots if s["id"] == "base-integration"), None)
    based = False
    st = slot_status(ctx, slot) if slot else ("", 0)
    target = ctx.ai / "backend/standards" / slot["file"] if slot else None
    untouched = (st[0] == "base" and ctx.state.get("generated_base") == sha(rd(target).encode()))
    if slot and not (label or bpath) and untouched:     # 之前自动切成「适用」、现在不依赖基座了：恢复成模板的「不适用」
        for root in ([pathlib.Path(ctx.state["template"])] if ctx.state.get("template") else []) + [AI]:
            src = root / "backend" / "standards" / slot["file"]
            if src.is_file() and "**状态：不适用**" in rd(src):
                wr(ctx.ai / "backend" / "standards" / slot["file"], rd(src))
                break
        st = slot_status(ctx, slot)
    if slot and (label or bpath) and (st[0] == "na" or untouched):
        try:    # 写相对路径：这个文件要提交入库，不能带某台机器的绝对路径
            rel = pathlib.Path(os.path.relpath(bpath, ctx.project)).as_posix() if bpath else ""
        except ValueError:
            rel = ""
        how, src = ctx.base_how
        where = ("基座仓位置由 `--base` 指定，记在 `.ai-native/local.json`（只在本机，不入库）" if how == "given" and bpath
                 else f"基座仓不在本机，接入脚本按坐标拉了基座文档包（`{pack_name(parse_coord(ctx.state.get('base_coord', '')) or ('', '', ''))}`），"
                      f"解压在 `{rel}/`（不入库；换机器重跑接入会按坐标再拉）" if how == "artifact" and rel
                 else f"接入时在相邻目录找到基座仓：`{rel}`（相对项目根；换一台机器位置可能不同）" if rel
                 else "基座仓不在本机，需要用户用 `--base` 给出位置，或把基座文档放进项目")
        src = {"根 POM": "根 `pom.xml`", "技术约定": f"`{ctx.state.get('conventions', '技术约定')}` 第一部分「基座」"}.get(src, src or "根 `pom.xml`")
        rows = [f"| {slot['must_answer'][0]} | 父 POM / 基座 `{label or bpath.name}`；升级规则 `{TBD}` | {src} |"]
        rows += [f"| {q} | `{TBD}` | |" for q in slot["must_answer"][1:]]
        wr(ctx.ai / "backend" / "standards" / slot["file"],
           "# 基座 / 脚手架接入规范\n\n"
           "> 规范槽位 `base-integration`（见 [README.md](README.md)）：项目依赖公司基座、脚手架或内部平台时，哪些能力直接用、怎么扩展、不许做什么。\n"
           "<!-- project:head -->\n"
           f"> **状态：适用**。本项目依赖基座 `{label or bpath.name}`（{where}）。下表由执行接入的 AI 读基座仓的 README 与文档后填写，只读基座仓，不改它。\n\n"
           "| 必答项 | 本项目结论 | 出处 |\n|--------|------------|------|\n" + "\n".join(rows) + "\n\n"
           "概设、详设、编码、修缺陷前必读本文件；表中仍是 `[TBD]` 的项被命中时停下来问人，问到后回写本表。基座有的能力直接用，不复制、不绕过，也不去改基座仓。\n"
           "<!-- /project:head -->\n\n"
           + base_facts_section())
        ctx.state["generated_base"] = sha(rd(target).encode())
        based = True
    ctx.std = {"slots": slots, "based": based or bool(slot and slot_status(ctx, slot)[0] == "base"),
               "base_tbd": slot_status(ctx, slot)[1] if slot else 0,
               "candidates": find_standard_docs(ctx, slots),
               "adopted": [s for s in slots if slot_status(ctx, s)[0] == "adopted"]}


def supplement(ctx: Ctx, slot: dict, source: pathlib.Path, section: str) -> str:
    """项目引用留在可升级的项目段落，不复制或拼接原规范正文。"""
    sid = slot["id"]
    target = ctx.ai / "backend/standards" / slot["file"]
    if slot_status(ctx, slot)[0] not in ("default", "base") or target.resolve() == source:
        return f"{sid} 缺少可补充的默认规范，已接管的槽位请改来源文档"
    try:
        ref = pathlib.Path(os.path.relpath(source, ctx.project)).as_posix()
    except ValueError:
        return "规范无法相对项目定位，请提供同盘可共享的来源"
    if section:
        ref += "#" + section
    if any(c in ref for c in ("\n", "\r", "`")):
        return "规范路径或章节不能包含换行或反引号"
    body = rd(target)
    tag = "<!-- /project:head -->" if sid == "base-integration" else "<!-- /project:supplement -->"
    if tag not in body:
        return f"{sid} 缺少项目段落，请先升级模板"
    files = ctx.state.setdefault("supplements", {}).setdefault(sid, [])
    if ref not in files:
        files.append(ref)
    line = "> **补充规范**（相对项目根） " + "、".join(f"`{r}`" for r in files) + "。适用条款优先，未覆盖处沿用兼容的默认条款。"
    body = re.sub(r"(?m)^> \*\*补充规范\*\*（相对项目根） .*\n", "", body)
    wr(target, body.replace(tag, line + "\n" + tag, 1))
    return ""


def adopt(ctx: Ctx, pairs: list[str], fill: dict | None = None, quiet: bool = False,
          supplements: list[str] | None = None) -> int:
    """完整规范接管槽位，局部规范仅登记适用来源。"""
    slots = {s["id"]: s for s in load_slots(ctx)}
    if not pairs and not supplements:
        print("可接管的规范槽位：")
        for s in slots.values():
            print(f"  {s['id']:<22} {s['title']}：{s['plain']}（现在：{ {'default': '模板默认', 'adopted': '已由项目规范接管', 'na': '不适用', 'base': '适用', 'missing': '缺文件'}[slot_status(ctx, s)[0]] }）")
        print('用法：onboard.py adopt --standard "槽位=项目文档路径" 或 --supplement "槽位=规范路径#章节"（可重复）')
        return 0
    overlap = {x.partition("=")[0].strip() for x in pairs} & {x.partition("=")[0].strip() for x in supplements or []}
    if overlap:
        print("[ERROR] 不能同时接管和补充同一槽位：" + "、".join(sorted(overlap)))
        return 2
    errs, done = [], []
    today = datetime.date.today().isoformat()
    for kv in [*pairs, *(supplements or [])]:
        sid, _, src = kv.partition("=")
        sid, src = sid.strip(), src.strip()
        slot = slots.get(sid)
        if not slot:
            errs.append(f"没有规范槽位「{sid}」；可用：" + "、".join(slots))
            continue
        partial = kv in (supplements or [])
        src, _, section = src.partition("#") if partial else (src, "", "")
        sp = pathlib.Path(src).expanduser()
        sp = (sp if sp.is_absolute() else ctx.project / sp).resolve()
        if not sp.is_file():
            errs.append(f"「{sid}」的来源文档不存在：{src}")
            continue
        if partial:
            error = supplement(ctx, slot, sp, section)
            if error:
                errs.append(error)
            else:
                done.append((slot, src, "已登记补充条款"))
            continue
        try:
            relsrc = sp.relative_to(ctx.project.resolve()).as_posix()
        except ValueError:
            errs.append(f"「{sid}」的来源文档不在项目里：{src}。请先把它放进项目（比如 docs/standards/），规范要跟着代码仓走")
            continue
        target = ctx.ai / "backend" / "standards" / slot["file"]
        if sp == target.resolve():
            errs.append(f"「{sid}」不能引用槽位自身")
            continue
        link = os.path.relpath(sp, target.parent.resolve()).replace(os.sep, "/")
        link = f"<{link}>" if " " in link else link
        prev = ctx.state.get("standards", {}).get(sid, {})
        given = (fill or {}).get(sid, {})
        if quiet and prev and prev.get("source") != relsrc and target.is_file() and prev.get("generated") != sha(rd(target).encode()):
            errs.append(f"{sid} 的来源已变更，原对照表保留。核对项目补充后用 adopt 指定新来源，再运行 draft")
            continue
        if prev.get("source") == relsrc and slot_status(ctx, slot)[0] == "adopted":
            current = rd(target)
            answers = adopted_answers(current)
            changed = [q for q, (v, _) in given.items() if q in slot["must_answer"] and answers.get(q) != cell(v)]
            if sid in (fill or {}):
                # 仅撤回原来从技术约定生成的结论，保留其他来源及人工补充。
                changed.extend(c[0] for c in map(_cells, current.splitlines()) if len(c) == 3
                               and c[2] == "技术约定 §二" and c[0] in answers and c[0] not in given)
            if not changed:
                done.append((slot, relsrc, "已是接管状态，对照表保持不动"))
                continue
            if prev.get("generated") != sha(current.encode()):
                errs.append(f"{sid} 对照表与技术约定不一致，核对并更新后重跑 draft：{'、'.join(changed)}")
                continue
        rows = "\n".join(f"| {q} | {cell(given[q][0])} | {given[q][1]} |" if q in given else f"| {q} | `{TBD}` | |"
                         for q in slot["must_answer"])
        wr(target,
           f"# {slot['title']}{ADOPT_MARK}\n\n"
           f"> 规范槽位 `{sid}`（见 [README.md](README.md)）。**本项目以 [{relsrc}]({link}) 为准**；下表是它对各必答项的结论摘要，供 Skill 快速取用。两者不一致时以来源文档为准，并回来修正本表。\n"
           f"> 接管日期：{today}。模板默认内容已不适用。来源文档没写到的项保留 `[TBD]`，被命中时停下来问人，问到后回写本表。\n"
           "> 项目根 `AGENTS.md`「编码约束」里的结构底线不受接管影响，仍然有效。\n\n"
           "| 必答项 | 本项目结论 | 出处（章节） |\n|--------|------------|--------------|\n" + rows + "\n")
        ctx.state.get("supplements", {}).pop(sid, None)
        ctx.state.setdefault("standards", {})[sid] = {"source": relsrc, "date": today}
        ctx.state["standards"][sid]["generated"] = sha(rd(target).encode())
        done.append((slot, relsrc, "已换成接管版"))
    if quiet:
        ctx.standard_errors.extend(errs)
        ctx.notes += [f"[技术约定] {e}" for e in errs]
        ctx.notes += [f"[接管] {slot['title']} ← {relsrc}：{what}" for slot, relsrc, what in done]
        if done:
            ctx.save()
        return 2 if errs else 0
    if errs:
        print("[ERROR] " + "\n[ERROR] ".join(errs))
    for slot, relsrc, what in done:
        print(f"[接管] {slot['title']}（{slot['file']}）← {relsrc}：{what}")
    if done:
        ctx.save()
        if pairs:
            print("【AI】对接管的槽位逐行填写对照表，注明出处。缺项保留 [TBD]。")
        print("核对生效条款，接入中运行 confirm，接入后运行 check。")
    return 2 if errs else 0


# ───────────────────────── 技术约定（用户按填写模板写的文档） ─────────────────────────
CONV_FILE = "templates/项目技术约定模板.md"
CONV_REQUIRED = ("架构形态", "P-1", "P-2", "P-3", "对外响应形态", "内部调用响应形态", "下游错误码策略", "统一响应", "错误码 / 异常")
CONV_ROW = {"P-1": "| **P-1** |", "P-2": "| **P-2** |", "P-3": "| **P-3** |"}
CONV_DOC_Q = "已有现成规范文档的路径（有就只填这一行）"
CONV_E_ASKS = {   # 技术约定第三部分的固定行：用户事先多半知道的已有选型项（P-5、P-6、E-4、E-5 用到再问）
    "E-1": ("配置中心或服务注册用什么", "本地配置文件 / Nacos / Consul / K8s ConfigMap"),
    "E-2": ("消息队列用什么", "RocketMQ / Kafka / RabbitMQ / 进程内事件 / 暂不引入"),
    "E-3": ("一次操作要同时改本库和外部系统（或其他服务）时，怎么保证一致", "本地事务 + 发件箱最终一致 / 同步调用 + 失败补偿 / 定时对账兜底 / Seata"),
    "E-6": ("多实例部署时，定时任务怎么防重复执行", "单实例部署无需处理 / ShedLock / XXL-JOB / K8s CronJob / 自建 DB 锁表"),
    "E-7": ("调用链追踪和日志排查怎么做", "日志打印并透传 X-Trace-Id / Micrometer + OpenTelemetry / SkyWalking"),
}
CONV_BASE_KEY = "基座"
CONV_BASE_Q = "依赖哪个公司基座？写基座父 POM 的坐标"
CONV_BASE_OPTS = ("`groupId:artifactId:版本`，比如 `com.xxx.platform:xxx-parent:1.2.0`；写了正式版本，本机没有基座仓时接入会按坐标拉基座文档包；"
                  "版本可不写（根 POM 继承基座时以 POM 为准）；不依赖写「无」；不知道就留空")
MW_HEADER = "| 组件 | 用途 | 项目里的封装类或入口 | 约束 | 来源 |"
# 接入时扫依赖识别的中间件：(名称, artifactId 片段, 已有选型项)。已有选型项的只提示「用到时按该项问」，其余登记进画像 §3.10。
# 只认这张表里的，普通工具库不登记；要识别新技术就往这里加一行。
MIDDLEWARE = (
    ("Redis", ("spring-boot-starter-data-redis", "redisson", "jedis", "lettuce-core"), ""),
    ("Elasticsearch", ("elasticsearch", "easy-es"), ""),
    ("MongoDB", ("mongodb",), ""),
    ("对象存储", ("minio", "aliyun-sdk-oss", "aws-java-sdk-s3", "cos_api", "qiniu-java-sdk"), ""),
    ("分库分表（ShardingSphere）", ("shardingsphere", "sharding-jdbc"), ""),
    ("多数据源", ("dynamic-datasource",), ""),
    ("响应式 Web（WebFlux）", ("spring-boot-starter-webflux",), ""),
    ("WebSocket", ("spring-boot-starter-websocket",), ""),
    ("本地缓存（Caffeine）", ("caffeine",), ""),
    ("Quartz 定时任务", ("quartz",), ""),
    ("限流熔断（Sentinel）", ("sentinel",), ""),
    ("Canal 数据同步", ("canal",), ""),
    ("ClickHouse", ("clickhouse",), ""),
    ("Kafka", ("spring-kafka", "kafka-clients"), "E-2"),
    ("RocketMQ", ("rocketmq",), "E-2"),
    ("RabbitMQ", ("spring-boot-starter-amqp", "amqp-client"), "E-2"),
    ("Nacos", ("nacos",), "E-1"),
    ("Seata", ("seata",), "E-3"),
    ("发件箱（Outbox）", ("outbox",), "E-3"),
    ("XXL-JOB", ("xxl-job",), "E-6"),
    ("ShedLock", ("shedlock",), "E-6"),
    ("SkyWalking / OpenTelemetry", ("skywalking", "opentelemetry"), "E-7"),
)


def conventions_template() -> str:
    """《项目技术约定》填写模板：问题全部取自 ASKS 与 slots.json，不手抄。"""
    out = ["# 项目技术约定", "",
           "<!-- 由 scripts/onboard.py template 生成：问题来自 scripts/onboard.py 的 ASKS 与 backend/standards/slots.json。不要手改本文件，改那两处后重新生成。 -->", "",
           "这份文档写清楚整个系统怎么写代码，一次写好，之后偶尔更新。复制一份放进你的项目（比如 `docs/技术约定.md`），在「答案」列里填写，接入时告诉 AI 它在哪。", "",
           "怎么填：", "",
           "- 只改「答案」列，问题和标题不要改，AI 靠它们对号入座。",
           "- 第一部分就是必须的 5 项选型（架构形态、仓库与发版、调用方式、数据访问、响应与错误码，后者拆成了 5 行）。可先留空。接入时按项目依据和适用的基座约束补齐，只问仍需决定的事项。最后一行「基座」写公司基座的坐标，不依赖写「无」，不知道就留空，都不挡接入。",
           "- 第二部分可选。每一节要么不填（用模板自带的默认规范），要么填全；只填了一部分的，没填的项第一次用到时会问你。已经有现成规范文档的，只填那一节第一行的文档路径（放在项目里，写相对项目根的路径）。",
           "- 依赖公司基座时，基座明确要求宿主遵守的写在这里，并注明「沿用基座」；类名写全限定名（比如 `沿用基座：统一包装体 R<T>，code == 0 为成功`、`com.xxx.common.result.R`），不要只写「用基座的」。基座只提供了类、没规定做法的项（比如下游报错怎么处理）由项目自己定。第二部分「基座接入」一节可以不填，接入时 AI 会读基座仓或基座文档包（按坐标从私服拉）补上；两样都拿不到时，把基座文档放进项目（比如 `docs/基座/`）再在那一节第一行写路径。",
           "- 第三部分登记模板没有覆盖的中间件，比如 Redis、Elasticsearch、对象存储。不写也行，接入时会扫依赖列出来，用到时再问你。",
           "- 不用写每个需求的技术方案（模块划分、接口、表结构），那部分由工作流从 PRD 产出，你只审核。", "",
           "## 一、技术选型（必须）", "",
           "| 问题 | 答案 | 可选项 |", "|------|------|--------|"]
    for k in CONV_REQUIRED:
        q, opts = ASKS[k]
        out.append(f"| {cell(q)}（{k}） |  | {cell(opts)} |")
    out.append(f"| {CONV_BASE_Q}（{CONV_BASE_KEY}） |  | {CONV_BASE_OPTS} |")
    out += ["", "## 二、技术规范（可选，不填就用默认）", "",
            "先看总览，和默认不同的那几份再到下面对应小节填写，其余不用管。", "",
            "| 规范 | 管什么 | 不填时默认 |", "|------|--------|------------|"]
    out += [f"| {s['title']} | {s['plain']} | {s.get('default', '模板自带规范')} |" for s in template_slots()]
    out.append("")
    for s in template_slots():
        if s["id"] == "base-integration":
            hint = "不用基座就不填。用了基座也可以不填，接入时 AI 会读基座仓或按坐标拉下来的基座文档包补上；两样都拿不到时，把基座文档放进项目，在第一行写路径。"
        else:
            hint = f"不填时默认：{s.get('default', '模板自带规范')}。和你们不同就填这一节，或在第一行写现成规范文档的路径。"
        out += [f"### {s['title']}（{s['id']}）", "", f"{s['plain']}。", "", hint, "",
                "| 问题 | 答案 |", "|------|------|", f"| {CONV_DOC_Q} |  |"]
        out += [f"| {cell(q)} |  |" for q in s["must_answer"]]
        out.append("")
    out += ["## 三、中间件与基础设施（可选）", "",
            "先看下面几项选型，知道就填，不知道留空，用到时会问你。", "",
            "| 问题 | 答案 | 可选项 |", "|------|------|--------|"]
    out += [f"| {q}（{k}） |  | {opts} |" for k, (q, opts) in CONV_E_ASKS.items()]
    out += ["", "上面没有的技术写在这里，一行一个，比如 Redis、Elasticsearch、对象存储。「约束」写团队对它的用法要求，比如缓存键怎么命名、过期时间多长、哪些数据不许放。"
            "写在这里的消息队列、定时任务框架等，接入时也会对应到上面那几项。", "",
            "| 组件 | 用途 | 项目里的封装类或入口 | 约束 |", "|------|------|----------------------|------|",
            "|  |  |  |  |", ""]
    return "\n".join(out)


UNDECIDED = ("tbd", "待补", "待定", "未定", "待确认", "不确定", "不知道", "无答案", "?", "？", "todo")


def adopted_answers(text: str) -> dict[str, str]:
    return {c[0]: c[1] for c in map(_cells, text.splitlines()) if len(c) == 3 and TBD not in c[1]}


def _cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _answer(v: str) -> str:
    v = v.strip()
    if len(v) > 1 and v[0] == v[-1] == "`" and "`" not in v[1:-1]:     # 整个答案是单独一段代码才去掉反引号；多段代码原样保留，否则反引号不配对
        v = v[1:-1].strip()
    core = v.strip("[]【】`* ").lower()
    return "" if not v or v in (TBD, PENDING, "-", "—") or core in UNDECIDED or re.fullmatch(r"\{.*\}", v) else v


def parse_conventions(path: pathlib.Path) -> dict:
    """读用户按模板填的技术约定。返回 {required: {键: 答案}, slots: {槽位: {doc, answers}}, middleware: [[组件, 用途, 封装, 约束]]}。"""
    res = {"required": {}, "slots": {}, "middleware": [], "base": "", "items": {}}
    part, sid = "", ""
    for line in rd(path).splitlines():
        if line.startswith("## "):
            part = "一" if "一" in line[:6] else "二" if "二" in line[:6] else "三" if "三" in line[:6] else ""
            sid = ""
            continue
        if line.startswith("### ") and part == "二":
            m = re.search(r"（([\w\-]+)）\s*$", line)
            sid = m.group(1) if m else ""
            continue
        if not line.startswith("|") or re.match(r"^\|[\s\-:|]+\|$", line):
            continue
        c = _cells(line)
        if c[0] in ("问题", "组件"):
            continue
        if part == "一" and len(c) >= 2:
            m = re.search(r"（([^（）]+)）$", c[0])
            if m and m.group(1) == CONV_BASE_KEY:
                res["base"] = _answer(c[1])
            elif m and m.group(1) in ASKS and _answer(c[1]):
                res["required"][m.group(1)] = _answer(c[1])
        elif part == "二" and sid and len(c) >= 2 and _answer(c[1]):
            slot = res["slots"].setdefault(sid, {"doc": "", "answers": {}})
            if c[0].startswith("已有现成规范文档"):
                slot["doc"] = _answer(c[1])
            else:
                slot["answers"][c[0]] = _answer(c[1])
        elif part == "三" and re.search(r"（(E-\d)）$", c[0]):
            k = re.search(r"（(E-\d)）$", c[0]).group(1)
            if len(c) >= 2 and _answer(c[1]):
                res["items"][k] = _answer(c[1])
        elif part == "三" and len(c) >= 4 and any(_answer(x) for x in c[:4]):
            res["middleware"].append([_answer(x) for x in c[:4]])
    return res


def conventions_path(ctx: Ctx) -> pathlib.Path | None:
    v = ctx.state.get("conventions")
    if not v:
        return None
    p = pathlib.Path(v).expanduser()
    p = p if p.is_absolute() else ctx.project / p
    return p if p.is_file() else None


def conventions_digest(conv: dict) -> str:
    return sha(json.dumps(conv, sort_keys=True, ensure_ascii=False).encode())


def conventions_issue(ctx: Ctx) -> str:
    path = conventions_path(ctx)
    if ctx.state.get("conventions") and not path:
        return "技术约定来源不存在：" + ctx.state["conventions"]
    digest = ctx.state.get("conventions_digest")
    if path and not digest:
        return "尚未核对技术约定，请先运行 onboard.py draft"
    if path and digest != conventions_digest(parse_conventions(path)):
        return "技术约定已变化，先运行 onboard.py draft 刷新受影响的选型"
    return ""


def take_conventions(ctx: Ctx, src: str) -> None:
    """记下技术约定的位置；不在项目里的复制进 docs/技术约定.md（技术约定要跟着代码仓走）。"""
    sp = pathlib.Path(src).expanduser()
    sp = (sp if sp.is_absolute() else pathlib.Path.cwd() / sp).resolve()
    if not sp.is_file():
        sys.exit(f"[ERROR] --conventions 指向的文件不存在：{src}")
    try:
        ctx.state["conventions"] = sp.relative_to(ctx.project.resolve()).as_posix()
    except ValueError:
        dst = ctx.project / "docs" / "技术约定.md"
        if not dst.exists() or rd(dst) != rd(sp):
            if dst.exists():
                sys.exit(f"[ERROR] 技术约定不在项目里，而项目里已有不同内容的 {rel(dst, ctx.project)}：请把文档放进项目后再传路径")
            wr(dst, rd(sp))
            ctx.notes.append(f"[技术约定] 已把 {sp} 复制到项目里的 docs/技术约定.md（技术约定要跟着代码仓走，以后改这一份）")
        ctx.state["conventions"] = "docs/技术约定.md"


def conventions_base(ctx: Ctx) -> str:
    """技术约定第一部分「基座」一行的答案；写「无」时返回 none。"""
    cp = conventions_path(ctx)
    v = parse_conventions(cp)["base"] if cp else ""
    return "none" if v.strip().lower() in NO_BASE else v


def conventions_arch(ctx: Ctx) -> str | None:
    cp = conventions_path(ctx)
    v = parse_conventions(cp)["required"].get("架构形态", "") if cp else ""
    if "微服务" in v:
        return "microservices"
    if "单体" in v:
        return "modular-monolith"
    return None


def middleware_item(comp: str) -> str:
    """技术约定里写的组件名对应哪个已有选型项（E-x），对不上返回空。"""
    c = comp.lower()
    for name, keys, item in MIDDLEWARE:
        if item and (name.split(" /")[0].lower() in c or any(k in c for k in keys)):
            return item
    return ""


def detect_middleware(project: pathlib.Path) -> list[tuple[str, str, list[str]]]:
    """扫构建文件，返回 [(中间件名, 已有选型项, 命中的依赖)]。"""
    arts: set[str] = set()
    for pom in walk_files(project, names={"pom.xml"}, max_depth=6):
        arts |= {a.lower() for _, a in pom_info(pom)[1]}
    gradle = " ".join(rd(g).lower() for g in walk_files(project, names={"build.gradle", "build.gradle.kts"}, max_depth=6))
    hits = []
    for name, keys, item in MIDDLEWARE:
        found = sorted({a for a in arts for k in keys if k in a} | {k for k in keys if k in gradle})
        if found:
            hits.append((name, item, found))
    return hits


def success_clause(v: str) -> str:
    """从「对外响应形态」的一句话里取判定成功的那一小句，比如「HTTP 2xx 且 code == 0 为成功」。取不到返回空。"""
    for seg in re.split(r"[，,；;。（）()]", v.replace("`", "")):
        seg = re.sub(r"^\s*(?:沿用基座|基座)\s*[:：]?\s*", "", seg).strip(" ：:")
        if "成功" in seg and re.search(r"code|2xx|==|状态码|HTTP|success", seg, re.I) and len(seg) <= 60:
            return seg
    return ""


def base_coords(base: pathlib.Path, conv_text: str) -> list[str]:
    """依赖坐标里脚本能确定的另外两类：技术约定原文点名的基座模块，基座画像里写成完整坐标的公共库。"""
    mods = {}
    for pom in walk_files(base, names={"pom.xml"}, max_depth=4):
        c = repo_coord(pom.parent)
        if c and not re.search(r"<packaging>\s*pom\s*</packaging>", rd(pom)):     # 父 POM、BOM、聚合工程不是要依赖的库
            mods[c[1]] = coord_label(c)
    out = [mods[a] for a in sorted(mods, key=len, reverse=True)
           if re.search(r"(?<![\w.\-])" + re.escape(a) + r"(?![\w\-])", conv_text)]
    prof = base / "AI-Native" / "backend" / "architecture" / "system-landscape.md"
    if prof.is_file():
        for l in rd(prof).splitlines():
            if l.startswith("|") and ("公共库" in l or "依赖坐标" in l):
                out += [f"{g}:{a}" for g, a in re.findall(r"`([\w.\-]+):([\w.\-]+)`", l) if a in mods]
    return list(dict.fromkeys(out))


def test_stack(base: pathlib.Path) -> str:
    """基座 BOM 管了哪些测试框架（只认常见的几种）。"""
    t = " ".join(rd(p) for p in walk_files(base, names={"pom.xml"}, max_depth=4))
    names = [n for n, k in (("JUnit 5", "junit-jupiter"), ("JUnit 5", "junit-bom"), ("Mockito", "mockito"),
                            ("Testcontainers", "testcontainers"), ("WireMock", "wiremock")) if k in t]
    return "、".join(dict.fromkeys(names))


def fill_from_known(ctx: Ctx, text: str, conv: dict, drafted: list) -> str:
    """画像里同一件事已在别处写了的，带过去：成功判据取自对外响应形态；依赖坐标、测试栈取自基座。"""
    crel = ctx.state.get("conventions", "")
    cur = get_row(text, "| 成功判据 |")
    shape = get_row(text, "| 对外响应形态 |") or ""
    if cur is not None and unconfirmed(cur) and success_clause(shape):
        mine = "对外响应形态" in conv.get("required", {})
        why = f"技术约定 {crel}（取自「对外响应形态」）" if mine else "画像 §3.7「对外响应形态」"
        text, ok = set_row(text, "| 成功判据 |", f"{PEND_CELL}{success_clause(shape)}")
        if ok:
            drafted.append(("§3.7", f"成功判据: {success_clause(shape)}", why))
    base = (ctx.base_info or {}).get("path")
    if base:
        cp = conventions_path(ctx)
        more = base_coords(base, rd(cp) if cp else "")
        dep = get_row(text, "| 依赖坐标 |")
        if more and dep is not None and unconfirmed(dep):
            have = re.findall(r"`([\w.\-]+:[\w.\-]+)`", dep) if "{" not in dep else []
            new = [x for x in more if x not in have]
            if new:
                text, _ = set_row(text, "| 依赖坐标 |", PEND_CELL + "、".join(f"`{x}`" for x in have + new))
                drafted.append(("§3.7", "依赖坐标: " + "、".join(new), "基座仓模块名与基座画像（技术约定点名或基座画像列出的公共库）"))
        ts = test_stack(base)
        if ts:
            lines = text.split("\n")
            for i, l in enumerate(lines):
                if l.startswith("| 测试 |") and "{" in l:
                    c = _cells(l)
                    lines[i] = f"| 测试 | `{ts}` | — | 读自基座 BOM；" + re.sub(r"^如 [^；]*；?", "", c[3]) + " |"
                    text = "\n".join(lines)
                    drafted.append(("§5.1", f"测试 {ts}", "基座仓 POM（BOM 管理的测试依赖）"))
                    break
    return text


def apply_conventions(ctx: Ctx, report: tuple[list, list]) -> None:
    """把技术约定与依赖扫描结果写进画像与规范槽位：选型进画像（待确认），规范接管槽位，中间件进 §3.10。"""
    drafted, unknown = report
    path = ctx.landscape("backend")
    text = rd(path)
    cp = conventions_path(ctx)
    conv = parse_conventions(cp) if cp else {"required": {}, "slots": {}, "middleware": []}
    crel = ctx.state.get("conventions", "")
    ctx.conv = conv
    if cp:
        ctx.state["conventions_digest"] = conventions_digest(conv)
    new = ctx.state.get("form") == "new"
    for k, ans in conv["required"].items():
        if k == "架构形态":
            continue
        prefix = CONV_ROW.get(k, f"| {k} |")
        cur = get_row(text, prefix)
        if cur is None:
            continue
        seen_cur = EVID_RE.sub("", cur.replace(PEND_CELL, "").replace(PENDING, "")).strip()
        placeholder = unconfirmed(seen_cur) and TBD not in seen_cur
        if (new and unconfirmed(cur)) or TBD in seen_cur or placeholder or seen_cur == ans or (PENDING in cur and re.sub(r"[`\s]", "", seen_cur) == re.sub(r"[`\s]", "", ans)):
            known = [re.split(r"[:：]", seg, 1)[-1].strip(" `") for seg in re.split(r"[；;]", seen_cur) if seg.strip() and TBD not in seg]
            if not new and not placeholder and any(v and v.replace(" ", "").lower() not in ans.replace(" ", "").lower() for v in known):
                ctx.conflicts.add(k)
                ctx.notes.append(f"[选型差异] {k}：技术约定「{ans}」，代码「{_short(seen_cur, 80)}」。核实后用 confirm --set 回填")
            text, ok = set_row(text, prefix, f"{PEND_CELL}{ans}（依据：技术约定 {crel}）")
            if ok:
                pid = k if k in CONV_ROW else ("§3.7" if k in ("统一响应", "错误码 / 异常") else "P-4")
                drafted[:] = [d for d in drafted if not (d[0] == pid and (pid in CONV_ROW or d[1].startswith(k)))]
                drafted.append((pid, ans if pid in CONV_ROW else f"{k}: {ans}", f"技术约定 {crel}"))
                if pid in CONV_ROW:
                    unknown[:] = [u for u in unknown if not u.startswith(pid)]
        elif not decision_matches(ctx, k, cur):
            ctx.conflicts.add(k)
            ctx.notes.append(f"[选型差异] {k}：技术约定「{ans}」，当前画像「{_short(seen_cur, 80)}」。核实后用 confirm --set 回填")
    want = conventions_arch(ctx) if cp else None
    current = ctx.state.get("arch", "")
    if ctx.arch_specified and current:
        ctx.state.setdefault("decisions", {})["架构形态"] = {
            "source": "指定架构", "value": fingerprint(current), "convention": conv["required"].get("架构形态")}
    if want and arch_pack(want) != ctx.state.get("pack", arch_pack(current)) and not (
            ctx.arch_specified or decision_matches(ctx, "架构形态", current)):
        ctx.conflicts.add("架构形态")
        ctx.notes.append(f"[选型差异] 架构形态：技术约定「{ARCH_NAMES[want]}」，已安装「{ARCH_NAMES[ctx.state['arch']]}」。核实后用 confirm --set 回填")
    p2 = decision_value(ctx, "P-2", text)
    if (ctx.state.get("pack") == "microservices" and "进程内" in p2 and not re.search(r"(?:微)?服务间\s*[:：]", p2)
            and not decision_matches(ctx, "P-2", p2)):
        ctx.conflicts.add("P-2")
        ctx.notes.append("[选型差异] P-2：请核对微服务之间的调用方式，区分服务内的进程内调用")
    # 规范：写了文档路径的接管到那份文档；逐条填了答案的接管到技术约定本身，并把答案填进对照表
    pairs, fill = [], {}
    for sid, v in conv["slots"].items():
        if v["doc"]:
            pairs.append(f"{sid}={v['doc']}")
        elif v["answers"] and cp:
            pairs.append(f"{sid}={cp}")
            fill[sid] = {q: (a, f"技术约定 §二") for q, a in v["answers"].items()}
    # 最后一项撤回后，解析结果不再包含该槽位。
    for sid, prev in ctx.state.get("standards", {}).items():
        if cp and prev.get("source") == crel and sid not in conv["slots"]:
            pairs.append(f"{sid}={cp}")
            fill[sid] = {}
    if pairs:
        adopt(ctx, pairs, fill=fill, quiet=True)
    # 已有选型项：第三部分固定行直接对应；自由行按 MIDDLEWARE 认出来的也写进对应 E 项，不再进 §3.10
    items = dict(conv.get("items", {}))
    free = []
    for comp, use, wrap, rule in conv["middleware"]:
        item = middleware_item(comp)
        if item and get_row(text, f"| **{item}** |") is not None:
            desc = comp + "".join(f"；{x}" for x in (use, wrap, rule) if x)
            items[item] = f"{items[item]}；{desc}" if item in items and comp.lower() not in items[item].lower() else items.get(item, desc)
        else:
            free.append([comp, use, wrap, rule])
    for k, ans in items.items():
        text, ok = set_row(text, f"| **{k}** |", f"{PEND_CELL}{ans}（依据：技术约定 {crel}）")
        if ok:
            drafted.append((k, ans, f"技术约定 {crel}"))
    # 中间件：技术约定写的 + 依赖扫出来的模板未覆盖项，登记进 §3.10（已登记的不重复）
    rows = [l for l in table_rows(text, MW_HEADER) if "{" not in l]
    have = {_cells(l)[0].strip("`") for l in rows}
    add = []
    for comp, use, wrap, rule in free:
        if comp and comp not in have:
            add.append(f"| {cell(comp)} | {cell(use) or '`' + TBD + '`'} | {cell(wrap) or '`' + TBD + '`'} | {cell(rule) or '`' + TBD + '`'} | 技术约定 |")
            have.add(comp)
    covered = []
    for name, item, deps in detect_middleware(ctx.project):
        if item:
            covered.append(f"{name}（对应选型项 {item}）")
        elif not any(name.split("（")[0].lower() in h.lower() or h.lower() in name.lower() for h in have if h):
            add.append(f"| {name} | `{TBD}` | `{TBD}` | `{TBD}` | 依赖扫描：{'、'.join(deps[:3])} |")
            have.add(name)
    if add:
        lines = text.split("\n")
        for i, l in enumerate(lines):
            if l.startswith(MW_HEADER):
                j = i + 2
                while j < len(lines) and lines[j].startswith("|"):
                    j += 1
                keep = [x for x in lines[i + 2:j] if "{" not in x]
                lines[i + 2:j] = keep + add
                text = "\n".join(lines)
                break
    text = fill_from_known(ctx, text, conv, drafted)
    ctx.mw = {"added": [_cells(a)[0] for a in add], "covered": covered,
              "open": [_cells(l)[0] for l in table_rows(text, MW_HEADER) if TBD in l and "{" not in l]}
    wr(path, text)


def draft(ctx: Ctx, name: str, preset: str | None) -> dict:
    report = {}
    if "backend" in ctx.lines:
        report["backend"] = apply_backend(ctx, name, preset)
        apply_conventions(ctx, report["backend"])
        apply_standards(ctx)
    if "frontend" in ctx.lines:
        report["frontend"] = apply_frontend(ctx, name)
    return report


# ───────────────────────── 3. 确认与自检 ─────────────────────────
EVID_RE = re.compile(r"（(?:依据|预设)：[^（）|]*(?:（[^（）|]*）[^（）|]*)*）(?=\s*$)")
ASKS = {  # 键 → (问用户的话, 可选项)；键同时是 confirm --set 的键
    "架构形态": ("系统打算做成单体还是微服务", "单体（按业务模块划分，部署制品见画像 §二）/ 微服务（服务独立演进）"),
    "P-1": ("代码仓怎么组织、怎么发版", "单仓多模块 / 一服务一仓 / 按业务域分仓；发布模式 unified / per-service / milestone-only"),
    "P-2": ("模块或服务之间怎么调用", "进程内调用 / OpenFeign / Dubbo / gRPC / RestClient（写成一句话，含跨系统调用方式）"),
    "P-2跨系统": ("调用外部系统用什么协议", "纯 HTTPS（RestClient）/ OpenFeign / Dubbo / gRPC / 无外部调用"),
    "P-3": ("数据访问怎么做", "须同时写明三项：ORM（MyBatis-Plus / MyBatis+XML / JPA / jOOQ）；主键（自增 / 雪花 / UUID）；删除（软删 / 状态作废）"),
    "统一响应": ("项目里统一返回体是哪个类", "全限定类名（如 com.x.common.Result）；不用包装体就写 N/A"),
    "错误码 / 异常": ("业务异常与错误码是哪几个类", "全限定类名，如 `BizException` / `ErrorCode`；没有就写 N/A"),
    "对外响应形态": ("对外接口返回什么格式", "统一包装体（按业务码判成功）/ 裸 DTO + HTTP 状态码"),
    "内部调用响应形态": ("内部之间或跨系统调用的返回格式", "同一包装体由调用层解包 / 裸 DTO + 状态码 / RPC 异常"),
    "下游错误码策略": ("下游报错时，错误码怎么处理", "透传下游业务码 / 保留已登记语义、其余映射为本系统错误"),
}
ASK_ROWS = {"P-1": "| **P-1** |", "P-2": "| **P-2** |", "P-3": "| **P-3** |"}
CHOICES = ("P-1", "P-2", "P-3", "对外响应形态", "内部调用响应形态", "下游错误码策略")
P3_FORMAT = "P-3 须同时写明 ORM: …；主键: …；删除: …"


def valid_p3(value: str) -> bool:
    return all(k in value for k in ("ORM", "主键", "删除"))


def open_asks(ctx: Ctx, text: str) -> list[str]:
    """按 --set 键返回需要补齐的选型。"""
    keys = ["架构形态"] if ctx.state.get("arch_open") else []
    for k in ("P-1", "P-2", "P-3"):
        v = get_row(text, ASK_ROWS[k])
        if v is not None and (TBD in v or (k == "P-3" and not valid_p3(v))):
            keys.append("P-2跨系统" if k == "P-2" and re.search(r"跨系统:\s*" + re.escape(TBD), v) else k)
    for label in ("对外响应形态", "内部调用响应形态", "下游错误码策略"):
        if TBD in (get_row(text, f"| {label} |") or ""):
            keys.append(label)
    if ctx.state.get("form") == "existing":
        for label in ("统一响应", "错误码 / 异常"):
            value = get_row(text, f"| {label} |") or ""
            if not value or "{" in value or TBD in value:
                keys.append(label)
    return keys


def force_row(text: str, prefix: str, value: str, transform=None) -> tuple[str, bool]:
    lines = text.split("\n")
    for i, l in enumerate(lines):
        if l.startswith(prefix):
            head, cur = last_cell(l)
            lines[i] = f"{head}| {cell(transform(cur) if transform else value)} |"
            return "\n".join(lines), True
    return text, False


HOLD_STOP, HOLD_GO = "[HOLD] stop", "[HOLD] go"


def switch_arch(ctx: Ctx, want: str) -> str:
    """用户说的架构形态与已安装的内容不是同一套：回模板仓重装对应结构的内容。返回错误信息（空 = 成功）。"""
    tpl = pathlib.Path(ctx.state.get("template", "")) / "scripts" / "onboard.py"
    if not ctx.state.get("template") or not tpl.is_file():
        return (f"架构形态要换成「{ARCH_NAMES[want]}」，但找不到当初的模板仓（{ctx.state.get('template') or '未记录'}）。"
                f"请在模板仓里运行：python3 scripts/onboard.py --target {ctx.project} --arch {want}，再回来 confirm")
    r = subprocess.run([sys.executable, str(tpl), "--target", str(ctx.project), "--arch", want, "--agent", "none", "--hold"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return f"换架构形态失败：{(r.stderr or r.stdout).strip()[-300:]}"
    ctx.reload()
    out = r.stdout.rstrip()
    ctx.switched = True
    print(out.replace(HOLD_STOP, "").replace(HOLD_GO, "").rstrip())
    print(f"\n[形态] 已按「{ARCH_NAMES[want]}」重装随结构变化的内容，画像也按新结构重新起草了（上面是新的摘要）")
    return ""


def apply_sets(ctx: Ctx, sets: list[str]) -> list[str]:
    """把已解决的答案写进画像。返回错误信息列表。"""
    errs = []
    path = ctx.landscape("backend")
    for kv in sets:
        k, _, v = kv.partition("=")
        if k.strip() not in ASKS or not _answer(v) or TBD in v or PENDING in v:
            return [f"--set 「{kv}」需要已知的键和明确的值（写法：键=值）"]
        if k.strip() == "P-3" and not valid_p3(v):
            return [P3_FORMAT]
    for kv in sets:                      # 架构形态先处理：换了结构，画像会整份重起草
        k, _, v = kv.partition("=")
        if k.strip() != "架构形态":
            continue
        want = ARCH_ALIASES.get(v.strip())
        if not want:
            return [f"架构形态只能是：{' / '.join(ARCH_ALIASES)}，收到「{v.strip()}」"]
        if arch_pack(want) != ctx.state.get("pack", arch_pack(ctx.state.get("arch", "microservices"))):
            err = switch_arch(ctx, want)
            if err:
                return [err]
        if arch_pack(ctx.state.get("arch", "")) != arch_pack(want) or ctx.state.get("arch") not in ARCH_NAMES:
            ctx.state["arch"] = want          # 同一套内容里（模块化单体 / 单体）保留探测出的细分
        ctx.state["arch_forced"] = ctx.state["arch"]
        ctx.state["arch_src"] = "指定"
        ctx.state["arch_open"] = False
    text = rd(path)
    for kv in sets:
        k, _, v = kv.partition("=")
        k, v = k.strip(), v.strip()
        if k == "架构形态":
            continue
        if k == "P-2跨系统":
            def tr(cur, v=v):
                cur = EVID_RE.sub("", cur.replace(PEND_CELL, ""))
                new, n = re.subn(r"(跨系统:\s*).*$", lambda m: m.group(1) + v, cur, count=1)
                return new if n else f"{cur}；跨系统: {v}"
            text, ok = force_row(text, ASK_ROWS["P-2"], v, tr)
        elif k in ASK_ROWS:
            text, ok = force_row(text, ASK_ROWS[k], v)
        elif k in ("对外响应形态", "内部调用响应形态", "下游错误码策略", "统一响应", "错误码 / 异常"):
            text, ok = force_row(text, f"| {k} |", v)
        else:
            errs.append(f"--set 的键「{k}」不认识；可用：" + "、".join(ASKS))
            continue
        if not ok:
            errs.append(f"画像里找不到「{k}」这一行")
    if not errs:
        wr(path, text)
    return errs


def decision_value(ctx: Ctx, key: str, text: str) -> str:
    if key == "架构形态":
        return ctx.state.get("arch", "")
    if key == "基座":
        return ctx.state.get("base_coord_guess") or ctx.state.get("base_coord", "")
    return get_row(text, ASK_ROWS.get(key, f"| {key} |")) or ""


def fingerprint(value: str) -> str:
    value = EVID_RE.sub("", value.replace(PEND_CELL, "")).strip()
    return sha(value.encode())


def decision_matches(ctx: Ctx, key: str, value: str) -> bool:
    saved = ctx.state.get("decisions", {}).get(key, {})
    return (saved.get("value") == fingerprint(value)
            and saved.get("convention") == ctx.conv.get("required", {}).get(key))


def migrate_choices(ctx: Ctx, old: str, new: str) -> str:
    """换架构时迁移已解决的答案，受部署边界影响的原值保留供核对。"""
    for key, saved in list(ctx.state.get("decisions", {}).items()):
        if key not in (*CHOICES, "统一响应", "错误码 / 异常"):
            continue
        value = decision_value(ctx, key, old)
        if not value or fingerprint(value) != saved.get("value"):
            continue
        new, ok = force_row(new, ASK_ROWS.get(key, f"| {key} |"), value)
        if ok and key in ("P-1", "P-2", "内部调用响应形态"):
            ctx.state["decisions"].pop(key)
            ctx.conflicts.add(key)
            ctx.notes.append(f"[选型差异] {key}：已保留原值「{value}」，请按新架构核对")
    return new


def pending_choices(ctx: Ctx, text: str) -> dict[str, str]:
    pending = dict(ctx.state.get("pending", {}))
    if "pending" not in ctx.state:   # 兼容旧版未确认的草稿
        for key in CHOICES:
            value = decision_value(ctx, key, text)
            if PENDING in value:
                pending[key] = fingerprint(value)
        if ctx.state.get("base_coord_guess"):
            pending["基座"] = fingerprint(decision_value(ctx, "基座", text))
    for key in open_asks(ctx, text):
        k = "P-2" if key == "P-2跨系统" else key
        if pending.get(k) != "conflict":
            pending[k] = "open"
    return pending


def confirm(ctx: Ctx, sets: list[str] | None = None, accepts: list[str] | None = None,
            sources: list[str] | None = None) -> int:
    """只处理明确解决的键。保存答案后校验，失败可直接重试。"""
    sets = sets or []
    if "backend" in ctx.lines:
        issue = conventions_issue(ctx)
        if issue:
            ctx.state.pop("confirmed", None)
            ctx.save()
            print("[未确认] " + issue)
            return 2
        path = ctx.landscape("backend")
        before = rd(path)
        try:
            pack = ctx.state.get("pack", arch_pack(ctx.state.get("arch", "microservices")))
            service_table(before, pack)
        except ValueError as exc:
            ctx.state.pop("confirmed", None)
            ctx.save()
            print(f"[未确认] {exc}")
            return 2
        pending = pending_choices(ctx, before)
        keys = {kv.partition("=")[0].strip() for kv in sets}
        if len(keys) != len(sets):
            print("[ERROR] --set 同一个键只能给出一个值")
            return 2
        if "P-2跨系统" in keys:
            if pending.get("P-2") == "conflict" or "P-2" in keys:
                print("[未确认] P-2 存在冲突或重复赋值，请用 --set 给出完整的 P-2。")
                return 2
            keys.remove("P-2跨系统")
            keys.add("P-2")
        take = {k.strip() for arg in (accepts or []) for k in arg.split(",")}
        evidence = {}
        for item in sources or []:
            k, _, ref = item.partition("=")
            k, ref = k.strip(), ref.strip()
            if k == "P-2跨系统":
                k = "P-2"
            if k not in keys | take or not ref or pathlib.PureWindowsPath(ref).is_absolute() or ref.startswith("/"):
                print(f"[ERROR] --source 需对应本次答案，使用相对文档名和章节：{k}")
                return 2
            evidence[k] = ref
        for k in sorted(take):
            if k in keys or k not in pending or pending[k] != fingerprint(decision_value(ctx, k, before)):
                print(f"[未确认] {k} 缺少可采纳的候选、已变化或与 --set 重复。核对后按键给出明确值。")
                return 2
        errs = apply_sets(ctx, sets) if sets else []
        if errs:
            print("[ERROR] " + "\n[ERROR] ".join(errs))
            return 2
        if ctx.switched:
            pending = pending_choices(ctx, rd(path))
            take = {k for k in take if pending.get(k) == fingerprint(decision_value(ctx, k, before))}
        if "架构形态" in take:
            ctx.state["arch_forced"] = ctx.state["arch"]
            ctx.state["arch_src"] = "指定"
            ctx.state["arch_open"] = False
        if "基座" in take:
            ctx.state["base_coord"] = ctx.state.pop("base_coord_guess")
        text = rd(path)
        cp = conventions_path(ctx)
        conv = parse_conventions(cp)["required"] if cp else {}
        for k in sorted(keys | take):
            value = decision_value(ctx, k, text)
            if not value or TBD in value:
                continue
            pending.pop(k, None)
            ctx.state.setdefault("decisions", {})[k] = {
                "source": evidence.get(k, "用户答复"), "value": fingerprint(value), "convention": conv.get(k)}
        # 只在最终选择确定后固化派生数据。
        if "对外响应形态" in keys | take:
            cur = get_row(text, "| 成功判据 |") or ""
            old = success_clause(decision_value(ctx, "对外响应形态", before))
            final = success_clause(decision_value(ctx, "对外响应形态", text))
            if unconfirmed(cur) or (old and cur == old):
                text, _ = force_row(text, "| 成功判据 |", final or TBD)
        resolved = tuple(ASK_ROWS.get(k, f"| {k} |") for k in keys | take)
        lines = []
        for line in text.split("\n"):
            if line.startswith("|") and PENDING in line and (not pending or line.startswith(resolved)):
                line = line.replace(PEND_CELL, "").replace(PENDING, "")
                if "（依据：" in line or "（预设：" in line:
                    line = EVID_RE.sub("", line.rstrip().removesuffix("|").rstrip()) + " |"
            lines.append(line)
        updated = "\n".join(lines)
        if updated != text:
            try:
                service_table(updated, ctx.state.get("pack", pack))
            except ValueError as exc:
                print(f"[未确认] {exc}")
                return 2
        wr(path, updated)
        ctx.state["pending"] = pending
        ctx.state.pop("confirmed", None)
        ctx.save()
        if pending:
            print("[未确认] 尚未解决：" + "、".join(pending))
            if ctx.switched:
                print("架构已切换，只核对变动后仍缺依据的选型。")
            show_choices(pending)
            return 2
    if "frontend" in ctx.lines and ctx.state.get("frontend_pending"):
        print("[未确认] " + ctx.state["frontend_pending"])
        return 2
    rc = check(ctx)
    if not rc:
        ctx.state["confirmed"] = datetime.date.today().isoformat()
        ctx.save()
    elif "frontend" in ctx.lines and ctx.state.pop("confirmed", None):
        ctx.save()
    return rc


def validation_shell() -> str | None:
    """Windows 优先使用与 Git 同位置的 Bash。WSL 启动器只接收相对脚本名。"""
    git = shutil.which("git") if os.name == "nt" else None
    if git:
        shell = pathlib.Path(git).resolve().parent.parent / "bin" / "bash.exe"
        if shell.is_file():
            return str(shell)
    return shutil.which("bash")


def check_choices(ctx: Ctx, text: str, services: list[list[str]], fails: list[str], warns: list[str]) -> None:
    """核对可确定的冲突；来源文档的适用范围由接入者判断。"""
    if ctx.state.get("pending"):
        fails.append("仍有待决项：" + "、".join(ctx.state["pending"]))
    fails.extend(ctx.state.get("standard_errors", []))
    for issue in (conventions_issue(ctx), base_mismatch(ctx)):
        if issue:
            fails.append(issue)
    success = success_clause(decision_value(ctx, "对外响应形态", text))
    current = get_row(text, "| 成功判据 |") or ""
    code = r"\bcode\s*==?\s*(\d+)"
    a, b = re.search(code, success, re.I), re.search(code, current, re.I)
    if a and b and a[1] != b[1]:
        fails.append("成功判据与对外响应形态中的成功码不一致")
    for key in CHOICES:
        value = decision_value(ctx, key, text)
        if not value or value.strip("` ") in ("", "—") or re.fullmatch(r"`?\{[^{}]+\}`?", value):
            fails.append(f"最小画像缺少 {key} 的有效值")
    if ctx.state.get("base_coord"):
        left = open_profile_rows(text)
        if left:
            warns.append("依赖基座，按适用文档补齐，暂无依据的标 [TBD] 并在首次使用前核实：" + "、".join(left))
    pack = ctx.state.get("pack")
    if pack == "monolith":
        products = [r for r in services if r[0] == "制品" and "{" not in r[1]]
        p1 = decision_value(ctx, "P-1", text)
        if len(products) > 1 or re.search(r"多制品|双制品|两个制品|[2-9]\d* 个制品", p1):
            if len(products) > 1 and re.search(r"单制品|一个制品|仅一个启动", p1):
                fails.append("画像 P-1 与 §二 的制品数量不一致")
            for f in [ctx.project / "AGENTS.md", ctx.project / "AGENTS.ai-native.md",
                      ctx.ai / "backend/skills/high-level-design/SKILL.md",
                      ctx.ai / "backend/skills/feature-coding/README.md",
                      ctx.ai / "backend/standards/project-layout.md",
                      ctx.ai / "backend/standards/architecture-boundary.md"]:
                if f.is_file() and re.search(r"单体架构.{0,10}一个制品|架构形态是单体.{0,10}一个制品|唯一可独立部署|只有一个启动类|单仓多模块（一个制品）", rd(f)):
                    fails.append(f"{rel(f, ctx.project)} 仍限制单制品，与画像中的多个制品冲突")
    for sid, refs in ctx.state.get("supplements", {}).items():
        for ref in refs:
            if not (ctx.project / ref.partition("#")[0]).is_file():
                fails.append(f"{sid} 补充规范来源不存在：{ref}")
            slot = next((s for s in load_slots(ctx) if s["id"] == sid), None)
            target = ctx.ai / "backend/standards" / slot["file"] if slot else None
            if not target or not target.is_file() or f"`{ref}`" not in rd(target):
                fails.append(f"{sid} 补充规范引用缺失：{ref}")


def commit_paths(ctx: Ctx) -> list[str]:
    """验收时列出接入产物和项目内引用的规范源文件。"""
    paths = ["AI-Native/", ".ai-native/", "AGENTS.md"]
    if (ctx.project / "CLAUDE.md").is_file():
        paths.append("CLAUDE.md")
    paths.extend(AGENT_DIRS[a][1] + "/" for a in ctx.state.get("agents", []) if a in AGENT_DIRS)
    covered = tuple(p for p in paths if p.endswith("/"))
    sources = [ctx.state.get("conventions")]
    sources.extend(entry.get("source") for entry in ctx.state.get("standards", {}).values())
    sources.extend(ref.partition("#")[0] for refs in ctx.state.get("supplements", {}).values() for ref in refs)
    root = ctx.project.resolve()
    for source in sources:
        if not source:
            continue
        try:
            path = (root / source).resolve().relative_to(root).as_posix()
        except ValueError:
            continue  # 仓外补充规范不随本项目提交
        if path not in paths and not path.startswith(covered):
            paths.append(path)
    return paths


def check_glossary(ctx: Ctx, line: str, fails: list[str], warns: list[str]) -> None:
    """仅识别项目词条与示例混用，不校验英文名、出处格式和业务覆盖。"""
    path = ctx.ai / line / "glossary/domain-glossary.md"
    label = f"{line} 领域词表 {rel(path, ctx.project)}"
    if not path.is_file():
        warns.append(f"{label} 缺失，核对原文件或在有依据时补充")
        return
    text = rd(path)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"(?ms)^ *(```|~~~).*?^ *\1 *$", "", text)
    in_terms = terms = examples = False
    for row in text.splitlines():
        if "|" not in row:
            in_terms = False
            continue
        cells = row.strip().removeprefix("|").split("|")
        name = _answer(cells[0].strip(" *`"))
        if name.startswith(("（示例）", "(示例)")):
            examples = True
        elif not in_terms:
            in_terms = any(c.strip(" *`").lower() in ("术语", "定义", "term", "definition") for c in cells)
        elif name and not re.fullmatch(r":?-+:?", name):
            terms = True
    if not terms:
        warns.append(f"{label} 未识别到项目词条，有可靠依据时按 ONBOARDING.md 第 3 步补充")
    elif examples:
        fails.append(f"{label} 混有模板示例，保留项目内容并清除示例行")


def check(ctx: Ctx, validate: bool = True) -> int:
    fails, warns, oks = [], [], []
    form = ctx.state.get("form", "existing")
    svc_placeholder = False
    for line in ctx.lines:
        check_glossary(ctx, line, fails, warns)
    agents_md = ctx.project / "AGENTS.md"
    if not agents_md.is_file():
        fails.append("项目根缺 AGENTS.md（运行 onboard.py 重新生成）")
    else:
        t = rd(agents_md)
        if "AI-Native/" not in t and "AGENTS.ai-native.md" not in t:
            fails.append("项目根 AGENTS.md 没有指向 AI-Native 工作流")
        if "{项目名}" in t:
            fails.append("项目根 AGENTS.md 仍有未替换的 {项目名}")
        oks.append("项目根 AGENTS.md")
    arch = ctx.state.get("arch", "microservices")
    pack = arch_pack(arch)
    if "backend" in ctx.lines:
        wrong, wrong_name = (MICRO_ONLY_MARKS, "微服务") if pack == "monolith" else (MONO_ONLY_MARKS, "单体")
        for f in (agents_md, ctx.project / "AGENTS.ai-native.md"):
            if f.is_file() and any(k in rd(f) for k in wrong):
                fails.append(f"{f.name} 的「编码约束」是{wrong_name}版，与架构形态「{ARCH_NAMES[arch]}」矛盾，请回模板仓核对架构并重新生成入口")
        left = [rel(f, ctx.ai) for f in sorted(ctx.ai.rglob("*.md")) if ARCH_MARK.search(rd(f))]
        if left:
            fails.append(f"AI-Native/ 下有 {len(left)} 个文件还带着两套结构的原始标记（{'、'.join(left[:3])}{' 等' if len(left) > 3 else ''}）："
                         "多半是手工复制了模板。请用模板仓的 onboard.py --target 安装，它会按架构形态只留一套")
        if ctx.state.get("arch_open"):
            fails.append('架构形态未定，核对项目依据后运行 onboard.py confirm --set "架构形态=单体|微服务"')

    if "backend" in ctx.lines:
        text = rd(ctx.landscape("backend"))
        if ctx.state.get("pack", pack) != pack:
            fails.append("架构形态与已安装内容不符，请按宿主架构用 --arch 重新接入")
        try:
            _, services = service_table(text, pack)
        except ValueError as exc:
            fails.append(str(exc))
            services = []
        else:
            svc_placeholder = not services or any("{" in r[1] or TBD in r[1] for r in services)
        check_choices(ctx, text, services, fails, warns)
        pend = pending_rows(text)
        if pend:
            fails.append(f"后端画像还有 {len(pend)} 行 [待确认]（{'、'.join(row_id(l).replace(PENDING, '') for l in pend[:6])}"
                         f"{' 等' if len(pend) > 6 else ''}）：核实并更新对应行后运行 onboard.py confirm")
        for pid in ("P-1", "P-2", "P-3"):
            v = get_row(text, f"| **{pid}** |")
            if v is None:
                fails.append(f"后端画像缺 {pid} 行（§5.4 编号不可改）")
            elif TBD in v:
                fails.append(f"后端画像 §5.4 {pid} 还有 [TBD]：{cell(v)[:70]}")
        p1 = get_row(text, "| **P-1** |") or ""
        m = re.search(r"发布模式\s*[:：]\s*([^\s，。；,;（）()`]+)", p1)
        if not m:
            fails.append("后端画像 P-1 必须写明发布模式")
        elif m.group(1) not in ("unified", "per-service", "milestone-only", TBD):
            fails.append(f"后端画像 P-1 发布模式「{m.group(1)}」无效（unified / per-service / milestone-only）")
        p2 = get_row(text, "| **P-2** |") or ""
        if pack == "monolith" and TBD not in p2 and "进程内" not in p2:
            warns.append("架构形态是模块化单体，但 P-2 没写模块间「进程内」调用：两者不一致时 Agent 会按远程调用设计")
        p3 = get_row(text, "| **P-3** |") or ""
        if TBD not in p3 and not valid_p3(p3):
            fails.append("后端画像 " + P3_FORMAT)
        slots = load_slots(ctx)
        by_id = {s["id"]: s for s in slots}
        if "persistence" not in by_id or len(by_id) != 9:
            fails.append("规范槽位清单 slots.json 缺失或不完整，请恢复模板中的 9 个槽位")
        for s in slots:
            st, tbd = slot_status(ctx, s)
            if st == "missing":
                fails.append(missing_adoption(s) if s["id"] in ctx.state.get("standards", {}) else
                             f"缺规范文件 standards/{s['file']}（{s['title']}）：从模板仓重新运行接入命令补齐")
            elif st == "adopted":
                src = ctx.state.get("standards", {}).get(s["id"], {}).get("source", "")
                if not src or not (ctx.project / src).is_file():
                    fails.append(f"规范「{s['title']}」由 {src} 接管，但这份文档不见了：恢复文档，或重新 adopt")
                if tbd:
                    warns.append(f"规范「{s['title']}」有 {tbd} 项来源文档没写到（[TBD]）：不挡接入，用到时会先问")
            elif st == "base":
                if tbd:
                    warns.append(f"基座接入规范还有 {tbd} 项没填（[TBD]）：不挡接入；概设、详设用到基座能力时会先问")
                body = rd(ctx.ai / "backend/standards" / s["file"])
                label = base_label(ctx, None)
                stated = re.findall(r"(?:本项目依赖基座|父 POM / 基座) `([^`]+)`", body)
                if (ctx.state.get("base") == "none" or conventions_base(ctx) == "none"
                        or (label and any(coord_label(parse_coord(v)) != label for v in stated if parse_coord(v)))):
                    fails.append("基座接入规范与当前基座不一致，请核对适用状态、坐标和已有项目条款")
            elif st == "na" and ctx.state.get("base_coord"):
                fails.append("项目已指定基座，基座接入规范仍为不适用，请运行 draft")
        pf = ctx.ai / "backend/standards/persistence.md"
        if pf.is_file() and "persistence" in by_id and p3 and TBD not in p3:
            body = rd(pf)
            state, _ = slot_status(ctx, by_id["persistence"])
            if state == "default" and "mybatis" not in p3.lower():
                fails.append("P-3 与默认 MyBatis 规范不兼容，请用项目持久化规范接管 persistence")
            if state == "adopted":
                # 对照表按「必答项 / 本项目结论 / 出处」取值，只比较明确且互斥的选型。
                answers = adopted_answers(body)
                def families(value: str) -> set[str]:
                    return set(re.findall(r"mybatis|jpa|jooq", value.lower()))
                orm = families(answers.get("ORM 与 SQL 写在哪", ""))
                if orm and families(p3) and orm.isdisjoint(families(p3)):
                    fails.append("接管规范明确的 ORM 与 P-3 冲突")
                pk = answers.get("主键生成方式", "").strip("` ")
                if "自增" in p3 and re.fullmatch(r"(?:应用侧)?(?:雪花(?:算法)?(?:\s*ID)?|UUID)", pk, re.I):
                    fails.append("接管规范的主键生成方式与 P-3 数据库自增冲突")
            if re.search(r"置为本行|deleted\s*=\s*id\b|deleted\s+BIGINT", p3, re.I) and re.search(
                    r"\bdeleted\s*(?:=\s*1\b|TINYINT)", body, re.I):
                fails.append("持久化规范的删除标记与 P-3 的行 ID 策略冲突")
            if "自增" in p3 and re.search(r"(?m)^\| 主键(?:策略|生成方式)? \| [^|]*(?:必须|统一)(?:使用|采用)?(?:雪花|UUID)", body):
                fails.append("持久化规范的主键生成方式与 P-3 数据库自增冲突")
        if slots:
            n_adopt = sum(1 for s in slots if slot_status(ctx, s)[0] == "adopted")
            oks.append(f"技术规范 {len(slots)} 个槽位（项目规范接管 {n_adopt} 个，局部补充 {len(ctx.state.get('supplements', {}))} 个）")
        for label in ("对外响应形态", "内部调用响应形态", "下游错误码策略"):
            if TBD in (get_row(text, f"| {label} |") or ""):
                fails.append(f"后端画像 P-4 未定：§3.7 选型结论「{label}」还是 [TBD]")
        no_duty = sum(1 for r in services if TBD in r[3])
        if no_duty and not svc_placeholder:
            warns.append(f"后端画像 §二 有 {no_duty} 个服务 / 模块的「职责」还是 [TBD]（不挡接入；拆卡前补上一句话）")
        anchor_placeholder = any("{" in v or TBD in v for v in (
            get_row(text, f"| {label} |") or "{缺行}" for label in ("统一响应", "错误码 / 异常")))
        if svc_placeholder:
            (warns if form == "new" else fails).append(
                "后端画像 §二 服务 / 模块清单为空或仍有模板占位" + ("（新项目：首个概设定稿后回写）" if form == "new" else ""))
        if anchor_placeholder and not (form == "new" and ctx.state.get("base_coord")):
            (warns if form == "new" else fails).append(
                "后端画像 §3.7 公共库锚点（统一响应 / 异常）仍是模板占位"
                + (("（依赖基座：公共库就是基座，按基座文档现在就填）" if ctx.state.get("base_coord") else "（新项目：公共库建好后回写）")
                   if form == "new" else "；确实不用包装体时填 N/A"))
        if "# 系统画像：{项目名}" in text:
            fails.append("后端画像标题仍是 {项目名}")
        oks.append("后端最小画像（§二 / §3.7 / P-1~P-4）")
    if "frontend" in ctx.lines:
        text = rd(ctx.landscape("frontend"))
        issue = frontend_issue(ctx, text)
        if issue:
            fails.append(issue)
        pend = pending_rows(text)
        if pend:
            fails.append(f"前端画像还有 {len(pend)} 行 [待确认]（{'、'.join(row_id(l) for l in pend[:6])}）：核实并更新对应行后运行 onboard.py confirm")
        if "{项目名}" in text.split("\n", 1)[0]:
            fails.append("前端画像标题仍是 {项目名}")
        version = ctx.ai / "frontend/docs/handoff/VERSION"
        if not version.is_file() or rd(version).strip() in ("", "TBD"):
            warns.append("handoff 待补（VERSION = TBD）：有接口的前端卡开工前要向后端拿契约快照")
        oks.append("前端画像与 handoff 状态")

    for a in ctx.state.get("agents", []):
        base = ctx.project / AGENT_DIRS[a][1]
        for stub in base.glob("*/SKILL.md"):
            t = rd(stub)
            if STUB_BANNER in t:
                m = re.search(r"本技能正文在 `([^`]+)`", t)
                if not m or not (ctx.project / m.group(1)).is_file():
                    fails.append(f"技能指针失效：{rel(stub, ctx.project)}（运行 onboard.py distribute 重新生成）")
        oks.append(f"{a} 技能指针")

    if validate:
        for line in ctx.lines:
            script = ctx.ai / line / "scripts" / "validate-skills.sh"
            shell = validation_shell()
            if not shell:
                fails.append(f"缺少 Bash，无法执行 {line} 线校验器。准备好 Bash 后重跑 confirm。")
                continue
            try:
                r = subprocess.run([shell, script.name, "--quiet-tick"], cwd=script.parent, capture_output=True,
                                   text=True, encoding="utf-8", errors="replace")
            except OSError as exc:
                fails.append(f"{line} 线校验器未启动：{exc}")
                continue
            if r.returncode != 0:
                tail = [l for l in r.stdout.splitlines() if "[FAIL]" in l][:5] or (r.stderr or r.stdout).splitlines()[-3:]
                fails.append(f"{line} 线校验器未通过（退出码 {r.returncode}）：" + "；".join(x.strip() for x in tail))
            else:
                oks.append(f"{line} 线校验器 PASSED")

    if "backend" in ctx.lines and ctx.state.get("base") != "none":
        rec = parse_coord(ctx.state.get("base_coord", ""))
        cur, src = project_coord(ctx)
        cache = ctx.project / ".ai-native" / pathlib.Path(*CACHE_DIR) / (rec or ("", "", ""))[0] / (rec or ("", "", ""))[1]
        cached = sorted(d.name for d in cache.iterdir() if (d / PACK_MARK).is_file()) if rec and cache.is_dir() else []
        if rec and cur and src != "上次记录" and coord_label(rec) == coord_label(cur) and concrete(cur[2]):
            had = rec[2] if concrete(rec[2]) else (cached[-1] if cached and cur[2] not in cached else "")
            if had and had != cur[2]:
                warns.append(f"基座版本对不上：{'根 POM' if src == '根 POM' else '技术约定'}写的是 {cur[2]}，接入时按 {had} 读的基座"
                             "（文档包、事实表都是旧版本的）：在项目根运行 python3 AI-Native/scripts/onboard.py draft（模板也要升级时，模板仓内 upgrade --apply 会顺带做），"
                             "会按新版本重新拉基座文档包，并把事实表里旧版本的行标「待复核」")
    ready = readiness(ctx, form, svc_placeholder) if not fails else []
    fails += [f"缺技能文件：{x['skill']}（从模板仓重新运行接入命令补齐）" for x in ready if x["missing"]]

    print("== 接入自检 ==")
    for x in oks:
        print(f"  [OK]   {x}")
    for x in warns:
        print(f"  [WARN] {x}")
    for x in fails:
        print(f"  [FAIL] {x}")
    print(f"RESULT: {'FAILED' if fails else 'PASSED'}（FAIL {len(fails)} / WARN {len(warns)}）")
    if not fails:
        later = [x for x in ready if x["asks"]]
        print("\n== 接入验收（逐个技能核对，不需要先写 Epic 或 Story）==")
        for x in ready:
            print(f"  [可用] {x['plain']}（{x['skill']}）" + ("：首次用到时会先问 " + "、".join(x["asks"]) if x["asks"] else ""))
        print(f"技能自检：{len(ready)} 个技能全部可用" + (f"；其中 {len(later)} 个在第一次用到某些能力时会先停下来问你（上面已列出），现在不用处理。" if later else "。"))
        print("\n【AI】自检通过。接入或升级时按 ONBOARDING.md 第 4 步确定独立审查范围，完成必要审查后再收尾。仅查看清单无需派审。")
        print("【接入收尾时转述以下四项及 WARN，另列已知兼容性风险（如有）】")
        print(f"  1. 结果：接入自检通过，{len(ready)} 个技能可用。")
        print("  2. 提交：接入结果要提交入库（" + "、".join(commit_paths(ctx)) + "），要我现在提交吗？")
        if "backend" in ctx.lines:
            first = "用 journey-scenario-design 把 <PRD 路径> 展开成 JSD"
            print(f"  3. 下一步怎么开口：手上有需求文档，就说「{first.replace('PRD 路径', '文档路径')}」；不知道做什么，就说「看一下现在的进度和下一步」。")
        else:
            first = "用 frontend-story-splitting 按 <Epic/PRD/原型路径> 和后端 handoff 拆前端卡"
            print(f"  3. 下一步怎么开口：后端 handoff 包到位后，就说「{first}」。")
        print(f"  4. 开一个新会话再开始：技能目录只在会话启动时扫描，这个会话里调不到刚装好的技能。新会话里第一句可以说「{first}」。")
        if "backend" in ctx.lines:
            print("【AI】用户问进度时运行 python3 AI-Native/backend/scripts/epic_registry.py --status")
        else:
            print("【AI】用户问进度时看 docs/requirements/ 下各 STORY-FE 卡表头的状态和 AI-Native/frontend/docs/handoff/VERSION")
    return 1 if fails else 0


T2_PLAIN = {"P-5": "内部接口保护与鉴权方式", "P-6": "公共库或共享模块能放什么", "E-1": "注册与配置中心", "E-2": "消息队列",
            "E-3": "跨进程写一致性方案", "E-4": "消息结构约定", "E-5": "契约测试工具", "E-6": "定时任务防重", "E-7": "链路追踪"}
SKILL_READY = [  # (技能, 大白话名, 可能命中的第二档选型)
    ("journey-scenario-design", "需求梳理", ()),
    ("high-level-design", "概要设计", ("E-1", "E-2", "E-3", "E-6")),
    ("story-splitting", "拆需求卡", ()),
    ("detail-design", "详细设计", ("P-5", "P-6", "E-2", "E-3", "E-4", "E-6", "E-7")),
    ("test-spec-alignment", "测试规格", ("E-5",)),
    ("feature-coding", "编码", ("P-5", "P-6")),
    ("integration-test-design", "集成测试", ("P-5", "E-1", "E-5")),
    ("api-handoff", "给前端交接接口", ()),
    ("qa-acceptance-case-design", "验收用例", ()),
    ("test-data-design", "测试造数", ()),
    ("api-blackbox-test", "部署后黑盒测试", ()),
    ("bugfix", "修缺陷", ("E-7",)),
    ("legacy-test-migration", "存量测试迁移", ()),
]
FE_READY = [  # 技能、名称、缺少 handoff 时是否提示接口卡前置条件
    ("frontend-story-splitting", "前端拆卡", True),
    ("frontend-detail-design", "前端详设", True),
    ("frontend-feature-coding", "前端编码", False),
    ("frontend-bugfix", "前端缺陷修复", False),
]


def readiness(ctx: Ctx, form: str, no_modules: bool) -> list[dict]:
    """逐个技能核对「现在能不能用、首次使用还会问什么」。只读画像与规范文件，不依赖任何 Epic / Story。"""
    out = []
    if "backend" in ctx.lines:
        text = rd(ctx.landscape("backend"))
        pack = arch_pack(ctx.state.get("arch", "microservices"))
        slots = load_slots(ctx)
        no_anchor = "{" in (get_row(text, "| 统一响应 |") or "") and "{" in (get_row(text, "| 错误码 / 异常 |") or "")
        left_rows = [x for x in open_profile_rows(text) if (x not in ("统一响应", "错误码 / 异常") or not no_anchor) and x != "核心栈·测试"]
        no_account = "{u-admin}" in text
        p3 = (get_row(text, "| **P-3** |") or "").lower()
        bi = next((s for s in slots if s["id"] == "base-integration"), None)
        bi_text = rd(ctx.ai / "backend" / "standards" / bi["file"]) if bi and (ctx.ai / "backend" / "standards" / bi["file"]).is_file() else ""
        skeleton = bool(bi) and slot_status(ctx, bi)[0] in ("base", "adopted") and "| 已运行" not in bi_text    # 事实表里还没有一条运行验证过的
        for skill, plain, t2 in SKILL_READY:
            asks = []
            if skeleton and skill == "high-level-design":
                asks.append("首个 Epic 概设定稿前先做一次基座接入冒烟（项目依赖基座，见基座接入规范）")
            if no_modules and skill in ("story-splitting", "detail-design", "feature-coding"):
                asks.append("模块清单（首个概设定稿后会回写）")
            if no_anchor and skill in ("detail-design", "feature-coding"):
                asks.append("公共库里统一响应与异常的类名")
            if left_rows and skill in ("detail-design", "feature-coding"):
                asks.append("画像里还没登记的" + "、".join(left_rows))
            for k in t2:
                if pack == "monolith" and k == "E-1":
                    continue
                if TBD in (get_row(text, f"| **{k}** |") or ""):
                    asks.append(T2_PLAIN[k])
            for s in slots:
                if skill not in s.get("used_by", []):
                    continue
                st, tbd = slot_status(ctx, s)
                if st in ("adopted", "base") and tbd:
                    asks.append(f"{s['title']}里没写到的 {tbd} 项")
                elif s["id"] == "persistence" and st == "default" and p3 and TBD not in p3 and "mybatis" not in p3:
                    asks.append("持久化写法（默认规范是 MyBatis，与选型不同）")
            if no_account and skill in ("test-data-design", "api-blackbox-test"):
                asks.append("测试账号约定")
            out.append({"skill": skill, "plain": plain, "asks": asks,
                        "missing": not (ctx.ai / "backend" / "skills" / skill / "SKILL.md").is_file()})
    if "frontend" in ctx.lines:
        version = ctx.ai / "frontend/docs/handoff/VERSION"
        no_handoff = not version.is_file() or rd(version).strip() in ("", "TBD")
        for skill, plain, hint_handoff in FE_READY:
            out.append({"skill": skill, "plain": plain,
                        "asks": ["后端接口契约（有接口的卡开工前要先拿到）"] if no_handoff and hint_handoff else [],
                        "missing": not (ctx.ai / "frontend" / "skills" / skill / "SKILL.md").is_file()})
    return out


PLAIN = {"形态": "架构形态", "基座": "依赖的基座", "§5.1": "核心栈", "P-1": "仓库与发版", "P-2": "调用方式", "P-3": "数据访问", "P-4": "响应与错误码",
         "§3.7": "公共库", "§二": "服务/模块清单", "§3.1": "前端框架与测试", "探测": "工程事实"}


def _short(v: str, n: int = 64, strip_label: bool = False) -> str:
    v = re.sub(r"（写在 §3\.7 选型结论）", "", v).replace("`", "")
    v = v.replace("[TBD]", "待定")
    for c in sorted(KNOWN_COORDS, key=len, reverse=True):       # 基座坐标太长，用户只需要知道「来自基座」
        v = re.sub(re.escape(c) + r"(:[\w.\-${}]+)?", "基座", v)
    v = v.replace("基座 基座", "基座")
    if strip_label:
        v = re.sub(r"^[^:：；（]{1,12}[:：]\s*", "", v)
    return v if len(v) <= n else v[:n] + "…"


def src_tier(ctx: Ctx, pid: str, why: str) -> tuple[str, str]:
    """一条起草结论的来源与档位：user = 用户写的（直接写入）；fact = 读出来的事实（写入并列出）；guess = 猜的（要问）。"""
    if pid == "形态":
        s = ctx.state.get("arch_src") or ("代码" if ctx.state.get("form") == "existing" else "默认")
        return {"技术约定": ("来自你的技术约定", "user"), "指定": ("你指定的", "user"), "当前画像": ("当前画像", "fact"),
                "预设": ("来自预设", "guess"), "默认": ("暂定", "guess")}.get(s, ("从代码推断", "guess"))
    if pid == "端形态" and why == "指定":
        return "按指定范围", "user"
    if why.startswith("技术约定"):
        return "来自你的技术约定", "user"
    if "预设" in why:
        return "来自预设", "guess"
    if "等用户确认" in why:
        return "暂定", "guess"
    if "基座侧已确认" in why:
        return "基座惯例", "guess"
    if pid in ("P-1", "P-2", "P-3", "P-4"):          # 选型靠启发式判断，归「猜的」
        return ("从基座推断" if "基座" in why else "从代码推断"), "guess"
    return ("从基座读到" if "基座" in why else "从代码读到"), "fact"


def stop_reasons(ctx: Ctx, report: dict, notes: list[str]) -> dict:
    """接入后要不要停下来问用户：有猜的、有冲突、有挡接入的开放题时才停。"""
    rows = [(pid, val, why) + src_tier(ctx, pid, why) for dr, _ in report.values() for pid, val, why in dr]
    if ctx.state.get("base_coord_guess") and ctx.base_how[0] == "neighbor":
        rows.insert(0, ("基座", f"依赖 `{ctx.state['base_coord_guess']}`（不对就说「不用基座」或给出正确的基座）",
                        ctx.base_how[1], "从相邻项目推断", "guess"))
    guesses = []
    if "backend" in ctx.lines:
        text = rd(ctx.landscape("backend"))
        pending = {}
        for row in rows:
            pid, val, _, _, tier = row
            k = {"形态": "架构形态", "P-4": val.partition(":")[0]}.get(pid, pid)
            if k == "架构形态" and ctx.state.get("arch_open"):
                continue
            if tier != "guess" or k not in (*CHOICES, "基座", "架构形态"):
                continue
            current = decision_value(ctx, k, text)
            if decision_matches(ctx, k, current):
                continue
            pending[k] = fingerprint(current)
            guesses.append(row)
        for key, previous in ctx.state.get("pending", {}).items():
            if key in CHOICES and key not in ctx.conv.get("required", {}) and key not in pending:
                # 直接修改画像或删除 [待确认] 不能替代明确选择。
                if not decision_matches(ctx, key, decision_value(ctx, key, text)):
                    pending[key] = "conflict" if previous == "conflict" else "open"
        pending.update(dict.fromkeys(sorted(ctx.conflicts), "conflict"))
        ctx.state["pending"] = pending
        ctx.state["pending"] = pending_choices(ctx, text)
        if ctx.state["pending"] or ctx.standard_errors:
            ctx.state.pop("confirmed", None)
    if ctx.state.get("frontend_pending"):
        ctx.state.pop("confirmed", None)
    ctx.state["standard_errors"] = ["规范来源或对照表无效，请按 draft 提示修正后重新起草"] if ctx.standard_errors else []
    return {"rows": rows,
            "guess": guesses,
            "asks": open_asks(ctx, rd(ctx.landscape("backend"))) if "backend" in ctx.lines else [],
            "conflicts": [n for n in notes if n.startswith("[选型差异]")]}


def show_choices(pending: dict[str, str]) -> None:
    candidates = [k for k, v in pending.items() if v not in ("open", "conflict")]
    required = [k for k in pending if k not in candidates]
    if candidates:
        print("   可采纳候选：" + "、".join(candidates) + "。仅对已有依据或用户选定的键用 --accept 键1,键2，其余用 --set 覆盖。")
    if required:
        print("   需要明确值：" + "、".join(required) + "。逐项用 --set \"键=值\"。")
    if "P-3" in pending:
        print("   " + P3_FORMAT)
    if pending:
        print("   依据项目文档或宿主强制约束决定时，附 --source \"键=文档名及章节\"。不把基座自己的惯例当作项目决定。")


def screen(ctx: Ctx, st: dict, report: dict, notes: list[str]) -> bool:
    """打印接入摘要。返回是否要停下来等用户（False = 接着自动确认）。"""
    form = ctx.state.get("form")
    unknown_all = [u for _, un in report.values() for u in un]
    asks, guess, conflicts = st["asks"], st["guess"], st["conflicts"]
    pending = ctx.state.get("pending", {})
    stop = bool(pending or ctx.standard_errors or ctx.state.get("frontend_pending"))
    std = ctx.std or {}
    q = "AI-Native/scripts/onboard.py"

    def group(rows: list) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for pid, val, _, label, _ in rows:
            out.setdefault(PLAIN.get(pid) or T2_PLAIN.get(pid, pid), []).append(f"{_short(val, strip_label=pid in ('形态', 'P-1'))}（{label}）")
        return out
    print("\n" + "=" * 60)
    print("【给用户看】（AI：先核实依据，只转述结论和剩余决策，不贴编号和路径）")
    print("=" * 60)
    print(f"项目：{ctx.state.get('name')}（{'已有代码' if form == 'existing' else '新项目'}）；接入：{'、'.join('后端' if l == 'backend' else '前端' for l in ctx.lines)}")
    done = [r for r in st["rows"] if r[4] != "guess" and r[0] not in ctx.conflicts and r[1].partition(":")[0] not in ctx.conflicts]
    if done:
        print("已写入的项目事实和约定：")
        for k, vs in group(done).items():
            print(f"  • {k}：" + "；".join(vs))
    if std.get("slots"):
        took = "、".join(s["title"] for s in std["adopted"])
        print(f"  • 技术规范：{len(std['slots'])} 个槽位" + (f"，其中 {took} 由项目文档接管" if took else "")
              + (f"，另有 {len(ctx.state['supplements'])} 个槽位登记了补充规范" if ctx.state.get("supplements") else ""))
        if std.get("based"):
            print("  • 基座：项目依赖公司基座，我会读基座的文档把「哪些能力直接用、不许做什么」整理成一份接入规范")
    mw = ctx.mw or {}
    done_mw = [m for m in mw.get("added", []) if m not in mw.get("open", [])]
    if done_mw:
        print(f"  • 其他技术：{'、'.join(done_mw)} 已按你的技术约定登记")
    if mw.get("open"):
        print(f"  • 其他技术：项目还用到 {'、'.join(mw['open'])}，模板没有现成约定，第一次用到时我会先问你怎么用")
    if guess:
        print("\n待核实的候选：")
        for k, vs in group(guess).items():
            print(f"  • {k}：" + "；".join(vs))
    if conflicts:
        print(f"\n技术约定与现有依据有 {len(conflicts)} 处差异，先核对适用范围。")
    if asks:
        print(f"\n还缺 {len(asks)} 项依据：")
        for i, k in enumerate(asks, 1):
            print(f"  {i}. {ASKS[k][0]}")
    if ctx.standard_errors:
        print("规范来源需要修复：" + "；".join(ctx.standard_errors))
    if ctx.state.get("frontend_pending"):
        print("前端待核实：" + ctx.state["frontend_pending"])
    if not stop:
        print("\n没有待决事项，接下来自动自检。")
    print("\n" + "=" * 60)
    print("【给 AI】以下不要给用户看")
    print("=" * 60)
    if stop:
        print("1. 先按 ONBOARDING.md 第 2 步查项目依据、适用架构与基座契约。核对适用范围，仅将仍有分歧或缺依据的必要选择合并问一次。")
        print(f"2. 需切换架构时先处理架构。按指南补齐有依据的画像和规范，再用 python3 {q} confirm 集中记录已解决项及出处。通过后输入未变，无需重复 check。")
        show_choices(pending)
        for k in asks:
            print(f"     {k}：{ASKS[k][1]}")
        if any(r[0] == "基座" for r in guess):
            print(f"   基座是从相邻项目推断的：用户说不用基座，先运行 python3 {q} draft --base none；说是别的基座，运行 python3 {q} draft --base <基座仓路径>。"
                  "采纳推断的基座时显式加 --accept 基座。")
    else:
        print("没有待决项。按指南核对适用规范和基座信息，若补充内容有变化，运行 check 验收。")
    for n in conflicts:
        print(f"   {n}")
    if ctx.state.get("conventions"):
        ext = [s["title"] for s in std.get("adopted", []) if (ctx.conv.get("slots", {}).get(s["id"], {}) or {}).get("doc")]
        if ext:
            print(f"   {'、'.join(ext)} 接管到了技术约定里写的现成文档，对照表还是 [TBD]：现在读那几份文档把对照表填上（不需要再 confirm）。")
    if mw.get("added") or mw.get("covered"):
        print("   中间件：" + (f"已登记进画像 §3.10：{'、'.join(mw.get('added', []))}" + ("（约束为 [TBD] 的用到时问用户）" if mw.get("open") else "") + "；" if mw.get("added") else "")
              + (f"依赖里还有 {'、'.join(mw['covered'])}，用到时按画像 §5.4 对应项问。" if mw.get("covered") else ""))
    print("按需补充：" + ("；".join(u for u in unknown_all if "不挡接入" in u or "回写" in u or "号段" in u) or "无"))
    if std.get("slots") and not ctx.state.get("conventions"):
        print("技术规范（槽位说明见 AI-Native/backend/standards/README.md）：")
        for sid, files in sorted(std.get("candidates", {}).items()):
            print(f"     疑似「{sid}」的现成文档：{'、'.join(files)}。先核实适用范围，只有无法判定且影响当前决策时才询问。")
        print(f"   完整规范用 python3 {q} adopt --standard \"槽位=文档路径\"，局部条款用 --supplement。无适用规范时沿用兼容的模板条款。")
    left = open_profile_rows(rd(ctx.landscape("backend"))) if "backend" in ctx.lines else []
    if left and (std.get("based") or ctx.state.get("conventions")):
        print(f"   画像待补：{'、'.join(left)}。只填写有依据的公共库和核心栈信息，暂缺的保留 [TBD]。")
    if std.get("slots"):
        if std.get("based") and slot_status(ctx, next(x for x in std["slots"] if x["id"] == "base-integration"))[0] == "base":
            bp = (ctx.base_info or {}).get("path")
            print(f"   基座接入规范已切到「适用」（AI-Native/backend/standards/base-integration.md，{std.get('base_tbd', 0)} 项待填）。"
                  + (f"基座位置：{bp}。" if bp else "优先查找可用的基座文档。")
                  + "按 ONBOARDING.md 第 2 步填写基座事实表，保留出处，无法核实的标 [TBD]。")
    print("\n依据明细：")
    for pid, val, why, label, tier in st["rows"]:
        print(f"  - {pid}  {val}\n      来源：{label}（{ {'user': '用户写的', 'fact': '读到的事实', 'guess': '候选，先查依据'}[tier] }）；依据：{why}")
    other = [u for u in unknown_all if not ("不挡接入" in u or "回写" in u or "号段" in u)]
    if other:
        print("探测不出的原话：")
        for u in other:
            print(f"  - {u}")
    rest = [n for n in notes if n not in conflicts]
    if rest:
        print("\n" + "\n".join(rest))
    if not (ctx.project / ".git").exists():
        print("提示：目标目录还不是 git 仓库，建议用户 git init 后把接入结果作为首个提交")
    return stop


# ───────────────────────── 入口 ─────────────────────────
def workspace(root: pathlib.Path, agent: str, check_only: bool) -> int:
    """只安装父目录入口及协调技能，先核对所有目标，再写入。"""
    source = AI / "workspace/workspace-coordination"
    if not source.is_dir():
        sys.exit("[ERROR] 请从模板仓执行 workspace。")
    if (not root.is_dir() or root == root.parent or root == AI or AI in root.parents
            or (root / ".ai-native/onboard.json").exists()):
        sys.exit("[ERROR] --target 请指定已有的项目父目录，不能是磁盘根、模板或已接入项目。")
    agents = detect_agents(root) if agent == "auto" else list(dict.fromkeys(a.strip() for a in agent.split(",")))
    if not agents or any(a not in AGENT_DIRS for a in agents):
        sys.exit("[ERROR] 工作区需要 --agent " + " / ".join(AGENT_DIRS))

    def current(path: pathlib.Path) -> str:
        if path.resolve() != path or (path.exists() and (not path.is_file() or path.stat().st_nlink > 1)):
            sys.exit(f"[ERROR] 工作区目标必须是本目录内的普通文件：{path}")
        return path.read_text(encoding="utf-8") if path.exists() else ""

    changes = {}
    files = {file: (source / file).read_text(encoding="utf-8") for file in ("SKILL.md", "scripts/members.py")}
    for a in agents:
        skill = root / AGENT_DIRS[a][1] / source.name
        entries = [root / "AGENTS.md"]
        if a == "claude":
            entries.append(root / "CLAUDE.md")
        if a == "copilot":
            entries.append(root / ".github/copilot-instructions.md")
        for file, new in files.items():
            dest = skill / file
            old = current(dest)
            if dest.exists() and old != new and f"<!-- workspace:{a}:{file} {sha(old.encode())} -->" not in current(entries[0]):
                sys.exit(f"[ERROR] 同名文件非本脚本生成或已手改，保留原文：{dest}")
            if old != new:
                changes[dest] = new
        for path in entries:
            before = current(path)
            body = changes.get(path, before)
            start, end = f"<!-- workspace:{a}:begin -->", f"<!-- workspace:{a}:end -->"
            link = os.path.relpath(skill / "SKILL.md", path.parent).replace(os.sep, "/")
            lines = [start, f"在本工作区处理项目任务、查询进度或操作 Git 前，先读 [工作区协调技能（{a}）]({link})。"]
            if path == entries[0]:
                lines.extend(f"<!-- workspace:{a}:{file} {sha(text.encode())} -->" for file, text in files.items())
            block = "\n".join([*lines, end])
            if start not in body and end not in body:
                body += ("\n\n" if body else "") + block + "\n"
            elif body.count(start) == body.count(end) == 1 and body.index(start) < body.index(end):
                managed = body[body.index(start):body.index(end)].splitlines()
                if (managed[:2] != lines[:2] or len(managed) != len(lines)
                        or any(not re.fullmatch(r"<!-- workspace:[^ ]+ [0-9a-f]{64} -->", row) for row in managed[2:])):
                    sys.exit(f"[ERROR] 工作区入口块已手改，保留原文：{path}")
                body = body[:body.index(start)] + block + body[body.index(end) + len(end):]
            else:
                sys.exit(f"[ERROR] 工作区入口标记不完整或重复：{path}")
            if body != before:
                changes[path] = body
    # 所有工具更新完再替换共享摘要。中断后已更新文件匹配新模板，剩余文件匹配旧摘要。
    for path in sorted(changes, key=lambda p: p == root / "AGENTS.md"):
        if check_only:
            print(f"[FAIL] 缺失或与模板不一致：{path}")
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent, delete=False)
        try:
            with tmp:
                tmp.write(changes[path])
            if path.exists():
                shutil.copymode(path, tmp.name)
            os.replace(tmp.name, path)
        finally:
            pathlib.Path(tmp.name).unlink(missing_ok=True)
    if check_only and changes:
        return 1
    print(f"[OK] 工作区入口与协调技能（{','.join(agents)}），请在父目录新开会话。", flush=True)
    return subprocess.run([sys.executable, str(source / "scripts/members.py"), "list", "--root", str(root)]).returncode


def main(argv: list[str] | None = None) -> int:
    if sys.version_info < (3, 9):
        sys.exit(f"[ERROR] 需要 Python 3.9 或更高版本，当前是 {sys.version.split()[0]}。请换一个解释器再运行（如 python3.11 scripts/onboard.py …）。")
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(description="AI-Native 接入：安装 → 最小画像起草 → 确认 → 自检")
    ap.add_argument("command", nargs="?", default="all",
                    choices=("all", "draft", "confirm", "check", "distribute", "presets", "adopt", "template", "upgrade", "pack-base", "workspace"))
    ap.add_argument("--target", help="目标项目根（在模板仓内运行时必填）")
    ap.add_argument("--frontend-root", action="append", default=[], help="前端应用根目录，相对项目根，多应用可重复指定")
    ap.add_argument("--frontend-platform", choices=FRONTENDS, help="明确指定前端运行平台")
    ap.add_argument("--lines", help="接入哪条线：backend / frontend / backend,frontend（默认按代码探测）")
    ap.add_argument("--agent", default="auto", help="auto（默认：识别正在执行本命令的 Agent）/ cursor / claude / codex / copilot / none，可逗号分隔")
    ap.add_argument("--preset", help="新项目的选型预设（onboard.py presets 查看），默认 feign-mybatis")
    ap.add_argument("--name", help="项目名（默认取目标目录名）")
    ap.add_argument("--set", dest="sets", action="append", default=[], metavar="键=值",
                    help="confirm 时回填已核实的答案，可重复；键见 confirm 的未确认提示")
    ap.add_argument("--base", help="基座仓路径：本项目继承外部父 POM 时，从基座带出 ORM / 响应体 / 公共库（默认在相邻目录自动找，找不到按坐标拉基座文档包；none = 不用）")
    ap.add_argument("--base-artifact", help="基座文档包（classifier=ai-native 的 zip）的本机位置：zip 文件，或 Maven 仓库目录 / file:// 地址；"
                    "离线或测试用，只存 local.json（默认：相邻目录找不到基座仓时用本机 mvn 按坐标从私服拉）")
    ap.add_argument("--arch", choices=tuple(ARCH_NAMES), help="指定架构形态（默认按模块依赖与启动类探测）；决定安装微服务还是单体那一套内容，换形态要在模板仓内重跑")
    ap.add_argument("--standard", dest="standards", action="append", default=[], metavar="槽位=文档路径",
                    help="adopt 时：让项目里的规范文档接管某个规范槽位，可重复")
    ap.add_argument("--supplement", action="append", default=[], metavar="槽位=文档路径",
                    help="adopt 时引用局部规范，保留其余兼容的模板条款")
    ap.add_argument("--accept", action="append", default=[], metavar="键[,键]",
                    help="confirm 时仅采纳列出的候选值，不适用于冲突或缺失项")
    ap.add_argument("--source", action="append", default=[], metavar="键=出处",
                    help="有明确适用依据时随 --set 或 --accept 标注出处，使用相对文档名和章节")
    ap.add_argument("--reset-standard", dest="reset_standards", action="append", default=[], metavar="槽位",
                    help="在模板仓内重跑时：把某个规范槽位恢复成模板默认内容，可重复")
    ap.add_argument("--conventions", help="用户按《项目技术约定模板》写的技术约定文档：写到的选型、规范、中间件直接用，不再追问")
    ap.add_argument("--out", help="template 时：写到这个文件（默认打印）；pack-base 时：文档包 zip 的位置（默认 target/<artifactId>-<版本>-ai-native.zip）")
    ap.add_argument("--check", action="store_true", help="只检查 template 填写模板或 workspace 工作区入口与技能")
    ap.add_argument("--apply", action="store_true", help="upgrade 时：真正写入（默认只预演）")
    ap.add_argument("--quiet", action="store_true", help="不输出摘要（脚本内部调用用）")
    ap.add_argument("--hold", action="store_true", help=argparse.SUPPRESS)   # 换架构形态时的子进程：只起草，不自动确认
    ap.add_argument("--form", choices=("existing", "new"), help="强制指定项目形态（默认探测：有构建文件/源码 = existing）")
    args = ap.parse_args(argv)
    if args.command == "workspace":
        if not args.target:
            ap.error("workspace 需要 --target <父目录>")
        try:
            return workspace(pathlib.Path(args.target).expanduser().resolve(), args.agent, args.check)
        except (OSError, UnicodeError, RuntimeError) as exc:
            sys.exit(f"[ERROR] 工作区接入失败：{exc}")
    if args.command == "presets":
        for p in list_presets(Ctx(AI.parent, AI)):
            print(f"{p['name']}（{ARCH_NAMES.get(p.get('arch', 'microservices'), '微服务')}）\n  {p['title']}\n  适用：{p['fit']}\n  P-2 {p['P-2']}\n  P-3 {p['P-3']}\n  P-4 " + "；".join(f"{k}: {v}" for k, v in p["3.7"].items()) + "\n")
        return 0
    if args.command == "template":
        body, f = conventions_template(), AI / CONV_FILE
        if args.check:
            readme = rd(AI / "backend" / "standards" / "README.md")
            bad = [x["id"] for x in template_slots()
                   if not re.search(r"^\| \[" + re.escape(x["file"]) + r"\]\([^)]*\) \| [^|]* \| " + re.escape(x.get("default", "")) + r" \|", readme, re.M)]
            if bad:
                print(f"[FAIL] backend/standards/README.md 槽位表「不填时的默认内容」一列与 slots.json 的 default 不一致：{'、'.join(bad)}")
                return 1
            if not f.is_file() or rd(f) != body:
                print(f"[FAIL] {CONV_FILE} 与 slots.json / ASKS 不一致：运行 python3 scripts/onboard.py template --out {CONV_FILE} 重新生成")
                return 1
            print(f"[OK] {CONV_FILE} 与生成结果一致")
            return 0
        if args.out:
            wr(pathlib.Path(args.out), body)
            print(f"[生成] {args.out}")
        else:
            print(body)
        return 0
    if args.command == "pack-base":
        root = pathlib.Path(args.target).expanduser() if args.target else (None if TEMPLATE_MODE else AI.parent)
        if root is None:
            sys.exit("[ERROR] 当前在模板仓内运行：请加 --target <基座仓根>。")
        return pack_base(root, pathlib.Path(args.out).expanduser().resolve() if args.out else None)
    ctx = resolve_ctx(args)
    if args.frontend_root or args.frontend_platform:
        if (args.command not in ("all", "draft") or (args.lines and "frontend" not in args.lines)
                or (args.command == "draft" and "frontend" not in ctx.lines)):
            ap.error("前端范围参数用于前端接入或 draft")
        try:
            ctx.fe_roots = frontend_roots(ctx.project, args.frontend_root)
        except ValueError as exc:
            ap.error(str(exc))
        ctx.fe_platform = FRONTENDS.get(args.frontend_platform)
    if args.command in ("all", "draft") and ctx.state.get("standards"):
        reset = args.reset_standards if args.command == "all" else []
        for slot in template_slots():
            if slot["id"] in ctx.state["standards"] and slot["id"] not in reset and slot_status(ctx, slot)[0] == "missing":
                sys.exit("[ERROR] " + missing_adoption(slot))
    ctx.arch_specified = bool(args.arch)
    if args.base_artifact:
        b = args.base_artifact
        ctx.state["base_artifact"] = b if b.startswith("file:") else str(pathlib.Path(b).expanduser().resolve())
    if args.conventions:
        take_conventions(ctx, args.conventions)
    name = args.name or ctx.state.get("name") or ctx.project.name
    if args.command != "all" and not ctx.ai.is_dir():
        sys.exit(f"[ERROR] {ctx.ai} 不存在：先运行 onboard.py --target <项目根> 完成安装。")
    if args.command == "confirm":
        return confirm(ctx, args.sets, args.accept, args.source)
    if args.command == "check":
        return check(ctx)
    if args.command == "adopt":
        return adopt(ctx, args.standards, supplements=args.supplement)
    if args.command == "upgrade":
        return upgrade(ctx, args.apply)
    if args.command == "distribute":
        print("\n".join(distribute(ctx, args.agent)))
        ctx.save()
        return 0

    if args.command == "all":
        form, why = detect_form(ctx.project) if ctx.project.is_dir() else ("new", [])
        lines = [l.strip() for l in args.lines.split(",")] if args.lines else []
        if not lines:
            if ctx.fe_roots or ctx.fe_platform:
                lines = ["frontend"]
            elif ctx.lines:
                lines = ctx.lines
            else:
                apps = frontend_apps(ctx)
                lines = detect_lines(ctx.project, form, apps)
                if not lines:
                    sys.exit("[待确认] 未找到明确的应用入口，请核对目标范围后用 --lines 指明工作流线")
        if "frontend" in lines and frontend_apps(ctx):
            form = "existing"
            if not why:
                why = [f"{d} · {facts['端形态'][1]}" for d, facts in ctx.frontends.items()][:5]
        form = args.form or ctx.state.get("form") or form
        bad = [l for l in lines if l not in LINES]
        if bad:
            sys.exit(f"[ERROR] --lines 只能是 backend / frontend，收到：{bad}")
        ctx.state.update({"form": form, "lines_wanted": lines})
        if args.base:
            set_base(ctx, args.base)
        if args.arch:
            ctx.state["arch_forced"] = args.arch
        arch, arch_src = decide_arch(ctx, form, args.preset)
        if "backend" in lines:
            if form == "new" and args.preset:
                load_preset(ctx, args.preset, arch_pack(arch))
            ctx.state["arch_open"] = arch_src == "默认"
            ctx.state["arch_src"] = arch_src
            ctx.state["arch"] = arch
        print(f"[探测] 项目形态：{'存量' if form == 'existing' else '新项目'}" + (f"（{'、'.join(why)}）" if why else "（空目录或无构建文件）")
              + f"；接入线：{'、'.join(lines)}" + (f"；架构形态：{ARCH_NAMES[arch]}（来源：{arch_src}）" if "backend" in lines else ""))
        install(ctx, lines, form, arch_pack(arch), tuple(args.reset_standards))
        ctx.state.update({"name": name, "installed": ctx.state.get("installed") or datetime.date.today().isoformat()})
    else:  # draft
        if args.form:
            ctx.state["form"] = args.form
        if args.arch and arch_pack(args.arch) != ctx.state.get("pack", arch_pack(ctx.state.get("arch", "microservices"))):
            sys.exit(f"[ERROR] 换成「{ARCH_NAMES[args.arch]}」要换一整套内容，draft 做不了：请在模板仓内运行 "
                     f"python3 scripts/onboard.py --target {ctx.project} --arch {args.arch}")
    if args.base and args.command == "draft":
        set_base(ctx, args.base)
    if args.arch:
        ctx.state.update({"arch_forced": args.arch, "arch": args.arch, "arch_src": "指定", "arch_open": False})
    notes = []
    report = draft(ctx, name, args.preset)          # 先起草：架构形态决定 AGENTS.md 用哪套编码约束
    notes += ctx.notes
    if args.command == "all":
        notes.append("[入口] " + write_agents(ctx, name))
        notes += distribute(ctx, args.agent)
    ctx.state["lines"] = ctx.lines
    st = stop_reasons(ctx, report, notes)
    ctx.save()
    if args.quiet:
        return 0
    stop = screen(ctx, st, report, notes)
    if args.hold:
        print(HOLD_STOP if stop else HOLD_GO)
        return 0
    if stop:
        return 0
    print("\n【自动确认】无待决项，开始自检")
    return confirm(ctx)


if __name__ == "__main__":
    raise SystemExit(main())
