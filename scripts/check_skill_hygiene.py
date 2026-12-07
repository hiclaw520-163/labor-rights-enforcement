#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_skill_hygiene.py — 防止 Skill 被某个真实案件"污染"。

背景：Skill 是从真实案件里长出来的，最大的风险是顺手把当事人的姓名、
单位信用代码、工号、金额、日期、绝对路径抄进模板；下次给别人用，
一建卷就带着上一案的隐私。本脚本把这条红线做成可执行检查。

三道检查
1. 通用特征（不需要知道案情）：身份证/信用代码（18 位）、手机号（11 位）、
   银行卡（16–19 位）、本机绝对路径、邮箱；文件名同样扫；图片/PDF/表格等
   二进制件一律警告（Skill 里不该出现案件截图或扫描件）。
2. 案件指纹（需要你提供）：把当前案件的敏感词逐行写进一个文件，
   用 --forbidden-file 指过来；命中任意一行即失败。**这个文件放案卷里，
   永远不要放进 Skill**，否则检查本身就成了泄露源。
3. 历史（可选）：--history 用 git 扫全部提交，防止"当前删干净了、历史里还在"。

用法
    python3 scripts/check_skill_hygiene.py
    python3 scripts/check_skill_hygiene.py --forbidden-file ../labor-case-archive/.hygiene/forbidden.txt
    python3 scripts/check_skill_hygiene.py --forbidden-file ../…/forbidden.txt --history

退出码：0 通过；1 有命中。
"""

from __future__ import annotations

import argparse
import re
import shlex
import subprocess
from pathlib import Path

TEXT_SUFFIX = {".md", ".py", ".json", ".txt", ".yaml", ".yml", ".toml",
               ".html", ".csv", ".sh", ".js", ".css"}
MEDIA_SUFFIX = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".docx",
                ".xlsx", ".xls", ".zip", ".mp4", ".mov", ".mp3", ".wav"}
SKIP_DIRS = {".git", ".venv", "__pycache__", ".mypy_cache", ".pytest_cache"}

GENERIC = [
    ("18 位身份证／统一社会信用代码", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
    ("11 位手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("16–19 位银行卡号", re.compile(r"(?<!\d)\d{16,19}(?!\d)")),
    # 占位写法（/Users/<名>、/Users/${USER}）不算泄露，真路径才算
    ("本机绝对路径", re.compile(r"/Users/(?![<${*~])[^/\s]+|[A-Za-z]:\\\\?Users\\\\")),
    ("邮箱地址", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")),
]

# 真实金额的典型写法：带千分位或 ≥5 位整数且有两位小数。
# 法条/地方标准多为整数（21.75、5000），不会命中；命中即提示"示例须标虚构"。
MONEY = re.compile(r"(?<![\d.])(?:\d{1,3}(?:,\d{3})+\.\d{2}|\d{5,}\.\d{2})(?![\d])")


def iter_text(skill: Path):
    for p in sorted(skill.rglob("*")):
        if p.is_dir() or p.suffix.lower() not in TEXT_SUFFIX:
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.name == "check_skill_hygiene.py":   # 规则本身含正则字面量，跳过自检
            continue
        try:
            yield p, p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue


def scan_history(skill: Path, tokens: list) -> list:
    """用 git 扫全部提交：当前树删干净了，历史里可能还留着。"""
    if not (skill / ".git").exists():
        return ["（--history）不是 git 仓库，跳过历史扫描"]
    hits = []
    pats = [t for t in tokens] + [r"\d{17}[\dXx]", r"1[3-9]\d{9}", r"/Users/[^/\s]+"]
    for pat in pats:
        cmd = f"git grep -n -I -F -- {shlex.quote(pat)} $(git rev-list --all)"
        r = subprocess.run(cmd, shell=True, cwd=skill, capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            # 检查脚本自身含正则字面量，会把规则当命中；按路径剔掉
            lines = [ln for ln in r.stdout.strip().splitlines()
                     if ":scripts/check_" not in ln]
            head = lines[:3]
            if not head:
                continue
            hits.append(f"历史命中「{pat[:10]}…」：\n    " + "\n    ".join(head))
    return hits


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill-dir", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--forbidden-file", help="每行一个案件敏感词；放案卷，不放 Skill")
    ap.add_argument("--history", action="store_true", help="另用 git 扫全部提交（防历史残留）")
    a = ap.parse_args()

    skill = Path(a.skill_dir).resolve()
    tokens = []
    if a.forbidden_file:
        raw = Path(a.forbidden_file).read_text(encoding="utf-8").splitlines()
        tokens = [x.strip() for x in raw if x.strip() and not x.strip().startswith("#")]
        # 自检：指纹文件本身不能在 Skill 目录里
        if skill in Path(a.forbidden_file).resolve().parents:
            raise SystemExit("拒绝执行：--forbidden-file 位于 Skill 目录内，会自我污染")

    fails, warns, scanned = [], [], 0
    for p in sorted(skill.rglob("*")):
        if p.is_file() and p.suffix.lower() in MEDIA_SUFFIX \
                and not any(part in SKIP_DIRS for part in p.parts):
            warns.append(f"{p.relative_to(skill)}  二进制/图片件（Skill 不应含案件截图或扫描件，如为图标请说明）")

    for p, text in iter_text(skill):
        scanned += 1
        rel = p.relative_to(skill)
        for label, pat in GENERIC:
            for m in pat.finditer(text):
                line = text[:m.start()].count("\n") + 1
                fails.append(f"{rel}:{line}  {label}：{m.group(0)[:12]}…")
        # 文件名本身也要干净（防「张三-仲裁申请书.md」这种）
        for label, pat in GENERIC:
            for m in pat.finditer(p.name):
                fails.append(f"{rel}  文件名含{label}：{m.group(0)[:12]}…")
        for m in MONEY.finditer(text):
            line = text[:m.start()].count("\n") + 1
            warns.append(f"{rel}:{line}  金额写法 {m.group(0)}（示例须标「虚构」）")
        for t in tokens:
            if t in text:
                idx = text.index(t)
                line = text[:idx].count("\n") + 1
                fails.append(f"{rel}:{line}  命中案件指纹：{t[:6]}…")
            if t in p.name:
                fails.append(f"{rel}  文件名命中案件指纹：{t[:6]}…")

    if a.history:
        fails.extend(scan_history(skill, tokens))

    print(f"扫描 {scanned} 个文本｜{len(fails)} 处必须修｜{len(warns)} 处待核")
    for x in fails[:30]:
        print(f"  ❌ {x}")
    for x in warns[:15]:
        print(f"  ⚠️ {x}")
    if len(fails) > 30:
        print(f"  …另有 {len(fails) - 30} 处")
    if not fails:
        print("  ✅ 未发现身份信息、联系方式、绝对路径或案件指纹")
    raise SystemExit(1 if fails else 0)


if __name__ == "__main__":
    main()
