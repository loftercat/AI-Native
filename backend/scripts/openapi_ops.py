#!/usr/bin/env python3
"""OpenAPI 3.0.3 轻量解析与确定性校验底库（纯 Python 3 标准库，零三方依赖）。

能力范围：
- 不依赖 PyYAML（接入项目不保证装），按缩进自适应，兼容 2/4 空格等任意空格缩进；
- `extract_operations` / `extract_operations_from_text`：提取 paths 下全部 operation 的
  `(method, path, operation_id, stories, summary)`，校验 tab 缩进、未知 path-item 键、
  缺失 operationId / x-stories、块状 x-stories 与空 paths；
- `check_openapi_refs`：收集全部 OpenAPI 3.0.3 `components.*` 定义并校验全量 `#/components/...`
  `$ref` 零悬空（跳过注释行与普通 description 文本）；
- `validate_openapi_text` / `validate_openapi_file`：一站式校验（零 Tab + `$ref` 零悬空 +
  `extract_operations` + 文档内 `operationId` 全局唯一）。

被 `gen-stories-index.sh`、`validate-skills.sh` 与 `merge_openapi_delta.py` 共用，
保证「生成 / 合并 / 校验」同一套解析口径。

命令行快捷用法（替代依赖 PyYAML 的解析预检）：
    python AI-Native/backend/scripts/openapi_ops.py --check docs/api/{service}/openapi.yaml
"""

from __future__ import annotations

import pathlib
import re
import sys

HTTP_METHODS = frozenset({"get", "post", "put", "patch", "delete", "head", "options", "trace"})

# Path Item Object 的合法非方法键（OpenAPI 3.0）；其余同缩进键视为结构错误
PATH_ITEM_KEYS = frozenset({"parameters", "servers", "summary", "description", "$ref"})

# OpenAPI 3.0.3 全部标准 components 子段
COMPONENT_SECTIONS = (
    "securitySchemes",
    "schemas",
    "examples",
    "responses",
    "parameters",
    "requestBodies",
    "headers",
    "links",
    "callbacks",
)

# 仅匹配作为 YAML 键的 $ref（常规键、列表项键、流式对象键），避免误伤 description 文案
REF_KEY_RE = re.compile(
    r"""(?:^\s*(?:-\s+)?|\{\s*|,\s*)\$ref\s*:\s*['"]?(#/components/([A-Za-z0-9_]+)/([A-Za-z0-9_.-]+))['"]?"""
)


def _strip_inline_comment(text: str) -> str:
    """剥离行尾注释（空格后的 #）。引号内的 # 不区分——只影响展示字段，不影响结构字段。"""
    index = text.find(" #")
    return text[:index].rstrip() if index > 0 else text


def _extract_mapping_key(stripped: str) -> str | None:
    """从单行 YAML 映射键中提取键名（兼容单/双引号包裹，忽略列表项）。"""
    if not stripped or stripped.startswith("#") or stripped.startswith("-"):
        return None
    if stripped[0] in ("'", '"'):
        quote = stripped[0]
        end_q = stripped.find(quote, 1)
        if end_q > 1 and stripped[end_q + 1 :].lstrip().startswith(":"):
            return stripped[1:end_q]
        return None
    if ":" not in stripped:
        return None
    raw_key = stripped.split(":", 1)[0].strip()
    return raw_key if raw_key else None


def find_top_block_range(lines: list[str], key: str) -> tuple[int, int] | None:
    """返回顶层键（缩进 0）从标题行到块尾（不含尾随空行）的 [start, end) 行号范围。"""
    start = None
    pat = re.compile(rf"^{re.escape(key)}\s*:(?:\s*(?:\{{\s*\}}|\[\s*\])?\s*(?:#.*)?$|\s+)")
    for idx, line in enumerate(lines):
        if pat.match(line):
            start = idx
            break
    if start is None:
        return None
    end = len(lines)
    for idx in range(start + 1, len(lines)):
        stripped = lines[idx].strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not lines[idx].startswith(" "):
            end = idx
            break
    while end > start + 1:
        tail = lines[end - 1]
        ts = tail.strip()
        if not ts:
            end -= 1
            continue
        if ts.startswith("#") and not tail.startswith(" "):
            end -= 1
            continue
        break
    return start, end


def detect_child_indent(lines: list[str], start: int, end: int, parent_indent: int) -> int | None:
    """探测父块内首个有效子行的空格缩进（自动兼容 2/4 空格）。"""
    for idx in range(start + 1, end):
        line = lines[idx]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent > parent_indent:
            return indent
    return None


