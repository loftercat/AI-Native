#!/usr/bin/env python3
"""接入回归：在临时目录里按固定场景跑 scripts/onboard.py，逐项检查结果（纯标准库）。

    python3 tests/onboarding/run.py                       # 用当前解释器
    python3 tests/onboarding/run.py --python python3.9    # 指定解释器（macOS 自带的是 3.9，必须过）
    python3 tests/onboarding/run.py --keep                # 保留临时目录，便于排查
    python3 tests/onboarding/run.py --only 新仓          # 只跑名字里含这几个字的场景

指定的解释器会同时作为子进程里的 python3 / python（校验器、epic_registry 等都用它），所以一次就能验证整条链路在该版本下能不能跑。
退出码非 0 = 有检查没过。场景和检查项写在本文件里，改接入流程时同步加场景，不要删旧场景。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
FIX = HERE / "fixtures"
TPL = HERE.parents[1]                       # 模板仓根
ONBOARD = TPL / "scripts" / "onboard.py"
BASE_COORD = "com.example.platform:demo-parent"
TBD_MARK = "[TBD]"

results: list[tuple[str, str, bool, str]] = []


def check(scene: str, name: str, ok: bool, detail: str = "") -> bool:
    results.append((scene, name, bool(ok), detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"：{detail}" if detail and not ok else ""))
    return bool(ok)


class Runner:
    def __init__(self, python: str, root: pathlib.Path):
        self.root = root
        real = shutil.which(python) or python
        self.bin = root / "_bin"
        self.bin.mkdir(parents=True, exist_ok=True)
        for n in ("python3", "python"):
            link = self.bin / n
            if not link.exists():
                link.symlink_to(real)
        self.env = dict(os.environ, PATH=f"{self.bin}{os.pathsep}{os.environ.get('PATH', '')}",
                        PYTHONDONTWRITEBYTECODE="1", PYTHONIOENCODING="utf-8",
                        AI_NATIVE_MVN="none")      # 回归不联网：不让接入脚本调本机 mvn（基座文档包场景里单独打开）
        self.env.pop("CLAUDECODE", None)
        self.env.pop("AI_NATIVE_BASE_ARTIFACT", None)
        self.version = subprocess.run([str(self.bin / "python3"), "--version"], capture_output=True, text=True).stdout.strip()

    def run(self, args: list[str], cwd: pathlib.Path | None = None) -> tuple[int, str]:
        r = subprocess.run(args, cwd=cwd, env=self.env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return r.returncode, r.stdout + r.stderr

    def onboard(self, *args: str, cwd: pathlib.Path | None = None) -> tuple[int, str]:
        return self.run([str(self.bin / "python3"), str(ONBOARD), *args], cwd=cwd)

    def project_cmd(self, project: pathlib.Path, *args: str) -> tuple[int, str]:
        return self.run([str(self.bin / "python3"), "AI-Native/scripts/onboard.py", *args], cwd=project)


# ───────────── 工具 ─────────────
def rd(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8") if p.is_file() else ""


def landscape(project: pathlib.Path) -> str:
    return rd(project / "AI-Native" / "backend" / "architecture" / "system-landscape.md")


def row(text: str, prefix: str) -> str:
    for l in text.splitlines():
        if l.startswith(prefix):
            return l
    return ""


def no_crash(scene: str, rc: int, out: str, what: str) -> bool:
    return check(scene, f"{what}：正常退出、没有堆栈", rc in (0, 2) and "Traceback" not in out,
                 out[-600:] if "Traceback" in out or rc not in (0, 2) else "")


def abs_paths(obj) -> list[str]:
    bad = []
    if isinstance(obj, dict):
        for v in obj.values():
            bad += abs_paths(v)
    elif isinstance(obj, list):
        for v in obj:
            bad += abs_paths(v)
    elif isinstance(obj, str) and (obj.startswith("/") or re.match(r"^[A-Za-z]:[\\/]", obj) or obj.startswith("~")):
        bad.append(obj)
    return bad


def committed_state_clean(scene: str, project: pathlib.Path) -> None:
    st = project / ".ai-native" / "onboard.json"
    data = json.loads(rd(st) or "{}")
    bad = abs_paths(data)
    check(scene, "入库的状态文件里没有本机绝对路径", not bad, "、".join(bad))


def fill_conventions(src: pathlib.Path, dst: pathlib.Path, extra: dict[str, str] | None = None) -> None:
    """复制技术约定样例；extra 按「（键）」填第一部分里当前模板新增的行（旧样例里没有的行会被跳过）。"""
    s = rd(src)
    for k, v in (extra or {}).items():
        s = re.sub(r"(\| [^|\n]*（" + re.escape(k) + r"） \| )\s*(\|)", lambda m: m.group(1) + v + " " + m.group(2), s)
    dst.write_text(s, encoding="utf-8")


def with_template_rows(conv: pathlib.Path, dst: pathlib.Path, answers: dict[str, str]) -> bool:
    """用当前模板重建一份技术约定：旧样例里已有的答案照搬，再按 answers 填当前模板才有的行。返回当前模板是否有这些行。"""
    tpl = rd(TPL / "templates" / "项目技术约定模板.md")
    old = rd(conv)
    has = all(f"（{k}）" in tpl for k in answers)
    out = []
    for line in tpl.splitlines():
        m = re.match(r"^\| ([^|]*（([^（）]+)）) \|\s*\|", line)
        if m and m.group(2) in answers:
            line = line.replace(f"| {m.group(1)} |  |", f"| {m.group(1)} | {answers[m.group(2)]} |", 1)
        elif m:
            o = row(old, f"| {m.group(1)} |")
            if o:
                ans = o.split("|")[2].strip()
                line = line.replace(f"| {m.group(1)} |  |", f"| {m.group(1)} | {ans} |", 1)
        out.append(line)
    dst.write_text("\n".join(out), encoding="utf-8")
    return has


# ───────────── 场景 ─────────────
def scene_glossary(r: Runner) -> None:
    """领域词表：缺资料可接入，只阻断项目词条和模板示例混用。"""
    s, p = "领域词表", r.root / "glossary"
    rc, out = r.onboard("--target", str(p), "--lines", "frontend", "--frontend-platform", "web", "--agent", "none")
    warn = "[WARN] frontend 领域词表"
    check(s, "新装仅提醒，保留自动确认", rc == 0 and warn in out
          and "confirmed" in json.loads(rd(p / ".ai-native/onboard.json")), out[-500:])
    f = p / "AI-Native/frontend/glossary/domain-glossary.md"
    template = rd(f)
    terms = ("# 预约系统\n\n## 预约管理（来源 需求 V1 §1）\n\n"
             "术语 | 英文 | 定义\n---|---|---\n预约单 | | 用户申请，查询 /bookings/{id}，结果 成功\\|失败\n")
    header = terms.rsplit("预约单", 1)[0]
    pending = header + "| [待确认] | | |\n| [TBD] | | |\n| — | | |\n| | | |\n"
    for name, content in (("文件缺失", None), ("空文件", ""), ("只有表头", header),
                          ("空值与待确认行", pending), ("模板含占位行", template + "\n" + pending),
                          ("模板仅补充来源", template + "\n| 版本 | 来源 |\n|---|---|\n| V1 | 需求 |\n"),
                          ("仅说明示例", "<!--\n" + terms + "-->\n~~~\n" + terms + "~~~\n")):
        if content is None:
            f.unlink()
        else:
            f.write_text(content, encoding="utf8")
        rc, out = r.project_cmd(p, "check")
        check(s, name + "仅提醒", rc == 0 and warn in out, out[-500:])
    f.write_text(template + "\n" + terms, encoding="utf8")
    rc, out = r.project_cmd(p, "check")
    check(s, "项目词条混入示例须清理", rc == 1 and "[FAIL] frontend 领域词表" in out, out[-500:])
    terms += "\n## 状态机\n\n| 状态 | 前置 |\n|---|---|\n| 作废 | [待确认] |\n"
    f.write_text(terms, encoding="utf8")
    rc, out = r.project_cmd(p, "confirm")
    check(s, "来源写在章节、英文未定和待核状态不阻断", rc == 0 and warn not in out, out[-500:])
    rc, out = r.onboard("--target", str(p), "--lines", "backend", "--agent", "none", "--arch", "monolith",
                        "--base", str(FIX / "base/demo-platform"), "--conventions", str(FIX / "conv-v1.md"))
    check(s, "追加后端仅提醒新增线", rc == 0 and "[WARN] backend 领域词表" in out
          and warn not in out and rd(f) == terms, out[-500:])
    be = p / "AI-Native/backend"
    (be / "glossary/domain-glossary.md").unlink()
    _git_commit_all(p)
    rc, out = r.onboard("upgrade", "--target", str(p), "--apply")
    check(s, "升级保留项目词表且不补回已删文件", rc == 0 and rd(f) == terms
          and not (be / "glossary/domain-glossary.md").exists(), out[-500:])
    f.unlink()
    for root in (be, f.parents[1]):
        (root / "architecture/links.md").write_text(
            "[相对路径](../glossary/domain-glossary.md) [线根路径](glossary/domain-glossary.md)\n", encoding="utf8")
    rc, out = r.project_cmd(p, "check")
    check(s, "升级后两线缺词表及相应链接仅提醒", rc == 0 and "[WARN] backend 领域词表" in out and warn in out, out[-500:])
    for root in (be, f.parents[1]):
        (root / "rules/broken.md").write_text("[断链](../glossary/missing.md)\n", encoding="utf8")
    rc, out = r.project_cmd(p, "check")
    check(s, "两线其他断链照常阻断", rc == 1 and out.count("missing.md") == 2, out[-500:])


def scene_neighbor(r: Runner) -> None:
    """新仓 + 技术约定（第一版格式）+ 相邻老仓继承基座：本次实跑 v2 的组合。"""
    s = "新仓+技术约定+相邻基座"
    ws = r.root / "neighbor"
    shutil.copytree(FIX / "base" / "demo-platform", ws / "demo-platform")
    shutil.copytree(FIX / "old-app", ws / "old-app")
    new = ws / "new-app"
    new.mkdir(parents=True)
    shutil.copy(FIX / "conv-v1.md", ws / "conv.md")
    rc, out = r.onboard("--target", str(new), "--agent", "claude", "--conventions", str(ws / "conv.md"))
    no_crash(s, rc, out, "接入")
    user_part = out.split("【给 AI】")[0]
    check(s, "基座是从相邻项目推断的：先核实，不自动确认",
          "依赖的基座" in user_part and "待核实的候选" in user_part and "【自动确认】" not in out, user_part[-400:])
    check(s, "推断的基座还没写进项目事实", "base_coord\"" not in rd(new / ".ai-native" / "onboard.json"))
    check(s, "不再让用户回「对」", "「对」" not in out.split("【给 AI】")[0])
    check(s, "架构形态的来源写技术约定，不写「来自代码」", "单体" in out and "来自代码" not in out.split("【给 AI】")[0])
    check(s, "技术约定复制进项目 docs/技术约定.md", (new / "docs" / "技术约定.md").is_file())
    check(s, "第一版格式的技术约定能解析（选型标「来自你的技术约定」）", out.count("来自你的技术约定") >= 4)
    check(s, "模板仓自己的回归用例没装进项目", not (new / "AI-Native" / "tests").exists())
    check(s, "按技术约定装单体那一套", "单体架构" in rd(new / "AI-Native/backend/skills/high-level-design/SKILL.md"))
    bi = rd(new / "AI-Native/backend/standards/base-integration.md")
    check(s, "找到相邻基座，基座接入规范切到「适用」", "状态：适用" in bi or "（项目规范接管）" in bi)
    text = landscape(new)
    for label in ("| 统一响应 |", "| 错误码 / 异常 |", "| 对外响应形态 |"):
        line = row(text, label)
        check(s, f"画像 {label.strip('| ')} 反引号配对", line.count("`") % 2 == 0, line)
    ver = row(text, "| 版本属性 |")
    check(s, "画像 §3.7「版本属性」写基座坐标而不是目录名", BASE_COORD in ver or "demo-platform" not in ver, ver)
    check(s, "接入摘要和画像里不出现公司专属字样 xlzt", "xlzt" not in out.lower() and "xlzt" not in text.lower())
    redis = row(text, "| Redis")
    check(s, "技术约定里写的 [待补] 当成未定（§3.10 记 [TBD]）", "[TBD]" in redis and "[待补]" not in redis, redis)
    e6 = row(text, "| **E-6** |")
    check(s, "第三部分登记的 XXL-JOB 对应到 E-6，不再留在 §3.10", "XXL" in e6 and not row(text, "| XXL-JOB"), e6[-120:])
    rc, out = r.project_cmd(new, "confirm", "--accept", "基座")
    no_crash(s, rc, out, "confirm")
    check(s, "confirm 自检通过", "RESULT: PASSED" in out, out[-400:])
    check(s, "自检通过后先指向接入审查，再给出收尾提示",
          0 <= out.find("RESULT: PASSED") < out.find("ONBOARDING.md 第 4 步") < out.find("2. 提交")
          and "独立审查" in out and "审查通过" not in out, out[-600:])
    check(s, "技术约定兼作接管来源时提交提示只列一次", row(out, "  2. 提交").count("docs/技术约定.md") == 1)
    check(s, "结尾四件事，开新会话是必做的一步并给出第一句话", "1. 结果" in out and "2. 提交" in out and "3. 下一步怎么开口" in out
          and "4. 开一个新会话" in out and "journey-scenario-design" in out.split("4. 开一个新会话")[-1])
    check(s, "依赖基座：验收清单提示首个 Epic 概设前做基座接入冒烟", "基座接入冒烟" in out.split("== 接入验收")[-1])
    bi = rd(new / "AI-Native/backend/standards/base-integration.md")
    check(s, "基座接入规范带基座事实表和基座接入冒烟两节", "## 基座事实表" in bi and "## 基座接入冒烟" in bi)
    check(s, "用户认可后，推断的基座坐标记进项目事实", BASE_COORD in rd(new / ".ai-native" / "onboard.json"))
    text = landscape(new)
    stack = "\n".join(l for l in text.splitlines() if l.startswith(("| 开发语言 |", "| 核心框架 |", "| 数据访问（ORM） |")))
    check(s, "核心栈：Java 与 Spring Boot 版本读自基座 POM，ORM 只指向 P-3", "`21`" in stack and "`4.1.3`" in stack
          and "见 §5.4 P-3" in stack and TBD_MARK not in stack, stack)
    check(s, "§3.7 分页取基座的一对类", "PageReq" in row(text, "| 分页 |") and "PageResp" in row(text, "| 分页 |"), row(text, "| 分页 |"))
    dep = row(text, "| 依赖坐标 |")
    check(s, "§3.7 依赖坐标：锚点类所在模块、技术约定点名的、基座画像列出的都带上",
          all(f"com.example.platform:{a}" in dep for a in ("demo-common", "demo-starter-http", "demo-starter-web")) and "demo-parent" not in dep, dep)
    check(s, "§3.7 成功判据取自对外响应形态", "code == 0" in row(text, "| 成功判据 |"), row(text, "| 成功判据 |"))
    check(s, "§5.1 测试栈读自基座 BOM", "JUnit 5" in row(text, "| 测试 |") and "Testcontainers" in row(text, "| 测试 |"), row(text, "| 测试 |"))
    check(s, "验收清单不再说成功判据要等用到时问", "成功判据" not in out.split("== 接入验收")[-1], out[-500:])
    committed_state_clean(s, new)
    rc, out = r.project_cmd(new, "confirm", "--set", "架构形态=微服务", "--set", "P-2=RestClient（HTTPS）")
    check(s, "确认时改结构：新摘要没有要问的就接着确认，输出不自相矛盾",
          rc == 0 and out.count("RESULT: PASSED") == 1 and "[未确认]" not in out and "[HOLD]" not in out
          and "| 服务 | 服务标识（简称）" in landscape(new), out[-300:])


def scene_alone(r: Runner) -> None:
    """机器上只有新仓：基座只能靠技术约定里写的坐标 + 用户给的位置。"""
    s = "只有新仓+技术约定写基座坐标"
    ws = r.root / "alone"
    new = ws / "new-app"
    new.mkdir(parents=True)
    has_row = with_template_rows(FIX / "conv-v1.md", ws / "conv.md", {"基座": BASE_COORD, "E-2": "RocketMQ 5"})
    if not check(s, "模板第一部分有「基座」一行", has_row):
        return
    rc, out = r.onboard("--target", str(new), "--agent", "none", "--conventions", str(ws / "conv.md"))
    no_crash(s, rc, out, "接入")
    check(s, "没找到基座仓时明确说出坐标并要位置，而不是悄悄退回预设",
          BASE_COORD in out and ("没找到" in out or "找不到" in out), out[-500:])
    shutil.copytree(FIX / "base" / "demo-platform", r.root / "elsewhere" / "deep" / "demo-platform")
    rc, out = r.onboard("--target", str(new), "--agent", "none", "--base", str(r.root / "elsewhere" / "deep" / "demo-platform"))
    no_crash(s, rc, out, "带 --base 重跑")
    check(s, "技术约定写了坐标、用户给了位置：全是用户写的和读到的，自动确认", "【自动确认】" in out and "RESULT: PASSED" in out, out[-300:])
    bi = rd(new / "AI-Native/backend/standards/base-integration.md")
    check(s, "带上位置后基座接入规范切到「适用」", "状态：适用" in bi)
    check(s, "基座接入规范第一行预填技术约定里的坐标", BASE_COORD in bi)
    check(s, "技术约定第三部分固定行的答案写进 E-2", "RocketMQ 5" in row(landscape(new), "| **E-2** |"), row(landscape(new), "| **E-2** |")[-120:])
    committed_state_clean(s, new)
    local = new / ".ai-native" / "local.json"
    check(s, "本机位置存在 .ai-native/local.json", "demo-platform" in rd(local))
    check(s, "local.json 写进 .gitignore", "local.json" in rd(new / ".gitignore") + rd(new / ".ai-native" / ".gitignore"))
    rc, out = r.project_cmd(new, "draft")
    no_crash(s, rc, out, "项目里重跑 draft")
    check(s, "重跑 draft 仍能找到基座（读本机位置）", "状态：适用" in rd(new / "AI-Native/backend/standards/base-integration.md")
          and "预设" not in "".join(l for l in out.splitlines() if "数据访问" in l), out[-300:])
    conv = new / "docs" / "技术约定.md"
    conv.write_text(re.sub(r"(（基座） \| )[^|]*(\|)", lambda m: m.group(1) + "无 " + m.group(2), rd(conv)), encoding="utf-8")
    rc, out = r.project_cmd(new, "draft")
    no_crash(s, rc, out, "技术约定改成「无」后重跑 draft")
    check(s, "技术约定改成「无」后不再用记下的基座", "**状态：不适用**" in rd(new / "AI-Native/backend/standards/base-integration.md")
          and "base_coord" not in rd(new / ".ai-native" / "onboard.json"), out[-300:])


def scene_existing(r: Runner) -> None:
    s = "存量项目+中间件"
    p = r.root / "existing"
    shutil.copytree(FIX / "existing", p)
    rc, out = r.onboard("--target", str(p), "--agent", "none")
    no_crash(s, rc, out, "接入")
    text = landscape(p)
    check(s, "存量项目的选型是从代码推断的：先查依据，不自动确认",
          "待核实的候选" in out and "【自动确认】" not in out, out[-300:])
    check(s, "仍有待决项时不提示送审或提交", "ONBOARDING.md 第 4 步" not in out and "2. 提交" not in out)
    check(s, "依赖扫描把 Redis 登记进 §3.10", bool(row(text, "| Redis")))
    check(s, "Kafka 对应到已有选型项 E-2，不进 §3.10", not row(text, "| Kafka") and "E-2" in out)
    rc, out = r.project_cmd(p, "confirm", "--set", "P-3=ORM: MyBatis-Plus；主键: 自增；删除: 软删",
                            "--set", "对外响应形态=统一包装体", "--set", "内部调用响应形态=同一包装体由调用层解包",
                            "--set", "下游错误码策略=透传", "--set", "统一响应=com.example.R",
                            "--set", "错误码 / 异常=com.example.BizException", "--set", "P-2跨系统=无",
                            "--accept", "架构形态,P-1")
    no_crash(s, rc, out, "confirm")
    check(s, "confirm 自检通过", "RESULT: PASSED" in out, out[-400:])
    check(s, "§二 职责待补时保留提醒", "有 1 个服务 / 模块的「职责」还是 [TBD]" in out, out[:600])
    profile = p / "AI-Native/backend/architecture/system-landscape.md"
    confirmed = landscape(p)
    filled = re.sub(r"职责：`\[TBD\]` \|.*", "职责：提供业务接口 | [TBD] | [TBD] |", confirmed)
    profile.write_text(filled, encoding="utf-8")
    rc, out = r.project_cmd(p, "check")
    check(s, "§二 端口和契约路径待定不报职责缺失",
          rc == 0 and "「职责」还是 [TBD]" not in out, out[:600])
    check(s, "单独 check 只报告自检，不宣告审查通过或要求重新派发",
          "ONBOARDING.md 第 4 步" in out and "仅查看" in out and "审查通过" not in out, out[-550:])
    first = row(filled, "| 制品 |")
    broken = filled.replace(first, first + "\n" + first.replace("`", ""))
    profile.write_text(broken, encoding="utf-8")
    rc, out = r.project_cmd(p, "check")
    check(s, "单体制品标识去掉反引号后仍应唯一", rc == 1 and "标识" in out and "重复" in out)
    profile.write_text(confirmed, encoding="utf-8")
    for script in ("epic_registry.py --write", "gen_code_map.py --write"):
        rc, out = r.run([str(r.bin / "python3"), *f"AI-Native/backend/scripts/{script}".split()], cwd=p)
        check(s, f"{script.split()[0]} 能写文件", rc == 0 and "Traceback" not in out, out[-300:])
    committed_state_clean(s, p)


def scene_empty(r: Runner) -> None:
    s = "空目录无技术约定"
    p = r.root / "empty" / "solo"
    p.mkdir(parents=True)
    rc, out = r.onboard("--target", str(p), "--agent", "none", "--base", "none")
    no_crash(s, rc, out, "接入")
    check(s, "没有依据时问单体还是微服务", "单体还是微服务" in out)
    rc, out = r.project_cmd(p, "confirm", "--set", "P-1=单仓库多服务；发布模式: unified", "--set", "P-3=ORM: MyBatis-Plus；主键: UUID；删除: 状态作废")
    rc, out = r.project_cmd(p, "confirm", "--set", "架构形态=单体")
    check(s, "切换架构保留仍适用的用户答复", "UUID" in row(landscape(p), "| **P-3** |") and
          "P-3" not in json.loads(rd(p / ".ai-native/onboard.json"))["pending"], out[-280:])
    no_crash(s, rc, out, "回答单体")
    check(s, "换结构时不会一边说「接入完成」一边说「未确认」", not ("接入好了" in out and "[未确认]" in out), out[-300:])
    r.project_cmd(p, "draft", "--quiet")
    state = json.loads(rd(p / ".ai-native/onboard.json"))
    check(s, "受部署边界影响的原答复保留待核，重复起草不跳过", state["pending"].get("P-1") == "conflict"
          and "单仓库多服务" in row(landscape(p), "| **P-1** |"))
    rc, out = r.project_cmd(p, "confirm", "--set", "P-1=单仓多模块；发布模式: unified", "--accept", "P-2,对外响应形态,内部调用响应形态,下游错误码策略")
    check(s, "换成单体后 confirm 自检通过", "RESULT: PASSED" in out, out[-400:])
    check(s, "换成单体那一套", "单体架构" in rd(p / "AI-Native/backend/skills/high-level-design/SKILL.md"))
    committed_state_clean(s, p)


def scene_arch_kept(r: Runner) -> None:
    """技术约定说单体，基座画像的 P-2 不含「进程内」：架构形态不能被基座扫描结果改成微服务。"""
    s = "技术约定定形态+基座不含进程内"
    ws = r.root / "archkept"
    shutil.copytree(FIX / "base" / "demo-platform", ws / "demo-platform")
    lf = ws / "demo-platform" / "AI-Native/backend/architecture/system-landscape.md"
    lf.write_text(rd(lf).replace("模块间: 进程内调用；跨系统: RestClient（HTTPS）", "OpenFeign（HTTP）"), encoding="utf-8")
    shutil.copytree(FIX / "old-app", ws / "old-app")
    new = ws / "new-app"
    new.mkdir(parents=True)
    rc, out = r.onboard("--target", str(new), "--agent", "none", "--conventions", str(FIX / "conv-v1.md"))
    no_crash(s, rc, out, "接入")
    st = json.loads(rd(new / ".ai-native" / "onboard.json") or "{}")
    check(s, "状态里的架构形态与装上的内容一致（都是单体）",
          st.get("pack") == "monolith" and st.get("arch") in ("modular-monolith", "monolith"), f"arch={st.get('arch')} pack={st.get('pack')}")

    # 先安装，再补充基座位置。宿主没有部署依据，保持未决。
    late = ws / "late"
    late.mkdir()
    r.onboard("--target", str(late), "--agent", "none", "--base", "none")
    shutil.copyfile(FIX / "base/demo-platform/AI-Native/backend/architecture/system-landscape.md", lf)
    rc, out = r.project_cmd(late, "draft", "--base", str(ws / "demo-platform"))
    state = json.loads(rd(late / ".ai-native/onboard.json"))
    check(s, "补充基座不会改变已安装的结构或替宿主决定架构",
          rc == 0 and state["pack"] == state["arch"] == "microservices" and state["arch_open"]
          and "架构形态" in state["pending"] and "模块化单体" not in out, out[-300:])
    legacy = late / ".ai-native/onboard.json"
    state.update({"arch_src": "基座", "arch_open": False})
    state["pending"]["架构形态"] = hashlib.sha256(b"microservices").hexdigest()
    legacy.write_text(json.dumps(state), encoding="utf8")
    rc, out = r.project_cmd(late, "confirm", "--accept", "架构形态")
    check(s, "旧版基座推断不能直接采纳", rc == 2 and "缺少可采纳的候选" in out, out[-300:])
    rc, out = r.project_cmd(late, "draft")
    state = json.loads(rd(legacy))
    check(s, "旧版草稿的架构恢复未决，保留已安装模板", rc == 0 and state["arch_open"] and state["arch_src"] == "默认"
          and state["pending"]["架构形态"] == "open" and state["pack"] == "microservices", out[-300:])
    r.project_cmd(late, "confirm", "--set", "架构形态=微服务", "--source", "架构形态=应用设计 §一")
    state = json.loads(rd(legacy))
    state["arch_src"] = "基座"
    legacy.write_text(json.dumps(state), encoding="utf8")
    rc, out = r.project_cmd(late, "draft")
    state = json.loads(rd(legacy))
    check(s, "旧版已有宿主答复则保留原决定与来源", rc == 0 and state["arch_src"] == "指定"
          and state["decisions"]["架构形态"]["source"] == "应用设计 §一" and "架构形态" not in state["pending"])
    rc, out = r.onboard("--target", str(late), "--agent", "none", "--base", str(ws / "demo-platform"))
    state = json.loads(rd(late / ".ai-native/onboard.json"))
    check(s, "重装复用已确认的宿主架构", rc == 0 and state["arch"] == state["pack"] == "microservices"
          and "架构形态" not in state["pending"] and not state["arch_open"], out[-300:])

    switch = ("--target", str(late), "--arch", "monolith", "--agent", "none", "--preset")
    before = {f: f.read_bytes() for f in late.rglob("*") if f.is_file()}
    rc, out = r.onboard(*switch, "feign-mybatis")
    check(s, "预设与切换目标冲突时不改项目文件", rc != 0 and "预设与宿主架构不符" in out
          and before == {f: f.read_bytes() for f in late.rglob("*") if f.is_file()}, out[-300:])
    rc, out = r.onboard(*switch, "monolith-mybatis")
    check(s, "纠正预设后可以直接重试", rc == 0 and json.loads(rd(legacy))["pack"] == "monolith"
          and "| 类型 | 标识（简称）" in landscape(late), out[-300:])

    supplied = ws / "supplied"
    supplied.mkdir()
    r.onboard("--target", str(supplied), "--agent", "none", "--base", "none")
    conv = supplied / "design.md"
    with_template_rows(FIX / "conv-v1.md", conv, {"架构形态": "微服务", "P-2": "OpenFeign（HTTP）", "基座": "无"})
    rc, out = r.project_cmd(supplied, "draft", "--conventions", str(conv))
    state = json.loads(rd(supplied / ".ai-native/onboard.json"))
    check(s, "后补的项目约定足以确定架构时不重复确认", rc == 0 and state["arch_src"] == "技术约定"
          and not state["arch_open"] and "架构形态" not in state["pending"], out[-400:])


def scene_service_table(r: Runner) -> None:
    """服务表格式、混合入口、手写内容保护。"""
    s = "微服务入口与画像表格"
    p = r.root / "entries"
    p.mkdir()
    rc, out = r.onboard("--target", str(p), "--agent", "none", "--arch", "microservices", "--base", "none")
    ai = p / "AI-Native/backend"
    profile = ai / "architecture/system-landscape.md"
    boundary = rd(ai / "standards/architecture-boundary.md")
    check(s, "入口按实际职责确定，保留独立 BFF 和同服务入口两种写法",
          rc == 0 and "对外 HTTP 只在 BFF" not in rd(p / "AGENTS.md") and "独立 BFF" in boundary
          and "本服务的应用层" in boundary and "内部接口" in boundary)
    original = rd(profile)
    header = row(original, "| 服务 | 服务标识")
    sep = "|:---|---:|:---:|---|---|---|"
    rows = [
        "| 网关 | `edge` | edge/ | [TBD] | — | — |",
        r"| 服务 | orders | orders/ | 对外查询 \| 内部消费 | [TBD] | docs/api/orders/openapi.yaml |",
        "| BFF | app-bff | app/ | 聚合 | 8000 | docs/api/app-bff/openapi.yaml |",
        "| 任务 | worker | worker/ | 异步处理 |  |  |",
    ]
    table = "\n".join([header, sep] + rows)
    valid = re.sub(re.escape(header) + r"(?:\n\|[^\n]*)+", lambda _: table, original, count=1)
    profile.write_text(valid.replace("异步处理", "`[待确认]` 异步处理"), encoding="utf8")
    rc, out = r.project_cmd(p, "confirm", "--accept", "P-1,P-2,P-3,对外响应形态,内部调用响应形态,下游错误码策略")
    check(s, "首行职责可见，混合入口、对齐分隔符、转义竖线与待定端口可通过",
          rc == 0 and "有 1 个服务 / 模块" in out and table in rd(profile) and out.count("== 接入自检 ==") == 1, out[-400:])
    check(s, "确认后移除行内标记并保留末尾空列", row(rd(profile), "| 任务 | worker |") == rows[-1])
    valid = rd(profile)
    for old, new, cause in ((sep + "\n", "", "分隔行"), (sep, "|---|---|", "分隔行"),
                            (rows[1], "\n" + rows[1], "空行"),
                            ("| 8000 |", "|", "6 列"), ("| worker |", "| edge |", "重复"),
                            ("| worker |", "|  |", "缺少服务 / 模块标识")):
        bad = valid.replace(old, new, 1)
        profile.write_text(bad, encoding="utf8")
        rc, out = r.project_cmd(p, "check")
        check(s, f"画像表格错误定位并保留原文（{cause}）", rc == 1 and "画像 §二 第" in out
              and cause in out and "Traceback" not in out and rd(profile) == bad, out[-360:])
        if not new:
            rc, out = r.project_cmd(p, "draft")
            check(s, "缺分隔行时禁止重写数据", rc != 0 and "分隔行" in out and rd(profile) == bad)
            rc, out = r.project_cmd(p, "confirm", "--set", "P-2=RestClient")
            check(s, "确认前检出表格损坏，不覆盖画像", rc == 2 and "分隔行" in out and rd(profile) == bad)
    profile.write_text(valid, encoding="utf8")
    rc, out = r.project_cmd(p, "check")
    check(s, "补回分隔行后通过并保留第一条服务", rc == 0 and "有 1 个服务 / 模块" in out and table in rd(profile))


def scene_template(r: Runner) -> None:
    s = "模板与校验器"
    rc, out = r.onboard("template", "--check")
    check(s, "技术约定模板与问题清单一致", rc == 0, out[-300:])
    for line in ("backend", "frontend"):
        rc, out = r.run(["bash", str(TPL / line / "scripts" / "validate-skills.sh"), "--quiet-tick"])
        check(s, f"{line} 校验器通过", "RESULT: PASSED" in out, out[-300:])


def scene_no_base(r: Runner) -> None:
    """技术约定「基座」写「无」：相邻目录有基座也不拿来用，且不挡接入。"""
    s = "技术约定写不依赖基座"
    ws = r.root / "nobase"
    shutil.copytree(FIX / "base" / "demo-platform", ws / "demo-platform")
    shutil.copytree(FIX / "old-app", ws / "old-app")
    new = ws / "new-app"
    new.mkdir(parents=True)
    if not with_template_rows(FIX / "conv-v1.md", ws / "conv.md", {"基座": "无"}):
        check(s, "模板第一部分有「基座」一行", False)
        return
    rc, out = r.onboard("--target", str(new), "--agent", "none", "--conventions", str(ws / "conv.md"))
    no_crash(s, rc, out, "接入")
    check(s, "不依赖基座：验收清单不提基座接入冒烟", "基座接入冒烟" not in out.split("== 接入验收")[-1])
    check(s, "基座接入规范保持「不适用」", "**状态：不适用**" in rd(new / "AI-Native/backend/standards/base-integration.md"))
    check(s, "没有去读相邻基座", "[基座]" not in out and "demo-platform" not in out, out[-300:])


def scene_legacy_state(r: Runner) -> None:
    """旧格式状态文件（基座仓、模板仓位置写在 onboard.json）：下次运行自动拆到 local.json。"""
    s = "旧状态文件迁移"
    ws = r.root / "legacy"
    shutil.copytree(FIX / "base" / "demo-platform", ws / "far" / "demo-platform")
    new = ws / "new-app"
    new.mkdir(parents=True)
    shutil.copy(FIX / "conv-v1.md", ws / "conv.md")
    rc, out = r.onboard("--target", str(new), "--agent", "none", "--conventions", str(ws / "conv.md"))
    no_crash(s, rc, out, "接入")
    st = new / ".ai-native" / "onboard.json"
    data = json.loads(rd(st))
    data["base"] = str(ws / "far" / "demo-platform")
    data["template"] = str(TPL)
    st.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    (new / ".ai-native" / "local.json").unlink(missing_ok=True)
    rc, out = r.project_cmd(new, "draft")
    no_crash(s, rc, out, "旧状态下重跑 draft")
    committed_state_clean(s, new)
    check(s, "旧的基座位置搬进 local.json 并仍然生效",
          "demo-platform" in rd(new / ".ai-native" / "local.json")
          and "状态：适用" in rd(new / "AI-Native/backend/standards/base-integration.md"))


def _story(e: str, n: str, deps: str, acs: str) -> str:
    return (f"# STORY-{e}-{n}-x\n\n| 字段 | 值 |\n|---|---|\n| 状态 | 草稿 |\n\n## 4. 验收标准（AC）\n\n{acs}\n\n"
            f"## 5. 依赖与追溯\n\n| 类型 | 引用 |\n|---|---|\n| **阻塞依赖 Story** | {deps} |\n"
            f"| **消费方 Story** | `STORY-{e}-099-later` |\n")


def scene_workspace(r: Runner) -> None:
    """工作区：两个同名后端仓和一个前端仓，父目录没有 Git。"""
    s, ws = "工作区", r.root / "workspace demo"
    a, b, web = ws / "a/app", ws / "b/app", ws / "web"
    py = str(r.bin / "python3")
    for p in (a, b, web):
        p.mkdir(parents=True)
        line = "frontend" if p == web else "backend"
        rc, out = r.onboard("--target", str(p), "--agent", "codex", "--lines", line,
                            *(["--frontend-platform", "web"] if p == web else []),
                            "--arch", "monolith", "--base", "none")
        if p != web:
            rc, out = r.project_cmd(p, "confirm", "--set", "P-1=单仓多模块；发布模式: unified",
                                    "--set", "P-3=ORM: MyBatis；主键: UUID；删除: 状态作废",
                                    "--accept", "P-2,对外响应形态,内部调用响应形态,下游错误码策略")
        check(s, f"接入 {p.relative_to(ws)}", rc == 0 and "RESULT: PASSED" in out
              and not (p / "AI-Native/workspace").exists(), out[-380:])
        _git_commit_all(p)
    entry = ws / "AGENTS.md"
    entry.write_text("已有说明\n", encoding="utf8")
    args = ["workspace", "--target", str(ws), "--agent", "codex,claude"]
    rc, out = r.onboard(*args, "--check")
    check(s, "只检查不写", rc == 1 and rd(entry) == "已有说明\n" and not (ws / ".agents").exists())
    rc, out = r.onboard(*args)
    skill = ws / ".agents/skills/workspace-coordination"
    tool = skill / "scripts/members.py"
    check(s, "成员发现、保留入口、父目录不装项目", rc == 0 and all(x in out for x in ("a/app", "b/app", "web"))
          and rd(entry).startswith("已有说明") and "workspace-coordination" in rd(ws / "CLAUDE.md")
          and not (ws / ".ai-native").exists() and not (ws / "AI-Native").exists(), out[-400:])
    before = rd(entry)
    check(s, "重复接入幂等，自检通过", r.onboard(*args)[0] == r.onboard(*args, "--check")[0] == 0
          and before == rd(entry) and not any(r.run(["git", "status", "--porcelain"], cwd=p)[1] for p in (a, b, web)))
    changed = before.replace("先读", "自定义")
    entry.write_text(changed, encoding="utf8")
    check(s, "保留人工修改的入口块", r.onboard(*args)[0] != 0 and rd(entry) == changed)
    entry.write_text(before, encoding="utf8")
    # 第二个工具更新中断后，旧摘要必须仍能证明尚未更新的文件未手改。
    tmp = r.root / "next-template"
    shutil.copytree(TPL / "workspace", tmp / "workspace")
    fresh = tmp / "workspace/workspace-coordination/SKILL.md"
    fresh.write_text(rd(fresh) + "\n更新\n", encoding="utf8")
    upgrade = """import sys, pathlib, os
