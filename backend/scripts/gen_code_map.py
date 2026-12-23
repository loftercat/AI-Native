#!/usr/bin/env python3
"""轻量代码地图（code-map）自动扫描、按需切片与校验脚本（AI-Native 通用微服务模板版）。

目标：
  1 秒内静态扫描仓库源码、ORM/XML、DDL 迁移、测试文件与核心契约文档，输出面向 AI 主会话与
  子代理的精简坐标索引。主会话派发执行子代理前运行本脚本（推荐即时 `--stdout` 按服务切片，
  或按需 `--write` 落盘为本地派生索引 `docs/code-map.md`），直接在简报中附带精确目标路径、
  关联表/DDL/枚举/跨模块接口签名与 1 套标准样板，避免子代理全仓按文件名漫游搜索。

设计原则（跨项目、多服务微服务原生通用）：
  - 纯 Python 3 标准库，零第三方依赖，跨 Windows / macOS / Linux 运行；
  - 零硬编码：不绑定具体项目名、包名或业务类，自动兼容单模块仓、多服务混仓（含聚合目录
    `{service}/{domain}-api` + `{domain}-impl`、BFF、Gateway）及一服务一仓；
  - 多栈兼容：兼容 Spring MVC / OpenFeign / HTTP Interface / Dubbo，兼容 MyBatis-Plus / JPA
    注解与纯 MyBatis + XML（无 `@TableName` 时基于 DDL + Mapper XML 自动兜底建表索引）；
  - 多服务独立演进：Flyway 下一个建议版本号按服务独立计算；支持 `--service` / `--module` /
    `--summary` 控制大仓上下文篇幅；支持 `--no-line-numbers` 消除入 Git 时的纯行号漂移冲突；
  - 确定性输出：不含时间戳、统一 LF 换行与稳定排序，支持 `--check` 精准检测是否过期。

用法：
    # 推荐（主会话派单前即时直查，零过期、零 Git 冲突）：
    python AI-Native/backend/scripts/gen_code_map.py --stdout
    python AI-Native/backend/scripts/gen_code_map.py --stdout --service order,bff-app
    python AI-Native/backend/scripts/gen_code_map.py --stdout --summary

    # 可选（落盘为本地派生索引 docs/code-map.md；建议 .gitignore，若入 Git 推荐加 --no-line-numbers）：
    python AI-Native/backend/scripts/gen_code_map.py --write [--no-line-numbers]
    python AI-Native/backend/scripts/gen_code_map.py --check [--no-line-numbers]
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import dataclass, field

# 遍历仓库时忽略的目录名
IGNORE_DIRS = {
    ".git",
    ".idea",
    ".vscode",
    ".mvn",
    "target",
    "build",
    "out",
    "dist",
    "node_modules",
    "__pycache__",
    "AI-Native",
}

# 常见的非业务模块层级目录名（用于在包路径中定位真实业务模块段）
LAYER_SEGMENTS = {
    "controller",
    "controllers",
    "web",
    "rest",
    "api",
    "interfaces",
    "interface",
    "adapter",
    "adapters",
    "provider",
    "providers",
    "rpc",
    "feign",
    "service",
    "services",
    "application",
    "app",
    "domain",
    "model",
    "models",
    "infrastructure",
    "infra",
    "dal",
    "dao",
    "repository",
    "repositories",
    "persistence",
    "mapper",
    "mappers",
    "dataobject",
    "entity",
    "entities",
    "po",
    "query",
    "queries",
    "vo",
    "dto",
    "req",
    "resp",
    "cmd",
    "param",
    "params",
    "impl",
    "admin",
    "platform",
    "client",
    "clients",
    "portal",
    "internal",
    "open",
    "validation",
    "validator",
    "validators",
    "enums",
    "enum",
    "constant",
    "constants",
    "exception",
    "exceptions",
    "event",
    "events",
    "convert",
    "converter",
    "assembler",
    "facade",
    "facades",
    "port",
    "ports",
    "stub",
    "stubs",
    "config",
    "configuration",
    "common",
    "shared",
    "base",
    "core",
    "util",
    "utils",
    "helper",
    "support",
    "governance",
    "security",
    "auth",
    "audit",
    "desensitize",
    "id",
}

# 横切基座/公共目录特征词
FOUNDATION_SEGMENTS = {
    "config",
    "configuration",
    "governance",
    "common",
    "shared",
    "base",
    "core",
    "security",
    "framework",
}

# HTTP 路由注解映射（Spring MVC + Spring 6 HTTP Interface）
HTTP_MAPPING_RE = re.compile(
    r"@(GetMapping|PostMapping|PutMapping|DeleteMapping|PatchMapping|RequestMapping"
    r"|GetExchange|PostExchange|PutExchange|DeleteExchange|PatchExchange|HttpExchange)\s*(?:\(([^)]*)\))?"
)
FEIGN_CLIENT_RE = re.compile(r"@FeignClient\s*\(([^)]*)\)")
PERM_ANNO_START_RE = re.compile(
    r"@(?:RequirePermission|PreAuthorize|SaCheckPermission|RequiresPermissions|Secured)\s*\("
)
PACKAGE_RE = re.compile(r"^\s*package\s+([\w.]+)\s*;", re.MULTILINE)
TYPE_DECL_RE = re.compile(
    r"\bpublic\s+(?:abstract\s+|final\s+|sealed\s+)?(class|interface|enum|record)\s+([A-Za-z_]\w*)"
)
TABLE_NAME_RE = re.compile(
    r"@(?:TableName|Table)\s*\((?:[^)]*\b(?:value|name)\s*=\s*)?\"([^\"]+)\""
)
BASE_MAPPER_GENERIC_RE = re.compile(
    r"\bextends\s+(?:BaseMapper|MPJBaseMapper|JpaRepository|CrudRepository|PagingAndSortingRepository|ListCrudRepository)\s*<\s*([A-Za-z_]\w*)"
)
CREATE_TABLE_RE = re.compile(
    r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(?:[`\"]?[\w]+[`\"]?\.)?[`\"]?([a-zA-Z0-9_]+)[`\"]?",
    re.IGNORECASE,
)
FLYWAY_VER_RE = re.compile(r"^V(\d+(?:[._]\d+)*)__(.+)\.sql$", re.IGNORECASE)
ERROR_CODE_NUM_RE = re.compile(r"\(\s*(\d{4,12})\s*,")
CONTRACT_SUFFIXES = ("Facade", "Port", "Api", "Client", "Gateway", "UsageChecker", "EventPublisher")
RPC_MARKERS = ("@FeignClient", "@HttpExchange", "@DubboService", "@DubboReference")


@dataclass
class RouteEntry:
    """单个 HTTP 接口路由元数据（Controller / FeignClient / HttpExchange）。"""

    service: str
    http_method: str
    full_path: str
    controller_rel: str
    line_no: int
    method_name: str
    permission: str = ""
    route_kind: str = "controller"  # controller / internal / feign


@dataclass
class TableEntry:
    """单张数据库表及其 ORM/XML/DDL 关联元数据。"""

    service: str
    table_name: str
    do_name: str
    do_rel: str
    module: str
    mapper_rel: str = ""
    xml_rel: str = ""
    ddl_rel: str = ""


@dataclass
class JavaFileInfo:
    """单个 Java 源码文件的轻量解析结果。"""

    service: str
    rel_path: str
    package: str
    base_package: str
    class_name: str
    kind: str  # class / interface / enum / record
    module: str
    role: str  # controller / feign / vo / service / facade / validator / do / mapper / query / error_code / enum / config / governance / other
    is_test: bool = False
    test_kind: str = ""  # webmvc / service / it / unit
    table_name: str = ""
    mapper_do_name: str = ""
    error_code_range: str = ""
    api_summary: str = ""
    is_contract: bool = False


@dataclass
class ServiceScan:
    """单个服务/模块根目录的聚合扫描结果。"""

    name: str
    root_rel: str
    group: str = ""  # 聚合服务目录名（如 {project}-order 聚合 {domain}-api + {domain}-impl）
    module_kind: str = "service"  # api / impl / bff / gateway / common / service
    java_files: list[JavaFileInfo] = field(default_factory=list)
    test_files: list[JavaFileInfo] = field(default_factory=list)
    routes: list[RouteEntry] = field(default_factory=list)
    tables: list[TableEntry] = field(default_factory=list)
    xml_by_namespace: dict[str, str] = field(default_factory=dict)
    xml_by_stem: dict[str, str] = field(default_factory=dict)
    ddl_files: list[tuple[tuple[int, tuple[int, ...]], str, list[str]]] = field(default_factory=list)


def posix_rel(path: pathlib.Path, root: pathlib.Path) -> str:
    """将路径转换为相对仓库根的统一 POSIX 斜杠格式。"""
    return path.relative_to(root).as_posix()


def display_path(path: pathlib.Path, root: pathlib.Path) -> str:
    """优先输出相对仓库根的 POSIX 路径；若输出位于仓外则安全降级为原路径串。"""
    try:
        return posix_rel(path, root)
    except ValueError:
        return str(path)


def snake_to_pascal(name: str) -> str:
    """将 snake_case 表名转换为 PascalCase（如 booking_order -> BookingOrder）。"""
    return "".join(part.capitalize() for part in name.lower().split("_") if part)


def detect_repo_root(explicit: str | None) -> pathlib.Path:
    """自动向上探测目标项目仓库根目录，兼容嵌套在 AI-Native/backend/scripts 下的脚本布局。"""
    if explicit:
        return pathlib.Path(explicit).resolve()

    cur = pathlib.Path(__file__).resolve().parent
    for parent in [cur, *cur.parents]:
        if (parent / "AI-Native").is_dir() and (
            (parent / "pom.xml").is_file()
            or (parent / "build.gradle").is_file()
            or (parent / "build.gradle.kts").is_file()
            or (parent / "src").is_dir()
            or (parent / ".git").exists()
        ):
            return parent

    cwd = pathlib.Path.cwd().resolve()
    for parent in [cwd, *cwd.parents]:
        if (
            (parent / "pom.xml").is_file()
            or (parent / "build.gradle").is_file()
            or (parent / "build.gradle.kts").is_file()
            or (parent / ".git").exists()
        ):
            return parent
    return cwd


def _read_pom_artifact_and_packaging(pom_path: pathlib.Path) -> tuple[str | None, str | None]:
    """轻量读取 pom.xml 顶层 artifactId 与 packaging。"""
    if not pom_path.is_file():
        return None, None
    try:
        root = ET.fromstring(pom_path.read_text(encoding="utf-8", errors="replace"))
    except ET.ParseError:
        return None, None
    aid, pkg = None, None
    for child in root:
        tag = child.tag.split("}")[-1]
        if tag == "artifactId" and child.text and child.text.strip():
            aid = child.text.strip()
        elif tag == "packaging" and child.text and child.text.strip():
            pkg = child.text.strip()
    return aid, pkg


def detect_service_name(service_dir: pathlib.Path, repo_root: pathlib.Path) -> str:
    """从 pom.xml 的 artifactId 或目录名推断服务/模块标识。"""
    aid, _ = _read_pom_artifact_and_packaging(service_dir / "pom.xml")
    if aid:
        return aid
    if service_dir == repo_root:
        return repo_root.name
    return service_dir.name


def classify_module_kind(name: str, rel_path: str) -> str:
    """识别模块在微服务体系中的角色（api / impl / bff / gateway / common / service）。"""
    lower = name.lower()
    if lower.endswith("-api") or lower == "api":
        return "api"
    if lower.endswith("-impl") or lower == "impl":
        return "impl"
    if "gateway" in lower:
        return "gateway"
    if "bff" in lower:
        return "bff"
    if lower.endswith(("-common", "-shared", "-core")) or lower in ("common", "shared", "core"):
        return "common"
    if rel_path.endswith("/api"):
        return "api"
    if rel_path.endswith("/impl"):
        return "impl"
    return "service"


def discover_service_roots(repo_root: pathlib.Path) -> list[tuple[str, pathlib.Path, str, str]]:
    """自动发现单模块或多模块仓库下所有含 src/main/java 的服务/模块根路径。

    返回列表元素：(service_name, service_dir, group_name, module_kind)。
    """
    found: list[tuple[str, pathlib.Path, str, str]] = []

    def walk(directory: pathlib.Path, depth: int) -> None:
        if depth > 4:
            return
        if (directory / "src" / "main" / "java").is_dir():
            rel = "." if directory == repo_root else posix_rel(directory, repo_root)
            name = detect_service_name(directory, repo_root)
            mod_kind = classify_module_kind(name, rel)
            group = ""
            # 若父目录是带 packaging=pom 的服务聚合目录（非仓库根），记录聚合归属
            if directory != repo_root and directory.parent != repo_root:
                p_aid, p_pkg = _read_pom_artifact_and_packaging(directory.parent / "pom.xml")
                if p_pkg == "pom" or mod_kind in ("api", "impl"):
                    group = p_aid or directory.parent.name
            found.append((name, directory, group, mod_kind))
            return
        try:
            children = sorted(directory.iterdir(), key=lambda p: p.name)
        except OSError:
            return
        for child in children:
            if not child.is_dir():
                continue
            if child.name in IGNORE_DIRS or child.name.startswith("."):
                continue
            walk(child, depth + 1)

    walk(repo_root, 0)
    return sorted(found, key=lambda item: (item[1] != repo_root, item[2] or item[0], item[0]))


def detect_base_package(java_root: pathlib.Path) -> str:
    """通过 SpringBootApplication 入口类或所有包的公共前缀自动推断基础包名。"""
    packages: list[str] = []
    app_pkg: str | None = None

    for java_file in sorted(java_root.rglob("*.java")):
        text = java_file.read_text(encoding="utf-8", errors="replace")
        pkg_m = PACKAGE_RE.search(text)
        if not pkg_m:
            continue
        pkg = pkg_m.group(1)
        packages.append(pkg)
        if "@SpringBootApplication" in text:
            app_pkg = pkg

    if app_pkg:
        return app_pkg
    if not packages:
        return ""

    split_pkgs = [p.split(".") for p in packages]
    common: list[str] = []
    for parts in zip(*split_pkgs):
        if len(set(parts)) == 1:
            common.append(parts[0])
        else:
            break
    return ".".join(common)


def strip_comments(text: str) -> str:
    """移除 Java 块注释与行注释（保留换行符以维持行号精确对齐）。"""
    def keep_newlines(match: re.Match[str]) -> str:
        return "\n" * match.group(0).count("\n")

    no_block = re.sub(r"/\*[\s\S]*?\*/", keep_newlines, text)
    return re.sub(r"(?<!:)//[^\n]*", "", no_block)


def normalize_url_path(prefix: str, sub: str) -> str:
    """拼接类级与方法级 HTTP 路由前缀，输出规范化的 `/a/b` 路径。"""
    parts = [p.strip("/") for p in (prefix, sub) if p and p.strip("/")]
    return "/" + "/".join(parts) if parts else "/"


def extract_mapping_path(arg_str: str | None) -> str:
    """从 Spring Mapping / FeignClient / HttpExchange 注解参数中提取路径字面量。

    仅匹配显式 `value`/`path`/`url` 参数或位于首位的无键名位置字符串，避免误抓 `produces`/`consumes`。
    """
    if not arg_str:
        return ""
    m_named = re.search(r"\b(?:value|path|url)\s*=\s*(?:\{\s*)?\"([^\"]*)\"", arg_str)
    if m_named:
        return m_named.group(1)
    m_pos = re.match(r"^\s*(?:\{\s*)?\"([^\"]*)\"", arg_str)
    return m_pos.group(1) if m_pos else ""


def extract_request_method(anno_name: str, arg_str: str | None) -> str:
    """解析注解对应的 HTTP 方法名。"""
    direct = {
        "GetMapping": "GET",
        "PostMapping": "POST",
        "PutMapping": "PUT",
        "DeleteMapping": "DELETE",
        "PatchMapping": "PATCH",
        "GetExchange": "GET",
        "PostExchange": "POST",
        "PutExchange": "PUT",
        "DeleteExchange": "DELETE",
        "PatchExchange": "PATCH",
    }
    if anno_name in direct:
        return direct[anno_name]
    if arg_str:
        m = re.search(r"(?:RequestMethod\.|method\s*=\s*\")(GET|POST|PUT|DELETE|PATCH)", arg_str)
        if m:
            return m.group(1)
    return "ANY"


def extract_permission_annotation(anno_window: str) -> str:
    """按括号配对（忽略引号内括号）提取权限注解完整实参，完整支持 SpEL 如 hasAuthority('a:b')。"""
    m = PERM_ANNO_START_RE.search(anno_window)
    if not m:
        return ""
    pos = m.end()
    depth = 1
    in_str: str | None = None
    escaped = False
    while pos < len(anno_window) and depth > 0:
        ch = anno_window[pos]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'"):
                in_str = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
        pos += 1
    raw = anno_window[m.end() : pos].strip()
    return re.sub(r"\s+", " ", raw).strip('"')


def _collect_annotation_text(lines: list[str], start_idx: int) -> tuple[str, int]:
    """合并可能跨多行的注解表达式，返回 `(合并文本, 结束行索引)`。"""
    anno_text = lines[start_idx]
    j = start_idx
    while anno_text.count("(") > anno_text.count(")") and j + 1 < min(len(lines), start_idx + 6):
        j += 1
        anno_text += " " + lines[j].strip()
    return anno_text, j


def extract_routes(
    service_name: str,
    rel_path: str,
    text: str,
    is_feign: bool = False,
) -> list[RouteEntry]:
    """从单个 Controller 或 Feign/HttpExchange 接口中提取路由、方法名、行号与权限标记。

    权限注解仅限定在紧邻当前方法的连续注解块内检索（不跨过方法体或上一方法边界），避免串行误抓。
    """
    cleaned = strip_comments(text)
    lines = cleaned.splitlines()

    class_line_idx = -1
    for idx, line in enumerate(lines):
        if TYPE_DECL_RE.search(line):
            class_line_idx = idx
            break
    if class_line_idx < 0:
        return []

    header_block = "\n".join(lines[:class_line_idx])
    class_prefix = ""
    for m in HTTP_MAPPING_RE.finditer(header_block):
        if m.group(1) in ("RequestMapping", "HttpExchange"):
            class_prefix = extract_mapping_path(m.group(2))
            break
    if not class_prefix and is_feign:
        fm = FEIGN_CLIENT_RE.search(header_block)
        if fm:
            pm = re.search(r"\bpath\s*=\s*\"([^\"]*)\"", fm.group(1))
            if pm:
                class_prefix = pm.group(1)

    routes: list[RouteEntry] = []
    i = class_line_idx + 1
    while i < len(lines):
        line = lines[i]
        m = HTTP_MAPPING_RE.search(line)
        if not m:
            i += 1
            continue

        anno_name = m.group(1)
        anno_text, j = _collect_annotation_text(lines, i)
        m_full = HTTP_MAPPING_RE.search(anno_text)
        arg_str = m_full.group(2) if m_full else m.group(2)

        http_method = extract_request_method(anno_name, arg_str)
        sub_path = extract_mapping_path(arg_str)
        full_path = normalize_url_path(class_prefix, sub_path)

        # 仅在紧邻本方法的连续注解块内找权限注解（支持多行注解，按括号深度跨越，不跨方法体边界）
        anno_block_start = i
        k = i - 1
        paren_depth = 0
        while k > class_line_idx:
            s = lines[k].strip()
            if not s:
                k -= 1
                continue
            # 去除字符串字面量内的括号后再统计括号配对，防止字符串内圆括号干扰深度
            no_str = re.sub(r'"(?:\\.|[^"\\])*"', '""', s)
            if paren_depth > 0:
                paren_depth += no_str.count(")") - no_str.count("(")
                if paren_depth < 0:
                    paren_depth = 0
                anno_block_start = k
                k -= 1
                continue
            if s.startswith("@"):
                anno_block_start = k
                k -= 1
                continue
            # 遇到方法结束 `}`、接口 `;` 或方法体 `{` 立即停止
            if s in ("}", ";") or s.endswith(";") or s.endswith("{") or (s.endswith("}") and not s.startswith("@")):
                break
            # 多行注解的结尾行（如独占 `)` 或参数末行含未闭合 `)`）
            net_close = no_str.count(")") - no_str.count("(")
            if net_close > 0:
                paren_depth = net_close
                anno_block_start = k
                k -= 1
                continue
            break

        method_sig_idx = j + 1
        while method_sig_idx < min(len(lines), j + 15):
            s = lines[method_sig_idx].strip()
            if not s or s.startswith("@"):
                if s.startswith("@"):
                    _, end_anno = _collect_annotation_text(lines, method_sig_idx)
                    method_sig_idx = end_anno + 1
                    continue
                method_sig_idx += 1
                continue
            break

        # 权限注解范围：[anno_block_start, method_sig_idx)，绝不越过当前方法签名进入下一方法
        anno_window = "\n".join(lines[anno_block_start:method_sig_idx])
        perm = extract_permission_annotation(anno_window)

        # 向上下文合并方法签名行（最多 4 行）以准确提取方法名
        method_name = ""
        sig_end = min(len(lines), method_sig_idx + 4)
        for k in range(method_sig_idx, sig_end):
            sig = lines[k].strip()
            if not sig or sig.startswith("@"):
                continue
            mm = re.search(r"\b([a-zA-Z_]\w*)\s*\(", sig)
            if mm and mm.group(1) not in {"if", "for", "while", "switch", "return", "new"}:
                method_name = mm.group(1)
                break

        if is_feign:
            route_kind = "feign"
        elif "/internal/" in full_path or "InternalController" in rel_path:
            route_kind = "internal"
        else:
            route_kind = "controller"

        routes.append(
            RouteEntry(
                service=service_name,
                http_method=http_method,
                full_path=full_path,
                controller_rel=rel_path,
                line_no=i + 1,
                method_name=method_name or "unknown",
                permission=perm,
                route_kind=route_kind,
            )
        )
        i = j + 1

    return routes


def extract_pkg_module(sub_pkg: str) -> str:
    """仅从包路径中提取显式业务模块段（不包含通用分层词），找不到返回空串。"""
    parts = [p for p in sub_pkg.split(".") if p]
    non_layer = [p for p in parts if p.lower() not in LAYER_SEGMENTS]
    return non_layer[0].lower() if non_layer else ""


def infer_module(
    sub_pkg: str,
    class_name: str,
    is_foundation: bool,
    known_modules: set[str],
    is_app_entry: bool = False,
) -> str:
    """结合已知真实模块集合与包/类名推断所属模块，避免无子包 VO/Controller 产生碎片模块。"""
    if is_foundation or is_app_entry:
        return "_foundation"

    pkg_mod = extract_pkg_module(sub_pkg)
    if pkg_mod:
        return pkg_mod

    # 包路径全为通用分层词时，从类名驼峰词匹配真实业务模块集合；多命中时取靠后的更具体子域词
    tokens = [t.lower() for t in re.findall(r"[A-Z][a-z0-9]*", class_name)]
    matched = [t for t in tokens if t in known_modules]
    if matched:
        return matched[-1]

    if class_name.startswith(("Abstract", "Base")) or class_name.endswith(("Support", "Fixture", "Helper", "Util")):
        return "_foundation"

    if any(p in {"validation", "validator", "validators", "support"} for p in sub_pkg.split(".")):
        return "_foundation"
    return "general"


def classify_main_role(
    sub_pkg: str,
    class_name: str,
    kind: str,
    text: str,
    module_kind: str = "service",
) -> tuple[str, bool]:
    """基于注解、继承与命名特征识别主源码类的架构角色与是否属于公共基座。"""
    parts = [p.lower() for p in sub_pkg.split(".") if p]
    in_foundation_dir = any(p in FOUNDATION_SEGMENTS for p in parts)

    if "@SpringBootApplication" in text or class_name.endswith("Application"):
        return "config", True
    if "@FeignClient" in text or "@HttpExchange" in text:
        return "feign", False
    if "@RestController" in text or "@Controller" in text or class_name.endswith("Controller"):
        return "controller", False
    if class_name.endswith("ErrorCode") or "implements ErrorCode" in text or "implements BizErrorCode" in text:
        return "error_code", True
    if "@Configuration" in text or class_name.endswith(("Config", "Configuration")):
        return "config", True
    if in_foundation_dir:
        if TABLE_NAME_RE.search(text) or class_name.endswith(("DO", "PO", "Entity")):
            return "do", True
        if "@Mapper" in text or BASE_MAPPER_GENERIC_RE.search(text) or class_name.endswith(("Mapper", "Repository")):
            return "mapper", True
        return "governance", True

    if any(p in {"validation", "validator", "validators"} for p in parts) and not extract_pkg_module(sub_pkg):
        return "governance", True
    if any(p in {"vo", "dto", "req", "resp", "cmd", "param"} for p in parts) or class_name.endswith(
        ("VO", "DTO", "ReqVO", "RespVO", "Req", "Resp", "Cmd")
    ):
        return "vo", False
    if TABLE_NAME_RE.search(text) or any(p in {"dataobject", "entity", "po"} for p in parts) or class_name.endswith(
        ("DO", "PO", "Entity")
    ):
        return "do", False
    if "@Mapper" in text or BASE_MAPPER_GENERIC_RE.search(text) or class_name.endswith(("Mapper", "Repository")):
        return "mapper", False
    if any(p in {"query", "queries"} for p in parts) or class_name.endswith("Query"):
        return "query", False
    if "Facade" in class_name or "@DubboService" in text:
        return "facade", False
    if "Validator" in class_name:
        return "validator", False
    if "@Service" in text or "service" in parts or class_name.endswith(("Service", "ServiceImpl")):
        return "service", False
    if kind == "enum" or "enums" in parts:
        return "enum", True
    if module_kind == "api" and kind == "interface":
        return "facade", False
    return "other", False


def is_contract_interface(kind: str, class_name: str, text: str, module_kind: str) -> bool:
    """判定是否为需暴露方法签名的跨模块门面/端口/远程契约接口（零项目类名硬编码）。"""
    if kind != "interface":
        return False
    if module_kind == "api":
        return True
    if any(marker in text for marker in RPC_MARKERS):
        return True
    return class_name.endswith(CONTRACT_SUFFIXES)


def classify_test_kind(class_name: str, text: str) -> str:
    """识别测试类分层类型（WebMvc / IT / Service / Unit）。"""
    if "@WebMvcTest" in text or class_name.endswith(("WebMvcTest", "ControllerTest")):
        return "webmvc"
    if "@SpringBootTest" in text or "@Testcontainers" in text or class_name.endswith(("IT", "IntegrationTest")):
        return "it"
    if "Service" in class_name or "Facade" in class_name or "Validator" in class_name:
        return "service"
    return "unit"


def extract_error_code_range(text: str) -> str:
    """从 ErrorCode 枚举中提取错误码号段摘要（最小值~最大值）。"""
    nums = [int(n) for n in ERROR_CODE_NUM_RE.findall(text)]
    if not nums:
        return ""
    return f"{min(nums)}~{max(nums)}（{len(nums)} 项）"


def extract_enum_constants(text: str) -> str:
    """从领域枚举中提取全部枚举常量名（忽略注释与方法体），避免子代理猜错常量值。"""
    cleaned = strip_comments(text)
    m = re.search(r"\benum\s+[A-Za-z_]\w*[^{]*\{", cleaned)
    if not m:
        return ""
    body = cleaned[m.end() :]
    depth = 0
    end_idx = len(body)
    for idx, ch in enumerate(body):
        if ch in "({":
            depth += 1
        elif ch in ")}":
            if depth == 0 and ch == "}":
                end_idx = idx
                break
            depth = max(0, depth - 1)
        elif ch == ";" and depth == 0:
            end_idx = idx
            break
    head = body[:end_idx]
    flat: list[str] = []
    depth = 0
    for ch in head:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        elif depth == 0:
            flat.append(ch)
    constants: list[str] = []
    for raw in "".join(flat).split(","):
        token = raw.strip()
        cm = re.match(r"^(?:@\w+(?:\([^)]*\))?\s*)*([A-Z][A-Z0-9_]*)\b", token)
        if cm:
            constants.append(cm.group(1))
    return ", ".join(constants)


def extract_interface_methods(text: str) -> str:
    """从跨模块 Facade / Port / RPC / Feign 契约接口中提取声明的方法名，防猜错签名。"""
    cleaned = strip_comments(text)
    m = re.search(r"\binterface\s+[A-Za-z_]\w*[^{]*\{", cleaned)
    if not m:
        return ""
    body = cleaned[m.end() :]
    methods: list[str] = []
    seen: set[str] = set()
    brace_depth = 0
    for line in body.splitlines():
        s = line.strip()
        if brace_depth == 0 and s and not s.startswith("@"):
            mm = re.search(r"\b([a-z][A-Za-z0-9_]*)\s*\(", s)
            if mm:
                name = mm.group(1)
                if name not in {"default", "static", "if", "for", "while", "switch", "return"} and name not in seen:
                    seen.add(name)
                    methods.append(name + "(...)")
        brace_depth += line.count("{") - line.count("}")
        if brace_depth < 0:
            break
    return ", ".join(methods)


def service_display_priority(info: JavaFileInfo) -> tuple[int, str]:
    """业务模块 Service 列表展示优先级：核心入口与跨模块契约排前，避免被截断隐藏。"""
    name = info.class_name
    if info.role == "feign":
        rank = 0
    elif info.kind == "interface" and name.endswith(("Service", "Api", "Facade")):
        rank = 1
    elif name.endswith("ServiceImpl"):
        rank = 2
    elif "Facade" in name or name.endswith(("PortImpl", "UsageChecker")):
        rank = 3
    elif "Validator" in name:
        rank = 4
    elif name.endswith("TransactionExecutor"):
        rank = 5
    else:
        rank = 6
    return (rank, info.rel_path)


def scan_mapper_xmls(res_root: pathlib.Path, repo_root: pathlib.Path) -> tuple[dict[str, str], dict[str, str]]:
    """扫描 resources 下所有 MyBatis Mapper XML，建立 namespace 与文件名双索引。"""
    by_ns: dict[str, str] = {}
    by_stem: dict[str, str] = {}
    if not res_root.is_dir():
        return by_ns, by_stem

    for xml_file in sorted(res_root.rglob("*.xml")):
        text = xml_file.read_text(encoding="utf-8", errors="replace")
        if "<mapper" not in text:
            continue
        rel = posix_rel(xml_file, repo_root)
        by_stem[xml_file.stem] = rel
        ns_m = re.search(r"<mapper\b[^>]*\bnamespace\s*=\s*\"([^\"]+)\"", text)
        if ns_m:
            by_ns[ns_m.group(1)] = rel
    return by_ns, by_stem


def parse_flyway_version(filename: str) -> tuple[int, tuple[int, ...]]:
    """解析 Flyway `V1__...` 或日期型 `V20260101__...` 版本号，返回 `(priority, ver_tuple)`。

    合法 Flyway 版本 priority=0，非标准 SQL 文件 priority=1（排在末尾，不误滤大版本号）。
    """
    m = FLYWAY_VER_RE.match(filename)
    if not m:
        return (1, ())
    parts = re.split(r"[._]", m.group(1))
    nums = tuple(int(p) for p in parts if p.isdigit())
    return (0, nums) if nums else (1, ())


def scan_ddl_files(
    service_dir: pathlib.Path, repo_root: pathlib.Path
) -> list[tuple[tuple[int, tuple[int, ...]], str, list[str]]]:
    """扫描服务下的数据库迁移脚本（Flyway/SQL），提取版本顺序与建表列表。"""
    sql_dirs = [
        service_dir / "src" / "main" / "resources" / "db" / "migration",
        service_dir / "src" / "main" / "resources" / "db",
    ]
    seen: set[pathlib.Path] = set()
    results: list[tuple[tuple[int, tuple[int, ...]], str, list[str]]] = []

    for d in sql_dirs:
        if not d.is_dir():
            continue
        for sql_file in sorted(d.rglob("*.sql")):
            if sql_file in seen:
                continue
            seen.add(sql_file)
            text = sql_file.read_text(encoding="utf-8", errors="replace")
            tables = sorted({m.group(1).lower() for m in CREATE_TABLE_RE.finditer(text)})
            ver = parse_flyway_version(sql_file.name)
            results.append((ver, posix_rel(sql_file, repo_root), tables))

    results.sort(key=lambda item: (item[0], item[1]))
    return results


def scan_service(
    service_name: str,
    service_dir: pathlib.Path,
    repo_root: pathlib.Path,
    group: str = "",
    module_kind: str = "service",
) -> ServiceScan:
    """对单个服务/模块执行完整的源码、路由、ORM/表、DDL 与测试静态扫描。"""
    root_rel = "." if service_dir == repo_root else posix_rel(service_dir, repo_root)
    scan = ServiceScan(name=service_name, root_rel=root_rel, group=group, module_kind=module_kind)

    java_root = service_dir / "src" / "main" / "java"
    test_root = service_dir / "src" / "test" / "java"
    res_root = service_dir / "src" / "main" / "resources"

    base_pkg = detect_base_package(java_root)
    scan.xml_by_namespace, scan.xml_by_stem = scan_mapper_xmls(res_root, repo_root)
    scan.ddl_files = scan_ddl_files(service_dir, repo_root)

    table_to_ddl: dict[str, str] = {}
    for _, ddl_rel, created_tables in scan.ddl_files:
        for t in created_tables:
            table_to_ddl.setdefault(t, ddl_rel)

    # 1. 预扫主源码包结构，提取权威业务模块集合
    main_raw: list[tuple[pathlib.Path, str, str, str]] = []
    known_modules: set[str] = set()
    for java_file in sorted(java_root.rglob("*.java")):
        text = java_file.read_text(encoding="utf-8", errors="replace")
        pkg_m = PACKAGE_RE.search(text)
        pkg = pkg_m.group(1) if pkg_m else ""
        sub_pkg = pkg[len(base_pkg) :].lstrip(".") if base_pkg and pkg.startswith(base_pkg) else pkg
        main_raw.append((java_file, text, pkg, sub_pkg))
        if not any(p in FOUNDATION_SEGMENTS for p in sub_pkg.split(".")):
            mod = extract_pkg_module(sub_pkg)
            if mod:
                known_modules.add(mod)

    # 2. 解析主源码文件并归类到权威模块
    mapper_by_do: dict[str, JavaFileInfo] = {}
    mapper_by_stem: dict[str, JavaFileInfo] = {}
    do_by_stem: dict[str, JavaFileInfo] = {}

    for java_file, text, pkg, sub_pkg in main_raw:
        rel = posix_rel(java_file, repo_root)
        type_m = TYPE_DECL_RE.search(strip_comments(text))
        kind = type_m.group(1) if type_m else "class"
        class_name = type_m.group(2) if type_m else java_file.stem

        role, is_foundation = classify_main_role(sub_pkg, class_name, kind, text, module_kind=module_kind)
        is_app = "@SpringBootApplication" in text or class_name.endswith("Application")
        module = infer_module(sub_pkg, class_name, is_foundation, known_modules, is_app_entry=is_app)

        table_m = TABLE_NAME_RE.search(text)
        table_name = table_m.group(1) if table_m else ""

        mapper_generic_m = BASE_MAPPER_GENERIC_RE.search(text)
        mapper_do = mapper_generic_m.group(1) if mapper_generic_m else ""

        err_range = extract_error_code_range(text) if role == "error_code" else ""
        contract_flag = is_contract_interface(kind, class_name, text, module_kind)
        api_summary = ""
        if role == "enum" and kind == "enum":
            api_summary = extract_enum_constants(text)
        elif contract_flag:
            api_summary = extract_interface_methods(text)

        info = JavaFileInfo(
            service=service_name,
            rel_path=rel,
            package=pkg,
            base_package=base_pkg,
            class_name=class_name,
            kind=kind,
            module=module,
            role=role,
            table_name=table_name,
            mapper_do_name=mapper_do,
            error_code_range=err_range,
            api_summary=api_summary,
            is_contract=contract_flag,
        )
        scan.java_files.append(info)

        if role == "controller":
            scan.routes.extend(extract_routes(service_name, rel, text, is_feign=False))
        elif role == "feign":
            scan.routes.extend(extract_routes(service_name, rel, text, is_feign=True))
        elif role == "mapper":
            if mapper_do:
                mapper_by_do[mapper_do] = info
            mapper_by_stem[class_name] = info
        elif role == "do":
            do_by_stem[class_name] = info

    # 3. 组装表与 ORM/XML/DDL 关联关系（优先注解；对纯 MyBatis 无 @TableName 由 DDL + 命名兜底）
    claimed_tables: set[str] = set()
    for info in scan.java_files:
        if not info.table_name:
            continue
        t_lower = info.table_name.lower()
        claimed_tables.add(t_lower)
        mapper_info = mapper_by_do.get(info.class_name)
        if mapper_info is None:
            guess_stem = re.sub(r"(DO|PO|Entity)$", "", info.class_name) + "Mapper"
            mapper_info = mapper_by_stem.get(guess_stem)

        mapper_rel = mapper_info.rel_path if mapper_info else ""
        xml_rel = ""
        if mapper_info:
            fqcn = f"{mapper_info.package}.{mapper_info.class_name}" if mapper_info.package else mapper_info.class_name
            xml_rel = scan.xml_by_namespace.get(fqcn) or scan.xml_by_stem.get(mapper_info.class_name, "")

        tbl_mod = info.module
        if tbl_mod == "_foundation":
            tbl_mod = "governance" if "/governance/" in info.rel_path else "foundation"

        scan.tables.append(
            TableEntry(
                service=service_name,
                table_name=info.table_name,
                do_name=info.class_name,
                do_rel=info.rel_path,
                module=tbl_mod,
                mapper_rel=mapper_rel,
                xml_rel=xml_rel,
                ddl_rel=table_to_ddl.get(t_lower, ""),
            )
        )

    # 纯 MyBatis + XML 兜底：DDL 里已建表但 DO 未标注 @TableName/@Table 时，按驼峰反查 DO/Mapper/XML
    for t_lower, ddl_rel in sorted(table_to_ddl.items()):
        if t_lower in claimed_tables:
            continue
        pascal = snake_to_pascal(t_lower)
        # 兼容去掉表前缀（如 t_order -> Order）
        short_pascal = snake_to_pascal(t_lower.split("_", 1)[1]) if "_" in t_lower else pascal
        do_info = None
        for base in dict.fromkeys([pascal, short_pascal]):
            for suffix in ("DO", "Entity", "PO", ""):
                cand = do_by_stem.get(base + suffix)
                if cand is not None:
                    do_info = cand
                    break
            if do_info is not None:
                break

        mapper_info = None
        if do_info is not None:
            mapper_info = mapper_by_do.get(do_info.class_name)
        if mapper_info is None:
            for base in dict.fromkeys([pascal, short_pascal]):
                for suffix in ("Mapper", "Repository"):
                    cand_m = mapper_by_stem.get(base + suffix)
                    if cand_m is not None:
                        mapper_info = cand_m
                        break
                if mapper_info is not None:
                    break

        xml_rel = ""
        if mapper_info:
            fqcn = f"{mapper_info.package}.{mapper_info.class_name}" if mapper_info.package else mapper_info.class_name
            xml_rel = scan.xml_by_namespace.get(fqcn) or scan.xml_by_stem.get(mapper_info.class_name, "")
        else:
            for base in dict.fromkeys([pascal, short_pascal]):
                if base + "Mapper" in scan.xml_by_stem:
                    xml_rel = scan.xml_by_stem[base + "Mapper"]
                    break

        tbl_mod = (
            do_info.module
            if do_info and do_info.module != "_foundation"
            else (mapper_info.module if mapper_info and mapper_info.module != "_foundation" else "general")
        )
        scan.tables.append(
            TableEntry(
                service=service_name,
                table_name=t_lower,
                do_name=do_info.class_name if do_info else "",
                do_rel=do_info.rel_path if do_info else "",
                module=tbl_mod,
                mapper_rel=mapper_info.rel_path if mapper_info else "",
                xml_rel=xml_rel,
                ddl_rel=ddl_rel,
            )
        )

    # 4. 扫描测试源码
    if test_root.is_dir():
        for test_file in sorted(test_root.rglob("*.java")):
            text = test_file.read_text(encoding="utf-8", errors="replace")
            rel = posix_rel(test_file, repo_root)
            pkg_m = PACKAGE_RE.search(text)
            pkg = pkg_m.group(1) if pkg_m else ""
            sub_pkg = pkg[len(base_pkg) :].lstrip(".") if base_pkg and pkg.startswith(base_pkg) else pkg
            class_name = test_file.stem
            in_foundation = any(p in FOUNDATION_SEGMENTS for p in sub_pkg.split("."))
            module = infer_module(sub_pkg, class_name, in_foundation, known_modules)
            t_kind = classify_test_kind(class_name, text)

            scan.test_files.append(
                JavaFileInfo(
                    service=service_name,
                    rel_path=rel,
                    package=pkg,
                    base_package=base_pkg,
                    class_name=class_name,
                    kind="class",
                    module=module,
                    role="test",
                    is_test=True,
                    test_kind=t_kind,
                )
            )

    scan.routes.sort(key=lambda r: (r.route_kind != "controller", r.full_path, r.http_method, r.line_no))
    scan.tables.sort(key=lambda t: (t.module, t.table_name))
    return scan


def collect_key_docs(repo_root: pathlib.Path) -> list[tuple[str, str, int]]:
    """收集仓库核心架构、契约、Schema 与 HLD/Epic 文档路径及行数（对齐 AI-Native 标准布局）。"""
    patterns = [
        ("系统画像（服务边界/13 项选型）", "AI-Native/backend/architecture/system-landscape.md"),
        ("领域术语表", "AI-Native/backend/glossary/domain-glossary.md"),
        ("Epic 版本总览", "docs/requirements/epics/README.md"),
    ]
    docs: list[tuple[str, str, int]] = []
    seen: set[str] = set()

    for label, rel in patterns:
        p = repo_root / rel
        if p.is_file():
            lines = len(p.read_text(encoding="utf-8", errors="replace").splitlines())
            docs.append((label, rel, lines))
            seen.add(rel)

    for openapi in sorted(repo_root.glob("docs/api/**/openapi.yaml")):
        rel = posix_rel(openapi, repo_root)
        if rel not in seen:
            lines = len(openapi.read_text(encoding="utf-8", errors="replace").splitlines())
            docs.append((f"OpenAPI 契约（{openapi.parent.name}）", rel, lines))
            seen.add(rel)

    for schema in sorted(repo_root.glob("docs/schema/**/schema.md")):
        rel = posix_rel(schema, repo_root)
        if rel not in seen:
            lines = len(schema.read_text(encoding="utf-8", errors="replace").splitlines())
            docs.append((f"数据库 Schema（{schema.parent.name}）", rel, lines))
            seen.add(rel)

    # 优先扫描现行标准目录 docs/design/hld/，向下兼容旧目录 docs/design/epics/
    for hld in sorted(repo_root.glob("docs/design/hld/HLD-*.md")):
        rel = posix_rel(hld, repo_root)
        if rel not in seen:
            lines = len(hld.read_text(encoding="utf-8", errors="replace").splitlines())
            docs.append((f"高层设计（{hld.stem}）", rel, lines))
            seen.add(rel)
    for hld in sorted(repo_root.glob("docs/design/epics/HLD-*.md")):
        rel = posix_rel(hld, repo_root)
        if rel not in seen:
            lines = len(hld.read_text(encoding="utf-8", errors="replace").splitlines())
            docs.append((f"高层设计（旧目录，{hld.stem}）", rel, lines))
            seen.add(rel)

    return docs


def format_path_list(paths: list[str], max_items: int = 6, preserve_order: bool = False) -> str:
    """将路径列表压缩为紧凑的行内代码串，超过阈值时附带省略计数。"""
    if not paths:
        return "—"
    unique = list(dict.fromkeys(paths)) if preserve_order else sorted(set(paths))
    shown = [f"`{p}`" for p in unique[:max_items]]
    if len(unique) > max_items:
        shown.append(f"等共 {len(unique)} 个")
    return "、".join(shown)


def compact_dir_summary(paths: list[str]) -> str:
    """将 VO/DTO 等高数量文件目录汇总为“目录（N 个文件）”，避免撑爆代码地图行数。"""
    if not paths:
        return "—"
    dir_counts: dict[str, int] = defaultdict(int)
    for p in paths:
        parent = pathlib.PurePosixPath(p).parent.as_posix()
        dir_counts[parent] += 1
    items = [f"`{d}/`（{cnt}）" for d, cnt in sorted(dir_counts.items())]
    return "、".join(items)


def pick_golden_samples(scans: list[ServiceScan]) -> list[tuple[str, dict[str, str]]]:
    """挑选 1–2 套推荐标准样板（同时兼容单体垂直模块与 BFF/领域服务分离的微服务架构）。"""
    vertical_candidates: list[tuple[int, str, dict[str, str]]] = []
    bff_candidates: list[tuple[int, str, dict[str, str]]] = []
    domain_candidates: list[tuple[int, str, dict[str, str]]] = []

    for scan in scans:
        if scan.module_kind in ("api", "common", "gateway"):
            continue
        by_mod_main: dict[str, list[JavaFileInfo]] = defaultdict(list)
        by_mod_test: dict[str, list[JavaFileInfo]] = defaultdict(list)
        for jf in scan.java_files:
            if jf.module != "_foundation":
                by_mod_main[jf.module].append(jf)
        for tf in scan.test_files:
            if tf.module != "_foundation":
                by_mod_test[tf.module].append(tf)

        table_by_mod: dict[str, list[TableEntry]] = defaultdict(list)
        for tbl in scan.tables:
            table_by_mod[tbl.module].append(tbl)

        for mod in sorted(by_mod_main.keys()):
            mains = by_mod_main[mod]
            tests = by_mod_test.get(mod, [])
            sample: dict[str, str] = {}

            controllers = [f.rel_path for f in mains if f.role == "controller"]
            svcs = [
                f.rel_path
                for f in mains
                if f.role == "service" and f.kind == "interface" and f.class_name.endswith("Service")
            ] or [f.rel_path for f in mains if f.role == "service" and f.kind == "interface"]
            svc_impls = [
                f.rel_path
                for f in mains
                if f.role == "service" and f.class_name.endswith("ServiceImpl")
            ] or [f.rel_path for f in mains if f.role == "service" and f.class_name.endswith("Impl")]
            facades = [f.rel_path for f in mains if f.role == "facade"]
            validators = [f.rel_path for f in mains if f.role == "validator"]
            tbls = table_by_mod.get(mod, [])

            webmvcs = [t.rel_path for t in tests if t.test_kind == "webmvc"]
            svc_tests = [
                t.rel_path for t in tests if t.test_kind == "service" and t.class_name.endswith("ServiceTest")
            ] or [t.rel_path for t in tests if t.test_kind == "service"]
            its = [t.rel_path for t in tests if t.test_kind == "it"]

            if controllers:
                sample["Controller"] = controllers[0]
            if facades:
                sample["Facade"] = facades[0]
            if svcs:
                sample["Service 接口"] = svcs[0]
            if svc_impls:
                sample["Service 实现"] = svc_impls[0]
            if validators:
                sample["Validator"] = validators[0]
            if tbls:
                t0 = tbls[0]
                if t0.do_rel:
                    sample["DO"] = t0.do_rel
                if t0.mapper_rel:
                    sample["Mapper"] = t0.mapper_rel
                if t0.xml_rel:
                    sample["Mapper XML"] = t0.xml_rel
            if webmvcs:
                sample["WebMvcTest"] = webmvcs[0]
            if svc_tests:
                sample["ServiceTest"] = svc_tests[0]
            if its:
                sample["集成测试 IT"] = its[0]

            score = len(sample)
            label = f"{scan.name} / {mod}" if len(scans) > 1 else mod
            if controllers and tbls and score >= 5:
                vertical_candidates.append((score, label, sample))
            elif (scan.module_kind == "bff" or (controllers and not tbls)) and score >= 2:
                role = "BFF 入口" if scan.module_kind == "bff" else "HTTP 入口"
                bff_candidates.append((score, f"{role} · {label}", sample))
            elif (scan.module_kind == "impl" or tbls) and score >= 3:
                domain_candidates.append((score, f"领域实现 · {label}", sample))

    vertical_candidates.sort(key=lambda item: (-item[0], item[1]))
    if vertical_candidates:
        return [(label, sample) for _, label, sample in vertical_candidates[:2]]

    picked: list[tuple[str, dict[str, str]]] = []
    bff_candidates.sort(key=lambda item: (-item[0], item[1]))
    domain_candidates.sort(key=lambda item: (-item[0], item[1]))
    if bff_candidates:
        picked.append((bff_candidates[0][1], bff_candidates[0][2]))
    if domain_candidates:
        picked.append((domain_candidates[0][1], domain_candidates[0][2]))
    return picked


def filter_scans(
    scans: list[ServiceScan],
    service_filters: list[str],
    module_filters: list[str],
) -> list[ServiceScan]:
    """按 --service 与 --module 过滤扫描结果，便于大型多服务仓局部直查控制篇幅。"""
    result = scans
    if service_filters:
        tokens = [t.lower() for t in service_filters if t]
        result = [
            s
            for s in result
            if any(
                tok in s.name.lower() or tok in s.root_rel.lower() or (s.group and tok in s.group.lower())
                for tok in tokens
            )
        ]

    if not module_filters:
        return result

    mod_tokens = {m.lower() for m in module_filters if m}
    filtered: list[ServiceScan] = []
    for s in result:
        kept_java = [jf for jf in s.java_files if jf.module == "_foundation" or jf.module.lower() in mod_tokens]
        kept_test = [tf for tf in s.test_files if tf.module == "_foundation" or tf.module.lower() in mod_tokens]
        kept_rels = {jf.rel_path for jf in kept_java}
        kept_routes = [r for r in s.routes if r.controller_rel in kept_rels]
        kept_tables = [t for t in s.tables if t.module.lower() in mod_tokens]
        filtered.append(
            ServiceScan(
                name=s.name,
                root_rel=s.root_rel,
                group=s.group,
                module_kind=s.module_kind,
                java_files=kept_java,
                test_files=kept_test,
                routes=kept_routes,
                tables=kept_tables,
                xml_by_namespace=s.xml_by_namespace,
                xml_by_stem=s.xml_by_stem,
                ddl_files=s.ddl_files,
            )
        )
    return filtered


def build_banner(no_line_numbers: bool) -> str:
    flag = " --no-line-numbers" if no_line_numbers else ""
    return f"<!-- 自动生成：python AI-Native/backend/scripts/gen_code_map.py --write{flag}；禁止手改 -->"


def render_markdown(
    repo_root: pathlib.Path,
    scans: list[ServiceScan],
    summary_only: bool = False,
    no_line_numbers: bool = False,
    filter_note: str = "",
) -> str:
    """将扫描结果渲染为面向 AI 速查的高信息密度 Markdown 代码地图。"""
    total_main = sum(len(s.java_files) for s in scans)
    total_test = sum(len(s.test_files) for s in scans)
    total_routes = sum(len(s.routes) for s in scans)
    total_tables = sum(len(s.tables) for s in scans)
    total_ddls = sum(len(s.ddl_files) for s in scans)
    multi_service = len(scans) > 1

    out: list[str] = [
        build_banner(no_line_numbers),
        "",
        f"# 代码地图（{repo_root.name}）",
        "",
        "> **用途**：面向 AI 主会话与子代理的轻量代码坐标索引。主会话派发执行子代理前，优先即时运行",
        "> `python AI-Native/backend/scripts/gen_code_map.py --stdout [--service <服务>]`（或读本地已刷新的 `docs/code-map.md`），",
        "> 在简报中附带**精确目标路径 + 关联表/DDL/枚举/接口签名 + 1 套样板文件**，严禁子代理全仓按文件名漫游搜索。",
        "",
        f"- **仓库快照**：模块/服务数 `{len(scans)}` ｜ 主源码 `{total_main}` 个 Java ｜ 测试 `{total_test}` 个 Java ｜ HTTP 路由 `{total_routes}` 个 ｜ ORM 表 `{total_tables}` 张 ｜ DDL 迁移 `{total_ddls}` 份",
    ]
    if filter_note:
        out.append(f"- **筛选范围**：{filter_note}")
    out.append("")

    # ── 服务/模块概览表（多服务或 summary 模式必出）───────────────
    if multi_service or summary_only:
        out.append("## 0. 服务与模块概览")
        out.append("")
        out.append("| 服务 / 模块 | 聚合归属 | 角色 | 路径 | 主源码 | 测试 | 路由 | 表 | DDL |")
        out.append("|---|---|---|---|---:|---:|---:|---:|---:|")
        for s in scans:
            grp = f"`{s.group}`" if s.group else "—"
            out.append(
                f"| `{s.name}` | {grp} | `{s.module_kind}` | `{s.root_rel}` | "
                f"{len(s.java_files)} | {len(s.test_files)} | {len(s.routes)} | {len(s.tables)} | {len(s.ddl_files)} |"
            )
        out.append("")

    if summary_only:
        key_docs = collect_key_docs(repo_root)
        if key_docs:
            out.append("## 关键架构、契约与文档入口")
            out.append("")
            out.append("| 文档 | 路径 | 行数 / 读取建议 |")
            out.append("|---|---|---|")
            for label, rel, lines in key_docs:
                tip = f"{lines} 行（>400 行，按行号或脚本局部读）" if lines > 400 else f"{lines} 行（可直接整篇读）"
                out.append(f"| {label} | `{rel}` | {tip} |")
            out.append("")
        return "\n".join(out).rstrip() + "\n"

    # ── §1 API 路由总表 ─────────────────────────────────────────
    out.append("## 1. API 路由总表")
    out.append("")
    if total_routes == 0:
        out.append("_当前未扫描到 Spring Controller / Feign / HttpExchange 路由。_")
    else:
        loc_header = "位置" if no_line_numbers else "位置:Line"
        if multi_service:
            out.append(f"| 服务 | 类型 | Method | Path | {loc_header} | 方法 | 权限注解 |")
            out.append("|---|---|---|---|---|---|---|")
        else:
            out.append(f"| 类型 | Method | Path | {loc_header} | 方法 | 权限注解 |")
            out.append("|---|---|---|---|---|---|")
        for scan in scans:
            for r in scan.routes:
                perm_cell = f"`{r.permission}`" if r.permission else "—"
                loc = f"`{r.controller_rel}`" if no_line_numbers else f"`{r.controller_rel}:{r.line_no}`"
                if multi_service:
                    out.append(
                        f"| `{r.service}` | `{r.route_kind}` | `{r.http_method}` | `{r.full_path}` | {loc} | `{r.method_name}` | {perm_cell} |"
                    )
                else:
                    out.append(
                        f"| `{r.route_kind}` | `{r.http_method}` | `{r.full_path}` | {loc} | `{r.method_name}` | {perm_cell} |"
                    )
    out.append("")

    # ── §2 业务模块分层矩阵 ─────────────────────────────────────
    out.append("## 2. 业务模块分层矩阵")
    out.append("")
    for scan in scans:
        if multi_service:
            grp_suffix = f"，归属 `{scan.group}`" if scan.group else ""
            out.append(f"### 服务：`{scan.name}`（`{scan.root_rel}` · `{scan.module_kind}`{grp_suffix}）")
            out.append("")
        by_mod_main: dict[str, list[JavaFileInfo]] = defaultdict(list)
        by_mod_test: dict[str, list[JavaFileInfo]] = defaultdict(list)
        for jf in scan.java_files:
            if jf.module != "_foundation":
                by_mod_main[jf.module].append(jf)
        for tf in scan.test_files:
            if tf.module != "_foundation":
                by_mod_test[tf.module].append(tf)

        all_mods = sorted(set(by_mod_main.keys()) | set(by_mod_test.keys()))
        if not all_mods:
            out.append("_无独立业务子模块（可能为公共基座/契约包，见 §4）。_")
            out.append("")
            continue

        heading_prefix = "####" if multi_service else "###"
        for mod in all_mods:
            mains = by_mod_main.get(mod, [])
            tests = by_mod_test.get(mod, [])
            controllers = [f.rel_path for f in mains if f.role == "controller"]
            feigns = [f.rel_path for f in mains if f.role == "feign"]
            vos = [f.rel_path for f in mains if f.role == "vo"]
            service_infos = sorted(
                [f for f in mains if f.role in {"service", "facade", "validator"}],
                key=service_display_priority,
            )
            services = [f.rel_path for f in service_infos]
            dos = [f.rel_path for f in mains if f.role == "do"]
            mappers = [f.rel_path for f in mains if f.role == "mapper"]
            queries = [f.rel_path for f in mains if f.role == "query"]
            others = [f.rel_path for f in mains if f.role == "other"]
            webmvcs = [t.rel_path for t in tests if t.test_kind == "webmvc"]
            svc_tests = [t.rel_path for t in tests if t.test_kind in {"service", "unit"}]
            its = [t.rel_path for t in tests if t.test_kind == "it"]

            out.append(f"{heading_prefix} 模块 `{mod}`（主源码 {len(mains)} / 测试 {len(tests)}）")
            if controllers:
                out.append(f"- **Controller**：{format_path_list(controllers, 8)}")
            if feigns:
                out.append(f"- **Feign / HTTP Client**：{format_path_list(feigns, 8)}")
            if vos:
                out.append(f"- **VO / DTO 目录**：{compact_dir_summary(vos)}")
            if services:
                out.append(f"- **Service / Facade / Validator**：{format_path_list(services, 12, preserve_order=True)}")
            if dos or mappers or queries:
                out.append(f"- **DO / Mapper**：{format_path_list(dos + mappers, 10)}")
                if queries:
                    out.append(f"- **Query 对象**：{format_path_list(queries, 6)}")
            if others:
                out.append(f"- **其他组件**：{format_path_list(others, 6)}")
            if webmvcs or svc_tests or its:
                test_parts: list[str] = []
                if webmvcs:
                    test_parts.append(f"WebMvc: {format_path_list(webmvcs, 4)}")
                if svc_tests:
                    test_parts.append(f"Unit/Service: {format_path_list(svc_tests, 6)}")
                if its:
                    test_parts.append(f"IT: {format_path_list(its, 4)}")
                out.append(f"- **测试文件**：{' ｜ '.join(test_parts)}")
            out.append("")

    # ── §3 数据库表、ORM 与 DDL 迁移索引 ────────────────────────
    out.append("## 3. 数据库表、ORM 与 DDL 迁移索引")
    out.append("")
    if total_tables == 0:
        out.append("_当前未扫描到 `@TableName` / `@Table` 实体或 `CREATE TABLE` 迁移脚本。_")
    else:
        if multi_service:
            out.append("| 服务 | 表名 | 模块 | DO | Mapper | XML | 建表 DDL |")
            out.append("|---|---|---|---|---|---|---|")
        else:
            out.append("| 表名 | 模块 | DO | Mapper | XML | 建表 DDL |")
            out.append("|---|---|---|---|---|---|")
        for scan in scans:
            for t in scan.tables:
                do_cell = f"`{t.do_rel}`" if t.do_rel else "—"
                mapper_cell = f"`{t.mapper_rel}`" if t.mapper_rel else "—"
                xml_cell = f"`{t.xml_rel}`" if t.xml_rel else "—"
                ddl_cell = f"`{t.ddl_rel}`" if t.ddl_rel else "—"
                if multi_service:
                    out.append(
                        f"| `{t.service}` | `{t.table_name}` | `{t.module}` | {do_cell} | {mapper_cell} | {xml_cell} | {ddl_cell} |"
                    )
                else:
                    out.append(
                        f"| `{t.table_name}` | `{t.module}` | {do_cell} | {mapper_cell} | {xml_cell} | {ddl_cell} |"
                    )
    out.append("")

    # DDL 版本顺序列表：每服务独立库，按服务各自推算下一个 V{n} 版本号（兼容顺序号与日期型版本号）
    ddl_scans = [s for s in scans if s.ddl_files]
    if ddl_scans:
        out.append("### DDL 迁移版本顺序（每服务独立递增）")
        for scan in ddl_scans:
            valid_vers = [ver for (prio, ver), _, _ in scan.ddl_files if prio == 0 and ver]
            next_major = (max(valid_vers)[0] + 1) if valid_vers else 1
            if multi_service:
                out.append(f"- **服务 `{scan.name}`**（下一个建议版本：`V{next_major}__...`）：")
                indent = "  "
            else:
                out.append(f"- 下一个建议版本：`V{next_major}__...`")
                indent = ""
            for _, rel, tbls in scan.ddl_files:
                tbl_desc = f"（建表：{', '.join(f'`{t}`' for t in tbls)}）" if tbls else ""
                out.append(f"{indent}- `{rel}`{tbl_desc}")
        out.append("")

    # ── §4 公共基座、治理、配置、枚举与跨模块契约签名 ────────────
    out.append("## 4. 公共基座、配置、枚举与契约签名")
    out.append("")
    for scan in scans:
        configs = [f for f in scan.java_files if f.role == "config"]
        err_codes = [f for f in scan.java_files if f.role == "error_code"]
        enums = [f for f in scan.java_files if f.role == "enum"]
        govs = [f for f in scan.java_files if f.role == "governance"]
        gov_tests = [t.rel_path for t in scan.test_files if t.module == "_foundation"]
        contracts = sorted(
            [f for f in scan.java_files if f.is_contract and f.api_summary],
            key=lambda x: x.rel_path,
        )
        if not any((configs, err_codes, enums, govs, gov_tests, contracts)):
            continue
        if multi_service:
            out.append(f"### 服务：`{scan.name}`")
        if configs:
            out.append(f"- **全局配置**：{format_path_list([f.rel_path for f in configs], 10)}")
        if err_codes:
            items = [
                f"`{f.rel_path}`" + (f"（号段 `{f.error_code_range}`）" if f.error_code_range else "")
                for f in sorted(err_codes, key=lambda x: x.rel_path)
            ]
            out.append(f"- **错误码枚举**：{'、'.join(items)}")
        if enums:
            out.append(f"- **领域枚举与常量值（{len(enums)} 个）**：")
            for ef in sorted(enums, key=lambda x: x.rel_path):
                vals = f" → `{ef.api_summary}`" if ef.api_summary else ""
                out.append(f"  - `{ef.rel_path}`{vals}")
        if contracts:
            out.append(f"- **跨模块契约与门面接口方法签名（{len(contracts)} 个，防猜错签名）**：")
            for cf in contracts:
                out.append(f"  - `{cf.class_name}`（`{cf.rel_path}`）→ `{cf.api_summary}`")
        if govs:
            by_sub: dict[str, list[str]] = defaultdict(list)
            for f in govs:
                sub = (
                    f.package[len(f.base_package) :].lstrip(".")
                    if f.base_package and f.package.startswith(f.base_package)
                    else f.package
                )
                sub_parts = sub.split(".")
                group_key = ".".join(sub_parts[:2]) if len(sub_parts) >= 2 else (sub_parts[0] if sub_parts else "base")
                by_sub[group_key].append(f.rel_path)
            out.append("- **治理与公共能力**：")
            for grp in sorted(by_sub.keys()):
                out.append(f"  - `{grp}`：{format_path_list(by_sub[grp], 10)}")
        if gov_tests:
            out.append(f"- **基座/枚举测试**：{format_path_list(gov_tests, 10)}")
        out.append("")

    # ── §5 子代理标准样板速查 ───────────────────────────────────
    out.append("## 5. 子代理标准样板速查（直接复制到派发简报）")
    out.append("")
    out.append("> 主会话派发执行子代理时，**仅挑 1 套样板**填入简报，并明确“首轮并行读给定路径，禁止全仓按文件名扫描其他模块”。")
    out.append("")
    samples = pick_golden_samples(scans)
    if not samples:
        out.append("_暂无同时覆盖完整分层的样板模块。_")
    else:
        for label, sample in samples:
            out.append(f"### 推荐样板：`{label}`")
            for role_label, path in sample.items():
                out.append(f"- {role_label}：`{path}`")
            out.append("")

    # ── §6 关键设计/契约文档入口 ────────────────────────────────
    key_docs = collect_key_docs(repo_root)
    if key_docs:
        out.append("## 6. 关键架构、契约与文档入口")
        out.append("")
        out.append("| 文档 | 路径 | 行数 / 读取建议 |")
        out.append("|---|---|---|")
        for label, rel, lines in key_docs:
            tip = f"{lines} 行（>400 行，按行号或脚本局部读）" if lines > 400 else f"{lines} 行（可直接整篇读）"
            out.append(f"| {label} | `{rel}` | {tip} |")
        out.append("")

    return "\n".join(out).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成、按需切片或校验 AI-Native 轻量代码地图")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--stdout", action="store_true", help="即时扫描并输出到标准输出（推荐，零过期/零冲突）")
    mode.add_argument("--write", action="store_true", help="生成或刷新本地派生代码地图文件")
    mode.add_argument("--check", action="store_true", help="校验现有代码地图文件是否与源码同步")
    parser.add_argument("--output", default="docs/code-map.md", help="输出路径（相对仓库根，默认 docs/code-map.md）")
    parser.add_argument("--repo-root", default=None, help="显式指定目标仓库根目录（默认自动向上探测）")
    parser.add_argument("--service", default="", help="按服务/模块名或聚合名过滤（逗号分隔，适合多服务大仓）")
    parser.add_argument("--module", default="", help="按业务子模块名过滤（逗号分隔）")
    parser.add_argument("--summary", action="store_true", help="仅输出服务概览与关键文档入口（超大仓摸底用）")
    parser.add_argument("--no-line-numbers", action="store_true", help="路由表省略行号（若将 code-map.md 入 Git 推荐启用，防行号漂移冲突）")
    args = parser.parse_args(argv)

    if (args.write or args.check) and (args.service or args.module or args.summary):
        print(
            "[ERROR] --service / --module / --summary 仅用于 --stdout 局部直查，禁止与 --write / --check 混用（防止局部视图覆写全仓代码地图）",
            file=sys.stderr,
        )
        return 2

    repo_root = detect_repo_root(args.repo_root)
    service_roots = discover_service_roots(repo_root)
    scans = [
        scan_service(name, sdir, repo_root, group=grp, module_kind=mkind)
        for name, sdir, grp, mkind in service_roots
    ]

    svc_filters = [s.strip() for s in args.service.split(",") if s.strip()]
    mod_filters = [m.strip() for m in args.module.split(",") if m.strip()]
    scans = filter_scans(scans, svc_filters, mod_filters)

    note_parts: list[str] = []
    if svc_filters:
        note_parts.append(f"service={','.join(svc_filters)}")
    if mod_filters:
        note_parts.append(f"module={','.join(mod_filters)}")
    filter_note = " ｜ ".join(note_parts)

    # --check 时若未显式指定 --no-line-numbers，自动跟随既有文件头 BANNER 约定
    out_path = (repo_root / args.output).resolve()
    no_lines = args.no_line_numbers
    if args.check and not no_lines and out_path.is_file():
        first_line = out_path.read_text(encoding="utf-8", errors="replace").splitlines()[:1]
        if first_line and "--no-line-numbers" in first_line[0]:
            no_lines = True

    content = render_markdown(
        repo_root,
        scans,
        summary_only=args.summary,
        no_line_numbers=no_lines,
        filter_note=filter_note,
    )

    if args.stdout:
        sys.stdout.write(content)
        return 0

    if args.write:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8", newline="\n") as fh:      # 兼容 Python 3.9（write_text 的 newline 参数要 3.10）
            fh.write(content)
        line_count = len(content.splitlines())
        print(f"[OK] 已生成代码地图: {display_path(out_path, repo_root)}（{line_count} 行，扫描 {len(scans)} 个服务/模块）")
        return 0

    if not out_path.is_file():
        print(
            f"[FAIL] 缺少代码地图文件: {args.output}；请运行: "
            f"python AI-Native/backend/scripts/gen_code_map.py --write{' --no-line-numbers' if no_lines else ''}"
        )
        return 1

    existing = out_path.read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")
    if existing != content:
        print(
            f"[FAIL] 代码地图已过期: {args.output}；请运行: "
            f"python AI-Native/backend/scripts/gen_code_map.py --write{' --no-line-numbers' if no_lines else ''}"
        )
        return 1

    print(f"[OK] 代码地图与当前源码同步: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