def find_sub_block_range(
    lines: list[str],
    parent_start: int,
    parent_end: int,
    sub_key: str,
    indent: int | None = None,
) -> tuple[int, int, int] | None:
    """在父块范围内查找直接子键的 (start, end, actual_indent)，未显式指定 indent 时自适应。"""
    parent_line = lines[parent_start]
    parent_indent = len(parent_line) - len(parent_line.lstrip(" "))
    target_indent = indent if indent is not None else detect_child_indent(lines, parent_start, parent_end, parent_indent)
    if target_indent is None:
        return None

    start = None
    for idx in range(parent_start + 1, parent_end):
        line = lines[idx]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        cur_indent = len(line) - len(line.lstrip(" "))
        if cur_indent != target_indent:
            continue
        key = _extract_mapping_key(_strip_inline_comment(stripped))
        if key == sub_key:
            start = idx
            break
    if start is None:
        return None

    end = parent_end
    for idx in range(start + 1, parent_end):
        line = lines[idx]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        cur_indent = len(line) - len(line.lstrip(" "))
        if cur_indent <= target_indent:
            end = idx
            break
    while end > start + 1:
        tail = lines[end - 1]
        ts = tail.strip()
        if not ts:
            end -= 1
            continue
        t_indent = len(tail) - len(tail.lstrip(" "))
        if ts.startswith("#") and t_indent <= target_indent:
            end -= 1
            continue
        break
    return start, end, target_indent


def split_mapping_entries(
    lines: list[str],
    start: int,
    end: int,
    entry_indent: int | None = None,
) -> tuple[list[tuple[str, list[str]]], int]:
    """按固定或自适应缩进切分映射块为 ([(key, entry_lines), ...], resolved_indent)。

    自动归并紧邻前导同缩进注释；若标题行本身为空映射（如 `paths: {}`）且无子行，返回 ([], fallback)。
    """
    parent_line = lines[start]
    parent_indent = len(parent_line) - len(parent_line.lstrip(" "))
    resolved_indent = (
        entry_indent
        if entry_indent is not None
        else detect_child_indent(lines, start, end, parent_indent)
    )
    if resolved_indent is None:
        return [], parent_indent + 2

    entries: list[tuple[str, list[str]]] = []
    cur_key: str | None = None
    cur_lines: list[str] = []
    pending_comments: list[str] = []

    for idx in range(start + 1, end):
        line = lines[idx]
        stripped = line.strip()
        cur_indent = len(line) - len(line.lstrip(" ")) if stripped else -1

        # 低缩进分节注释不归属任何单个条目，先收尾当前条目再跳过
        if stripped.startswith("#") and cur_indent < resolved_indent:
            if cur_key is not None:
                while cur_lines and not cur_lines[-1].strip():
                    cur_lines.pop()
                entries.append((cur_key, cur_lines))
                cur_key = None
                cur_lines = []
            pending_comments = []
            continue

        if cur_indent == resolved_indent and stripped.startswith("#"):
            pending_comments.append(line)
            continue

        if cur_indent == resolved_indent:
            key = _extract_mapping_key(_strip_inline_comment(stripped))
            if key is not None:
                if cur_key is not None:
                    while cur_lines and not cur_lines[-1].strip():
                        cur_lines.pop()
                    entries.append((cur_key, cur_lines))
                cur_key = key
                cur_lines = pending_comments + [line]
                pending_comments = []
                continue

        if pending_comments:
            if cur_key is not None:
                cur_lines.extend(pending_comments)
            pending_comments = []
        if cur_key is not None:
            cur_lines.append(line)

    if cur_key is not None:
        while cur_lines and not cur_lines[-1].strip():
            cur_lines.pop()
        entries.append((cur_key, cur_lines))
    return entries, resolved_indent