sys.path.insert(0, sys.argv[1])
import onboard
onboard.AI = pathlib.Path(sys.argv[2])
parent = pathlib.Path(sys.argv[sys.argv.index("--target") + 1])
entry = parent / "AGENTS.md"
before = entry.read_bytes()
real = os.replace
def replace(src, dst):
    if ".claude" in pathlib.Path(dst).parts:
        raise PermissionError("模拟占用")
    return real(src, dst)
os.replace = replace
try:
    onboard.main(sys.argv[3:])
except SystemExit as exc:
    assert "模拟占用" in str(exc)
    print(exc)
else:
    raise AssertionError("未在第二个工具更新时中断")
finally:
    os.replace = real
assert entry.read_bytes() == before
assert ((parent / ".agents/skills/workspace-coordination/SKILL.md").read_bytes()
        != (parent / ".claude/skills/workspace-coordination/SKILL.md").read_bytes())
assert onboard.main(sys.argv[3:]) == 0
assert onboard.main([*sys.argv[3:], "--check"]) == 0
"""
    rc, out = r.run([py, "-c", upgrade, str(TPL / "scripts"), str(tmp), *args])
    check(s, "刷新第二个工具时中断，原命令可重试", rc == 0 and "模拟占用" in out
          and rd(skill / "SKILL.md") == rd(ws / ".claude/skills/workspace-coordination/SKILL.md") == rd(fresh), out[-500:])
    check(s, "工作区不能覆盖项目", r.onboard("workspace", "--target", str(a), "--agent", "codex")[0] != 0)
    def route(*params):
        return r.run([py, str(tool), "route", *params], cwd=b)
    rc, out = route("a/app", "backend", "detail-design")
    check(s, "从另一仓运行仍绑定明确项目", rc == 0 and str(a / "AI-Native/backend/skills/detail-design/SKILL.md") in out, out)
    check(s, "前端线独立路由", route("web", "frontend", "frontend-detail-design")[0] == 0
          and route("web", "backend", "detail-design")[0] != 0)
    check(s, "前端缺陷修复只路由到前端线", route("web", "frontend", "frontend-bugfix")[0] == 0
          and route("a/app", "backend", "frontend-bugfix")[0] != 0)
    for key in ("app", "../a/app", "a/missing", "a/app/../app"):
        check(s, "目录不能猜测或越界 " + key, route(key, "backend")[0] != 0)
    check(s, "错误分支、缺技能都不回退", route("a/app", "backend", "--branch", "wrong")[0] != 0
          and route("b/app", "backend", "missing")[0] != 0)
    (ws / "alias").symlink_to(b, target_is_directory=True)
    check(s, "不经别名进入其他工作树", route("alias", "backend")[0] != 0)
    (skill / "SKILL.md").write_text("项目手改", encoding="utf8")
    check(s, "不覆盖手改技能", r.onboard(*args)[0] != 0 and rd(skill / "SKILL.md") == "项目手改")

    def story(p, n, upstream="", local="无", status="已确认"):
        path = p / f"docs/requirements/E01/STORY-E01-{n}-x.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        text = _story("E01", n, local, "").replace("草稿", status)
        if upstream:
            text += f"| 跨仓依赖 | {upstream} |\n"
        path.write_text(text, encoding="utf8")
        return path
    script = [py, "AI-Native/backend/scripts/workflow_checks.py", "topology"]
    def chain():
        return r.run(script + ["--workspace", str(ws), "--target", "STORY-E01-002"], cwd=a)
    story(a, "001", status="已完成")
    story(a, "002", "b/app#STORY-E01-001")
    story(b, "001")
    rc, out = chain()
    check(s, "本仓同号已完成不掩盖外仓未完成", rc == 0 and "[WARN]" in out and "b/app#STORY-E01-001（已确认）" in out, out)
    code = ("import sys,pathlib; sys.path.insert(0,'AI-Native/backend/scripts'); import epic_registry as e; "
            "print(e.dispatch_hints(pathlib.Path.cwd(),['STORY-E01-002']))")
    rc, out = r.run([py, "-c", code], cwd=a)
    check(s, "进度不会误推荐开工", rc == 0 and "核对跨仓依赖" in out and "编码或续修候选" not in out, out)
    check(s, "无父目录时明确未核实", "跨仓依赖未核实" in r.run(script, cwd=a)[1])
    story(a, "001")
    story(b, "001", status="已完成")
    rc, out = chain()
    check(s, "无关本仓卡不阻塞外仓依赖", rc == 0 and "[WARN]" not in out and "b/app#STORY-E01-001（已完成）" in out, out)
    third = story(a, "003", "b/app#STORY-E01-001", local="STORY-E01-002")
    for flags in ([], ["--target", "STORY-E01-002", "STORY-E01-003"]):
        rc, out = r.run(script + ["--workspace", str(ws), *flags], cwd=a)
        check(s, "目标同时是未完成上游仍提示等待 " + str(flags), rc == 0 and "[WARN] 上游未完成" in out
              and "a/app#STORY-E01-002" in out.split("[WARN]")[-1], out)
    story(a, "002", local="[STORY-E01-001](./STORY-E01-001-x.md)")
    story(a, "003", local="STORY-E01-001 / STORY-E01-002")
    check(s, "保留本仓链接和斜杠分隔的本仓卡", r.run(script, cwd=a)[0] == 0)
    third.unlink()
    story(a, "001", status="已完成")
    story(a, "002", local="[STORY-E01-001](../../../../../b/app/docs/requirements/E01/STORY-E01-001-x.md)")
    check(s, "链接指向外仓不能按本仓同号卡调度", "单列跨仓依赖" in r.run([py, "-c", code], cwd=a)[1]
          and chain()[0] != 0)
    path = story(a, "002", "b/app#STORY-E01-001")
    path.write_text(rd(path).replace("| 跨仓依赖 | b/app#STORY-E01-001 |", "跨仓依赖 | b/app#STORY-E01-001"), encoding="utf8")
    story(b, "001", "a/app#STORY-E01-002")
    check(s, "表格省略两侧竖线仍识别跨仓环", "依赖成环" in chain()[1]
          and "核对跨仓依赖" in r.run([py, "-c", code], cwd=a)[1])
    story(b, "001", status="已完成")
    story(a, "002", "b/app#STORY-E01-002")
    for dep in ("待定", "STORY-E01-001、待定", "STORY-E01-001、[TBD]"):
        story(b, "002", local=dep, status="已完成")
        rc, out = chain()
        check(s, "上游未决不能判定依赖链完整 " + dep, rc != 0 and "核对阻塞依赖" in out, out)
    story(a, "002", "b/app#STORY-E01-001")
    duplicate = b / "docs/requirements/E01/STORY-E01-001-y.md"
    duplicate.write_text("同号卡", encoding="utf8")
    check(s, "同仓重号停止解析", "重名" in chain()[1])
    duplicate.unlink()
    story(b, "002", local="STORY-E01-001")
    story(a, "002", "b/app#STORY-E01-002")
    story(b, "001", "a/app#STORY-E01-002")
    rc, out = chain()
    check(s, "跨仓经过本仓依赖成环", rc == 1 and "依赖成环" in out, out)
    story(b, "001", local="STORY-E01-002")
    check(s, "跨仓定点检查保留上游仓内顺序约束", "序号不小于" in chain()[1])
    for ref in ("missing#STORY-E01-001", "../b/app#STORY-E01-001", "alias#STORY-E01-001",
                "b/app#STORY-E01-999", "b/app#STORY-E01-001、待定", "web#STORY-E01-001"):
        story(a, "002", ref)
        rc, out = chain()
        check(s, "拒绝不可解析依赖 " + ref, rc == 1 and "[FAIL]" in out and "Traceback" not in out, out[-250:])
    story(a, "002", local="b/app/STORY-E01-001")
    rc, out = r.run(script, cwd=a)
    check(s, "旧字段写入外仓号不会误认成本仓", rc == 1 and "单列跨仓依赖" in out, out)


def scene_workflow_checks(r: Runner) -> None:
    """检查脚本 workflow_checks.py：每个子命令都能抓到问题，没有对象时明说跳过。"""
    s = "检查脚本"
    script = TPL / "backend" / "scripts" / "workflow_checks.py"
    def wc(root: pathlib.Path, *args: str) -> tuple[int, str]:
        return r.run([str(r.bin / "python3"), str(script), *args, "--root", str(root)])

    empty = r.root / "wc-empty"
    empty.mkdir()
    rc, out = wc(empty, "all")
    check(s, "空项目：全部跳过、不报失败、不说检查过", rc == 0 and "[PASS]" not in out and out.count("[SKIP]") >= 4
          and "检查 0 项" in out, out[-400:])

    good = r.root / "wc-good"
    req, ts, api, ho = (good / "docs/requirements/E01", good / "docs/test-spec/E01",
                        good / "docs/api/demo-app", good / "frontend/docs/handoff/openapi")
    for d in (req, ts, api, ho):
        d.mkdir(parents=True)
    (req / "STORY-E01-001-a.md").write_text(_story("E01", "001", "无", "### AC-01：x\n### AC-02：y"), encoding="utf-8")
    (req / "STORY-E01-002-b.md").write_text(_story("E01", "002", "`STORY-E01-001-a`", "### AC-01：x"), encoding="utf-8")
    (req / "README-E01-交付计划.md").write_text("[卡](STORY-E01-001-a.md) [坏](../nope.md#x) [外](https://x.y) [锚](#a)", encoding="utf-8")
    (ts / "TS-STORY-E01-001-a.md").write_text(
        "## 2. AC → 用例追溯表\n\n| AC | 用例（测试类#方法） | 层 | 成败 |\n|---|---|---|---|\n"
        "| AC-01 | `AIT#ok` | 集成 | 成功 |\n| AC-02 | 待定 | 单元 | 失败 |\n", encoding="utf-8")
    (api / "openapi.yaml").write_text("openapi: 3.0.0\npaths: {}\n", encoding="utf-8")
    (ho / "demo-app.yaml").write_text("openapi: 3.0.0\npaths: {}\n", encoding="utf-8")
    rc, out = wc(good, "topology")
    check(s, "拓扑：合法依赖通过", rc == 0 and "[PASS] 需求卡依赖拓扑" in out, out[-400:])
    rc, out = wc(good, "links")
    check(s, "链接：抓到打不开的相对链接，外链和锚点不算", rc == 1 and "nope.md" in out and "https" not in out.split("[FAIL]")[1], out[-400:])
    rc, out = wc(good, "coverage", "--epic", "E01")
    check(s, "AC 覆盖：有测试规格的卡通过，没有的跳过", rc == 0 and "[PASS] AC → 测试规格 STORY-E01-001" in out
          and "[SKIP] AC → 测试规格 STORY-E01-002" in out, out[-400:])
    rc, out = wc(good, "handoff")
    check(s, "handoff：快照与源契约一致时通过", rc == 0 and "[PASS] handoff 快照" in out, out[-400:])
    rc, out = wc(good, "covered", "--epic", "E01")
    check(s, "已覆盖汇总：只收状态为「已完成」的卡", rc == 0 and "AIT#ok" not in out and "[SKIP]" in out, out[-400:])
    (req / "STORY-E01-001-a.md").write_text(_story("E01", "001", "无", "### AC-01：x\n### AC-02：y").replace("| 状态 | 草稿 |", "| 状态 | 已完成 |"), encoding="utf-8")
    rc, out = wc(good, "covered", "--epic", "E01")
    check(s, "已覆盖汇总：只收写成「类#方法」的用例", rc == 0 and "AIT#ok" in out and "待定" not in out, out[-400:])

    (req / "STORY-E01-001-a.md").write_text(_story("E01", "001", "`STORY-E01-002-b`", "### AC-01：x\n### AC-02：y\n### AC-03：z"), encoding="utf-8")
    (req / "STORY-E01-003-c.md").write_text(_story("E01", "003", "`STORY-E01-007-none`", "### AC-01：x"), encoding="utf-8")
    (api / "openapi.yaml").write_text("openapi: 3.0.0\npaths:\n  /a: {}\n", encoding="utf-8")
    rc, out = wc(good, "topology")
    check(s, "拓扑：抓到序号倒挂、依赖不存在和成环", rc == 1 and "序号不小于本卡" in out and "不存在" in out and "成环" in out, out[-500:])
    rc, out = wc(good, "coverage", "--epic", "E01")
    check(s, "AC 覆盖：抓到测试规格漏掉的 AC", rc == 1 and "AC-03" in out, out[-400:])
    rc, out = wc(good, "handoff")
    check(s, "handoff：源契约变了而快照没重发时失败", rc == 1 and "不一致" in out, out[-400:])
    prd, jsd = good / "prd.md", good / "jsd.md"
    prd.write_text("BR-01 BR-02 EX-01 SC-10 SC-J1-2", encoding="utf-8")
    jsd.write_text("覆盖 BR-01、EX-01、SC-10、SC-J1-2；BR-010 不算 BR-02", encoding="utf-8")
    rc, out = wc(good, "coverage", "--source", str(prd), "--target", str(jsd))
    check(s, "编号覆盖：全部被引用时通过", rc == 0 and "[PASS]" in out, out[-300:])
    jsd.write_text("覆盖 BR-01、EX-01；BR-020、SC-J1-2-1", encoding="utf-8")
    rc, out = wc(good, "coverage", "--source", str(prd), "--target", str(jsd))
    check(s, "编号覆盖：抓到漏掉的编号（含 PRD 自带的 SC-J1-x），前缀相同的不顶替", rc == 1 and "BR-02" in out and "SC-10" in out and "SC-J1-2" in out.split("未被引用")[-1], out[-300:])

    old, new = good / "prd-old.md", good / "prd-new.md"
    old.write_text("# PRD\n## 1. 范围\n租户\n## 2. 功能\n### 2.1 创建\nBR-01\n## 修订记录\n| 版本 | 摘要 |\n|---|---|\n| 1.0 | 首版 |\n", encoding="utf-8")
    new.write_text("# PRD\n## 1. 范围\n租户\n## 2. 功能\n### 2.1 创建\nBR-01 BR-02\n### 2.2 按城市查询\nBR-03\n## 修订记录\n| 版本 | 摘要 |\n|---|---|\n| 1.0 | 首版 |\n| 1.1 | 新增：按城市查询 |\n", encoding="utf-8")
    rc, out = wc(good, "changes", "--old", str(old), "--new", str(new))
    check(s, "变更比对：列出新增、改动章节和新编号，带出修订记录最后一行，修订记录本身不算改动",
          rc == 0 and "2.2 按城市查询" in out and "2.1 创建" in out and "BR-03" in out and "新增：按城市查询" in out
          and "  - PRD / 修订记录" not in out, out[-500:])
    new.write_text(new.read_text(encoding="utf-8").replace("| 1.1 | 新增：按城市查询 |", "| 1.1 | 新增：按城市查询；删掉旧 BR-77 |"), encoding="utf-8")
    rc, out = wc(good, "changes", "--old", str(old), "--new", str(new))
    check(s, "变更比对：修订记录里提到的编号不算新编号", rc == 0 and "BR-03" in out and "BR-77" not in out.split("新出现的编号")[1].split("\n")[0], out[-500:])
    rc, out = wc(good, "changes", "--old", str(old), "--new", str(old))
    check(s, "变更比对：两版相同时明说没有改动", rc == 0 and "[SKIP]" in out, out[-300:])

    land = good / "AI-Native" / "backend" / "architecture"
    land.mkdir(parents=True)
    (land / "system-landscape.md").write_text("| 缓存封装类 | [TBD] |\n| 鉴权 | 基座 |\n```\n[TBD] 代码块里的不算\n```\n", encoding="utf-8")
    rc, out = wc(good, "tbd")
    check(s, "列出画像里仍是 [TBD] 的行，代码块里的不算", rc == 0 and "缓存封装类" in out and "1 行仍是 [TBD]" in out, out[-300:])

    # 回写候选、ADR 过期提示、不变量负向用例
    wb = r.root / "wc-wb"
    for d in ("docs/requirements/E01", "docs/design/E01", "docs/design/hld", "docs/test-spec/E01", "AI-Native/backend/architecture"):
        (wb / d).mkdir(parents=True)
    def gitc(*a: str, when: str) -> None:
        env = dict(r.env, GIT_AUTHOR_DATE=when, GIT_COMMITTER_DATE=when)
        subprocess.run(["git", "-C", str(wb), "-c", "user.name=t", "-c", "user.email=t@t", *a], env=env, capture_output=True, check=True)
    subprocess.run(["git", "-C", str(wb), "init", "-q"], check=True, capture_output=True)
    (wb / "docs/design/hld/HLD-EPIC-E01-x.md").write_text("| ADR-03 | 宿主事务包住基座调用 |\n", encoding="utf-8")
    (wb / "docs/requirements/E01/STORY-E01-008-x.md").write_text(_story("E01", "008", "无", "### AC-01：x") + "\nBR-05 依据 ADR-03\n", encoding="utf-8")
    (wb / "docs/design/E01/DD-STORY-E01-008-x.md").write_text("# DD\n## 11. 变更记录\n", encoding="utf-8")
    (wb / "AI-Native/backend/architecture/system-landscape.md").write_text("# 画像\n", encoding="utf-8")
    (wb / "docs/design/E01/DD-STORY-E01-002-y.md").write_text(
        "### 1.4 不变量与约束（INV）\n\n| 编号 | 不变量 | 来源 | 守护点 | 负向用例 |\n|---|---|---|---|---|\n"
        "| INV-01 | 版本唯一 | BR-01 | A#b | `AT#dup` |\n| INV-02 | 唯一约束 | BR-02 | uk_x | 不适用：数据库唯一约束且有迁移测试 |\n| INV-03 | 事务内禁止出站 | BF-55 | C#d | `CT#tx` |\n\n"
        "### 10.1 回写候选\n\n| 编号 | 目标卡 | 目标工件 | 要改什么 | 依据 |\n|---|---|---|---|---|\n"
        "| WB-E01-002-01 | STORY-E01-008 | 详设 | 事务写法按 ADR-03 新版 | ADR-03 |\n"
        "| WB-E01-002-02 | — | 画像 | §3.10 补封装类 | BF-55 |\n"
        "| WB-E01-002-03 | STORY-E01-009 | 需求卡 | 补 AC | 待决：D-01 |\n"
        "| WB-{Epic编号}-{序号}-01 | | | 模板占位不算 | |\n", encoding="utf-8")
    (wb / "docs/test-spec/E01/TS-STORY-E01-002-y.md").write_text(
        "## 2. AC → 用例追溯表\n\n| AC | 用例（测试类#方法） | 层 | 成败 |\n|---|---|---|---|\n| AC-01 / INV-01 | `AT#dup` | 单元 | 失败 |\n"
        "| INV-03 | `CT#tx` | 单元 | 成功 |\n\n## 7. 变更记录\n\n| 2026 | 补 INV-04 说明 |\n", encoding="utf-8")
    gitc("add", "-A", when="2026-01-01T10:00:00+08:00")
    gitc("commit", "-q", "-m", "init", when="2026-01-01T10:00:00+08:00")
    (wb / "docs/design/hld/HLD-EPIC-E01-x.md").write_text("| ADR-03 | 改为基座先提交 |\n", encoding="utf-8")
    gitc("commit", "-qam", "hld: 修订 ADR-03", when="2026-01-02T10:00:00+08:00")
    rc, out = wc(wb, "writebacks", "--target", "STORY-E01-008")
    check(s, "回写候选：目标卡开工前查出未关条目，模板占位行不算", rc == 1 and "WB-E01-002-01" in out and "WB-E01-002-02" not in out and "{Epic" not in out, out[-500:])
    rc, out = wc(wb, "writebacks", "--source", "STORY-E01-002")
    check(s, "回写候选：来源卡检查拦截未关的全局条目，未完成的目标卡另行核对", rc == 1 and "WB-E01-002-02" in out and "WB-E01-002-01" not in out, out[-500:])
    rc, out = wc(wb, "all")
    wl = [l for l in out.splitlines() if l.startswith("[") and "回写候选" in l]
    check(s, "回写候选：all 里目标卡已开工（有详设）的报失败，目标卡没展开的延后、来源卡没完成的只提示",
          any(l.startswith("[FAIL]") for l in wl) and "WB-E01-002-01" in out.split("[FAIL] 回写候选")[1].split("\n[")[0]
          and "WB-E01-002-03" in out.split("[WARN] 回写候选延后")[1].split("\n[")[0]
          and "WB-E01-002-02" in out.split("[WARN] 回写候选（")[1].split("\n[")[0], out[-900:])
    (wb / "docs/design/E01/DD-STORY-E01-008-x.md").write_text("# DD\n按 WB-E01-002-01 正文里提一句不算\n## 11. 变更记录\n", encoding="utf-8")
    rc, out = wc(wb, "writebacks", "--target", "STORY-E01-008")
    check(s, "回写候选：编号只写在目标工件正文里不算关", rc == 1 and "WB-E01-002-01" in out, out[-300:])
    (wb / "docs/design/E01/DD-STORY-E01-008-x.md").write_text("# DD\n## 11. 变更记录\n| 2026-01-03 | 按 WB-E01-002-01 改事务写法 |\n", encoding="utf-8")
    rc, out = wc(wb, "writebacks", "--target", "STORY-E01-008")
    check(s, "回写候选：目标工件的变更记录写了编号即判为已关", rc == 0 and "都已关" in out, out[-300:])
    wb2 = r.root / "wc-wb2"
    for d in ("docs/requirements/epics", "docs/requirements/E02", "docs/design/E02", "docs/design/hld"):
        (wb2 / d).mkdir(parents=True)
    (wb2 / "docs/requirements/epics/JSD-EPIC-E02-x.md").write_text("# JSD\n## 变更记录\n| d | 初版 |\n", encoding="utf-8")
    (wb2 / "docs/design/hld/HLD-EPIC-E02-x.md").write_text(
        "### 11.1 回写候选\n\n| 编号 | 目标卡 | 目标工件 | 要改什么 | 依据 |\n|---|---|---|---|---|\n"
        "| WB-E02-HLD-01 | — | JSD | 补场景 | ADR-01 |\n| WB-E02-HLD-02 | — | 运行台账 | 记决定 | ADR-02 |\n| WB-E02-HLD-03 | STORY-E02-005 | 画像 | 由 005 处理 | ADR-03 |\n", encoding="utf-8")
    (wb2 / "docs/requirements/E02/STORY-E02-001-a.md").write_text(_story("E02", "001", "无", "### AC-01：x"), encoding="utf-8")
    (wb2 / "docs/design/E02/DD-STORY-E02-001-a.md").write_text(
        "### 10.1 回写候选\n\n| 编号 | 目标卡 | 目标工件 | 要改什么 | 依据 |\n|---|---|---|---|---|\n"
        "| WB-E02-001-01 | — | 001 详设 | 改别的文档 | BF-01 |\n| WB-E02-001-02 | STORY-E02-005 | 需求卡 | 卡还没展开 | BF-02 |\n", encoding="utf-8")
    rc, out = wc(wb2, "all")
    bad = out.split("[FAIL] 回写候选写法")[1].split("\n[")[0] if "[FAIL] 回写候选写法" in out else ""
    late = out.split("[FAIL] 回写候选（")[1].split("\n[")[0] if "[FAIL] 回写候选（" in out else ""
    check(s, "回写候选：目标写成台账或找不到目标文件的报「永远关不掉」，目标卡还没展开的不算",
          "WB-E02-HLD-02" in bad and "WB-E02-001-01" in bad and "WB-E02-001-02" not in bad, out[-900:])
    check(s, "回写候选：概设自己的条目在本 Epic 已有详设后还没关，报已过关口；写了处理卡的按那张卡", "WB-E02-HLD-01" in late and "WB-E02-HLD-03" not in late, out[-900:])
    (wb2 / "docs/requirements/epics/JSD-EPIC-E02-x.md").write_text("# JSD\n## 变更记录\n| d | 按 WB-E02-HLD-01 补场景 |\n", encoding="utf-8")
    rc, out = wc(wb2, "writebacks", "--epic", "E02")
    check(s, "回写候选：目标写 JSD 的，JSD 变更记录写了编号即关", "WB-E02-HLD-01" not in out, out[-600:])
    rc, out = r.run([str(r.bin / "python3"), str(TPL / "backend/scripts/card_ops.py"), "finish", "STORY-E02-001", "--note", "x", "--root", str(wb2)])
    check(s, "finish：本卡写法关不掉的回写候选也拦（未展开的目标卡可延后）", rc == 1 and "WB-E02-001-01" in out and "永远关不掉" in out and "WB-E02-001-02" not in out, out[-500:])
    (wb2 / "docs/test-spec/E02").mkdir(parents=True)
    (wb2 / "docs/test-spec/E02/TS-STORY-E02-001-a.md").write_text("## 2. AC → 用例追溯表\n\n| AC | 用例（测试类#方法） |\n|---|---|\n| AC-01 | `AT#x` |\n", encoding="utf-8")
    with open(wb2 / "docs/design/E02/DD-STORY-E02-001-a.md", "a", encoding="utf-8") as fh:
        fh.write("| WB-E02-001-03 | STORY-E02-001 | 需求卡 | 改 AC-01 口径 | 审查 |\n")
    rc, out = wc(wb2, "coverage", "--epic", "E02")
    check(s, "测试规格领先需求卡：发往本卡需求卡的回写候选没落到卡上时提示", "[WARN] 测试规格领先需求卡 STORY-E02-001" in out and "WB-E02-001-03" in out, out[-400:])

    rc, out = wc(wb, "stale", "--epic", "E01")
    check(s, "过期提示：卡最后一次提交之后，概设里它引用的那条 ADR 改了", rc == 0 and "[WARN]" in out and "STORY-E01-008 引用 ADR-03" in out, out[-400:])
    (wb / "docs/requirements/E01/STORY-E01-009-z.md").write_text(_story("E01", "009", "无", "### AC-01：x") + "\n依据 ADR-04\n", encoding="utf-8")
    (wb / "docs/requirements/E01/STORY-E01-007-d.md").write_text(_story("E01", "007", "无", "### AC-01：x").replace("| 状态 | 草稿 |", "| 状态 | 已完成 |") + "\n依据 ADR-03\n", encoding="utf-8")
    (wb / "docs/design/hld/HLD-EPIC-E01-x.md").write_text("| ADR-03 | 改为基座先提交 |\n| ADR-04 | 缓存走基座 |\n", encoding="utf-8")
    gitc("add", "-A", when="2026-01-03T10:00:00+08:00")
    gitc("commit", "-q", "-m", "009", when="2026-01-03T10:00:00+08:00")
    (wb / "docs/design/hld/HLD-EPIC-E01-x.md").write_text("| ADR-03 | 改为基座先提交 |\n| ADR-04 | 缓存走基座 |\n\n## 11.1 回写候选\n\n按 ADR-04 新加的说明行，ADR-03 也提一句\n", encoding="utf-8")
    gitc("commit", "-qam", "hld: 加回写候选", when="2026-01-04T10:00:00+08:00")
    rc, out = wc(wb, "stale", "--epic", "E01")
    check(s, "过期提示：概设别处提到 ADR 编号不算改了那一条；已完成的卡不报",
          "STORY-E01-009" not in out and "STORY-E01-007" not in out and "STORY-E01-008 引用 ADR-03" in out, out[-400:])
    rc, out = wc(wb, "inv", "--epic", "E01")
    check(s, "不变量：按行核对，成败不是失败的行不算，带理由的「不适用」放行，AC 列写「AC-01 / INV-01」算",
          rc == 1 and "INV-03" in out and "INV-02" not in out and "INV-01" not in out, out[-400:])
    dd2 = (wb / "docs/design/E01/DD-STORY-E01-002-y.md")
    dd2.write_text(dd2.read_text(encoding="utf-8").replace("| INV-03 | 事务内禁止出站 | BF-55 | C#d | `CT#tx` |",
                   "| INV-03 | 事务内禁止出站 | BF-55 | C#d | `CT#tx` |\n| INV-04 | 金额非负 | BR-03 | E#f | `ET#neg` |"), encoding="utf-8")
    rc, out = wc(wb, "inv", "--epic", "E01")
    check(s, "不变量：编号只写在测试规格变更记录里不算", rc == 1 and "INV-04" in out.split("只在说明")[1], out[-400:])

    # 增量卡：没有测试规格时 coverage / covered / inv 读卡内「测试用例」一节；跨卡测试清单进 covered
    inc = (TPL / "backend/skills/story-splitting/templates/increment-card-template.md").read_text(encoding="utf-8")
    inc = inc.replace("| 状态 | 草稿 / 已确认 / 已完成", "| 状态 | 已确认 |", 1).replace("{Epic编号}", "E01")
    inc = inc.replace("| INV-01 | | | `测试类#方法` |", "| INV-01 | 城市名精确匹配不区分全半角 | 本项目：`Q#find` | `QIT#fullWidth` |")
    inc = inc.replace("| AC-01 | | | 成功 | | | |", "| AC-01 | `QIT#byCity` | 集成 | 成功 | | 本项目 | |\n| INV-01 | `QIT#fullWidth` | 集成 | 失败 | | 本项目 | |")
    inc = inc.replace("### AC-01：{标题}", "### AC-01：按城市查询\n\n### AC-02：城市为空")
    (wb / "docs/requirements/E01/STORY-E01-012-city.md").write_text(inc, encoding="utf-8")
    rc, out = wc(wb, "coverage", "--epic", "E01")
    check(s, "增量卡：没有测试规格时读卡内「测试用例」一节，抓到漏掉的 AC", rc == 1 and "STORY-E01-012" in out and "AC-02" in out.split("STORY-E01-012")[-1] and "还没有测试规格" not in [l for l in out.splitlines() if "012" in l][0], out[-500:])
    (wb / "docs/test-spec/E01/IT-CROSS-E01.md").write_text("| 链路 | 用例（测试类#方法） | 层 | 涉及卡 |\n|---|---|---|---|\n| 建租户后登录 | `TenantLoginChainIT#login` | 集成 | 002、008 |\n", encoding="utf-8")
    rc, out = wc(wb, "covered", "--epic", "E01")
    check(s, "已覆盖汇总：增量卡没完成时不收，跨卡测试清单照收", rc == 0 and "QIT#byCity" not in out and "TenantLoginChainIT#login" in out, out[-500:])
    (wb / "docs/requirements/E01/STORY-E01-012-city.md").write_text(inc.replace("| 状态 | 已确认 |", "| 状态 | 已完成 |", 1), encoding="utf-8")
    rc, out = wc(wb, "covered", "--epic", "E01")
    check(s, "已覆盖汇总：收进已完成增量卡的用例（含 INV 行）和跨卡测试清单", rc == 0 and "QIT#byCity" in out and "| STORY-E01-012 | INV-01 | `QIT#fullWidth`" in out
          and "TenantLoginChainIT#login" in out and "跨卡" in out, out[-500:])
    (wb / "docs/requirements/E01/STORY-E01-012-city.md").write_text(inc, encoding="utf-8")
    rc, out = wc(wb, "inv", "--epic", "E01")
    check(s, "增量卡：不变量按卡内「测试用例」一节核对，不要求详设两节", "STORY-E01-012" in out and "[PASS] 不变量 → 负向用例 STORY-E01-012" in out and "详设结构 STORY-E01-012" not in out, out[-500:])

    inc2 = inc.replace("| INV-01 | `QIT#fullWidth` | 集成 | 失败 | | 本项目 | |\n", "")
    (wb / "docs/requirements/E01/STORY-E01-012-city.md").write_text(inc2, encoding="utf-8")
    rc, out = wc(wb, "inv", "--epic", "E01")
    check(s, "增量卡：按模板 4 列不变量表登记的 INV，测试用例里没有负向用例时报失败",
          rc == 1 and any(l.startswith("[FAIL]") and "STORY-E01-012" in l and "INV-01" in l for l in out.splitlines()), out[-500:])
    (wb / "docs/requirements/E01/STORY-E01-012-city.md").write_text(inc, encoding="utf-8")

    # AC 覆盖只认本卡定义的 AC 标题；测试规格 §5 标了 N/A 的算写到
    ac = r.root / "wc-ac"
    for d in ("docs/requirements/E01", "docs/test-spec/E01"):
        (ac / d).mkdir(parents=True)
    (ac / "docs/requirements/E01/STORY-E01-001-a.md").write_text(_story("E01", "001", "无",
        "### AC-01：按信用代码筛选\n\n口径同 `STORY-E01-004` AC-08，分页沿用 004 AC-06。\n\n### AC-02：提示文案"), encoding="utf-8")
    ts_ac = ac / "docs/test-spec/E01/TS-STORY-E01-001-a.md"
    ts_head = ("## 2. AC → 用例追溯表\n\n| AC | 用例（测试类#方法） | 层 | 成败 |\n|---|---|---|---|\n| AC-01 | `QIT#byCode` | 集成 | 成功 |\n\n"
               "## 5. 前端-only / N/A 标注\n\n| AC | 原因 |\n|---|---|\n")
    ts_ac.write_text(ts_head + "| AC-02 | 前端-only：只改提示文案 |\n\n## 7. 变更记录\n", encoding="utf-8")
    rc, out = wc(ac, "coverage", "--epic", "E01")
    check(s, "AC 覆盖：正文引用别卡的 AC 不算本卡 AC，§5 标了 N/A 的算写到",
          rc == 0 and "[PASS] AC → 测试规格 STORY-E01-001（2 条 AC）" in out, out[-400:])
    ts_ac.write_text(ts_head + "\n## 7. 变更记录\n\n| 2026 | 去掉 AC-02 的 N/A |\n", encoding="utf-8")
    rc, out = wc(ac, "coverage", "--epic", "E01")
    check(s, "AC 覆盖：§5 没标、只在变更记录里提到的 AC 仍报缺", rc == 1 and "AC-02" in out and "AC-08" not in out and "AC-06" not in out, out[-400:])

    # 技能要求落盘的 Epic 级文件过命名校验
    code = ("import sys,re; sys.path.insert(0, sys.argv[1]); import epic_registry as m; "
            "ok = lambda a, n: any(re.fullmatch(p.replace('{E}', 'E01'), n) for p in m.DIR_PATTERNS[a]); "
            "print(ok('test-spec', 'IT-CROSS-E01.md'), ok('qa', 'QA-SUMMARY-E01.md'), ok('qa', 'QA-SUMMARY-E02.md'))")
    rc, out = r.run([str(r.bin / "python3"), "-c", code, str(TPL / "backend" / "scripts")])
    check(s, "命名校验：跨卡测试清单和 Epic 级验收汇总合规，编号对不上的不合规", rc == 0 and out.strip() == "True True False", out[-300:])

    # 场景覆盖：交付计划「覆盖场景」可以写范围，只比场景编号
    jsd2, plan2 = good / "jsd2.md", good / "plan2.md"
    jsd2.write_text("SC-J1-01 SC-J1-02 SC-J1-06 SC-J1-08 SC-J2-01 BR-01", encoding="utf-8")
    plan2.write_text("| 001 | SC-J1-01～08 |\n| 002 | SC-J2-01 |", encoding="utf-8")
    rc, out = wc(good, "coverage", "--source", str(jsd2), "--target", str(plan2), "--ids", r"SC-J\d+-\d+")
    check(s, "场景覆盖：范围写法展开，只比场景编号（BR 不算）", rc == 0 and "[PASS]" in out, out[-300:])
    plan2.write_text("| 001 | SC-J1-01～05 |\n| 002 | SC-J2-01 |", encoding="utf-8")
    rc, out = wc(good, "coverage", "--source", str(jsd2), "--target", str(plan2), "--ids", r"SC-J\d+-\d+")
    check(s, "场景覆盖：范围外的场景报缺", rc == 1 and "SC-J1-06" in out and "SC-J1-08" in out, out[-300:])

    # 基座事实表单元格里的 \| 不当列分隔；R1 复判已取消，r1 子命令不再接受
    r1 = r.root / "wc-r1"
    (r1 / "AI-Native/backend/standards").mkdir(parents=True)
    (r1 / "AI-Native/backend/standards/base-integration.md").write_text(
        "## 基座事实表（随时追加）\n\n| 编号 | 类别 | 事实 | 出处 | 版本 | 验证方式 | 发现环节 |\n|---|---|---|---|---|---|---|\n"
        "| BF-01 | 鉴权 | 403 | A:1 | 1.0 | 已运行（SkIT#auth） | 冒烟 |\n| BF-06 | 入口 | q \\| r | A:6 | 1.0 | 已运行（SkIT#q） | 冒烟 |\n", encoding="utf-8")
    rc, out = wc(r1, "r1", "--target", "STORY-E01-007")
    check(s, "R1 复判已取消：r1 子命令报用法错误", rc != 0 and "invalid choice" in out, out[-300:])
    rc, out = wc(r1, "facts")
    check(s, "基座事实表：单元格里的 \\| 不当列分隔", "BF-06" not in out, out[-300:])
    cov = r1 / "cov"
    cov.mkdir()
    (cov / "jsd.md").write_text("# JSD\n| SC-J9-01 | x |\n引用 PRD:SC-J9-07\n\n## 变更记录\n\n| 日期 | 变更 |\n|---|---|\n| d | 删掉 SC-J9-03 |\n", encoding="utf-8")
    (cov / "plan.md").write_text("覆盖 SC-J9-01\n", encoding="utf-8")
    rc, out = wc(r1, "coverage", "--source", str(cov / "jsd.md"), "--target", str(cov / "plan.md"))
    check(s, "场景覆盖：带前缀的外部编号和只在变更记录里的编号不算", rc == 0 and "SC-J9-07" not in out and "SC-J9-03" not in out, out[-300:])
    (cov / "prd.md").write_text("# PRD\n- BR-04 规则\n- BR-05 规则\n- BR-06 规则\n- BR-07 规则\n", encoding="utf-8")
    (cov / "jsd2.md").write_text("| SC-01 | 依据 BR-04.1 |\n| BR-05 | 本文自己的规则 |\n| BR-06 | 本文自己的 |\n| SC-02 | PRD:BR-06 |\n| SC-03 | BR-07 |\n", encoding="utf-8")
    rc, out = wc(r1, "coverage", "--source", str(cov / "prd.md"), "--target", str(cov / "jsd2.md"))
    check(s, "编号覆盖：引用子编号算覆盖父编号；下游表格首列也有同形编号又没带前缀引用的只提示",
          rc == 0 and "[WARN]" in out and "BR-05" in out.split("[WARN]")[1] and "BR-04" not in out and "BR-06" not in out and "BR-07" not in out, out[-400:])

    # 滚动拆卡：交付计划里「已展开」写「否」的行算没展开的卡，Epic 收尾会被拦
    plan_tpl = (TPL / "backend/skills/story-splitting/templates/epic-plan-template.md").read_text(encoding="utf-8")
    pd = r.root / "wc-roll" / "requirements" / "E01"
    pd.mkdir(parents=True)
    (pd / "README-E01-交付计划.md").write_text(plan_tpl.replace("{Epic编号}", "E01"), encoding="utf-8")
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import epic_registry as m, pathlib; "
            "print(','.join(m.unexpanded_cards(pathlib.Path(sys.argv[2]), 'E01')))")
    rc, out = r.run([str(r.bin / "python3"), "-c", code, str(TPL / "backend" / "scripts"), str(r.root / "wc-roll")])
    check(s, "滚动拆卡：按交付计划模板，「已展开」写「否」的卡被认出来", rc == 0 and out.strip() == "004", out[-300:])

    # 基座事实表：一行混着几种验证方式时提示拆行
    std = wb / "AI-Native/backend/standards"
    std.mkdir(parents=True)
    (std / "base-integration.md").write_text(
        "## 基座事实表（随时追加）\n\n| 编号 | 类别 | 事实 | 出处 | 版本 | 验证方式 | 发现环节 |\n|---|---|---|---|---|---|---|\n"
        "| BF-01 | 鉴权 | 无权限码 403 | A:1 | 1.0 | 已运行（SkIT#auth） | 骨架 |\n"
        "| BF-02 | 入口 | 查询参数生效；路由重叠 | A:2 | 1.0 | 查询参数部分已运行，路由重叠仍为读源码 | 003 |\n"
        "| BF-03 | 入口 | 写接口同样 | A:3 | 1.0 | 推论 | 003 |\n"
        "| BF-04 | 入口 | 写接口同样 | A:3 | 1.0 | 推论（由 BF-01 推出） | 003 |\n"
        "| BF-05 | 部署 | 代理传协议头 | 替身 FakeProxy；部署后 curl 看 Location | 1.0 | 留到部署 | 005 |\n", encoding="utf-8")
    rc, out = wc(wb, "facts")
    check(s, "事实表：混写验证方式、推论没写出处的提示拆行或补全，规范的行不报",
          rc == 0 and "[WARN]" in out and "BF-02" in out and "BF-03" in out and "BF-01：" not in out and "BF-04" not in out and "BF-05" not in out, out[-500:])

    # 详设两节「没写就算通过」堵上：缺节或空节报 FAIL，写「无」放行，已完成卡只提示，正文自由文字回写候选提示
    ds = r.root / "wc-dd"
    for d in ("docs/requirements/E01", "docs/design/E01"):
        (ds / d).mkdir(parents=True)
    (ds / "docs/requirements/E01/STORY-E01-001-a.md").write_text("| 状态 | 已确认 |\n", encoding="utf-8")
    (ds / "docs/requirements/E01/STORY-E01-002-b.md").write_text("| 状态 | 已完成 |\n", encoding="utf-8")
    (ds / "docs/requirements/E01/STORY-E01-003-c.md").write_text("| 状态 | 已确认 |\n", encoding="utf-8")
    (ds / "docs/design/E01/DD-STORY-E01-001-a.md").write_text("# DD\n## 1. 概述\n正文\n### 1.4 不变量与约束（INV）\n\n> 没有不变量写「无」。\n\n## 10. 风险\n另案修订：画像要补\n", encoding="utf-8")
    (ds / "docs/design/E01/DD-STORY-E01-002-b.md").write_text("# DD\n## 1. 概述\n旧模板写的详设\n", encoding="utf-8")
    (ds / "docs/design/E01/DD-STORY-E01-003-c.md").write_text("# DD\n### 1.4 不变量与约束（INV）\n\n无\n\n### 10.1 回写候选\n\n| 编号 | 目标卡 | 目标工件 | 要改什么 | 依据 | 状态 |\n|---|---|---|---|---|---|\n| 无 | | | | | |\n", encoding="utf-8")
    rc, out = wc(ds, "inv", "--epic", "E01")
    f1 = [l for l in out.splitlines() if "STORY-E01-001" in l]
    check(s, "详设缺回写候选一节、不变量一节只有说明没写「无」：进行中的卡报失败",
          rc == 1 and any("[FAIL]" in l and "§10.1" in l and "缺" in l for l in f1) and any("[FAIL]" in l and "§1.4" in l and "没写「无」" in l for l in f1), out[-800:])
    check(s, "正文自由文字写了另案修订而表里没有条目：提示搬进表里", any("[WARN]" in l and "另案修订" in l for l in f1), out[-800:])
    check(s, "已完成的卡缺这两节只提示不报失败", all("[WARN]" in l for l in out.splitlines() if "STORY-E01-002" in l) and "STORY-E01-002" in out, out[-800:])
    check(s, "写了「无」的两节算通过", not any("STORY-E01-003" in l for l in out.splitlines()), out[-800:])

    # 运行台账：缺文件、排队待修没清、要你定的没答复都拦
    rc, out = wc(ds, "ledger", "--epic", "E01")
    check(s, "运行台账：有需求卡却没有台账时报失败", rc == 1 and "缺 docs/requirements/E01/RUN-E01.md" in out, out[-300:])
    led = (TPL / "backend/skills/story-splitting/templates/run-ledger-template.md").read_text(encoding="utf-8").replace("{Epic编号}", "E01")
    (ds / "docs/requirements/E01/RUN-E01.md").write_text(led, encoding="utf-8")
    rc, out = wc(ds, "ledger", "--epic", "E01")
    check(s, "运行台账：用模板新建、两栏为空时通过", rc == 0 and "[PASS] 运行台账 E01" in out, out[-300:])
    led2 = led.replace("| 卡号 | 一句话 | 来源（被审的提交 / 文档审查） | 级别 |\n|------|--------|------------------------------|------|",
                       "| 卡号 | 一句话 | 来源（被审的提交 / 文档审查） | 级别 |\n|------|--------|------------------------------|------|\n| STORY-E01-002 | 日志脱敏 | a1b2c3d | P2 |")
    led2 = led2.replace("| 编号 | 决定 | 可选方案与推荐 | 用户答复 | 依赖的事实 |\n|------|------|----------------|----------|------------|",
                        "| 编号 | 决定 | 可选方案与推荐 | 用户答复 | 依赖的事实 |\n|------|------|----------------|----------|------------|\n| D-01 | 分页上限 | 100 / 500，推荐 100 | | — |\n| D-02 | 时区 | UTC+8 | 同意 | BF-03 |")
    (ds / "docs/requirements/E01/RUN-E01.md").write_text(led2, encoding="utf-8")
    rc, out = wc(ds, "ledger", "--epic", "E01")
    check(s, "运行台账：排队待修没清、要你定的没答复时报失败，已答复的不算",
          rc == 1 and "排队待修」还有 1 条" in out and "D-01" in out and "D-02" not in out, out[-400:])
    rc, out = wc(ds, "all", "--epic", "E01")
    ll = [l for l in out.splitlines() if "运行台账" in l]
    check(s, "运行台账：all 里只输出一行计数的提示，不报失败",
          len(ll) == 1 and ll[0].startswith("[WARN]") and "排队待修 1 条" in ll[0] and "未答复 1 项" in ll[0], out[-600:])

    led3 = led.replace("|------|--------|------------------------------|------|", "|------|--------|------------------------------|------|\n\n- STORY-E01-003 补日志脱敏（P2）", 1)
    (ds / "docs/requirements/E01/RUN-E01.md").write_text(led3 + "\n" * 120, encoding="utf-8")
    rc, out = wc(ds, "ledger", "--epic", "E01")
    check(s, "运行台账：排队写成列表也算没清；超过一百行只提示", rc == 1 and "补日志脱敏" in out and "[WARN]" in out and "一百行" in out, out[-400:])
    (ds / "docs/design/E01/DD-STORY-E01-004-d.md").write_text("# DD\n### 1.4 不变量与约束（INV）\n\n| 编号 | 不变量 | 来源 | 守护点 | 负向用例 |\n|---|---|---|---|---|\n| INV-01 | | | | |\n\n### 10.1 回写候选\n\n- **无**\n", encoding="utf-8")
    (ds / "docs/requirements/E01/STORY-E01-004-d.md").write_text("| 状态 | 已确认 |\n", encoding="utf-8")
    rc, out = wc(ds, "inv", "--epic", "E01")
    l4 = [l for l in out.splitlines() if "STORY-E01-004" in l]
    check(s, "详设：模板留下的空 INV 行不算条目，「- **无**」算写了无", any("§1.4" in l and "[FAIL]" in l for l in l4) and not any("§10.1" in l for l in l4), out[-600:])

    # 产出模板按落盘位置写链接：原样复制到项目 docs 下，指向 AI-Native 的链接都能打开
    tp = r.root / "wc-tpl"
    (tp / "AI-Native").mkdir(parents=True)
    (tp / "AI-Native" / "backend").symlink_to(TPL / "backend")
    placed = {"story-splitting/templates/story-template.md": "docs/requirements/E01/STORY-E01-001-t.md",
              "story-splitting/templates/epic-plan-template.md": "docs/requirements/E01/README-E01-交付计划.md",
              "journey-scenario-design/templates/jsd-template.md": "docs/requirements/epics/JSD-EPIC-E01-t.md",
              "high-level-design/templates/epic-input-template.md": "docs/requirements/epics/EPIC-E01-t.md",
              "detail-design/templates/design-template.md": "docs/design/E01/DD-STORY-E01-001-t.md",
              "test-spec-alignment/templates/ts-template.md": "docs/test-spec/E01/TS-STORY-E01-001-t.md",
              "test-data-design/templates/data-profile-template.md": "docs/qa/data-profiles/E01/DP-STORY-E01-001-t.md"}
    for src, dst in placed.items():
        d = tp / dst
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TPL / "backend" / "skills" / src, d)
    rc, out = wc(tp, "links")
    check(s, "产出模板复制到项目落盘位置后，指向 AI-Native 的链接都能打开", rc == 0 and "[PASS] 项目内相对链接" in out, out[-600:])


def scene_workflow_checks_trial4(r: Runner) -> None:
    """检查脚本第 4 轮试跑问题：回写候选延后与判关、inv 按行、增量卡覆盖、stale/changes 误报、all 含台账、reserve-bf 多卡。"""
    s = "检查脚本·试跑4"
    script = TPL / "backend" / "scripts" / "workflow_checks.py"
    def wc(root: pathlib.Path, *args: str) -> tuple[int, str]:
        return r.run([str(r.bin / "python3"), str(script), *args, "--root", str(root)])
    def block(out: str, head: str) -> str:
        return out.split(head, 1)[1].split("\n[", 1)[0] if head in out else ""

    p = r.root / "wc-t4"
    for d in ("docs/requirements/E01", "docs/design/E01", "docs/design/hld", "docs/test-spec/E01", "docs/requirements/epics"):
        (p / d).mkdir(parents=True)
    req, des, tsd = p / "docs/requirements/E01", p / "docs/design/E01", p / "docs/test-spec/E01"
    done = lambda t: t.replace("| 状态 | 草稿 |", "| 状态 | 已完成 |")
    conf = lambda t: t.replace("| 状态 | 草稿 |", "| 状态 | 已确认 |")
    acs6 = "\n".join(f"### AC-0{i}：x" for i in range(1, 7))
    (req / "STORY-E01-001-a.md").write_text(done(_story("E01", "001", "无", acs6)), encoding="utf-8")
    (req / "STORY-E01-007-b.md").write_text(_story("E01", "007", "无", "### AC-01：x"), encoding="utf-8")
    (req / "STORY-E01-009-c.md").write_text(conf(_story("E01", "009", "无", "### AC-01：x")) + "\n正文按 WB-E01-001-03 改过，不算关\n\n## 9. 变更记录\n\n| 日期 | 变更 |\n|---|---|\n| d | 初版 |\n", encoding="utf-8")
    (des / "DD-STORY-E01-009-c.md").write_text("# DD\n\n| 字段 | 值 |\n|---|---|\n| 状态 | 已确认 |\n\n## 11. 变更记录\n\n| d | 按 WB-E01-001-03 改 |\n", encoding="utf-8")
    (des / "DD-STORY-E01-001-a.md").write_text(
        "# DD\n\n| 字段 | 值 |\n|---|---|\n| 状态 | 已确认 |\n\n"
        "### 1.4 不变量与约束（INV）\n\n| 编号 | 不变量 | 来源 | 守护点 | 守护归属 | 负向用例 |\n|---|---|---|---|---|---|\n"
        "| INV-01 | 版本唯一 | BR-01 | A#b | 本项目 | `AT#dup` |\n| INV-02 | 金额非负 | BR-02 | A#c | 本项目 | `AT#neg` |\n\n"
        "### 10.1 回写候选\n\n| 编号 | 目标卡 | 目标工件 | 状态 | 要改什么 | 依据 |\n|---|---|---|---|---|---|\n"
        "| WB-E01-001-01 | STORY-E01-007 | 需求卡 | 未关 | 补 AC | 审查 |\n"
        "| WB-E01-001-02 | STORY-E01-008 | 详设 | 未关 | 事务写法 | ADR-03 |\n"
        "| WB-E01-001-03 | STORY-E01-009 | 需求卡 | 已关 | 改口径 | 审查 |\n", encoding="utf-8")
    (des / "DD-STORY-E01-003-d.md").write_text(
        "# DD\n\n| 字段 | 值 |\n|---|---|\n| 状态 | 草稿 |\n\n### 10.1 回写候选\n\n| 编号 | 目标卡 | 目标工件 | 要改什么 | 依据 |\n|---|---|---|---|---|\n"
        "| WB-E01-003-01 | — | JSD | 新写的 | BF-01 |\n", encoding="utf-8")
    (p / "docs/requirements/epics/JSD-EPIC-E01-x.md").write_text("# JSD\n## 变更记录\n| d | 初版 |\n", encoding="utf-8")
    (tsd / "TS-STORY-E01-001-a.md").write_text(
        "## 2. AC → 用例追溯表\n\n> INV-02 由金额校验保证，见说明。\n\n| AC | 用例（测试类#方法） | 层 | 成败 | 断言 | 证明 | 备注 |\n|---|---|---|---|---|---|---|\n"
        "| AC-01、02 | `AIT#ok` | 集成 | 成功 | | | |\n| AC-03/INV-01 | `AT#dup` | 单元 | 失败 | | | |\n"
        "| AC-04 / INV-02 | `AT#pos` | 单元 | 成功 | | | |\n| AC-05、06 | `AIT#page` | 集成 | 成功 | | | |\n", encoding="utf-8")

    # 1. 回写候选：延后与判关
    rc, out = wc(p, "writebacks", "--epic", "E01")
    late = block(out, "[WARN] 回写候选延后")
    fail = block(out, "[FAIL] 回写候选（")
    check(s, "回写候选：目标卡草稿未开工、目标卡没展开、来源详设还是草稿的都延后为 WARN，不算失败",
          all(w in late for w in ("WB-E01-001-01", "WB-E01-001-02", "WB-E01-003-01")) and not any(w in fail for w in ("WB-E01-001-01", "WB-E01-001-02", "WB-E01-003-01")), out[-1200:])
    check(s, "回写候选：目标是需求卡时只认需求卡的变更记录（同卡号详设变更记录、需求卡正文里写了都不算关）",
          rc == 1 and "WB-E01-001-03" in fail, out[-1200:])
    check(s, "回写候选：§10.1 多出「状态」列时按表头取列，「目标工件」不读错", "回写候选写法" not in out and "STORY-E01-007 需求卡" in late, out[-1200:])
    rc, out = wc(p, "writebacks", "--target", "STORY-E01-007")
    check(s, "回写候选：--target 是目标卡开工关口，目标卡草稿也照样报未关", rc == 1 and "WB-E01-001-01" in block(out, "[FAIL] 回写候选（"), out[-600:])
    c9 = req / "STORY-E01-009-c.md"
    c9.write_text(c9.read_text(encoding="utf-8") + "| d2 | 按 WB-E01-001-03 改口径 |\n", encoding="utf-8")
    rc, out = wc(p, "writebacks", "--epic", "E01")
    check(s, "回写候选：需求卡变更记录写了编号即关；其余都延后时不报失败", rc == 0 and "WB-E01-001-03" not in out, out[-800:])

    # 2. inv：按行
    rc, out = wc(p, "inv", "--epic", "E01")
    line = next((l for l in out.splitlines() if "不变量 → 负向用例 STORY-E01-001" in l), "")
    check(s, "不变量：AC 列「AC-03/INV-01」且失败的行算；只在说明句和成功行出现的 INV-02 不算",
          line.startswith("[FAIL]") and "INV-02" in line and "INV-01" not in line, out[-600:])

    # 3. coverage / covered：AC 列归一拆分，INV 行进 covered
    rc, out = wc(p, "coverage", "--epic", "E01")
    check(s, "AC 覆盖：「AC-01、02」「AC-05、06」拆开后都算写到", "[PASS] AC → 测试规格 STORY-E01-001（6 条 AC）" in out, out[-600:])
    rc, out = wc(p, "covered", "--epic", "E01")
    check(s, "已覆盖汇总：AC 列拆成逐个编号，INV 行也收", rc == 0 and "| STORY-E01-001 | AC-06 | `AIT#page`" in out
          and "| STORY-E01-001 | INV-01 | `AT#dup`" in out and "| STORY-E01-001 | AC-02 | `AIT#ok`" in out, out[-900:])
    inc = (TPL / "backend/skills/story-splitting/templates/increment-card-template.md").read_text(encoding="utf-8")
    inc = inc.replace("| 状态 | 草稿 / 已确认 / 已完成", "| 状态 | 已完成 |", 1).replace("{Epic编号}", "E01")
    inc = inc.replace("| 来源 | 变更：", "| **来源** | **变更**：", 1).replace("### AC-01：{标题}", "### AC-01：按城市查询")
    inc = inc.replace("| AC-01 | | | 成功 | | | |", "| AC-01 | `QIT#byCity` | 集成 | 成功 | | 本项目 | |")
    (req / "STORY-E01-012-city.md").write_text(inc, encoding="utf-8")
    rc, out = wc(p, "coverage", "--epic", "E01")
    check(s, "增量卡：来源写成加粗的「**来源** | **变更**：」也认，coverage 不再 SKIP", "[PASS] AC → 测试规格 STORY-E01-012" in out, out[-600:])

    # 4. stale：只在回写候选 / 变更记录里提到 ADR 不算改了 ADR
    def git(*a: str) -> None:
        subprocess.run(["git", "-C", str(p), "-c", "user.name=t", "-c", "user.email=t@t", *a], capture_output=True, check=True)
    git("init", "-q")
    (req / "STORY-E01-010-e.md").write_text(conf(_story("E01", "010", "无", "### AC-01：x")) + "\n依据 ADR-05、ADR-03\n", encoding="utf-8")
    hld = p / "docs/design/hld/HLD-EPIC-E01-x.md"
    hld.write_text("# HLD\n\n## 9. 关键 ADR\n\n| ADR-03 | 宿主事务 |\n\n## ADR-05：缓存走基座\n\n结论：走基座。\n\n### 11.1 回写候选\n\n| 编号 | 目标卡 | 目标工件 | 要改什么 | 依据 |\n|---|---|---|---|---|\n\n## 12. 变更记录\n\n| d | 初版 |\n", encoding="utf-8")
    git("add", "-A"); git("commit", "-qm", "init")
    hld.write_text(hld.read_text(encoding="utf-8").replace("|---|---|---|---|---|\n", "|---|---|---|---|---|\n| WB-E01-HLD-01 | STORY-E01-010 | 需求卡 | 按 ADR-05 改 | ADR-05、ADR-03 |\n")
                   .replace("| d | 初版 |", "| d | 初版 |\n| d2 | 加回写候选，ADR-05 ADR-03 |"), encoding="utf-8")
    git("commit", "-qam", "hld: 加回写候选")
    rc, out = wc(p, "stale", "--epic", "E01")
    check(s, "过期提示：概设只在 §11.1 回写候选和变更记录里加了提到 ADR 的行，不算改了 ADR", "STORY-E01-010" not in out and "[PASS]" in out, out[-500:])
    hld.write_text(hld.read_text(encoding="utf-8").replace("结论：走基座。", "结论：改为本地缓存。"), encoding="utf-8")
    git("commit", "-qam", "hld: 改 ADR-05")
    rc, out = wc(p, "stale", "--epic", "E01")
    check(s, "过期提示：ADR 正文改了照样提示", "STORY-E01-010 引用 ADR-05" in out and "ADR-03" not in out.split("STORY-E01-010 引用 ADR-05")[0].split("[WARN]")[-1], out[-500:])

    # 5. changes：没有标题的修订记录表、「修订历史」节里的编号不算新编号
    old, new = p / "prd-old.md", p / "prd-new.md"
    old.write_text("# PRD\n\n**修订记录**\n\n| 版本 | 日期 | 修订内容 |\n|---|---|---|\n| 1.0 | d | 首版 |\n\n## 1. 功能\nBR-01\n", encoding="utf-8")
    new.write_text("# PRD\n\n**修订记录**\n\n| 版本 | 日期 | 修订内容 |\n|---|---|---|\n| 1.0 | d | 首版 |\n| 1.1 | d2 | 新增 BR-02，删掉 BR-77 |\n\n"
                   "## 1. 功能\nBR-01 BR-02\n\n## 附：修订历史\n\n删 BR-88\n", encoding="utf-8")
    rc, out = wc(p, "changes", "--old", str(old), "--new", str(new))
    ids = out.split("新出现的编号：")[1].split("\n")[0] if "新出现的编号：" in out else ""
    check(s, "变更比对：修订记录表（无标题）和「修订历史」节里的编号不算新编号", "BR-02" in ids and "BR-77" not in ids and "BR-88" not in ids
          and "新增 BR-02" in out.split("修订记录最后一行：")[1], out[-500:])

    # 6. all 含 ledger
    (req / "RUN-E01.md").write_text("# 台账\n\n## 排队待修\n\n| 卡 | 事项 |\n|---|---|\n| 007 | 补测试 |\n\n## 要你定的\n\n| 编号 | 事项 | 选项 | 答复 |\n|---|---|---|---|\n", encoding="utf-8")
    rc, out = wc(p, "all", "--epic", "E01")
    check(s, "all：有台账时带上台账计数（只提示）", "[WARN] 运行台账 E01：排队待修 1 条" in out, out[-500:])

    # 7. reserve-bf 多张卡
    bi = p / "AI-Native/backend/standards/base-integration.md"
    bi.parent.mkdir(parents=True)
    bi.write_text("# 基座接入\n\n## 基座事实表\n\n| 编号 | 结论 |\n|---|---|\n| BF-03 | x |\n\n## 基座接入冒烟\n", encoding="utf-8")
    rc, out = r.run([str(r.bin / "python3"), str(TPL / "backend/scripts/card_ops.py"), "reserve-bf", "STORY-E01-007", "STORY-E01-009", "--size", "5", "--root", str(p)])
    inc_card = req / "STORY-E01-012-city.md"
    inc_card.write_text(inc.replace("| 状态 | 已完成 |", "| 状态 | 草稿 |", 1), encoding="utf-8")
    rc2, out2 = r.run([str(r.bin / "python3"), str(TPL / "backend/scripts/card_ops.py"), "confirm", "STORY-E01-012", "STORY-E01-007", "--what", "story", "--note", "用户确认分级", "--root", str(p)])
    t12, t07 = inc_card.read_text(encoding="utf-8"), (req / "STORY-E01-007-b.md").read_text(encoding="utf-8")
    check(s, "confirm：增量卡状态写「已确认（增量卡免需求卡审查…）」，普通卡仍是「已确认」",
          rc2 == 0 and "| 状态 | 已确认（增量卡免需求卡审查，按 change-intake §四） |" in t12 and "| 状态 | 已确认 |" in t07, out2[-400:])
    check(s, "reserve-bf：给多张卡时逐张预留，号段依次往后排", rc == 0 and "BF-04～BF-08" in out and "BF-09～BF-13" in out
          and "| STORY-E01-009 |" in bi.read_text(encoding="utf-8"), out[-400:])


def concurrent_reservations(python: str, proj: pathlib.Path, env: dict) -> None:
    """用独立进程同时争用事实表；也可在 Windows 原生解释器单独调用。"""
    table = proj / "AI-Native/backend/standards/base-integration.md"
    table.parent.mkdir(parents=True, exist_ok=True)
    table.write_text("## 基座事实表\n\n<!-- /project:reserve -->\n", encoding="utf-8")
    script = TPL / "backend/scripts/card_ops.py"
    cmd = [python, str(script), "reserve-bf", "--root", str(proj), "--size", "3"]
    ids = [f"STORY-E01-{i:03d}" for i in range(1, 7)]
    workers = [subprocess.Popen([*cmd, sid], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
               for sid in ids + ids[:2]]
    logs = [p.communicate()[0].decode("utf-8", "replace") for p in workers]
    rows = re.findall(r"^\| BF-(\d+)～BF-(\d+) \| (STORY-E01-\d+) \|", rd(table), re.M)
    check("卡片杂活脚本", "并发预留不丢行、不同卡不重叠、重复申请幂等",
          all(p.returncode == 0 for p in workers) and sorted(s for _, _, s in rows) == ids
          and sorted((int(a), int(b)) for a, b, _ in rows) == [(i, i + 2) for i in range(1, 19, 3)],
          "".join(logs) + str(rows))
    before = rd(table)
    bad = subprocess.run([*cmd, ids[0], "--more", "--size", "0"], env=env, capture_output=True)
    check("卡片杂活脚本", "无效号段长度不得写回", bad.returncode != 0 and before == rd(table))


def scene_card_ops(r: Runner) -> None:
    """卡片杂活脚本 card_ops.py：翻状态、finish 前检查、预留事实编号、按卡号归集改动。"""
    s = "卡片杂活脚本"
    concurrent_reservations(str(r.bin / "python3"), r.root / "concurrent-bf", r.env)
    script = TPL / "backend" / "scripts" / "card_ops.py"
    proj = r.root / "cardops"
    for d in ("docs/requirements/E01", "docs/design/E01", "docs/test-spec/E01", "AI-Native/backend/standards"):
        (proj / d).mkdir(parents=True)
    tpl_story = (TPL / "backend/skills/story-splitting/templates/story-template.md").read_text(encoding="utf-8")
    story = proj / "docs/requirements/E01/STORY-E01-003-x.md"
    story.write_text(re.sub(r"^\| 状态 \|[^\n]*", "| 状态 | 草稿 |", tpl_story, count=1, flags=re.M), encoding="utf-8")
    dd = proj / "docs/design/E01/DD-STORY-E01-003-x.md"
    dd.write_text("# DD\n\n| 字段 | 值 |\n|---|---|\n| 状态 | 评审中 |\n\n## 10.1 回写候选\n\n| 编号 | 目标卡 | 目标工件 | 要改什么 | 依据 |\n|---|---|---|---|---|\n"
                  "| WB-E01-003-02 | STORY-E01-001-base | 测试规格 | 更新共享测试环境 | AC-01 |\n"
                  "| WB-E01-003-03 | STORY-E01-004 | 详设 | 补接口约束 | AC-02 |\n"
                  "| WB-E01-003-01 | — | 画像 | 补封装类 | BF-60 |\n\n## 11. 变更记录\n\n| 日期 | 变更 | 作者 |\n|------|------|------|\n| | | |\n", encoding="utf-8")
    ts = proj / "docs/test-spec/E01/TS-STORY-E01-003-x.md"
    ts.write_text("# TS\n\n| 字段 | 值 |\n|---|---|\n| 状态 | 草稿 |\n\n## 2. AC → 用例追溯表\n\n| AC | 用例（测试类#方法） | 层 | 成败 |\n|---|---|---|---|\n"
                  "| AC-01 | `FooIT#creates` | 集成 | 成功 |\n\n### 2.1 反证表\n\n"
                  + [l for l in (TPL / "backend/skills/test-spec-alignment/templates/ts-template.md").read_text(encoding="utf-8").splitlines() if l.startswith("| 用例（测试类#方法） | 改坏")][0]
                  + "\n|---|---|---|---|\n| `BarTest#rejectsDup` | 去掉查重 | 只有它断言 409，`Props#dupFlag` 为真 | 红 |\n", encoding="utf-8")
    land = proj / "AI-Native/backend/architecture"
    land.mkdir(parents=True)
    (land / "system-landscape.md").write_text("# 画像\n", encoding="utf-8")
    shutil.copy(TPL / "backend/standards/base-integration.md", proj / "AI-Native/backend/standards/base-integration.md")
    run = lambda *a: r.run([str(r.bin / "python3"), str(script), *a, "--root", str(proj)])
    rc, out = run("confirm", "STORY-E01-003", "--what", "dd")
    check(s, "confirm 不写闭环摘要时拒绝", rc != 0, out[-200:])
    rc, out = run("finish", "STORY-E01-003", "--note", "代码审查闭环")
    check(s, "finish：详设、测试规格没确认、回写候选没关时拒绝，并逐条说明", rc == 1 and "DD-STORY-E01-003" in out and "TS-STORY-E01-003" in out
          and "WB-E01-003-01" in out and "| 状态 | 草稿 |" in rd(story), out[-500:])
    rc, out = run("confirm", "STORY-E01-003", "--what", "dd,ts", "--note", "DD/TS 审查闭环")
    check(s, "confirm：详设和测试规格一起改为已确认，变更记录追加一行、模板空行去掉",
          rc == 0 and "| 状态 | 已确认 |" in rd(dd) and "| 状态 | 已确认 |" in rd(ts) and "DD/TS 审查闭环" in rd(dd) and "| | | |" not in rd(dd), out[-300:])
    (land / "system-landscape.md").write_text("# 画像\n## 变更记录\n| 2026 | 按 WB-E01-003-01 补封装类 |\n", encoding="utf-8")
    rc, out = run("finish", "STORY-E01-003", "--note", "代码审查 L2 闭环")
    check(s, "finish：测试规格写的「测试类#方法」在代码里找不到时拒绝", rc == 1 and "FooIT#creates" in out and "BarTest#rejectsDup" in out, out[-500:])
    (proj / "app/src/test/java/x").mkdir(parents=True)
    ts.write_text(rd(ts).replace("| AC-01 | `FooIT#creates` | 集成 | 成功 |", "| AC-01 | `FooIT#creates` | 集成 | 成功 |\n| AC-01 | `FooIT.Dup#rejected` | 集成 | 失败 |")
                  + "\n## 7. 变更记录\n\n| 日期 | 变更 |\n|---|---|\n| 2026 | 用例由 `FooIT#dupFails` 改名为 `FooIT.Dup#rejected` |\n", encoding="utf-8")
    (proj / "app/src/test/java/x/FooIT.java").write_text("class FooIT { @Test void creates() {} @Nested class Dup { @Test void rejected() {} } }", encoding="utf-8")
    (proj / "app/src/test/java/x/BarTest.java").write_text("class BarTest { @Test void rejectsDup() {} }", encoding="utf-8")
    ts.write_text(rd(ts).replace("| AC-01 | `FooIT#creates` | 集成 | 成功 |", "| AC-01 | `FooIT#creates` | 集成 | 成功 `Props#defaultId` 为空 |"), encoding="utf-8")
    rc, out = run("finish", "STORY-E01-003", "--note", "缺需求确认")
    check(s, "finish：DD、TS 和测试齐全也不能跳过草稿需求卡",
          rc == 1 and "需求卡尚未确认" in out and "| 状态 | 草稿 |" in rd(story), out)
    rc, out = run("confirm", "STORY-E01-003", "--what", "story", "--note", "需求审查闭环")
    check(s, "confirm：确认需求卡后允许进入收尾检查", rc == 0, out)
    target = story.with_name("STORY-E01-001-base.md")
    target_ts = ts.with_name("TS-STORY-E01-001-base.md")

    def workflow(*args):
        return r.run([str(r.bin / "python3"), str(script.with_name("workflow_checks.py")), *args, "--root", str(proj)])

    for state, body in (("已完成", None), ("`已完成`", None), ("**已完成**", None),
                        ("**已完成**", "# TS\n正文提及 WB-E01-003-02\n## 变更记录\n")):
        target.write_text(f"# Story\n| 状态 | {state} |\n", encoding="utf-8")
        if body:
            target_ts.write_text(body, encoding="utf-8")
        case = "只在正文提及编号" if body else "缺目标工件"
        rc, out = workflow("writebacks", "--source", "STORY-E01-003")
        blocked, why = run("finish", "STORY-E01-003", "--note", "尝试提前完成")
        check(s, f"目标卡 {state} {case}时，来源检查和完成命令都拦截，未展开卡仍延后",
              rc == blocked == 1 and "WB-E01-003-02" in out and "WB-E01-003-02" in why
              and "WB-E01-003-03" not in out + why and "| 状态 | 已确认 |" in rd(story), out + why)
        rc, out = workflow("all")
        failure = out.partition("[FAIL] 回写候选（")[2].split("\n[")[0]
        check(s, f"all：目标卡 {state} {case}时即使没有详设也须关闭回写",
              rc == 1 and "WB-E01-003-02" in failure and "WB-E01-003-03" not in failure, out[-900:])
    target_ts.write_text(rd(target_ts) + "| 2026 | WB-E01-003-02 更新共享测试环境 |\n", encoding="utf-8")
    rc, out = workflow("writebacks", "--source", "STORY-E01-003")
    check(s, "已完成卡写入变更记录后来源检查通过", rc == 0 and "2 条都已关" in out, out)
    # 两卡均已开工，来源卡先完成，目标卡仍需处理开工后收到的回写。
    dest = story.with_name("STORY-E01-004-y.md")
    dest_dd = dd.with_name("DD-STORY-E01-004-y.md")
    for path in (dest, dest_dd, ts.with_name("TS-STORY-E01-004-y.md")):
        path.write_text("# 测试\n\n| 状态 | 已确认 |\n\n## 变更记录\n", encoding="utf-8")
    rc, out = run("finish", "STORY-E01-003", "--note", "代码审查 L2 闭环")
    check(s, "finish：嵌套测试类到外层类文件里找，变更记录里的旧方法名、预期列里的「类#属性」都不算", rc == 0, out[-300:])
    check(s, "finish：条件满足后需求卡改为已完成", rc == 0 and "| 状态 | 已完成 |" in rd(story) and "代码审查 L2 闭环" in rd(story), out[-300:])
    dd.with_name("DD-STORY-E01-009-z.md").write_text(
        "# DD\n\n| 状态 | 评审中 |\n\n## 10.1 回写候选\n| WB-E01-009-01 | STORY-E01-004 | 详设 | 待审 | AC-01 |\n", encoding="utf-8")
    before = rd(dest)
    source_rc, _ = workflow("writebacks", "--source", "STORY-E01-004")
    rc, out = workflow("writebacks", "--target", "STORY-E01-004")
    check(s, "收尾构建前：本卡发出的回写通过，指向本卡的到期回写仍会拦截",
          source_rc == 0 and rc == 1 and "WB-E01-003-03" in out and rd(dest) == before, out)
    rc, out = run("finish", "STORY-E01-004", "--note", "尝试提前完成")
    check(s, "finish：拦截指向本卡的到期回写，来源仍在评审的延后，失败不改卡",
          rc == 1 and "WB-E01-003-03" in out and "WB-E01-009-01" not in out and rd(dest) == before, out)
    dest_dd.write_text(rd(dest_dd) + "| 2026 | WB-E01-003-03 补接口约束 |\n", encoding="utf-8")
    rc, out = workflow("writebacks", "--target", "STORY-E01-004")
    check(s, "收尾构建前：到期回写已关，来源仍在评审的回写仅提示",
          rc == 0 and "[WARN]" in out and "WB-E01-009-01" in out and "WB-E01-003-03" not in out, out)
    rc, out = run("finish", "STORY-E01-004", "--note", "回写已关")
    check(s, "finish：补齐目标工件变更记录后可完成", rc == 0 and "| 状态 | 已完成 |" in rd(dest), out)
    # 同一卡分开确认时，未通过的工件不能被一起翻状态或提前交付。
    for seq, first, other in (("005", "dd", "ts"), ("006", "ts", "dd")):
        sid = f"STORY-E01-{seq}"
        docs = {key: path.with_name(path.name.replace("003", seq))
                for key, path in (("story", story), ("dd", dd), ("ts", ts))}
        for path in docs.values():
            path.write_text("# 测试\n\n| 状态 | 评审中 |\n", encoding="utf-8")
        rc, out = run("confirm", sid, "--what", "story", "--note", "只确认需求")
        check(s, f"{sid} 只确认需求时不连带确认 DD 和 TS",
              rc == 0 and "| 状态 | 已确认 |" in rd(docs["story"])
              and all("| 状态 | 评审中 |" in rd(docs[k]) for k in ("dd", "ts")), out)
        rc, out = run("confirm", sid, "--what", first, "--note", "单份已审")
        frozen = rd(docs[first])
        blocked, why = run("finish", sid, "--note", "尝试提前完成")
        check(s, f"只确认 {first} 时，未确认的 {other} 阻止完成",
              rc == 0 and "| 状态 | 已确认 |" in frozen and blocked == 1 and docs[other].name in why
              and "| 状态 | 已确认 |" in rd(docs["story"]), out + why)
        rc, out = run("confirm", sid, "--what", other, "--note", "补审另一份")
        if first == "dd":
            # 只退回需求卡，已审设计和测试结论仍有效。
            rejected = rd(docs["story"]).replace("| 状态 | 已确认 |", "| 状态 | 评审中 |", 1)
            docs["story"].write_text(rejected, encoding="utf-8")
            blocked, why = run("finish", sid, "--note", "中断后尝试完成")
            check(s, "finish：只退回 Story 时不能沿用 DD 和 TS 的状态放行",
                  blocked == 1 and "需求卡尚未确认" in why and rd(docs["story"]) == rejected, why)
            run("confirm", sid, "--what", "story", "--note", "需求复核通过")
        done, result = run("finish", sid, "--note", "两份均已审")
        check(s, f"补审 {other} 后可以完成，原 {first} 未重复确认",
              rc == done == 0 and rd(docs[first]) == frozen and "| 状态 | 已完成 |" in rd(docs["story"]), out + result)
    inc = story.with_name("STORY-E01-007-inc.md")
    inc.write_text("# 增量卡\n\n| 来源 | 变更：补充校验 |\n| 状态 | 草稿 |\n", encoding="utf-8")
    blocked, why = run("finish", "STORY-E01-007", "--note", "未确认")
    rc, out = run("confirm", "STORY-E01-007", "--what", "story", "--note", "用户确认分级与影响")
    done, result = run("finish", "STORY-E01-007", "--note", "增量卡审查闭环")
    check(s, "finish：增量卡须确认需求，确认后仍免单独 DD 和 TS",
          blocked == 1 and "需求卡尚未确认" in why and rc == done == 0 and "| 状态 | 已完成 |" in rd(inc),
          why + out + result)
    legacy = story.with_name("STORY-E01-008-legacy.md")
    for status, expected in (("**评审中**", 1), ("**已确认**", 0), ("`已确认`", 0)):
        legacy.write_text(f"# 旧增量卡\n\n| 来源 | 变更：补充校验 |\n| 状态 | {status} |\n", encoding="utf-8")
        rc, out = run("finish", "STORY-E01-008", "--note", "兼容旧状态格式")
        final_state = status if expected else "已完成"
        check(s, f"finish：已有卡的状态值 {status} 与纯文本判定一致",
              rc == expected and f"| 状态 | {final_state} |" in rd(legacy), out)
    bi = proj / "AI-Native/backend/standards/base-integration.md"
    with open(bi, "a", encoding="utf-8") as fh:
        fh.write("")
    txt = rd(bi).replace("|------|------|------------------------------|-----------------|----------|----------|",
                         "|------|------|------------------------------|-----------------|----------|----------|\n| BF-12 | 鉴权 | x | y | z | 读源码 | 接入 |", 1)
    bi.write_text(txt, encoding="utf-8")
    rc, out = run("reserve-bf", "STORY-E01-003", "--size", "5")
    rc2, out2 = run("reserve-bf", "STORY-E01-004")
    rc3, out3 = run("reserve-bf", "STORY-E01-003")
    check(s, "预留事实编号：从现有最大号之后开始，号段不重叠，同一张卡不重复预留",
          rc == rc2 == rc3 == 0 and "BF-13～BF-17" in out and "BF-18～BF-27" in out2 and "已经预留过" in out3
          and rd(bi).count("| STORY-E01-003 |") == 1, out + out2 + out3)
    rc, out = run("reserve-bf", "STORY-E01-003", "--more", "--size", "3")
    rc2, out2 = run("reserve-bf", "STORY-E01-003 x")
    check(s, "预留事实编号：--more 给同一张卡追加一段、接着全部号段往后排；卡号写错拒绝",
          rc == 0 and "BF-28～BF-30" in out and "| STORY-E01-003（追加） |" in rd(bi) and rc2 == 1 and "卡号" in out2, out + out2)
    subprocess.run(["git", "-C", str(proj), "init", "-q"], check=True, capture_output=True)
    (proj / "src").mkdir()
    (proj / "src/A.java").write_text("x", encoding="utf-8")
    (proj / "docs/requirements/E01/STORY-E01-004-y.md").write_text("x", encoding="utf-8")
    rc, out = run("files", "STORY-E01-003")
    check(s, "按卡号归集：本卡、别的卡、归属不明分三组，默认不暂存",
          rc == 0 and "TS-STORY-E01-003-x.md" in out.split("别的卡的")[0] and "STORY-E01-004-y.md" in out.split("别的卡的")[1].split("归属不明")[0]
          and "src/A.java" in out.split("归属不明")[1], out[-600:])


def _git_commit_all(path: pathlib.Path) -> None:
    if not (path / ".git").exists():
        subprocess.run(["git", "init", "-q"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=path, check=True, capture_output=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"], cwd=path, check=True, capture_output=True)


def _fhash(r: Runner, f: pathlib.Path) -> str:
    code = "import sys; sys.path.insert(0, sys.argv[1]); import onboard; print(onboard.fhash(open(sys.argv[2], 'rb').read()))"
    return r.run([str(r.bin / "python3"), "-c", code, str(TPL / "scripts"), str(f)])[1].strip()


def _tpl_old_version(path: str) -> str:
    """模板仓里这个文件和当前不同的一个旧版内容（没有就返回空）。"""
    cur = rd(TPL / path)
    for rv in subprocess.run(["git", "log", "--format=%H", "--", path], cwd=TPL, capture_output=True, text=True).stdout.split()[1:]:
        old = subprocess.run(["git", "show", f"{rv}:{path}"], cwd=TPL, capture_output=True, text=True, encoding="utf-8").stdout
        if old and old != cur and "<!-- arch:" not in old:
            return old
    return ""


def scene_upgrade(r: Runner) -> None:
    """模板升级：默认预演、--apply 写入；没改过的换新、模板没动的不提示、项目删掉的不装回、项目段落保留、早期项目按模板历史识别。"""
    s = "模板升级"
    proj = r.root / "upgrade-app"
    proj.mkdir()
    rc, out = r.onboard("--target", str(proj), "--agent", "none")
    no_crash(s, rc, out, "接入")
    st = json.loads(rd(proj / ".ai-native/onboard.json") or "{}")
    hashes = json.loads(rd(proj / ".ai-native/template-files.json") or "{}")
    check(s, "接入时记下模板提交号和日期", len(st.get("template_rev", "")) == 40 and re.match(r"\d{4}-\d{2}-\d{2}$", st.get("template_date", "")), str(st)[:300])
    check(s, "接入时记下每个装进项目的文件和项目根入口的校验值", "backend/rules/code-review.md" in hashes and "../AGENTS.md" in hashes, str(list(hashes))[:300])
    _git_commit_all(proj)
    rc, out = r.onboard("upgrade", "--target", str(proj))
    check(s, "刚接入就预演：没有要换、要手工合并的文件", rc == 0 and "替换 0 个" in out and "新增 0 个" in out and "手工合并" not in out, out[-600:])
    ai = proj / "AI-Native"
    old_rule, mine, gone_f = ai / "backend/rules/code-review.md", ai / "backend/rules/story-review.md", ai / "backend/rules/retired.md"
    old_rule.write_text("旧版规则\n", encoding="utf-8")                       # 模拟旧版模板装的、项目没改过
    hashes["backend/rules/code-review.md"] = _fhash(r, old_rule)
    mine.write_text(rd(mine) + "\n项目自己加的一行\n", encoding="utf-8")       # 项目改过、模板没变
    both = ai / "backend/rules/change-intake.md"                             # 项目改过、模板也变了
    both.write_text(rd(both) + "\n项目改的\n", encoding="utf-8")
    hashes["backend/rules/change-intake.md"] = "0" * 64
    gone_f.write_text("x", encoding="utf-8")                                 # 模板后来删掉的文件
    hashes["backend/rules/retired.md"] = _fhash(r, gone_f)
    (ai / "backend/rules/memory-safe-io.md").unlink()                        # 新版模板新增的文件（校验值表里没有）
    hashes.pop("backend/rules/memory-safe-io.md", None)
    shutil.rmtree(ai / "backend/skills/legacy-test-migration")              # 项目裁剪掉的技能
    land = ai / "backend/architecture/system-landscape.md"
    land.write_text(rd(land) + "\n项目事实\n", encoding="utf-8")
    (proj / "工程规范.md").write_text("# 模块边界\n", encoding="utf8")
    rc, _ = r.project_cmd(proj, "adopt", "--supplement", "architecture-boundary=工程规范.md#模块边界")
    std = ai / "backend/standards/architecture-boundary.md"
    std.write_text(rd(std) + "\n旧版默认条款\n", encoding="utf8")
    hashes["backend/standards/architecture-boundary.md"] = _fhash(r, std)
    (proj / ".ai-native/template-files.json").write_text(json.dumps(hashes), encoding="utf-8")
    old = subprocess.run(["git", "log", "-1", "--format=%H", "HEAD~1"], cwd=TPL, capture_output=True, text=True).stdout.strip()
    st.update({"template_rev": old, "template_date": "2000-01-01"})
    (proj / ".ai-native/onboard.json").write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    rc, out = r.onboard("upgrade", "--target", str(proj))
    check(s, "默认只预演，不改文件", rc == 0 and "旧版规则" in rd(old_rule) and "只是预演" in out, out[-600:])
    rc, out = r.onboard("upgrade", "--target", str(proj), "--apply")
    check(s, "工作区有未提交改动时 --apply 停下", rc == 1 and "未提交" in out and "旧版规则" in rd(old_rule), out[-400:])
    _git_commit_all(proj)
    rc, out = r.onboard("upgrade", "--target", str(proj), "--apply")
    no_crash(s, rc, out, "升级")
    next_step = row(out, "[升级] 下一步")
    check(s, "升级后先自检，再按接入指南判断审查范围",
          0 <= next_step.find("onboard.py check") < next_step.find("ONBOARDING.md 第 4 步") < next_step.find("提交"), next_step)
    def section_of(title: str) -> str:
        return out.split(title)[1].split("\n[升级]")[0] if title in out else ""
    check(s, "项目没改过的文件换成新版，按名字列出", "旧版规则" not in rd(old_rule) and "L0" in rd(old_rule) and "backend/rules/code-review.md" in section_of("替换成新版"), out[-900:])
    check(s, "项目改过、模板没变的：不动，也不提示", "项目自己加的一行" in rd(mine) and "story-review.md" not in out, out[-900:])
    check(s, "两边都改过的：不动，列进「手工合并」", "项目改的" in rd(both) and "change-intake.md" in section_of("手工合并"), out[-900:])
    check(s, "新版新增的文件装上并列出名字", (ai / "backend/rules/memory-safe-io.md").is_file() and "memory-safe-io.md" in section_of("新增（"), out[-900:])
    check(s, "项目裁剪掉的技能不装回，只列出", not (ai / "backend/skills/legacy-test-migration").exists()
          and "legacy-test-migration" in section_of("项目删掉的") and "legacy-test-migration" not in section_of("新增（"), out[-900:])
    check(s, "模板删掉的文件列出来，不自动删", gone_f.is_file() and "backend/rules/retired.md" in section_of("已删除"), out[-900:])
    check(s, "项目资产（画像）不碰", "项目事实" in rd(land))
    check(s, "升级替换旧默认条款，保留补充规范", "旧版默认条款" not in rd(std) and rd(std).count("工程规范.md#模块边界") == 1)
    check(s, "列出跨过的模板提交和升级说明", "跨过的模板提交" in out and "升级说明" in out, out[-800:])
    st2 = json.loads(rd(proj / ".ai-native/onboard.json") or "{}")
    head = subprocess.run(["git", "log", "-1", "--format=%H"], cwd=TPL, capture_output=True, text=True).stdout.strip()
    check(s, "升级后记下新的模板提交号", st2.get("template_rev") == head, str(st2)[:200])
    _git_commit_all(proj)
    rc, out = r.onboard("upgrade", "--target", str(proj))
    check(s, "再预演一次：没有要替换的，项目改过而模板没变的不再列出", "替换 0 个" in out and "story-review.md" not in out, out[-600:])

    # 入口模板和项目根 AGENTS.md 都是旧版、项目没改过：一次 --apply 就把根入口升到新版
    root_ag, ag_tpl = proj / "AGENTS.md", ai / "templates/AGENTS.template.md"
    fresh = rd(root_ag)
    root_ag.write_text("旧版入口\n", encoding="utf-8")
    ag_tpl.write_text("旧版入口模板\n", encoding="utf-8")
    hashes = json.loads(rd(proj / ".ai-native/template-files.json"))
    hashes["../AGENTS.md"], hashes["templates/AGENTS.template.md"] = _fhash(r, root_ag), _fhash(r, ag_tpl)
    (proj / ".ai-native/template-files.json").write_text(json.dumps(hashes), encoding="utf-8")
    _git_commit_all(proj)
    rc, out = r.onboard("upgrade", "--target", str(proj), "--apply")
    check(s, "入口模板也是旧版时，项目根 AGENTS.md 一次升级就换成新版", rc == 0 and rd(root_ag) == fresh and "旧版入口模板" not in rd(ag_tpl), out[-600:])
    _git_commit_all(proj)

    # 新版模板删掉或改名了项目段落标记：项目里那段有内容就不自动替换，列进手工合并
    code = ("import sys; sys.path.insert(0, sys.argv[1]); import onboard as o; "
            "cur = b'x\\n<!-- project:facts -->\\n| BF-01 |\\n<!-- /project:facts -->\\n'; "
            "print(o.lost_blocks(b'y\\n<!-- project:fact -->\\n<!-- /project:fact -->\\n', cur), "
            "o.lost_blocks(b'y\\n<!-- project:facts -->\\n<!-- /project:facts -->\\n', cur))")
    rc, out = r.run([str(r.bin / "python3"), "-c", code, str(TPL / "scripts")])
    check(s, "新版模板没有项目段落 facts 时认出来会丢内容，标记还在时不误报", rc == 0 and out.strip() == "['facts'] []", out[-300:])
    rc, out = r.run([str(r.bin / "python3"), "-c", "import sys; sys.path.insert(0, sys.argv[1]); import onboard as o, inspect; "
                     "src = inspect.getsource(o.upgrade); print(src.index('lost_blocks(new, cur)') < src.index('rec and h_cur == rec'))", str(TPL / "scripts")])
    check(s, "升级时先查项目段落会不会丢，再按「项目没改过」替换", out.strip() == "True", out[-300:])

    # 滚动拆卡：还有没展开的卡时，--status 和门禁都不说「可以收尾」；Epic 标已完成会报失败
    epics, e01 = proj / "docs/requirements/epics", proj / "docs/requirements/E01"
    epics.mkdir(parents=True, exist_ok=True)
    e01.mkdir(parents=True, exist_ok=True)
    card = ("# Epic：EPIC-E01-demo\n\n| 字段 | 值 |\n|------|-----|\n| 编号 | `E01` |\n| 名称 | 演示 |\n| slug | `demo` |\n| 状态 | 已确认 |\n"
            "| 交付状态 | 进行中 |\n| 前置 Epic | — |\n| 目标版本 | `0.1.0` |\n")
    (epics / "EPIC-E01-demo.md").write_text(card, encoding="utf-8")
    (e01 / "STORY-E01-001-a.md").write_text("# STORY-E01-001-a\n\n| 字段 | 值 |\n|---|---|\n| 状态 | 已完成 |\n", encoding="utf-8")
    plan = rd(TPL / "backend/skills/story-splitting/templates/epic-plan-template.md").replace("{Epic编号}", "E01")
    (e01 / "README-E01-交付计划.md").write_text(plan, encoding="utf-8")
    reg = [str(r.bin / "python3"), "AI-Native/backend/scripts/epic_registry.py"]
    rc, out = r.run(reg + ["--status"], cwd=proj)
    check(s, "滚动拆卡：--status 在还有没展开的卡时建议展开下一波，不说可以收尾", "没展开" in out and "可以收尾发版" not in out, out[-600:])
    rc, out = r.run(reg, cwd=proj)
    check(s, "滚动拆卡：门禁提示展开下一波", "没展开" in out and "可收尾" not in out, out[-600:])
    # 同一波里，未完成、未知依赖和可推进的卡不能只靠卡号排序。
    for n, dep in (("002", "无"), ("003", "STORY-E01-002"), ("004", "STORY-E01-001"),
                   ("005", "STORY-E01-009"), ("006", "无"), ("007", "待定"), ("008", "无"),
                   ("010", "STORY-E01-001、待定"), ("011", "STORY-E01-001、[TBD]"),
                   ("012", "STORY-E01-001、STORY-{Epic编号}-{序号}")):
        text = _story("E01", n, dep, "")
        if n != "002":
            text = text.replace("草稿", "已确认")
        if n in ("006", "010", "011", "012"):
            text = text.replace("| 状态 | 已确认 |", "| 来源 | 变更：修订 |\n| 状态 | 已确认（增量卡） |")
        (e01 / f"STORY-E01-{n}-x.md").write_text(text, encoding="utf-8")
    for area, prefix in (("design", "DD"), ("test-spec", "TS")):
        path = proj / f"docs/{area}/E01/{prefix}-STORY-E01-008-x.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("| 状态 | 已确认 |\n", encoding="utf-8")
    rc, out = r.run(reg + ["--status"], cwd=proj)
    check(s, "进度：并列列出各阶段候选、未完成与缺失的上游，不把消费方当依赖",
          rc == 0 and all(x in out for x in ("待确认需求：STORY-E01-002", "STORY-E01-003 ← STORY-E01-002",
          "详设或测试规格待完成/确认：STORY-E01-004", "STORY-E01-005 ← STORY-E01-009",
          "编码或续修候选：STORY-E01-006，STORY-E01-008", "核对阻塞依赖：STORY-E01-007")), out[-900:])
    check(s, "进度：有已完成前置卡时仍识别同一格的待定项、TBD 和卡号占位符",
          rc == 0 and "核对阻塞依赖：STORY-E01-007，STORY-E01-010，STORY-E01-011，STORY-E01-012" in out,
          out[-900:])
    (epics / "EPIC-E01-demo.md").write_text(card.replace("| 交付状态 | 进行中 |", "| 交付状态 | 已完成 |"), encoding="utf-8")
    rc, out = r.run(reg + ["--status"], cwd=proj)
    check(s, "收尾提示限定交付仓与标签", rc == 0 and "核对交付仓" in out and "git add -A" not in out
          and "--tags" not in out and "git push origin" not in out, out[-550:])
    rc, out = r.run(reg, cwd=proj)
    check(s, "滚动拆卡：Epic 标了已完成却还有没展开的卡，门禁报失败", rc != 0 and "还有没展开的卡" in out, out[-600:])

    # 校验器第 1b 步：规则里写死 Agent 工具名会被拦
    bad = ai / "backend/rules/tool-name.md"
    bad.write_text("派发时用 invoke_subagent 开子代理\n", encoding="utf-8")
    rc, out = r.run(["bash", "AI-Native/backend/scripts/validate-skills.sh", "--quiet-tick"], cwd=proj)
    check(s, "校验器拦住写死的工具名", rc != 0 and "写死了工具名" in out and "tool-name.md" in out, out[-400:])
    bad.unlink()


def scene_upgrade_base(r: Runner) -> None:
    """依赖基座的项目：规范里的项目段落（必答项、事实行、编号预留）不算改动，升级换规则文字、保留项目内容；早期项目按模板历史识别。"""
    s = "模板升级（基座项目与早期项目）"
    ws = r.root / "upg-base"
    proj = ws / "app"
    proj.mkdir(parents=True)
    shutil.copytree(FIX / "base" / "demo-platform", ws / "demo-platform")
    rc, out = r.onboard("--target", str(proj), "--agent", "none", "--base", str(ws / "demo-platform"))
    no_crash(s, rc, out, "接入")
    ai = proj / "AI-Native"
    bi = ai / "backend/standards/base-integration.md"
    check(s, "基座接入规范切到「适用」且带项目段落标记", "状态：适用" in rd(bi) and "<!-- project:facts -->" in rd(bi) and "<!-- project:head -->" in rd(bi))
    txt = rd(bi).replace("|------|------|------------------------------|-----------------|----------|----------|\n<!-- /project:facts -->",
                         "|------|------|------------------------------|-----------------|----------|----------|\n| BF-01 | 鉴权 | 无权限码 403 | A:1 | 1.0 | 读源码 | 接入 |\n<!-- /project:facts -->")
    bi.write_text(txt, encoding="utf-8")
    rc, out = r.run([str(r.bin / "python3"), "AI-Native/backend/scripts/card_ops.py", "reserve-bf", "STORY-E01-003"], cwd=proj)
    check(s, "编号预留写进项目段落里", rc == 0 and rd(bi).index("### 编号预留") < rd(bi).index("<!-- /project:reserve -->"), out[-300:])
    _git_commit_all(proj)
    rc, out = r.onboard("upgrade", "--target", str(proj))
    check(s, "加了事实行和预留后预演：基座接入规范不算项目改过", "base-integration.md" not in out.split("升级说明")[0] and "替换 0 个" in out, out[-600:])
    # 模拟旧版模板：规则文字不同、项目段落相同
    old_txt = rd(bi).replace("**一行只写一个能断言的结论**", "**旧版的一句规则**")
    bi.write_text(old_txt, encoding="utf-8")
    hashes = json.loads(rd(proj / ".ai-native/template-files.json"))
    hashes["backend/standards/base-integration.md"] = _fhash(r, bi)
    (proj / ".ai-native/template-files.json").write_text(json.dumps(hashes), encoding="utf-8")
    _git_commit_all(proj)
    rc, out = r.onboard("upgrade", "--target", str(proj), "--apply")
    t = rd(bi)
    check(s, "升级换掉规则文字，事实行、编号预留、必答项结论原样保留",
          "旧版的一句规则" not in t and "一行只写一个能断言的结论" in t and "| BF-01 | 鉴权 | 无权限码 403" in t
          and "STORY-E01-003" in t and "状态：适用" in t, out[-600:] + t[:400])

    # 早期接入的项目：没有校验值表、没记版本
    _git_commit_all(proj)
    (proj / ".ai-native/template-files.json").unlink()
    st = json.loads(rd(proj / ".ai-native/onboard.json"))
    st.pop("template_rev", None)
    st.pop("template_date", None)
    (proj / ".ai-native/onboard.json").write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    rc, out = r.onboard("--target", str(proj), "--agent", "none")
    st = json.loads(rd(proj / ".ai-native/onboard.json"))
    check(s, "早期项目重跑接入（一个文件都没复制）不把版本号记成最新", "template_rev" not in st, str(st)[:200])
    oldp = "backend/rules/code-review.md"
    oldv = _tpl_old_version(oldp)
    if not check(s, "模板仓里能找到 code-review.md 的旧版", bool(oldv)):
        return
    (ai / oldp).write_text(oldv, encoding="utf-8")
    agents = proj / "AGENTS.md"
    agents.write_text(rd(agents) + "\n旧入口里的一句\n", encoding="utf-8")
    _git_commit_all(proj)
    rc, out = r.onboard("upgrade", "--target", str(proj))
    check(s, "早期项目：内容等于模板旧版的文件认出来、换成新版", oldp in out.split("等于模板旧版")[1].split("\n[升级")[0] if "等于模板旧版" in out else False, out[-900:])
    check(s, "早期项目：项目根 AGENTS.md 列进对照清单", "AGENTS.md（项目根入口" in out, out[-900:])


def scene_frontend(r: Runner) -> None:
    """前端应用识别、范围、确认、分发与升级。"""
    s = "前端平台"
    profile = "AI-Native/frontend/architecture/system-landscape.md"
    state = ".ai-native/onboard.json"

    def setup(name, files, *args):
        p = r.root / name
        p.mkdir()
        for f, body in files.items():
            (p / f).parent.mkdir(parents=True, exist_ok=True)
            (p / f).write_text(body, encoding="utf8")
        rc, out = r.onboard("--target", str(p), "--agent", "codex", *args)
        no_crash(s, rc, out, name)
        return p, out

    def has(p, *tokens):
        text = rd(p / profile)
        return all(t in text for t in tokens) and bool(json.loads(rd(p / state)).get("confirmed"))

    vue = {"package.json": '{"dependencies":{"vue":"3"},"devDependencies":{"vite":"6","vitest":"3"},'
                           '"scripts":{"dev":"vite","build":"vite build","test":"vitest run"}}',
           "src/main.ts": "import { createApp } from 'vue'; createApp(App).mount('#app')",
           "index.html": '<script type="module" src="/src/main.ts"></script>'}
    mini = {"app.json": '{"pages":["pages/index"]}', "pages/index.wxml": "<view/>", "app.js": "App({})"}
    p, out = setup("vue", {**vue, "public/app.json": '{"pages":{"landing":"/"}}',
                           **{"examples/old/" + k: v for k, v in mini.items()}})
    stub = rd(p / ".agents/skills/frontend-feature-coding/SKILL.md")
    check(s, "Vue 应用按自身入口取证，忽略普通 pages 字段与示例",
          has(p, "前端（Web）", "Vue", "TypeScript", "Vite", "vitest", "测试脚本", "src/main.ts")
          and not (p / "AI-Native/backend").exists() and "小程序" not in rd(p / profile)
          and "小程序" not in stub and "frontend-feature-coding" in stub, out[-500:])
    react = {"package.json": '{"dependencies":{"react-dom":"19"}}',
             "src/main.jsx": "import {createRoot} from 'react-dom/client';createRoot(el).render(<App/>)"}
    react_dir, _ = setup("react", react)
    check(s, "React DOM 入口", has(react_dir, "前端（Web）", "| React |"))
    app_profile = react_dir / profile
    additions = rd(app_profile).replace("| React | package.json、src/main.jsx |",
                                          "| React | package.json、src/main.jsx |\n| 状态 | 页面内 | 手填 |")
    app_profile.write_text(additions, encoding="utf8")
    (react_dir / "src/main.jsx").unlink()
    check(s, "手填其他行后仍能发现入口失效", "手填" in additions and r.project_cmd(react_dir, "check")[0] == 1
          and r.project_cmd(react_dir, "draft")[0] == 0 and not has(react_dir) and rd(app_profile) == additions)
    rc, _ = r.project_cmd(react_dir, "draft", "--frontend-platform", "web")
    check(s, "补充选型可恢复确认，重探与自检保留手填行", rc == 0 and has(react_dir)
          and r.project_cmd(react_dir, "draft")[0] == 0 and has(react_dir)
          and r.project_cmd(react_dir, "check")[0] == 0 and rd(app_profile) == additions)
    ssr, _ = setup("ssr", {"package.json": '{"dependencies":{"next":"15"},"scripts":{"build":"next build"}}',
                           "app/page.tsx": "export default function Home() {return null}"})
    check(s, "无 index.html 的 Web 框架", has(ssr, "前端（Web）", "Next.js"))
    plain, _ = setup("vanilla", {"index.html": '<script src="app.js"></script>', "app.js": "document.title='Demo'"})
    check(s, "无包管理器的原生 Web 是存量工程，不猜框架",
          has(plain, "前端（Web）") and "| 框架 |" not in rd(plain / profile)
          and json.loads(rd(plain / state))["form"] == "existing")
    mp, _ = setup("mini", {"project.config.json": '{"miniprogramRoot":"src/"}',
                           **{d + k: v for d in ("src/", "examples/old/") for k, v in mini.items()}})
    check(s, "微信工程实际根与页面", has(mp, "前端（微信小程序）", "`src`", "主包 1 页"))
    rc, _ = r.project_cmd(mp, "draft", "--frontend-root", ".")
    check(s, "选工程根时遵循小程序源码配置", rc == 0 and has(mp, "`src`"))
    check(s, "两端复用技能，入口不强制读取另一端工程规则",
          all("miniprogram-" not in rd(skill) and "web-project.md" not in rd(skill)
              for skill in (mp / "AI-Native/frontend/skills").glob("*/SKILL.md"))
          and rd(mp / ".agents/skills/frontend-feature-coding/SKILL.md") == stub)
    for name, files in (("tool", {"package.json": '{"scripts":{"lint":"eslint ."}}'}),
                        ("lib", {"package.json": '{"dependencies":{"react":"19","vue":"3"}}', "src/index.ts": "export {}"}),
                        ("config-only", {"project.config.json": '{"miniprogramRoot":"src/"}'}),
                        ("static", {"index.html": "<link rel=stylesheet href=style.css>"}),
                        ("compiled", {"package.json": '{"dependencies":{"@tarojs/taro":"4"}}',
                                      "project.config.json": '{"miniprogramRoot":"dist/"}',
                                      **{"dist/" + k: v for k, v in mini.items()}}),
                        ("data", {"index.html": '<script type="application/json">{"data":[]}</script>'}),
                        ("pages", {"app.json": '{"pages":["a"]}'})):
        unknown = r.root / name
        unknown.mkdir()
        for f, body in files.items():
            (unknown / f).parent.mkdir(parents=True, exist_ok=True)
            (unknown / f).write_text(body, encoding="utf8")
        rc, out = r.onboard("--target", str(unknown))
        check(s, name + " 证据不足时不安装错误的工作流", "--lines" in out and not (unknown / "AI-Native").exists(), out[-300:])
    nested, _ = setup("nested", {"sub/.git": "gitdir: stub", "sub/index.html": "<script>document.title='ok'</script>"},
                      "--frontend-root", "sub")
    check(s, "显式选择嵌套应用，复验与重探沿用目录", has(nested, "`sub`")
          and r.project_cmd(nested, "check")[0] == 0 and r.project_cmd(nested, "draft")[0] == 0 and has(nested))
    child, out = setup("source", {"project.config.json": '{"miniprogramRoot":"src/"}',
                                  "src/app.json": '{"pages":["main"]}'},
                       "--frontend-root", "src", "--frontend-platform", "web")
    check(s, "选中源码目录仍核对父级平台配置", not has(child) and "冲突" in out)
    rc, _ = r.project_cmd(child, "draft", "--frontend-root", "src")
    check(s, "父级配置与复验结论一致", rc == 0 and has(child, "微信小程序") and r.project_cmd(child, "check")[0] == 0)
    mixed, _ = setup("both-auto", {"pom.xml": "<project/>", **{"ui/" + k: v for k, v in vue.items()}}, "--base", "none")
    check(s, "前后端独立识别", (mixed / "AI-Native/backend").is_dir() and "`ui`" in rd(mixed / profile))
    empty, out = setup("blank", {}, "--lines", "frontend")
    rc, _ = r.project_cmd(empty, "confirm")
    check(s, "空白前端不默认指定平台，confirm 不代选", rc == 2 and not has(empty) and "--frontend-platform" in out)
    rc, _ = r.project_cmd(empty, "draft", "--frontend-platform", "web")
    check(s, "明确 Web 后自动确认，重复起草不追问", rc == 0 and has(empty, "前端（Web）")
          and r.project_cmd(empty, "draft")[0] == 0 and has(empty))
    annotated, _ = setup("annotated", {}, "--frontend-platform", "web")
    note = rd(annotated / profile).replace("· 指定 |", "· 指定（项目技术约定 §一） |")
    (annotated / profile).write_text(note, encoding="utf8")
    rc, _ = r.project_cmd(annotated, "draft", "--frontend-platform", "web")
    check(s, "行内补充来源不影响指定平台和无参重跑", rc == 0 and has(annotated, "项目技术约定 §一")
          and r.project_cmd(annotated, "draft")[0] == 0 and has(annotated)
          and r.project_cmd(annotated, "check")[0] == 0 and rd(annotated / profile) == note)
    old_state = json.loads(rd(annotated / state))
    old_state.pop("frontend_declared", None)
    (annotated / state).write_text(json.dumps(old_state), encoding="utf8")
    check(s, "兼容仅在画像中记录指定来源的旧接入", r.project_cmd(annotated, "check")[0] == 0
          and r.project_cmd(annotated, "draft")[0] == 0 and has(annotated) and rd(annotated / profile) == note)
    changed = note.replace("前端（Web）", "前端（微信小程序）").replace("| Web |", "| 微信小程序 |")
    (annotated / profile).write_text(changed, encoding="utf8")
    check(s, "手改平台不能静默替换已确认的选型", r.project_cmd(annotated, "check")[0] == 1
          and "冲突" in r.project_cmd(annotated, "draft")[1] and not has(annotated) and rd(annotated / profile) == changed)
    (annotated / profile).write_text(note, encoding="utf8")
    check(s, "恢复原平台后无参重跑通过", r.project_cmd(annotated, "draft")[0] == 0 and has(annotated))
    for target in (empty, annotated):
        for f, content in mini.items():
            (target / f).parent.mkdir(parents=True, exist_ok=True)
            (target / f).write_text(content, encoding="utf8")
    check(s, "已有来源备注仍核对反向工程证据", r.project_cmd(annotated, "check")[0] == 1
          and "冲突" in r.project_cmd(annotated, "draft")[1] and not has(annotated) and rd(annotated / profile) == note)
    rc, out = r.project_cmd(empty, "draft")
    check(s, "重探与明确选型冲突时不静默换端", not has(empty) and "冲突" in out and "前端（Web）" in rd(empty / profile))
    rc, out = r.project_cmd(empty, "draft", "--frontend-platform", "miniprogram")
    check(s, "明确调整选型后按新平台起草", rc == 0 and has(empty, "前端（微信小程序）"))
    rc, _ = r.project_cmd(p, "draft", "--frontend-platform", "miniprogram")
    check(s, "指定平台与实际冲突时保留原文并阻断", not has(p) and "前端（Web）" in rd(p / profile)
          and r.project_cmd(p, "confirm")[0] == 2)
    r.project_cmd(p, "draft")
    check(s, "重新核对后恢复", has(p, "前端（Web）"))
    multi, out = setup("apps", {**{"admin/" + k: v for k, v in vue.items()}, **{"mobile/" + k: v for k, v in mini.items()}})
    check(s, "多应用候选不抢选", "--frontend-root" in out and not has(multi))
    partial = multi / profile
    saved = rd(partial)
    custom = saved.replace("{项目名}", "手工项目").replace("`.` · {依据}", "`admin` · 人工选择")
    partial.write_text(custom, encoding="utf8")
    r.project_cmd(multi, "draft", "--frontend-root", "admin")
    check(s, "未填完的手工画像也不覆盖", not has(multi) and rd(partial) == custom)
    partial.write_text(saved, encoding="utf8")
    rc, _ = r.project_cmd(multi, "draft", "--frontend-root", "admin")
    check(s, "按范围确认，重跑不引入兄弟应用", rc == 0 and r.project_cmd(multi, "draft")[0] == 0
          and has(multi, "`admin`") and "mobile" not in rd(multi / profile))
    rc, _ = r.project_cmd(multi, "draft", "--frontend-root", "admin", "--frontend-root", "mobile")
    check(s, "多应用分别记录，重复核验", rc == 0 and has(multi, "前端（多应用）", "| Web | `admin`", "| 微信小程序 | `mobile`")
          and r.project_cmd(multi, "check")[0] == 0)
    rc, _ = r.project_cmd(multi, "draft", "--frontend-root", "..")
    check(s, "目录不能越界", rc != 0 and has(multi))
    r.project_cmd(multi, "draft", "--frontend-root", "admin", "--frontend-platform", "web")
    r.project_cmd(multi, "draft", "--frontend-root", "admin", "--frontend-root", "mobile")
    (multi / "admin/src/main.ts").unlink()
    (multi / "admin/index.html").unlink()
    check(s, "多个应用仅复用本目录的明确选型", r.project_cmd(multi, "draft")[0] == 0
          and has(multi, "| Web | `admin`", "| 微信小程序 | `mobile`") and r.project_cmd(multi, "check")[0] == 0)
    (multi / "mobile/app.json").unlink()
    check(s, "未指定的兄弟应用失去依据仍阻断", r.project_cmd(multi, "check")[0] == 1
          and "mobile 缺少原端形态依据" in r.project_cmd(multi, "draft")[1] and not has(multi))
    f = p / profile
    manual = rd(f).replace("| Vue |", "| React |") + "\n项目补充\n"
    f.write_text(manual, encoding="utf8")
    check(s, "手改框架与工程冲突时只提示", r.project_cmd(p, "check")[0] == 1
          and r.project_cmd(p, "draft")[0] == 0 and not has(p) and rd(f) == manual)
    f.write_text(manual.replace("| React |", "| Vue |"), encoding="utf8")
    r.project_cmd(p, "draft")
    check(s, "保留人工内容", has(p, "项目补充"))
    legacy = re.sub(r"^\| 端形态 .+\n", "", rd(f), flags=re.M).replace("前端（Web）", "前端（微信小程序）")
    f.write_text(legacy, encoding="utf8")
    _git_commit_all(p)
    rc, out = r.onboard("upgrade", "--target", str(p), "--apply")
    check(s, "旧错误画像升级提醒，保留内容且不得误放行", rc == 0 and "前端画像" in out
          and rd(f) == legacy and not has(p) and r.project_cmd(p, "check")[0] != 0, out[-500:])
    f.write_text(legacy.replace("前端（微信小程序）", "前端（Web）"), encoding="utf8")
    rc, out = r.project_cmd(p, "draft")
    check(s, "旧画像修正端形态后增补范围", rc == 0 and has(p, "| 端形态 | Web |", "项目补充"), out[-500:])
    _git_commit_all(p)
    rc, out = r.onboard("upgrade", "--target", str(p), "--apply")
    check(s, "重复升级不污染画像", rc == 0 and has(p) and not r.run(["git", "diff", "--", profile], cwd=p)[1])
    f.write_text(rd(f).replace("| Vue |", "| `[待确认]` Vue |"), encoding="utf8")
    check(s, "无参数确认不清除手工待确认标记", r.project_cmd(p, "confirm")[0] != 0 and "[待确认]" in rd(f))


def scene_lines(r: Runner) -> None:
    """只接一条线：指向另一条线的链接换成文字说明、不装用不到的后端入口模板、完成提示按装的线说；两条线都接时原样。"""
    s = "只接一条线"
    fe, be, both = r.root / "lines-fe", r.root / "lines-be", r.root / "lines-both"
    for d in (fe, be, both):
        d.mkdir()
    rc, out = r.onboard("--target", str(fe), "--lines", "frontend", "--frontend-platform", "web", "--agent", "codex")
    no_crash(s, rc, out, "只接前端线")
    fix = "frontend/skills/frontend-bugfix/SKILL.md"
    stub = ".agents/skills/frontend-bugfix/SKILL.md"
    check(s, "无 handoff、无卡时可使用前端缺陷修复，不额外提示索取契约",
          rc == 0 and "  [可用] 前端缺陷修复（frontend-bugfix）" in out.splitlines()
          and "frontend-bugfix" in rd(fe / "AGENTS.md") and rd(fe / "AI-Native" / fix) == rd(TPL / fix)
          and f"AI-Native/{fix}" in rd(fe / stub) and not (fe / ".agents/skills/bugfix").exists(), out[-700:])
    readme = rd(fe / "AI-Native/README.md")
    check(s, "只接前端：不装后端入口模板", not (fe / "AI-Native/templates/AGENTS.template.md").exists())
    check(s, "只接前端：根 README 里指向后端线的链接换成文字说明", "](backend/" not in readme and "接了后端线才有" in readme, readme[:300])
    check(s, "只接前端：ONBOARDING 里没有指向后端线的链接", "](backend/" not in rd(fe / "AI-Native/ONBOARDING.md"))
    review = rd(fe / "AI-Native/ONBOARDING.md").partition("### 4. 验收与收尾")[2].partition("\n## ")[0]
    check(s, "前端自动确认后也能找到接入审查规则",
          "【自动确认】" in out and "ONBOARDING.md 第 4 步" in out
          and all(term in review for term in ("独立审查", "完整审查", "差量审查", "免审")), out[-550:])
    check(s, "只接前端：完成提示按前端技能说，不提后端技能和脚本",
          "frontend-story-splitting" in out and "journey-scenario-design" not in out and "epic_registry" not in out, out[-600:])
    check(s, "只接前端：项目根入口指向前端执行节奏规则", "frontend/rules/execution-cadence.md" in rd(fe / "AGENTS.md"))
    fe_skill = rd(fe / "AI-Native/frontend/skills/frontend-story-splitting/SKILL.md")
    check(s, "前端按发布标识与版本定位契约", "{契约标识}.yaml" in fe_skill and "{契约标识} @ `{VERSION}`" in fe_skill
          and "只调 BFF" not in rd(fe / "AI-Native/frontend/rules/miniprogram-project.md"))
    check(s, "只接前端：项目根入口有「常用指令」，只有升级工作流一条、不提升级基座",
          "## 常用指令" in rd(fe / "AGENTS.md") and "升级工作流" in rd(fe / "AGENTS.md") and "升级基座" not in rd(fe / "AGENTS.md"))
    for folder in ("handoff", "requirements/E01", "design/E01"):
        (fe / "docs" / folder).mkdir(parents=True, exist_ok=True)
    (fe / "docs/handoff/VERSION").write_text("service @ v2.0.0\n", encoding="utf-8")
    for folder, prefix in (("requirements", "STORY"), ("design", "DD")):
        for suffix, version in (("001-ui", "不适用"), ("002-api", "v1.0.0")):
            doc = fe / "docs" / folder / "E01" / f"{prefix}-FE-E01-{suffix}.md"
            doc.write_text(f"# 测试\n\n| 状态 | 已确认 |\n| 契约版本 | {version} |\n", encoding="utf-8")
    rc, out = r.run(["bash", "AI-Native/frontend/scripts/validate-skills.sh", "--quiet-tick"], cwd=fe)
    check(s, "前端契约漂移：纯 UI 卡及详设免检，接口卡及详设仍提示真实版本差异",
          rc == 0 and "001-ui.md" not in out and all(f"{p}-FE-E01-002-api.md 契约版本" in out for p in ("STORY", "DD")), out[-800:])
    rc, out = r.onboard("--target", str(be), "--lines", "backend", "--agent", "codex", "--base", "none")
    no_crash(s, rc, out, "只接后端线")
    check(s, "只接后端时只分发后端修缺陷技能", (be / ".agents/skills/bugfix/SKILL.md").is_file()
          and not (be / stub).exists() and "frontend-bugfix" not in rd(be / "AGENTS.md"))
    readme = rd(be / "AI-Native/README.md")
    check(s, "只接后端：项目根入口文档地图里没有前端线", "AI-Native/frontend/" not in rd(be / "AGENTS.md"))
    check(s, "只接后端：根 README 里指向前端线的链接换成文字说明", "](frontend/" not in readme and "接了前端线才有" in readme, readme[:300])
    check(s, "只接后端：后端文档里没有指向前端线的链接",
          not any("](../frontend/" in rd(be / "AI-Native/backend" / f) for f in ("README.md", "USAGE.md", "Skill清单与栈依赖.md")))
    for d in (fe, be):
        _git_commit_all(d)
        rc, out = r.onboard("upgrade", "--target", str(d))
        check(s, f"{d.name} 刚接入就预演：没有要换、要新增的文件", rc == 0 and "替换 0 个" in out and "新增 0 个" in out, out[-500:])
    # 模拟只有三个主流程技能的旧版前端，清单里从未安装过独立缺陷修复技能。
    manifest = fe / ".ai-native/template-files.json"
    files = json.loads(rd(manifest))
    files.pop(fix, None)
    manifest.write_text(json.dumps(files, ensure_ascii=False), encoding="utf-8")
    (fe / "AI-Native" / fix).unlink(missing_ok=True)
    (fe / stub).unlink(missing_ok=True)
    _git_commit_all(fe)
    rc, out = r.onboard("upgrade", "--target", str(fe))
    check(s, "前端升级预演列出新技能且不写入", rc == 0 and fix in out
          and not (fe / "AI-Native" / fix).exists() and not (fe / stub).exists(), out[-500:])
    rc, out = r.onboard("upgrade", "--target", str(fe), "--apply")
    check(s, "前端升级补齐技能并刷新已接入工具的指针", rc == 0 and rd(fe / "AI-Native" / fix) == rd(TPL / fix)
          and f"AI-Native/{fix}" in rd(fe / stub) and fix in json.loads(rd(manifest)), out[-500:])
    # 旧版接入的只接后端项目：README 还是带前端链接的原文、项目没改过 → 升级换成处理过的版本
    (be / "AI-Native/README.md").write_text(rd(TPL / "README.md"), encoding="utf-8")
    hashes = json.loads(rd(be / ".ai-native/template-files.json"))
    hashes["README.md"] = _fhash(r, be / "AI-Native/README.md")
    (be / ".ai-native/template-files.json").write_text(json.dumps(hashes), encoding="utf-8")
    _git_commit_all(be)
    rc, out = r.onboard("upgrade", "--target", str(be), "--apply")
    check(s, "旧版接入的只接后端项目：升级把 README 里的前端链接换成文字说明", rc == 0 and "](frontend/" not in rd(be / "AI-Native/README.md"), out[-500:])
    # 早期接入（没记校验值）的只接后端项目：README 是旧版安装脚本装的（没处理跨线链接）也认成模板旧版
    old_readme = subprocess.run(["git", "show", "HEAD:README.md"], cwd=TPL, capture_output=True, text=True, encoding="utf-8").stdout
    (be / "AI-Native/README.md").write_text(old_readme, encoding="utf-8")
    (be / ".ai-native/template-files.json").unlink()
    st = json.loads(rd(be / ".ai-native/onboard.json"))
    st.pop("template_rev", None)
    st.pop("template_date", None)
    (be / ".ai-native/onboard.json").write_text(json.dumps(st, ensure_ascii=False), encoding="utf-8")
    _git_commit_all(be)
    rc, out = r.onboard("upgrade", "--target", str(be))
    sec = out.split("等于模板旧版")[1].split("\n[升级")[0] if "等于模板旧版" in out else ""
    check(s, "早期只接后端项目：旧版装的 README 认成模板旧版、自动换新", "README.md" in sec.split("\n  ") or "  README.md" in sec, out[-900:])
    # 追加另一条线：没改过的文档换回链接，入口按两条线重新生成
    be2, fe2 = r.root / "lines-be2", r.root / "lines-fe2"
    be2.mkdir()
    fe2.mkdir()
    r.onboard("--target", str(be2), "--lines", "backend", "--agent", "none", "--base", "none")
    rc, out = r.onboard("--target", str(be2), "--lines", "frontend", "--frontend-platform", "web", "--agent", "none")
    check(s, "只接后端再追加前端：README、后端 USAGE 的「接了前端线才有」换回链接",
          "接了前端线才有" not in rd(be2 / "AI-Native/README.md") and "](../frontend/USAGE.md)" in rd(be2 / "AI-Native/backend/USAGE.md"), out[-600:])
    check(s, "只接后端再追加前端：项目根入口补回前端线一行", "AI-Native/frontend/README.md" in rd(be2 / "AGENTS.md"), out[-600:])
    r.onboard("--target", str(fe2), "--lines", "frontend", "--frontend-platform", "web", "--agent", "none")
    rc, out = r.onboard("--target", str(fe2), "--lines", "backend", "--agent", "none", "--base", "none")
    check(s, "只接前端再追加后端：入口换成完整入口、装上入口模板、链接换回",
          "编码约束" in rd(fe2 / "AGENTS.md") and (fe2 / "AI-Native/templates/AGENTS.template.md").is_file()
          and "接了后端线才有" not in rd(fe2 / "AI-Native/README.md"), out[-600:])
    rc, out = r.onboard("--target", str(both), "--lines", "backend,frontend", "--frontend-platform", "web", "--agent", "codex", "--base", "none")
    no_crash(s, rc, out, "两条线都接")
    check(s, "双线缺陷修复指针各自指向对应技能",
          f"AI-Native/{fix}" in rd(both / stub) and "frontend-bugfix" in rd(both / "AGENTS.md")
          and "AI-Native/backend/skills/bugfix/SKILL.md" in rd(both / ".agents/skills/bugfix/SKILL.md"))
    check(s, "两条线都接：链接原样，入口有前端线", "](frontend/README.md)" in rd(both / "AI-Native/README.md")
          and "接了前端线才有" not in rd(both / "AI-Native/README.md") and "接了后端线才有" not in rd(both / "AI-Native/README.md") and "AI-Native/frontend/README.md" in rd(both / "AGENTS.md"))
    for project, lines in ((fe, ("frontend",)), (be, ("backend",)), (both, ("backend", "frontend")),
                           (fe2, ("backend", "frontend")), (be2, ("backend", "frontend"))):
        entry = rd(project / "AGENTS.md")
        refs = {f"AI-Native/{line}/rules/code-review.md" for line in lines}
        check(s, f"{project.name} 审查入口仅指向已安装的规则",
              set(re.findall(r"AI-Native/(?:backend|frontend)/rules/code-review\.md", entry)) == refs
              and all((project / ref).is_file() for ref in refs))
    for project in (be, both):
        rules = project / "AI-Native/backend/rules"
        check(s, f"{project.name} 工件与 Story 审查共用代码审查的闭环规则",
              all("](code-review.md)" in rd(rules / doc) for doc in ("story-review.md", "artifact-review.md")))


def scene_openapi_merge(r: Runner) -> None:
    """契约合并脚本 merge_openapi_delta.py：已有 path 下追加方法、保留注释、默认只预演、冲突阻断、悬空引用不落盘。"""
    s = "契约合并脚本"
    script = TPL / "backend" / "scripts" / "merge_openapi_delta.py"
    d = r.root / "oas"
    d.mkdir()
    target = d / "openapi.yaml"
    base = ("openapi: 3.0.3\ninfo:\n  title: demo\n  version: 0.1.0\n# 主契约注释要保留\ntags:\n  - name: order\npaths:\n"
            "  /orders:\n    post:\n      operationId: createOrder\n      x-stories: [STORY-E01-001]\n      tags: [order]\n      responses:\n        '200':\n"
            "          description: ok\n          content:\n            application/json:\n              schema:\n"
            "                $ref: '#/components/schemas/Order'\ncomponents:\n  schemas:\n    Order:\n      type: object\n"
            "      properties:\n        id:\n          type: string\n")
    target.write_text(base, encoding="utf-8")
    run = lambda *a: r.run([str(r.bin / "python3"), str(script), "--target", str(target), *a])
    rc, out = run("--check-only")
    check(s, "校验：合法主契约通过", rc == 0, out[-300:])
    delta = d / "delta.yaml"
    delta.write_text("paths:\n  /orders:\n    get:\n      operationId: listOrders\n      x-stories: [STORY-E01-002]\n      tags: [order]\n      responses:\n        '200':\n"
                     "          description: ok\n          content:\n            application/json:\n              schema:\n"
                     "                $ref: '#/components/schemas/OrderPage'\ncomponents:\n  schemas:\n    OrderPage:\n      type: object\n"
                     "      properties:\n        total:\n          type: integer\n", encoding="utf-8")
    rc, out = run("--source", str(delta))
    check(s, "默认只预演，不改文件", rc == 0 and rd(target) == base, out[-300:])
    rc, out = run("--source", str(delta), "--write")
    t = rd(target)
    check(s, "已有 path 下追加新方法，原方法、注释和新 schema 都在", rc == 0 and "createOrder" in t and "listOrders" in t
          and "OrderPage:" in t and "# 主契约注释要保留" in t, out[-400:] + t[-400:])
    rc, out = run("--source", str(delta), "--write")
    check(s, "同样的增量再合一次：已有的接口报出来、不改文件，并提示 --skip-existing", rc != 0 and rd(target) == t and "--skip-existing" in out, out[-400:])
    rc, out = run("--source", str(delta), "--write", "--skip-existing")
    check(s, "加 --skip-existing 重跑：保留已有定义，文件不变", rc == 0 and rd(target) == t, out[-400:])
    clash = d / "clash.yaml"
    clash.write_text("components:\n  schemas:\n    Order:\n      type: object\n      properties:\n        id:\n          type: integer\n", encoding="utf-8")
    rc, out = run("--source", str(clash), "--write")
    check(s, "已有 schema 内容不同：默认阻断，不改文件", rc != 0 and rd(target) == t, out[-400:])
    rc, out = run("--source", str(clash), "--write", "--replace-existing")
    check(s, "显式 --replace-existing 才原地替换", rc == 0 and "type: integer" in rd(target).split("Order:")[1].split("OrderPage")[0], out[-400:])
    t2 = rd(target)
    dangling = d / "dangling.md"
    dangling.write_text("# DD\n\n```yaml\npaths:\n  /orders/{id}:\n    get:\n      operationId: getOrder\n      x-stories: [STORY-E01-003]\n      tags: [order]\n"
                        "      parameters:\n        - name: id\n          in: path\n          required: true\n          schema:\n            type: string\n"
                        "      responses:\n        '200':\n          description: ok\n          content:\n            application/json:\n"
                        "              schema:\n                $ref: '#/components/schemas/Missing'\n```\n", encoding="utf-8")
    rc, out = run("--source", str(dangling), "--write")
    check(s, "从详设 Markdown 的 yaml 代码块取增量；$ref 悬空时不落盘", rc != 0 and rd(target) == t2 and "Missing" in out, out[-400:])


FAKE_MVN = """#!/usr/bin/env python3
# 回归用的假 mvn：只认 dependency:copy，从 FAKE_REPO（Maven 仓库目录结构）里拷 classifier 制品
import os, pathlib, shutil, sys
art = next(a.split("=", 1)[1] for a in sys.argv if a.startswith("-Dartifact="))
out = next(a.split("=", 1)[1] for a in sys.argv if a.startswith("-DoutputDirectory="))
g, a, v, typ, cls = art.split(":")
f = pathlib.Path(os.environ["FAKE_REPO"]).joinpath(*g.split("."), a, v, f"{a}-{v}-{cls}.{typ}")
if "dependency:copy" not in sys.argv or not f.is_file():
    print(f"[ERROR] Failed to execute goal: Could not find artifact {art} in fake")
    sys.exit(1)
