#!/usr/bin/env python3
"""工作区成员发现、目标与技能定位。只读，不运行成员项目中的代码。"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

IGNORE = {"node_modules", "target", "build", "dist", "out", "vendor", "__pycache__"}
LINES = ("backend", "frontend")


def local(path: Path) -> Path:
    if path.resolve() != path:
        raise ValueError(f"路径经过链接或重定向：{path}")
    return path


def record(project: Path) -> dict:
    data = json.loads(local(project / ".ai-native/onboard.json").read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not isinstance(data.get("lines"), list) or not data["lines"] or any(
            line not in LINES for line in data["lines"]):
        raise ValueError("接入记录缺少有效工作流线")
    if not local(project / "AGENTS.md").is_file():
        raise ValueError("缺少项目入口 AGENTS.md")
    return data


def list_members(root: Path) -> None:
    def skipped(error):
        print(f"[WARN] 跳过不可读目录：{error}")

    count = 0
    for base, dirs, files in os.walk(root, onerror=skipped):
        project = Path(base)
        marked = ".ai-native" in dirs
        repo = ".git" in dirs or ".git" in files
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in IGNORE
                         and not (project / d).is_symlink() and (project / d).resolve() == project / d)
        if not marked or not (project / ".ai-native/onboard.json").exists():
            if repo and project != root:
                dirs[:] = []
            continue
        dirs[:] = []
        key = project.relative_to(root).as_posix()
        try:
            state = record(project)
            flag = "候选" if ready(state) else "待核实"
            print(f"[{flag}] {key}  {','.join(state['lines'])}  {state.get('name', '')}")
            count += 1
        except (OSError, ValueError, RuntimeError) as exc:
            print(f"[WARN] {key}：{exc}")
    if not count:
        print("[WARN] 暂未找到可识别的成员，请核对项目接入和工作区位置。")


def ready(state: dict) -> bool:
    return bool(state.get("confirmed") and not state.get("pending") and not state.get("standard_errors"))


def git(project: Path, *args: str) -> str:
    result = subprocess.run(["git", "-C", str(project), *args], capture_output=True,
                            encoding="utf-8", errors="replace")
    return result.stdout.strip() if result.returncode == 0 else ""


def route(root: Path, key: str, line: str, skill: str | None, branch: str | None) -> None:
    if (not key or Path(key).anchor or "\\" in key or ":" in key
            or any(part in ("", ".", "..") for part in key.split("/"))):
        raise ValueError("使用工作区内的完整相对目录，分隔符用 /")
    project = local(root / key)
    state = record(project)
    if not ready(state):
        raise ValueError("项目接入未确认或有待决事项，请先核实接入状态")
    if line not in state["lines"]:
        raise ValueError(f"未接入 {line}")
    base = project / "AI-Native" / line
    files = [project / "AGENTS.md", base / "architecture/system-landscape.md", base / "rules/execution-cadence.md"]
    if "AGENTS.ai-native.md" in files[0].read_text(encoding="utf-8"):
        files.insert(1, project / "AGENTS.ai-native.md")
    if skill:
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", skill):
            raise ValueError("技能名无效")
        files.append(base / "skills" / skill / "SKILL.md")
    for path in files:
        if not local(path).is_file():
            raise ValueError(f"缺少 {path}")
    top = git(project, "rev-parse", "--show-toplevel")
    if not top and (project / ".git").exists():
        raise ValueError("无法核实 Git 工作树")
    if top and Path(top).resolve() != project:
        raise ValueError(f"Git 根与目标项目不一致：{top}")
    active = git(project, "symbolic-ref", "--short", "-q", "HEAD") if top else ""
    if branch and branch != active:
        raise ValueError(f"分支不符：预期 {branch}，实际 {active or '无活动分支'}")
    print(f"项目根：{project}\n工作流：{line} @ {state.get('template_rev') or '版本待核实'}")
    head = git(project, "rev-parse", "--verify", "HEAD") if top else ""
    print(f"分支：{active or '无活动分支'}，HEAD：{head or '无提交或无 Git 根'}")
    print(*files, sep="\n")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="command")
    listing = commands.add_parser("list")
    listing.add_argument("--root", type=Path, help="接入时由模板指定工作区")
    target = commands.add_parser("route")
    target.add_argument("member")
    target.add_argument("line", choices=LINES)
    target.add_argument("skill", nargs="?")
    target.add_argument("--branch", help="预期写入分支")
    args = parser.parse_args()
    script = Path(__file__).resolve()
    if args.command == "list" and args.root:
        return list_members(args.root.resolve(strict=True))
    if script.parents[2].name != "skills":
        raise ValueError("请使用工作区已分发的协调技能脚本")
    root = script.parents[4]  # <root>/<agent>/skills/workspace-coordination/scripts/members.py
    if args.command == "list":
        list_members(root)
    else:
        route(root, args.member, args.line, args.skill, args.branch)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(f"[ERROR] {exc}")