def extract_operations_from_text(yaml_text: str, display_name: str = "<memory>") -> tuple[list[dict], list[str]]:
    """解析内存中的 OpenAPI 文本，返回 `(operations, errors)`。

    operations 元素：{method, path, operation_id, stories, summary}
    """
    lines = yaml_text.replace("\r\n", "\n").splitlines()
    operations, errors = [], []
    in_paths = False
    found_paths = False
    path_indent = None
    method_indent = None
    current_path = None
    current = None
    tab_reported = False
    # parameters:/servers: 的列表项键（如 in: query）不是方法，整块跳过
    skip_block_indent = None

    def flush():
        nonlocal current
        if current is None:
            return
        label = f"{current['method'].upper()} {current['path']}"
        if current["operation_id"] is None:
            errors.append(f"{display_name}: {label} 缺 operationId")
        elif current.get("invalid"):
            pass  # 格式错误已单独报过，不重复
        elif not current["stories"]:
            errors.append(f"{display_name}: {label} 缺 x-stories")
        else:
            operations.append(dict(current))
        current = None

    for raw in lines:
        if not raw.strip():
            continue
        leading = raw[: len(raw) - len(raw.lstrip())]
        if "\t" in leading:
            if not tab_reported:
                errors.append(f"{display_name}: 含 tab 缩进（YAML 要求统一用空格，否则层级会错位）")
                tab_reported = True
            continue
        stripped = _strip_inline_comment(raw.strip())
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))

        if indent == 0:
            flush()
            in_paths = stripped == "paths:"
            found_paths = found_paths or in_paths
            path_indent = None
            method_indent = None
            current_path = None
            skip_block_indent = None
            continue
        if not in_paths:
            continue

        # 跳过 parameters:/servers: 的整个子块（其列表项键会被误认为方法拼错）
        if skip_block_indent is not None:
            if indent > skip_block_indent:
                continue
            skip_block_indent = None

        # path 行：以 / 开头（可带引号），以 : 结尾
        body = stripped[:-1].strip() if stripped.endswith(":") else ""
        if body and (body.startswith("/") or body.startswith('"/') or body.startswith("'/")):
            flush()
            path_indent = indent
            method_indent = None
            current_path = body.strip("\"'")
            continue

        key = stripped.split(":", 1)[0].strip().strip("\"'")

        # path-item 层的 parameters:/servers:：其子块与 operation 无关，整块跳过
        if key in ("parameters", "servers") and current is None and stripped.endswith(":"):
            skip_block_indent = indent
            continue

        # 方法行：与同一 path 下第一个方法同缩进；深层字段可能刚好叫 options/get，不能当方法
        if key in HTTP_METHODS and current_path is not None:
            if method_indent is None:
                method_indent = indent
            if indent == method_indent:
                flush()
                current = {
                    "method": key,
                    "path": current_path,
                    "operation_id": None,
                    "stories": [],
                    "summary": "",
                    "invalid": False,
                }
                continue

        # 第一个方法之前、比 path 深一层的纯字母键：只可能是方法拼错
        # （path-item 的 parameters/summary 等通过白名单放行；列表项含空格/短横，不会命中）
        if (
            current_path is not None
            and method_indent is None
            and path_indent is not None
            and indent > path_indent
            and key.isalpha()
            and key not in PATH_ITEM_KEYS
            and not key.startswith("x-")
        ):
            errors.append(
                f"{display_name}: {current_path} 下有未知键 '{key}'（HTTP 方法拼错或非标准字段）"
            )
            continue

        # path-item 层：未知键不能沿用旧 path（否则 /b 的 operation 会被记到 /a）
        if path_indent is not None and indent == path_indent:
            if key in PATH_ITEM_KEYS or key.startswith("x-"):
                continue
            errors.append(
                f"{display_name}: {current_path} 下有未知键 '{key}'（HTTP 方法拼错或非标准字段）"
            )
            flush()
            current_path = None
            continue

        # operation 内的字段：缩进必须深于方法行
        if current is None or method_indent is None or indent <= method_indent:
            continue
        value = stripped.split(":", 1)[1].strip() if ":" in stripped else ""
        if key == "operationId":
            current["operation_id"] = value.strip("\"'")
        elif key == "x-stories":
            if value.startswith("[") and value.endswith("]"):
                current["stories"] = [
                    item.strip().strip("\"'") for item in value[1:-1].split(",") if item.strip()
                ]
            else:
                current["invalid"] = True
                errors.append(
                    f"{display_name}: {current['method'].upper()} {current['path']} "
                    "的 x-stories 不是行内数组（不支持块状写法）"
                )
        elif key == "summary":
            current["summary"] = value

    flush()

    if not found_paths:
        errors.append(f"{display_name}: 未找到 paths: 顶层键（文件结构或缩进异常）")
    elif not operations and not errors:
        errors.append(f"{display_name}: 未解析出任何 operation（检查 paths: 下的缩进与结构）")
    return operations, errors


def extract_operations(openapi_path: str | pathlib.Path) -> tuple[list[dict], list[str]]:
    """解析单个契约文件，返回 `(operations, errors)`。"""
    try:
        text = pathlib.Path(openapi_path).read_text(encoding="utf-8")
    except OSError as exc:
        return [], [f"{openapi_path}: 读取失败（{exc}）"]
    return extract_operations_from_text(text, str(openapi_path))