shutil.copy(f, out)
"""


def _pom_with_parent(d: pathlib.Path, ver: str) -> None:
    d.mkdir(parents=True, exist_ok=True)
    (d / "pom.xml").write_text("<project><modelVersion>4.0.0</modelVersion>\n"
                               f"<parent><groupId>com.example.platform</groupId><artifactId>demo-parent</artifactId><version>{ver}</version></parent>\n"
                               f"<groupId>com.example</groupId><artifactId>{d.name}</artifactId><version>1.0.0</version></project>\n", encoding="utf-8")


def _set_parent_ver(d: pathlib.Path, ver: str) -> None:
    pom = d / "pom.xml"
    pom.write_text(re.sub(r"(<artifactId>demo-parent</artifactId><version>)[^<]+", lambda m: m.group(1) + ver, rd(pom)), encoding="utf-8")


def scene_base_pack(r: Runner) -> None:
    """基座不在本机：宿主只写父 POM 坐标，接入按坐标拉基座文档包（classifier=ai-native），缓存、失败兜底、SNAPSHOT、升版本、防路径穿越。"""
    s = "基座文档包"
    src = r.root / "pack-src" / "x" / "y"            # 基座源码放得远远的：相邻目录找不到
    shutil.copytree(FIX / "base" / "demo-platform", src / "demo-platform")
    v11 = src / "v11" / "demo-platform"
    shutil.copytree(FIX / "base" / "demo-platform", v11)
    for pom in v11.rglob("pom.xml"):
        pom.write_text(rd(pom).replace("<version>1.0.0</version>", "<version>1.1.0</version>"), encoding="utf-8")
    repo = r.root / "pack-repo"                      # file:// 仓库：Maven 目录结构
    rel = pathlib.Path("com/example/platform/demo-parent")
    zips = {}
    for ver, d in (("1.0.0", src / "demo-platform"), ("1.1.0", v11)):
        z = repo / rel / ver / f"demo-parent-{ver}-ai-native.zip"
        rc, out = r.run([str(r.bin / "python3"), str(ONBOARD), "pack-base", "--target", str(d), "--out", str(z)])
        zips[ver] = z
        if ver == "1.0.0":
            names = zipfile.ZipFile(z).namelist() if z.is_file() else []
            check(s, "pack-base 打出文档包：根 POM、*-parent POM、基座画像都在包里", rc == 0 and "pom.xml" in names
                  and "demo-parent/pom.xml" in names and "AI-Native/backend/architecture/system-landscape.md" in names, out[-400:] + str(names[:8]))
    hosts = r.root / "pack" / "h"

    # (a) --base-artifact 给 zip：接入成功、从包里带出基座画像、缓存目录不入库
    app = hosts / "app"
    _pom_with_parent(app, "1.0.0")
    rc, out = r.onboard("--target", str(app), "--agent", "none", "--base-artifact", str(zips["1.0.0"]))
    no_crash(s, rc, out, "带 --base-artifact 接入")
    cache = app / ".ai-native" / "cache" / "base" / "com.example.platform" / "demo-parent" / "1.0.0"
    check(s, "按坐标用上文档包：提示里写明来源是制品文档包和版本", "1.0.0 版的基座文档包" in out and "demo-parent:1.0.0:zip:ai-native" in out, out[-800:])
    check(s, "文档包解压到 .ai-native/cache/base/<g>/<a>/<v>/", (cache / "pom.xml").is_file() and (cache / ".ai-native-pack.json").is_file())
    check(s, "从文档包带出基座画像（P-3 取基座已确认的结论）", "MyBatis-Plus" in row(landscape(app), "| **P-3** |"), row(landscape(app), "| **P-3** |"))
    bi = rd(app / "AI-Native/backend/standards/base-integration.md")
    check(s, "基座接入规范切到「适用」并写明来自文档包", "状态：适用" in bi and "文档包" in bi, bi[:600])
    check(s, "cache/ 写进 .ai-native/.gitignore", "cache/" in rd(app / ".ai-native" / ".gitignore").split())
    _git_commit_all(app)
    tracked = subprocess.run(["git", "ls-files", ".ai-native"], cwd=app, capture_output=True, text=True).stdout
    check(s, "缓存目录没有入库", "cache/" not in tracked and "onboard.json" in tracked, tracked)
    check(s, "--base-artifact 只记在 local.json", "ai-native.zip" in rd(app / ".ai-native/local.json")
          and "base_artifact" not in rd(app / ".ai-native/onboard.json"))
    committed_state_clean(s, app)

    # (b) 已有缓存：再跑不重复解压
    (cache / "sentinel").write_text("x", encoding="utf-8")
    rc, out = r.project_cmd(app, "draft")
    no_crash(s, rc, out, "有缓存时重跑 draft")
    check(s, "已有缓存直接用，不重复拉、不重复解压", "本机缓存" in out and (cache / "sentinel").is_file(), out[-500:])
    (cache / "sentinel").unlink()

    # (c) 拉取失败：退回原提示，接入不中断
    miss = hosts / "miss"
    _pom_with_parent(miss, "1.0.0")
    rc, out = r.onboard("--target", str(miss), "--agent", "none", "--base-artifact", (r.root / "no-such-repo").as_uri())
    no_crash(s, rc, out, "文档包不存在时接入")
    check(s, "文档包不存在：一行说明原因，退回「加 --base / 把基座文档放进项目」", "没拿到基座" in out and "--base" in out
          and "docs/基座/" in out and (miss / "AGENTS.md").is_file(), out[-600:])
    check(s, "拉取失败不留缓存目录", not (miss / ".ai-native" / "cache" / "base" / "com.example.platform" / "demo-parent" / "1.0.0").exists())
    nomvn = hosts / "nomvn"
    _pom_with_parent(nomvn, "1.0.0")
    env0 = dict(r.env)
    r.env["AI_NATIVE_MVN"] = str(r.root / "no-mvn-here")
    rc, out = r.onboard("--target", str(nomvn), "--agent", "none")
    no_crash(s, rc, out, "本机没有 mvn 时接入")
    check(s, "没有 mvn：说明原因，接入照常完成", "本机没有 mvn" in out and (nomvn / "AGENTS.md").is_file(), out[-600:])
    fake = r.root / "_bin" / "fake-mvn"
    fake.write_text(FAKE_MVN, encoding="utf-8")
    fake.chmod(0o755)
    r.env.update(AI_NATIVE_MVN=str(fake), FAKE_REPO=str(repo))
    viamvn = hosts / "viamvn"
    _pom_with_parent(viamvn, "1.0.0")
    rc, out = r.onboard("--target", str(viamvn), "--agent", "none")
    no_crash(s, rc, out, "走 mvn dependency:copy 接入")
    check(s, "走 mvn 按坐标拉到文档包", "mvn 从私服拉取" in out and (viamvn / ".ai-native/cache/base/com.example.platform/demo-parent/1.0.0/pom.xml").is_file(), out[-600:])
    r.env["FAKE_REPO"] = str(r.root / "empty-repo")
    gone = hosts / "gone"
    _pom_with_parent(gone, "1.0.0")
    rc, out = r.onboard("--target", str(gone), "--agent", "none")
    no_crash(s, rc, out, "私服上没有文档包时接入")
    check(s, "私服上没有这个 classifier：说明原因，接入照常完成", "私服上没有这个文档包" in out and (gone / "AGENTS.md").is_file(), out[-600:])
    r.env.clear()
    r.env.update(env0)

    # (d) SNAPSHOT 不拉
    snap = hosts / "snap"
    _pom_with_parent(snap, "1.0.0-SNAPSHOT")
    rc, out = r.onboard("--target", str(snap), "--agent", "none", "--base-artifact", str(repo))
    no_crash(s, rc, out, "SNAPSHOT 基座接入")
    check(s, "SNAPSHOT 不拉，提示先发正式版或用 --base", "SNAPSHOT" in out and "先发正式版本" in out
          and not (snap / ".ai-native" / "cache").exists(), out[-600:])

    # (g) 路径穿越：整包拒收
    evil = r.root / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("pom.xml", rd(src / "demo-platform" / "pom.xml"))
        z.writestr("../../escaped.txt", "x")
    trav = hosts / "trav"
    _pom_with_parent(trav, "1.0.0")
    rc, out = r.onboard("--target", str(trav), "--agent", "none", "--base-artifact", str(evil))
    no_crash(s, rc, out, "带越界路径的文档包")
    check(s, "zip 里有 ../ 条目：整包拒收，不写出缓存外的文件", "越界路径" in out
          and not list((trav / ".ai-native").rglob("escaped.txt")) and not (trav / ".ai-native" / "cache" / "escaped.txt").exists()
          and not (trav / ".ai-native" / "cache" / "base" / "com.example.platform" / "demo-parent" / "1.0.0").exists(), out[-600:])

    # (f) POM 升到 1.1.0、还没升级：check 给 WARN 不给 FAIL
    ai = app / "AI-Native"
    bif = ai / "backend/standards/base-integration.md"
    sep = "|------|------|------------------------------|-----------------|----------|----------|\n"
    bif.write_text(rd(bif).replace(sep + "<!-- /project:facts -->",
                                   sep + "| BF-01 | 鉴权与权限码 | 无权限码返回 403 | A.java:1 | 1.0.0 | 读源码 | 接入 |\n"
                                   "| BF-02 | 错误码与 HTTP 状态 | 业务异常返回 200 | B.java:2 | 1.1.0 | 读源码 | STORY-E01-001 |\n"
                                   "<!-- /project:facts -->"), encoding="utf-8")
    _set_parent_ver(app, "1.1.0")
    _git_commit_all(app)
    rc, out = r.project_cmd(app, "check")
    warn = [l for l in out.splitlines() if "基座版本对不上" in l]
    check(s, "POM 基座版本和记下的不一致：check 出 WARN、不出 FAIL", bool(warn) and all("[WARN]" in l for l in warn), out[-800:])

    # (e) 升级：按新版本重新拉、事实表里旧版本的行标「待复核」
    rc, out = r.onboard("upgrade", "--target", str(app), "--base-artifact", repo.as_uri())
    check(s, "升级预演说出基座版本变化，不动文件", "[升级预演] 基座版本 1.0.0 → 1.1.0" in out and not (cache.parent / "1.1.0").exists(), out[-600:])
    rc, out = r.onboard("upgrade", "--target", str(app), "--base-artifact", repo.as_uri(), "--apply")
    t = rd(bif)
    check(s, "升级时按新版本重新拉文档包", rc == 0 and (cache.parent / "1.1.0" / ".ai-native-pack.json").is_file() and "1.1.0 版的基座文档包" in out, out[-800:])
    check(s, "事实表里旧版本的行标「待复核（基座升至 1.1.0）」，新版本的行不动",
          "| 接入；待复核（基座升至 1.1.0） |" in row(t, "| BF-01 |") and "待复核" not in row(t, "| BF-02 |"), row(t, "| BF-01 |") + "\n" + row(t, "| BF-02 |"))
    check(s, "记下的基座坐标换成新版本", json.loads(rd(app / ".ai-native/onboard.json")).get("base_coord", "").endswith(":1.1.0"))
    rc, out = r.run([str(r.bin / "python3"), "AI-Native/backend/scripts/workflow_checks.py", "facts"], cwd=app)
    check(s, "标注后事实表仍通过 workflow_checks facts", "PASS" in out and "WARN" not in out.split("RESULT")[0], out[-400:])
    rc, out = r.onboard("upgrade", "--target", str(app), "--base-artifact", repo.as_uri())
    check(s, "版本对上后再预演不再提基座版本", "[升级预演] 基座版本" not in out, out[-400:])
    rc, out = r.project_cmd(app, "check")
    check(s, "升级后 check 不再提示基座版本对不上", "基座版本对不上" not in out, out[-400:])
    ent = rd(app / "AGENTS.md")
    check(s, "项目根入口有「常用指令」：升级工作流、升级基座两类说法，含糊时先问",
          "## 常用指令" in ent and "升级工作流" in ent and "升级基座" in ent and "先问" in ent, ent[:400])

    # 升级基座的常规路径：改 POM 版本后在项目里跑 draft（不经模板仓）
    v12 = src / "v12" / "demo-platform"
    shutil.copytree(v11, v12)
    for pom in v12.rglob("pom.xml"):
        pom.write_text(rd(pom).replace("<version>1.1.0</version>", "<version>1.2.0</version>"), encoding="utf-8")
    r.run([str(r.bin / "python3"), str(ONBOARD), "pack-base", "--target", str(v12), "--out", str(repo / rel / "1.2.0" / "demo-parent-1.2.0-ai-native.zip")])
    _set_parent_ver(app, "1.2.0")
    rc, out = r.project_cmd(app, "draft", "--base-artifact", repo.as_uri())
    no_crash(s, rc, out, "改 POM 版本后在项目里跑 draft")
    t = rd(bif)
    check(s, "项目里 draft 也会按新版本拉文档包、标待复核、换记下的坐标",
          (cache.parent / "1.2.0" / ".ai-native-pack.json").is_file() and "待复核（基座升至 1.2.0）" in row(t, "| BF-02 |")
          and "基座版本 1.1.0 → 1.2.0" in out and json.loads(rd(app / ".ai-native/onboard.json")).get("base_coord", "").endswith(":1.2.0"),
          out[-600:] + row(t, "| BF-02 |"))
    rc, out = r.project_cmd(app, "check")
    check(s, "draft 后 check 不再提示基座版本对不上", "基座版本对不上" not in out, out[-400:])


def scene_decisions(r: Runner) -> None:
    """按项决策、证据复用、双制品、规范补充及校验失败后的续跑。"""
    s = "接入决策"
    ws = r.root / "decisions"
    p, base = ws / "app", ws / "demo-platform"
    shutil.copytree(FIX / "base/demo-platform", base)
    p.mkdir()
    state_file = p / ".ai-native/onboard.json"
    ai = p / "AI-Native"
    profile = ai / "backend/architecture/system-landscape.md"

    def state():
        return json.loads(rd(state_file))

    def run(*args):
        return r.project_cmd(p, *args)

    args = ("--target", str(p), "--base", str(base), "--agent", "codex")
    rc, out = r.onboard(*args)
    check(s, "基座惯例仅为候选，架构与发布模式须有项目依据",
          rc == 0 and {"架构形态", "P-1", "P-2", "P-3"} <= set(state()["pending"])
          and "confirmed" not in state() and "你们有现成的技术规范文档" not in out, out[-400:])
    check(s, "基座的进程内调用不能决定宿主架构", state()["arch_open"] and state()["pack"] == state()["arch"] == "microservices"
          and state()["pending"]["架构形态"] == "open" and "进程内" not in row(landscape(p), "| **P-2** |"))
    rc, out = run("confirm", "--set", "架构形态=单体", "--set", "P-3=MyBatis-Plus，主键自增，软删除")
    check(s, "P-3 缺 ORM 标签时在切换或写入前提示格式", rc == 2 and "ORM:" in out and "接入自检" not in out
          and state()["arch_open"] and "P-3" in state()["pending"])
    rc, out = run("confirm", "--set", "P-1=")
    check(s, "空答案被拒绝，保留未决项", rc == 2 and "P-1" in state()["pending"])
    rc, out = run("confirm")
    check(s, "直接 confirm 不得放行候选", rc == 2 and "P-1" in out and "confirmed" not in state())
    rc, out = run("confirm", "--set", "架构形态=单体", "--source", "架构形态=工程规格 §二")
    check(s, "宿主架构明确后才按单体给出跨系统候选", rc == 2 and state()["pack"] == "monolith"
          and "进程内" in row(landscape(p), "| **P-2** |") and state()["decisions"]["架构形态"]["source"] == "工程规格 §二")
    rc, out = run("confirm", "--accept", "P-2", "--source", "P-2=工程规格 §三")
    check(s, "部分确认记录依据，只留下未决项",
          rc == 2 and "P-2" not in state()["pending"] and state()["decisions"]["P-2"]["source"] == "工程规格 §三")
    rc, out = run("draft")
    check(s, "重新起草不会重复询问已解决的项目选择",
          rc == 0 and not {"架构形态", "P-2"} & set(state()["pending"]) and "P-1" in state()["pending"], out[-300:])
    original = rd(profile)
    profile.write_text(original.replace("unified", "milestone-only"), encoding="utf8")
    rc, out = run("confirm", "--accept", "P-1")
    check(s, "变化的候选不沿用旧答复", rc == 2 and "P-1" in state()["pending"])
    profile.write_text(original, encoding="utf8")
    ref = ws / "工程规范.md"
    ref.write_text("# 工程规范\n\n## 模块边界\n\n依赖经接口传递。\n", encoding="utf8")
    slot = ai / "backend/standards/architecture-boundary.md"
    old = rd(slot)
    sup = ("adopt", "--supplement", "architecture-boundary=../工程规范.md#模块边界")
    rc, out = run(*sup, "--standard", "architecture-boundary=../工程规范.md")
    check(s, "禁止一条命令同时接管和补充同一槽位", rc == 2 and "不能同时" in out and rd(slot) == old)
    local = p / "docs/项目规范.md"
    local.parent.mkdir(exist_ok=True)
    local.write_text("# 项目规范\n\n## 目录\n\n## 编码\n", encoding="utf8")
    rc, out = run(*sup, "--supplement", "project-layout=docs/项目规范.md#目录",
                  "--supplement", "coding=docs/项目规范.md#编码")
    run(*sup)
    check(s, "补充条款可重复登记，保留默认条款，不复制原文",
          rc == 0 and rd(slot).count("../工程规范.md#模块边界") == 1
          and "依赖经接口传递" not in rd(slot) and old.strip().splitlines()[-1] in rd(slot))
    broken = ref.with_suffix(".bak")
    ref.rename(broken)
    rc, out = run("confirm", "--set", "P-1=单仓双制品。发布模式: unified。标签 v{目标版本}",
                  "--set", "P-3=ORM: MyBatis-Plus；主键: 自增；删除: 默认状态作废，仅特定资源 deleted BIGINT 置为本行 id",
                  "--source", "P-3=宿主规范 §四", "--accept", "对外响应形态,内部调用响应形态,下游错误码策略")
    check(s, "来源缺失时保留已答项，自检失败不写完成日期",
          rc == 1 and "补充规范来源不存在" in out and not state()["pending"] and "confirmed" not in state(), out[-520:])
    check(s, "自检失败不提示送审或提交", "ONBOARDING.md 第 4 步" not in out and "2. 提交" not in out)
    broken.rename(ref)
    rc, out = run("confirm")
    check(s, "补回规范后直接复验，数据库占位单独提示",
          rc == 0 and "核心栈·数据库" in out and state().get("confirmed"), out[-550:])
    hint = row(out, "  2. 提交")
    check(s, "提交提示按文件合并补充规范，不列章节或仓外来源",
          hint.count("docs/项目规范.md") == 1 and "#" not in hint and "工程规范.md" not in hint, hint)
    rc, out = r.onboard(*args)
    check(s, "重装复用发布决策和规范补充，保留标签占位",
          rc == 0 and "【自动确认】" in out and "v{目标版本}" in landscape(p)
          and state()["decisions"]["P-3"]["source"] == "宿主规范 §四" and "工程规范.md#" in rd(slot), out[-500:])
    check(s, "没有产生额外确认文档", not (p / "docs/技术约定.md").is_file())
    committed_state_clean(s, p)
    hld = ai / "backend/skills/high-level-design/SKILL.md"
    db = ai / "backend/standards/persistence.md"
    clean = rd(db)
    hld_orig = rd(hld)
    hld.write_text(hld_orig + "\n单体架构（一个制品）\n", encoding="utf8")
    db.write_text(clean + "\nSET deleted = 1\n", encoding="utf8")
    rc, out = run("check")
    check(s, "识别单制品冲突及行 ID 删除策略冲突",
          rc == 1 and "仍限制单制品" in out and "删除标记" in out, out[-550:])
    db.write_text(clean, encoding="utf8")
    hld.write_text(hld_orig, encoding="utf8")
    rc, out = run("confirm", "--set", "P-3=ORM: JPA；主键: 自增；删除: 状态作废")
    check(s, "不兼容的默认 ORM 规范不得直接放行",
          rc == 1 and "不兼容" in out and "confirmed" not in state())
    source = p / "持久化.md"
    source.write_text("# 持久化\n\n使用 JPA。\n", encoding="utf8")
    rc, out = run("adopt", "--standard", "persistence=持久化.md")
    rc2, out = run("confirm")
    check(s, "完整接管替换默认，缺少的非必需细节按需补充",
          rc == rc2 == 0 and "项目规范接管" in rd(db) and "MyBatis ORM 基线" not in rd(db), out[-450:])
    hint = row(out, "  2. 提交")
    check(s, "提交提示同时保留接管和补充的规范源文件", "持久化.md" in hint and "docs/项目规范.md" in hint, hint)
    adopted = rd(db)
    original_source = source.read_bytes()
    db.unlink()
    rc, out = r.onboard("--target", str(p), "--base", str(base), "--agent", "codex")
    rc2, out2 = run("check")
    check(s, "已接管文件丢失时拒绝重装，不补回默认正文", rc != 0 and rc2 == 1 and not db.exists()
          and "缺少对照表" in out and "adopt --standard" in out2 and source.read_bytes() == original_source, out[-300:])
    rc, out = run("adopt", "--standard", "persistence=持久化.md")
    check(s, "显式重新接管可恢复缺失的表", rc == 0 and rd(db) == adopted and source.read_bytes() == original_source)
    db.write_text(clean, encoding="utf8")
    rc, out = run("draft")
    rc2, out2 = run("check")
    check(s, "历史记录不能使补回的默认文件冒充接管表", rc != 0 and rc2 == 1 and "缺少对照表" in out2 and rd(db) == clean)
    rc, out = run("adopt", "--standard", "persistence=持久化.md")
    rc2, out2 = run("check")
    check(s, "恢复为默认正文后也允许从原来源重新接管", rc == rc2 == 0 and rd(db) == adopted and source.read_bytes() == original_source)
    db.write_text(adopted.replace("| ORM 与 SQL 写在哪 | `[TBD]` |", "| ORM 与 SQL 写在哪 | MyBatis + XML |"), encoding="utf8")
    rc, out = run("check")
    check(s, "接管表已填 ORM 时检测冲突", rc == 1 and "ORM 与 P-3 冲突" in out, out[-400:])
    db.write_text(adopted, encoding="utf8")
    slots = db.with_name("slots.json")
    backup = rd(slots)
    slots.write_text("{}", encoding="utf8")
    rc, out = run("check")
    check(s, "规范清单损坏时提示修复", rc == 1 and "slots.json 缺失" in out and "Traceback" not in out, out[-340:])
    malformed = json.loads(backup)
    malformed["slots"][0]["file"] = None
    slots.write_text(json.dumps(malformed), encoding="utf8")
    rc, out = run("check")
    check(s, "规范槽位文件名类型损坏时不抛异常", rc == 1 and "slots.json 缺失" in out and "Traceback" not in out, out[-340:])
    slots.write_text(backup, encoding="utf8")
    profile.write_text(rd(profile) + "\n项目补充\n", encoding="utf8")
    rc, out = run("confirm", "--set", "架构形态=微服务")
    check(s, "切换架构前保护项目已补充的画像", rc == 2 and "项目补充" in rd(profile) and state()["pack"] == "monolith", out[-300:])
    # 根 POM 声明的坐标优先校验，防止使用不匹配的本机基座。
    wrong = ws / "wrong"
    wrong.mkdir()
    (wrong / "pom.xml").write_text("<project><parent><groupId>other</groupId><artifactId>other-parent</artifactId>"
                                   "<version>1.0</version></parent><artifactId>app</artifactId></project>", encoding="utf8")
    rc, out = r.onboard("--target", str(wrong), "--base", str(base), "--agent", "none", "--arch", "monolith")
    check(s, "用户给定的基座坐标与父 POM 不同，安装前阻断", rc != 0 and "核对 --base" in out
          and not (wrong / "AI-Native").exists(), out[-350:])
    q = ws / "with-conventions"
    q.mkdir()
    args = ("--target", str(q), "--base", str(base), "--agent", "none", "--conventions", str(FIX / "conv-v1.md"))
    rc, out = r.onboard(*args)
    check(s, "有完整技术约定且基座明确时无需人工确认", rc == 0 and "RESULT: PASSED" in out, out[-420:])
    conv = q / "docs/技术约定.md"
    record = q / ".ai-native/onboard.json"
    legacy = json.loads(rd(record))
    legacy.pop("conventions_digest")
    record.write_text(json.dumps(legacy), encoding="utf8")
    rc, out = r.project_cmd(q, "confirm")
    rc2, out2 = r.project_cmd(q, "draft")
    check(s, "旧版缺技术约定摘要时先刷新，有依据的项目仍能自动通过",
          rc == 2 and "draft" in out and rc2 == 0 and "RESULT: PASSED" in out2, out2[-340:])
    dbq = q / "AI-Native/backend/standards/persistence.md"
    conv.write_text(rd(conv).replace("| ORM 与 SQL 写在哪 |  |", "| ORM 与 SQL 写在哪 | MyBatis + XML |"), encoding="utf8")
    r.project_cmd(q, "draft")
    conv.write_text(rd(conv).replace("| MyBatis + XML |", "| JPA |"), encoding="utf8")
    rc, out = r.project_cmd(q, "draft")
    check(s, "技术约定同一文件改动时刷新自动生成的接管表，识别新冲突",
          rc == 1 and "ORM 与 P-3 冲突" in out and "JPA" in row(rd(dbq), "| ORM 与 SQL 写在哪 |"), out[-380:])
    chosen = rd(conv)
    conv.write_text(chosen.replace("| 主键生成方式 |  |", "| 主键生成方式 | 数据库自增 |"), encoding="utf8")
    r.project_cmd(q, "draft")
    conv.write_text(rd(conv).replace("| JPA |", "|  |"), encoding="utf8")
    rc, out = r.project_cmd(q, "draft")
    check(s, "撤回单项时仅清除该项，未撤回的结论保留", rc == 0 and "RESULT: PASSED" in out
          and TBD_MARK in row(rd(dbq), "| ORM 与 SQL 写在哪 |") and "数据库自增" in row(rd(dbq), "| 主键生成方式 |"), out[-350:])
    conv.write_text(chosen.replace("| JPA |", "|  |"), encoding="utf8")
    rc, out = r.project_cmd(q, "draft")
    check(s, "撤回最后一项时不沿用旧接管结论", rc == 0 and "RESULT: PASSED" in out
          and TBD_MARK in row(rd(dbq), "| 主键生成方式 |"), out[-350:])
    conv.write_text(chosen, encoding="utf8")
    r.project_cmd(q, "draft")
    dbq.write_text("<!-- 项目补充 -->\n" + rd(dbq).replace("（项目规范接管）", "（自有说明）"), encoding="utf8")
    kept = rd(dbq)
    rc, out = r.project_cmd(q, "draft")
    check(s, "接管表标题已改时保留项目内容并仍检查生效 ORM", rc == 1 and "ORM 与 P-3 冲突" in out and rd(dbq) == kept, out[-350:])
    conv.write_text(rd(conv).replace("| JPA |", "| MyBatis + XML |"), encoding="utf8")
    rc, out = r.project_cmd(q, "draft")
    rc2, out2 = r.project_cmd(q, "confirm")
    check(s, "有项目补充的接管表禁止覆盖，冲突未处理前不通过", "对照表与技术约定不一致" in out
          and rc2 != 0 and rd(dbq) == kept, out[-330:])
    dbq.write_text(rd(dbq).replace("| JPA |", "| MyBatis + XML |"), encoding="utf8")
    r.project_cmd(q, "draft")
    conv.write_text(rd(conv).replace("发布模式: unified", "发布模式: milestone-only"), encoding="utf8")
    rc, out = r.project_cmd(q, "confirm")
    rc2, out2 = r.project_cmd(q, "check")
    check(s, "技术约定变更后直接确认或自检均要求刷新", rc == 2 and rc2 == 1 and "技术约定已变化" in out and "技术约定已变化" in out2)
    rc, out = r.project_cmd(q, "draft", "--quiet")
    rc1, out1 = r.project_cmd(q, "confirm", "--accept", "P-1")
    rc2, out2 = r.project_cmd(q, "confirm")
    check(s, "约定发生冲突时，静默起草、采纳候选或直接确认均不能放行",
          rc == 0 and rc1 == rc2 == 2 and "P-1" in out1 and "P-1" in out2, out2[-300:])
    rc, out = r.project_cmd(q, "confirm", "--set", "P-1=单仓多模块；发布模式: unified")
    rc2, out2 = r.project_cmd(q, "draft")
    check(s, "明确处理过的冲突在依据不变时不重复提问", rc == rc2 == 0 and "RESULT: PASSED" in out2, out2[-400:])
    conv.write_text(rd(conv).replace("（架构形态） | 单体 |", "（架构形态） | 微服务 |"), encoding="utf8")
    rc, out = r.project_cmd(q, "draft")
    check(s, "新项目架构约定改变时不得沿用旧模板通过", rc == 0 and "架构形态" in json.loads(rd(q / ".ai-native/onboard.json"))["pending"]
          and "RESULT: PASSED" not in out, out[-340:])
    rc, out = r.project_cmd(q, "confirm", "--set", "架构形态=微服务", "--set", "P-1=单仓多服务；发布模式: unified")
    check(s, "切换到微服务后，技术约定中沿用的进程内调用须重新核对", rc == 2
          and json.loads(rd(record))["pending"].get("P-2") == "conflict", out[-340:])
    multi = ws / "multi"
    for name in ("first", "second"):
        mod = multi / name
        pkg = mod / "src/main/java/demo"
        pkg.mkdir(parents=True)
        (pkg / "App.java").write_text("package demo;\n@SpringBootApplication\npublic class App {}\n", encoding="utf8")
        (mod / "pom.xml").write_text(f"<project><artifactId>{name}</artifactId></project>", encoding="utf8")
    rc, out = r.onboard("--target", str(multi), "--base", str(base), "--agent", "none", "--arch", "monolith")
    prof = landscape(multi)
    check(s, "显式单体的两个启动模块按多制品起草，调用方式区分内外",
          "单仓多制品（2 个制品" in row(prof, "| **P-1** |") and "同一制品内" in row(prof, "| **P-2** |")
          and row(prof, "| **P-2** |").count("跨系统:") == 1, out[-300:])
    alt = ws / "another-platform"
    shutil.copytree(base, alt)
    parent = alt / "demo-parent/pom.xml"
    parent.write_text(rd(parent).replace("com.example.platform", "com.example.another"), encoding="utf8")
    rc, out = r.project_cmd(multi, "draft", "--base", str(alt))
    check(s, "仅有上次记录时允许纠正基座位置", rc == 0 and "com.example.another:demo-parent" in rd(multi / ".ai-native/onboard.json"), out[-320:])
    rc, out = r.project_cmd(multi, "confirm", "--accept", "P-1")
    rc, out = r.project_cmd(multi, "confirm", "--set", "对外响应形态=统一包装体，code == 200 为成功")
    check(s, "分批答复后，成功判据按最终对外响应重算", "code == 200" in row(landscape(multi), "| 成功判据 |"), out[-300:])
    bi = multi / "AI-Native/backend/standards/base-integration.md"
    bi.write_text(rd(bi) + "\n项目补充\n", encoding="utf8")
    for dest in (str(base), "none"):
        r.project_cmd(multi, "draft", "--base", dest)
        rc, out = r.project_cmd(multi, "check")
        check(s, f"切换基座后保留已补充的旧规范并阻止误用（{'无' if dest == 'none' else '更换'}）",
              rc == 1 and "基座接入规范与当前基座不一致" in out and "项目补充" in rd(bi), out[-420:])


SCENES = [scene_frontend, scene_glossary, scene_decisions, scene_neighbor, scene_alone, scene_no_base, scene_legacy_state, scene_existing, scene_empty, scene_arch_kept, scene_service_table, scene_template, scene_workspace, scene_workflow_checks, scene_workflow_checks_trial4, scene_card_ops, scene_upgrade, scene_upgrade_base, scene_base_pack, scene_lines, scene_openapi_merge]


def main() -> int:
    ap = argparse.ArgumentParser(description="接入回归")
    ap.add_argument("--python", default=sys.executable, help="跑接入脚本用的解释器（默认当前解释器）")
    ap.add_argument("--keep", action="store_true", help="保留临时目录")
    ap.add_argument("--only", help="只跑场景说明里含这几个字的场景")
    args = ap.parse_args()
    root = pathlib.Path(tempfile.mkdtemp(prefix="onboard-regress-"))
    r = Runner(args.python, root)
    print(f"解释器：{r.version}；临时目录：{root}")
    for fn in SCENES:
        doc = (fn.__doc__ or fn.__name__).strip().splitlines()[0]
        if args.only and args.only not in doc and args.only not in fn.__name__:
            continue
        print(f"\n== {fn.__name__}：{doc}")
        try:
            fn(r)
        except Exception as e:      # 场景本身出错也算失败，继续跑下一个
            check(fn.__name__, "场景执行", False, repr(e))
    failed = [x for x in results if not x[2]]
    print(f"\n共 {len(results)} 项检查，失败 {len(failed)} 项（{r.version}）")
    for scene, name, _, detail in failed:
        print(f"  - [{scene}] {name}" + (f"：{detail[:200]}" if detail else ""))
    if not args.keep:
        shutil.rmtree(root, ignore_errors=True)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
