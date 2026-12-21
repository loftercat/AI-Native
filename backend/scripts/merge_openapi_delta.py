#!/usr/bin/env python3
"""OpenAPI 3.0.3 确定性增量合并与全量校验工具（AI-Native 通用模板版，纯标准库，零三方依赖）。

用途：
  1. 替代大模型在单次编辑中手抄数百行 YAML，把 OpenAPI 增量合并压至 <1 秒；
  2. 推荐输入独立临时增量 `.yaml`（或 `--source -` 标准输入），也兼容从 DD `.md` 中提取
     含 `paths:` / `components:` / `tags:` 的 ```yaml 代码块（不强求把大段 YAML 塞进 DD 正文）；
  3. 按条目级无损合并：
     - 支持在**已有 path 下追加新 HTTP method**（如已有 POST /orders，无损追加 GET /orders）；
     - 完整保留目标 `openapi.yaml` 的注释、空行、键顺序与 2/4 空格缩进风格；
     - 自动处理 `paths: {}`、`components: {}`、`tags: []` 或缺失顶层 `tags:`/`components:`；
     - 完整覆盖 OpenAPI 3.0.3 全部 9 类 `components` 子段（含 `requestBodies` / `headers` 等）；
     - 冲突安全防护：内容完全一致的既有公共 Schema/Tag 自动幂等跳过；存在内容差异时默认
       阻断报错（绝不静默吞掉字段演进），支持 `--replace-existing` 显式原地更新或
       `--skip-existing` 显式保留目标既有定义并告警；
  4. 落盘前复用同目录 `openapi_ops.validate_openapi_text` 强制校验：零 Tab、全量 `$ref` 零悬空、
     `operationId` 全局唯一、以及 `x-stories` 行内数组合法。

用法示例：
  # 仅校验主契约（零写入）
  python AI-Native/backend/scripts/merge_openapi_delta.py \
      --target docs/api/{service}/openapi.yaml --check-only

  # 从独立增量 YAML 预演合并（默认 dry-run，不改文件）
  python AI-Native/backend/scripts/merge_openapi_delta.py \
      --target docs/api/{service}/openapi.yaml \
      --source delta.yaml

  # 确认无误后正式落盘（支持 --skip-existing 或 --replace-existing）
  python AI-Native/backend/scripts/merge_openapi_delta.py \
      --target docs/api/{service}/openapi.yaml \
      --source delta.yaml --write
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

SCRIPT_DIR = pathlib.Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import openapi_ops  # noqa: E402

YAML_FENCE_RE = re.compile(r"```ya?ml\s*\n(.*?)\n```", re.DOTALL | re.IGNORECASE)
EMPTY_MAPPING_RE = re.compile(r"""^(\s*(?:"[^"]+"|'[^']+'|(?!#)\S.*?)\s*):\s*\{\s*\}\s*(#.*)?$""")
EMPTY_LIST_RE = re.compile(r"""^(\s*(?:"[^"]+"|'[^']+'|(?!#)\S.*?)\s*):\s*\[\s*\]\s*(#.*)?$""")
LIST_ITEM_PREFIX_RE = re.compile(r"^(-\s+)")


def extract_delta_yaml(source_arg: str) -> str:
    """从独立 .yaml、标准输入（`-`）或含 YAML 代码块的 Markdown 文件读取增量内容。"""
    if source_arg == "-":
        text = sys.stdin.read().replace("\r\n", "\n")
        if not text.strip():
            raise ValueError("标准输入为空，未提供 OpenAPI 增量 YAML")
        return text

    source_path = pathlib.Path(source_arg)
    if not source_path.exists():
        raise ValueError(f"来源文件不存在: {source_path}")

    text = source_path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if source_path.suffix.lower() in (".yaml", ".yml"):
        return text

    # Markdown 兜底：优先在常见 OpenAPI 增量标题之后搜索 YAML 代码块，避免误抓正文小示例
    search_text = text
    for marker in ("OpenAPI 增量", "OpenAPI 契约增量", "附录 A"):
        idx = text.find(marker)
        if idx >= 0:
            search_text = text[idx:]
            break
    blocks = YAML_FENCE_RE.findall(search_text)
    if not blocks and search_text != text:
        blocks = YAML_FENCE_RE.findall(text)

    candidates = [b for b in blocks if re.search(r"(?m)^(paths|components|tags)\s*:", b)]
    if not candidates:
        raise ValueError(f"未在 {source_path} 中找到包含 paths:/components:/tags: 的 YAML 代码块")
    return max(candidates, key=len)