def collect_defined_components(lines: list[str]) -> dict[str, set[str]]:
    """收集 OpenAPI 文本中 `components` 下全部标准子段的已定义键名（自适应 2/4 空格）。"""
    defined: dict[str, set[str]] = {sec: set() for sec in COMPONENT_SECTIONS}
    comp_range = find_top_block_range(lines, "components")
    if not comp_range:
        return defined
    for sec in COMPONENT_SECTIONS:
        sec_info = find_sub_block_range(lines, comp_range[0], comp_range[1], sec)
        if not sec_info:
            continue
        entries, _ = split_mapping_entries(lines, sec_info[0], sec_info[1])
        for key, _ in entries:
            defined[sec].add(key)
    return defined


def check_openapi_refs(yaml_text: str, display_name: str = "<memory>") -> tuple[list[str], dict[str, int]]:
    """检查零 Tab 与全量 `#/components/<section>/<name>` `$ref` 零悬空，返回 `(errors, stats)`。"""
    errors: list[str] = []
    lines = yaml_text.replace("\r\n", "\n").splitlines()

    for i, line in enumerate(lines, start=1):
        leading = line[: len(line) - len(line.lstrip())]
        if "\t" in leading:
            errors.append(f"{display_name}:{i} 存在 Tab 缩进")
            break

    defined = collect_defined_components(lines)
    ref_count = 0
    for i, line in enumerate(lines, start=1):
        if line.lstrip().startswith("#"):
            continue
        # 仅取有效代码部分（行尾 # 注释跳过，但不破坏引号内 #/components/...）
        for m in REF_KEY_RE.finditer(line):
            full_ref, sec, name = m.group(1), m.group(2), m.group(3)
            ref_count += 1
            if sec not in defined or name not in defined[sec]:
                errors.append(f"{display_name}:{i} 存在悬空 $ref -> {full_ref}")

    stats = {
        "schemas": len(defined["schemas"]),
        "examples": len(defined["examples"]),
        "refs": ref_count,
    }
    return errors, stats


def validate_openapi_text(yaml_text: str, display_name: str = "<memory>") -> tuple[list[str], dict[str, int]]:
    """执行完整校验：零 Tab + 全量 `$ref` 零悬空 + `extract_operations` + 文档内 `operationId` 唯一。"""
    ref_errors, stats = check_openapi_refs(yaml_text, display_name)
    ops, op_errors = extract_operations_from_text(yaml_text, display_name)

    errors: list[str] = []
    seen_msgs: set[str] = set()
    # 避免 Tab 错误在两处重复报两次
    for err in ref_errors + op_errors:
        if "tab 缩进" in err.lower() and any("tab 缩进" in x.lower() for x in errors):
            continue
        if err not in seen_msgs:
            seen_msgs.add(err)
            errors.append(err)

    seen_op_ids: set[str] = set()
    for op in ops:
        oid = op["operation_id"]
        if oid in seen_op_ids:
            errors.append(f"{display_name}: 重复的 operationId -> {oid}")
        seen_op_ids.add(oid)

    stats["operations"] = len(ops)
    return errors, stats


def validate_openapi_file(openapi_path: str | pathlib.Path) -> tuple[list[str], dict[str, int]]:
    """对磁盘上的单个 OpenAPI YAML 执行完整校验。"""
    p = pathlib.Path(openapi_path)
    try:
        text = p.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"{p}: 读取失败（{exc}）"], {"operations": 0, "schemas": 0, "examples": 0, "refs": 0}
    return validate_openapi_text(text, str(p))


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args or args[0] in ("-h", "--help"):
        print("用法: python AI-Native/backend/scripts/openapi_ops.py --check <openapi.yaml>...")
        return 0
    files = [a for a in args if a != "--check"]
    if not files:
        print("[ERROR] 请至少指定一个 openapi.yaml 文件路径", file=sys.stderr)
        return 2
    failed = False
    for f in files:
        errors, stats = validate_openapi_file(f)
        if errors:
            failed = True
            for err in errors:
                print(f"[FAIL] {err}", file=sys.stderr)
        else:
            print(
                f"[OK] OpenAPI 校验通过: {f} "
                f"(operations={stats['operations']}, schemas={stats['schemas']}, "
                f"examples={stats['examples']}, refs={stats['refs']}, dangling=0)"
            )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