def detect_doc_indent_step(lines: list[str]) -> int:
    """探测 OpenAPI 文档的一级缩进宽度（2 或 4 空格，默认 2）。"""
    for top_key in ("paths", "components", "info"):
        rng = openapi_ops.find_top_block_range(lines, top_key)
        if rng:
            step = openapi_ops.detect_child_indent(lines, rng[0], rng[1], parent_indent=0)
            if step in (2, 4):
                return step
            if step and step > 0:
                return step
    return 2


def reindent_block(
    block_lines: list[str],
    src_base: int,
    dst_base: int,
    src_step: int,
    dst_step: int,
) -> list[str]:
    """将 YAML 块按目标基准缩进与步长重排，维护序列项（`- key: val`）内容列栈防错位。"""
    if src_base == dst_base and src_step == dst_step:
        return list(block_lines)
    out: list[str] = []
    # 栈元素：(源基准列, 目标基准列)；遇 `- ` 序列项压入内容列，保证同对象后续键严格对齐
    stack: list[tuple[int, int]] = [(src_base, dst_base)]
    for line in block_lines:
        if not line.strip():
            out.append("")
            continue
        cur_indent = len(line) - len(line.lstrip(" "))
        content = line[cur_indent:]
        while len(stack) > 1 and cur_indent < stack[-1][0]:
            stack.pop()
        b_src, b_dst = stack[-1]
        rel = max(0, cur_indent - b_src)
        if src_step == dst_step:
            new_indent = b_dst + rel
        else:
            levels, rem = divmod(rel, src_step)
            new_indent = b_dst + levels * dst_step + rem
        out.append((" " * new_indent) + content)
        m_dash = LIST_ITEM_PREFIX_RE.match(content)
        if m_dash:
            dash_len = len(m_dash.group(1))
            stack.append((cur_indent + dash_len, new_indent + dash_len))
    return out


def normalize_block_for_compare(block_lines: list[str], step: int) -> list[str]:
    """将块内容归一化（忽略首尾空行、行尾空白、绝对缩进基准与步长），用于精准判等。"""
    trimmed = [line.rstrip() for line in block_lines]
    while trimmed and not trimmed[0].strip():
        trimmed.pop(0)
    while trimmed and not trimmed[-1].strip():
        trimmed.pop()
    if not trimmed:
        return []
    indents = [len(line) - len(line.lstrip(" ")) for line in trimmed if line.strip()]
    base = min(indents) if indents else 0
    return reindent_block(trimmed, src_base=base, dst_base=0, src_step=step, dst_step=2)


def _expand_empty_header(lines: list[str], idx: int) -> None:
    """将 `key: {}` 或 `key: []` 展开为 `key:`，便于在其下追加子项。"""
    m_map = EMPTY_MAPPING_RE.match(lines[idx])
    if m_map:
        comment = f" {m_map.group(2)}" if m_map.group(2) else ""
        lines[idx] = f"{m_map.group(1)}:{comment}"
        return
    m_list = EMPTY_LIST_RE.match(lines[idx])
    if m_list:
        comment = f" {m_list.group(2)}" if m_list.group(2) else ""
        lines[idx] = f"{m_list.group(1)}:{comment}"


def split_tag_entries(lines: list[str], start: int, end: int) -> tuple[list[tuple[str, list[str]]], int]:
    """按自适应缩进的 `- name: xxx` 切分 tags 列表条目。"""
    tag_indent: int | None = None
    for idx in range(start + 1, end):
        stripped = lines[idx].strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("-"):
            tag_indent = len(lines[idx]) - len(lines[idx].lstrip(" "))
            break
    if tag_indent is None:
        return [], 2

    pat = re.compile(rf"^{' ' * tag_indent}-\s+name\s*:\s*(.+?)\s*$")
    entries: list[tuple[str, list[str]]] = []
    cur_name: str | None = None
    cur_lines: list[str] = []
    pending_comments: list[str] = []

    for idx in range(start + 1, end):
        line = lines[idx]
        stripped = line.strip()
        cur_indent = len(line) - len(line.lstrip(" ")) if stripped else -1

        if cur_indent == tag_indent and stripped.startswith("#"):
            pending_comments.append(line)
            continue

        m = pat.match(openapi_ops._strip_inline_comment(line))
        if m:
            if cur_name is not None:
                while cur_lines and not cur_lines[-1].strip():
                    cur_lines.pop()
                entries.append((cur_name, cur_lines))
            cur_name = m.group(1).strip().strip("\"'")
            cur_lines = pending_comments + [line]
            pending_comments = []
            continue

        if pending_comments:
            if cur_name is not None:
                cur_lines.extend(pending_comments)
            pending_comments = []
        if cur_name is not None:
            cur_lines.append(line)

    if cur_name is not None:
        while cur_lines and not cur_lines[-1].strip():
            cur_lines.pop()
        entries.append((cur_name, cur_lines))
    return entries, tag_indent


def _split_block_entries_with_spans(
    lines: list[str],
    start: int,
    end: int,
    entry_indent: int | None = None,
) -> tuple[list[tuple[str, int, int, list[str]]], int]:
    """切分映射条目并保留每条目的精确行号区间 [span_start, span_end)，支持原地替换。"""
    parent_indent = len(lines[start]) - len(lines[start].lstrip(" "))
    resolved_indent = (
        entry_indent
        if entry_indent is not None
        else openapi_ops.detect_child_indent(lines, start, end, parent_indent)
    )
    if resolved_indent is None:
        return [], parent_indent + 2

    entries: list[tuple[str, int, int, list[str]]] = []
    cur_key: str | None = None
    cur_start = -1
    cur_lines: list[str] = []
    pending_comments: list[str] = []
    pending_start = -1

    for idx in range(start + 1, end):
        line = lines[idx]
        stripped = line.strip()
        cur_indent = len(line) - len(line.lstrip(" ")) if stripped else -1

        # 低缩进分节注释不归属任何单个条目，避免破坏判等或被 --replace-existing 误删
        if stripped.startswith("#") and cur_indent < resolved_indent:
            if cur_key is not None:
                span_end = pending_start if pending_comments else idx
                while cur_lines and not cur_lines[-1].strip():
                    cur_lines.pop()
                    span_end -= 1
                entries.append((cur_key, cur_start, span_end, cur_lines))
                cur_key = None
                cur_start = -1
                cur_lines = []
            pending_comments = []
            pending_start = -1
            continue

        if cur_indent == resolved_indent and stripped.startswith("#"):
            if not pending_comments:
                pending_start = idx
            pending_comments.append(line)
            continue

        if cur_indent == resolved_indent:
            key = openapi_ops._extract_mapping_key(openapi_ops._strip_inline_comment(stripped))
            if key is not None:
                if cur_key is not None:
                    span_end = pending_start if pending_comments else idx
                    while cur_lines and not cur_lines[-1].strip():
                        cur_lines.pop()
                        span_end -= 1
                    entries.append((cur_key, cur_start, span_end, cur_lines))
                cur_key = key
                cur_start = pending_start if pending_comments else idx
                cur_lines = pending_comments + [line]
                pending_comments = []
                pending_start = -1
                continue

        if pending_comments:
            if cur_key is not None:
                cur_lines.extend(pending_comments)
            pending_comments = []
            pending_start = -1
        if cur_key is not None:
            cur_lines.append(line)

    if cur_key is not None:
        span_end = pending_start if pending_comments else end
        while cur_lines and not cur_lines[-1].strip():
            cur_lines.pop()
            span_end -= 1
        entries.append((cur_key, cur_start, span_end, cur_lines))
    return entries, resolved_indent


def merge_delta(
    target_text: str,
    delta_text: str,
    skip_existing: bool = False,
    replace_existing: bool = False,
) -> tuple[str, list[str]]:
    """将 delta_text 中的 tags / paths / components 增量条目无损合并到 target_text。"""
    target_lines = target_text.replace("\r\n", "\n").splitlines()
    delta_lines = delta_text.replace("\r\n", "\n").splitlines()

    t_step = detect_doc_indent_step(target_lines)
    d_step = detect_doc_indent_step(delta_lines)
    summary: list[str] = []

    # ── 1. 合并 tags ───────────────────────────────────────────
    d_tags = openapi_ops.find_top_block_range(delta_lines, "tags")
    if d_tags:
        delta_tag_entries, d_tag_indent = split_tag_entries(delta_lines, d_tags[0], d_tags[1])
        if delta_tag_entries:
            t_tags = openapi_ops.find_top_block_range(target_lines, "tags")
            if t_tags is None:
                # 目标尚无 tags: 块时，自动插在 paths: 之前（或文件末尾）
                t_paths_pos = openapi_ops.find_top_block_range(target_lines, "paths")
                insert_at = t_paths_pos[0] if t_paths_pos else len(target_lines)
                new_block = ["tags:"]
                for tag_name, tag_block in delta_tag_entries:
                    aligned = reindent_block(tag_block, d_tag_indent, t_step, d_step, t_step)
                    new_block.extend(aligned)
                    summary.append(f"[ADD]  tag: {tag_name}")
                new_block.append("")
                target_lines[insert_at:insert_at] = new_block
            else:
                _expand_empty_header(target_lines, t_tags[0])
                existing_tags, t_tag_indent = split_tag_entries(target_lines, t_tags[0], t_tags[1])
                existing_tag_names = {k for k, _ in existing_tags}
                dst_tag_indent = t_tag_indent if existing_tags else t_step
                to_insert: list[str] = []
                for tag_name, tag_block in delta_tag_entries:
                    if tag_name in existing_tag_names:
                        summary.append(f"[SKIP] tag: {tag_name}")
                    else:
                        to_insert.extend(reindent_block(tag_block, d_tag_indent, dst_tag_indent, d_step, t_step))
                        summary.append(f"[ADD]  tag: {tag_name}")
                if to_insert:
                    target_lines[t_tags[1] : t_tags[1]] = to_insert

    # ── 2. 合并 paths（支持同 path 追加不同 HTTP method）─────────
    d_paths = openapi_ops.find_top_block_range(delta_lines, "paths")
    if d_paths:
        delta_path_entries, d_path_indent = openapi_ops.split_mapping_entries(delta_lines, d_paths[0], d_paths[1])
        if delta_path_entries:
            t_paths = openapi_ops.find_top_block_range(target_lines, "paths")
            if t_paths is None:
                raise ValueError("目标 OpenAPI 缺少顶层 paths: 块")
            _expand_empty_header(target_lines, t_paths[0])

            for path_key, path_block in delta_path_entries:
                # 每次修改后刷新目标 paths 范围与条目 span
                t_paths = openapi_ops.find_top_block_range(target_lines, "paths")
                assert t_paths is not None
                t_path_entries, detected_t_path_indent = _split_block_entries_with_spans(
                    target_lines, t_paths[0], t_paths[1]
                )
                t_path_indent = detected_t_path_indent if t_path_entries else t_step
                t_path_map = {k: (s, e, blk) for k, s, e, blk in t_path_entries}

                if path_key not in t_path_map:
                    aligned = reindent_block(path_block, d_path_indent, t_path_indent, d_step, t_step)
                    insert_block = ([""] if t_path_entries else []) + aligned
                    target_lines[t_paths[1] : t_paths[1]] = insert_block
                    summary.append(f"[ADD]  path: {path_key}")
                    continue

                # 同一 path 已存在：下沉到 method / path-item 子键级合并，避免丢弃同 path 新 method
                d_header_idx = 0
                while d_header_idx < len(path_block) and (
                    not path_block[d_header_idx].strip()
                    or path_block[d_header_idx].lstrip().startswith("#")
                ):
                    d_header_idx += 1
                d_sub_entries, d_sub_indent = openapi_ops.split_mapping_entries(
                    path_block, d_header_idx, len(path_block)
                )
                if not d_sub_entries:
                    summary.append(f"[SKIP] path: {path_key}（增量 path 下无子操作）")
                    continue

                for sub_key, sub_block in d_sub_entries:
                    # 重算目标该 path 的最新范围（处理同一 path 下一次合并多个 method 的场景）
                    t_paths = openapi_ops.find_top_block_range(target_lines, "paths")
                    assert t_paths is not None
                    t_path_entries, _ = _split_block_entries_with_spans(
                        target_lines, t_paths[0], t_paths[1], entry_indent=t_path_indent
                    )
                    p_span_start, p_span_end, _ = next(
                        (s, e, blk) for k, s, e, blk in t_path_entries if k == path_key
                    )
                    # 找到 path 键所在真实标题行（跳过前导空行与注释）
                    p_header_idx = p_span_start
                    while p_header_idx < p_span_end and (
                        not target_lines[p_header_idx].strip()
                        or target_lines[p_header_idx].lstrip().startswith("#")
                    ):
                        p_header_idx += 1
                    _expand_empty_header(target_lines, p_header_idx)

                    t_sub_entries, detected_t_sub_indent = _split_block_entries_with_spans(
                        target_lines, p_header_idx, p_span_end
                    )
                    t_sub_indent = detected_t_sub_indent if t_sub_entries else (t_path_indent + t_step)
                    t_sub_map = {k: (s, e, blk) for k, s, e, blk in t_sub_entries}
                    op_label = f"{sub_key.upper()} {path_key}" if sub_key in openapi_ops.HTTP_METHODS else f"{path_key}.{sub_key}"
                    aligned_sub = reindent_block(sub_block, d_sub_indent, t_sub_indent, d_step, t_step)

                    if sub_key not in t_sub_map:
                        target_lines[p_span_end:p_span_end] = aligned_sub
                        summary.append(f"[ADD]  operation: {op_label}")
                        continue

                    old_s, old_e, old_blk = t_sub_map[sub_key]
                    is_same = normalize_block_for_compare(old_blk, t_step) == normalize_block_for_compare(
                        sub_block, d_step
                    )
                    if is_same:
                        if skip_existing or replace_existing:
                            summary.append(f"[SKIP-SAME] operation: {op_label}")
                        else:
                            raise ValueError(
                                f"目标 OpenAPI 已存在相同定义 {op_label}（幂等重跑请加 --skip-existing）"
                            )
                    elif replace_existing:
                        target_lines[old_s:old_e] = aligned_sub
                        summary.append(f"[UPDATE] operation: {op_label}")
                    else:
                        raise ValueError(
                            f"目标 OpenAPI 已存在 {op_label} 且与增量内容存在差异！"
                            "为防静默丢失契约变更已阻断（确认需覆盖既有定义请加 --replace-existing，或手工合并）"
                        )

    # ── 3. 合并 components 下全部 9 类标准子段 ──────────────────
    d_comp = openapi_ops.find_top_block_range(delta_lines, "components")
    if d_comp:
        for sec in openapi_ops.COMPONENT_SECTIONS:
            d_sec_info = openapi_ops.find_sub_block_range(delta_lines, d_comp[0], d_comp[1], sec)
            if not d_sec_info:
                continue
            d_sec_start, d_sec_end, _ = d_sec_info
            delta_entries, d_entry_indent = openapi_ops.split_mapping_entries(delta_lines, d_sec_start, d_sec_end)
            if not delta_entries:
                continue

            t_comp = openapi_ops.find_top_block_range(target_lines, "components")
            if t_comp is None:
                if target_lines and target_lines[-1].strip():
                    target_lines.append("")
                target_lines.append("components:")
                t_comp = (len(target_lines) - 1, len(target_lines))
            else:
                _expand_empty_header(target_lines, t_comp[0])

            t_sec_info = openapi_ops.find_sub_block_range(target_lines, t_comp[0], t_comp[1], sec)
            if t_sec_info is None:
                sec_indent = openapi_ops.detect_child_indent(target_lines, t_comp[0], t_comp[1], parent_indent=0) or t_step
                entry_indent = sec_indent + t_step
                new_sec_block = ["", f"{' ' * sec_indent}{sec}:"]
                for key, block in delta_entries:
                    aligned = reindent_block(block, d_entry_indent, entry_indent, d_step, t_step)
                    new_sec_block.extend(aligned)
                    summary.append(f"[ADD]  components.{sec}: {key}")
                target_lines[t_comp[1] : t_comp[1]] = new_sec_block
                continue

            for key, block in delta_entries:
                # 逐条重算目标 section 区间，支持同 section 内安全原地替换与追加
                t_comp = openapi_ops.find_top_block_range(target_lines, "components")
                assert t_comp is not None
                t_sec_info = openapi_ops.find_sub_block_range(target_lines, t_comp[0], t_comp[1], sec)
                assert t_sec_info is not None
                t_sec_start, t_sec_end, t_sec_indent = t_sec_info
                _expand_empty_header(target_lines, t_sec_start)

                t_entries, detected_entry_indent = _split_block_entries_with_spans(
                    target_lines, t_sec_start, t_sec_end
                )
                t_entry_indent = detected_entry_indent if t_entries else (t_sec_indent + t_step)
                t_entry_map = {k: (s, e, blk) for k, s, e, blk in t_entries}
                aligned = reindent_block(block, d_entry_indent, t_entry_indent, d_step, t_step)

                if key not in t_entry_map:
                    insert_block = ([""] if t_entries else []) + aligned
                    target_lines[t_sec_end:t_sec_end] = insert_block
                    summary.append(f"[ADD]  components.{sec}: {key}")
                    continue

                old_s, old_e, old_blk = t_entry_map[key]
                is_same = normalize_block_for_compare(old_blk, t_step) == normalize_block_for_compare(block, d_step)
                if is_same:
                    summary.append(f"[SKIP-SAME] components.{sec}: {key}")
                elif replace_existing:
                    target_lines[old_s:old_e] = aligned
                    summary.append(f"[UPDATE] components.{sec}: {key}")
                elif skip_existing:
                    summary.append(
                        f"[WARN-SKIP-DIFF] components.{sec}: {key}（与目标定义存在差异，已按 --skip-existing 保留既有定义，请人工核对）"
                    )
                else:
                    raise ValueError(
                        f"目标 OpenAPI 已存在 components.{sec}.{key} 且与增量定义存在差异！"
                        "为防静默丢失字段演进已阻断（确认覆盖请加 --replace-existing，仅保留既有定义请加 --skip-existing）"
                    )

    merged_text = "\n".join(target_lines).rstrip("\n") + "\n"
    return merged_text, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OpenAPI 3.0.3 确定性增量合并与全量校验工具")
    parser.add_argument("--target", required=True, help="目标主 OpenAPI YAML 文件路径")
    parser.add_argument("--source", help="增量来源（推荐独立 .yaml 或 `-` 标准输入；也兼容含 YAML 代码块的 .md）")
    parser.add_argument("--check-only", action="store_true", help="仅校验目标 OpenAPI，不执行合并")
    conflict = parser.add_mutually_exclusive_group()
    conflict.add_argument(
        "--skip-existing",
        action="store_true",
        help="遇到同定义的既有 operation 幂等跳过，遇到有差异的既有 component 保留原样并告警（有差异的既有 operation 仍阻断）",
    )
    conflict.add_argument(
        "--replace-existing",
        action="store_true",
        help="遇到已存在且有差异的 operation 或 component 时原地替换为增量定义（用于显式契约演进）",
    )
    parser.add_argument("--write", action="store_true", help="将合并结果落盘（默认 dry-run 预演）")
    args = parser.parse_args(argv)

    target_path = pathlib.Path(args.target)
    if not target_path.exists():
        print(f"[ERROR] 目标文件不存在: {target_path}", file=sys.stderr)
        return 1

    target_text = target_path.read_text(encoding="utf-8")

    if args.check_only:
        errors, stats = openapi_ops.validate_openapi_text(target_text, str(target_path))
        if errors:
            for err in errors:
                print(f"[FAIL] {err}", file=sys.stderr)
            return 1
        print(
            f"[OK] OpenAPI 校验通过: {target_path} "
            f"(operations={stats['operations']}, schemas={stats['schemas']}, "
            f"examples={stats['examples']}, refs={stats['refs']}, dangling=0)"
        )
        return 0

    if not args.source:
        print("[ERROR] 未指定 --source（若仅做校验请加 --check-only）", file=sys.stderr)
        return 1

    try:
        delta_text = extract_delta_yaml(args.source)
        merged_text, summary = merge_delta(
            target_text,
            delta_text,
            skip_existing=args.skip_existing,
            replace_existing=args.replace_existing,
        )
    except ValueError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    errors, stats = openapi_ops.validate_openapi_text(merged_text, str(target_path))
    for item in summary:
        print(item)
    if errors:
        for err in errors:
            print(f"[FAIL] {err}", file=sys.stderr)
        return 1

    if args.write:
        with open(target_path, "w", encoding="utf-8", newline="\n") as fh:      # 兼容 Python 3.9（write_text 的 newline 参数要 3.10）
            fh.write(merged_text)
        print(
            f"[OK] 已合并落盘: {target_path} "
            f"(operations={stats['operations']}, schemas={stats['schemas']}, "
            f"examples={stats['examples']}, refs={stats['refs']}, dangling=0)"
        )
    else:
        print(
            f"[DRY-RUN OK] 预演通过（未改文件，加 --write 落盘）: "
            f"operations={stats['operations']}, schemas={stats['schemas']}, "
            f"examples={stats['examples']}, refs={stats['refs']}, dangling=0"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
