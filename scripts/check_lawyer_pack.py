#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_lawyer_pack.py — 律师交接包内容体检。

规范见 references/process/lawyer-pack.md。它查的不是"文件在不在"，而是"能不能直接递给律师"：
四件齐不齐、每件该有的节有没有、版本头有没有、数字与案卷对不对得上、期限漏没漏、
有没有过期或残留占位符。

用法
    python3 scripts/check_lawyer_pack.py --case-dir .
    python3 scripts/check_case.py --case-dir .     # 第 9 项会自动带上本检查

退出码：0 通过（可有警告）；1 有失败。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

PACK = "律师交接包"
FILES = {
    "00-先读这一页.md": ["一句话", "五个数字", "案件事实", "主张", "时间表",
                    "现在能交给", "要请您回答", "红线", "阅读顺序"],
    "01-委托须知与红线.md": ["代理范围", "市场行情", "硬规则", "8 件事", "法律援助"],
    "02-材料交付与保密清单.md": ["第一次见面", "绝对不给", "脱敏", "怎么交", "结案后"],
    "03-要律师回答的问题.md": ["实体", "程序", "策略与费用", "记录区"],
}
HEADER = re.compile(r"版本：\d{4}-\d{2}-\d{2}")
MONEY = re.compile(r"\d{1,3}(?:,\d{3})+\.\d{2}")


def evaluate(case_dir: str) -> tuple[str, str, str]:
    """返回 (level, 标题, 详情)，供 check_case.py 复用。"""
    pack = Path(case_dir) / PACK
    if not pack.is_dir():
        return ("✅", "9. 律师交接包（未建）", "可选：init_case.py --lawyer-pack；决定请律师时再建")

    bad, warn = [], []
    got = sorted(p.name for p in pack.iterdir() if p.is_file() and not p.name.startswith("."))
    missing = [n for n in FILES if n not in got]
    extra = [n for n in got if n not in FILES]
    if missing:
        bad.append("缺件：" + "；".join(missing))
    if extra:
        warn.append("多余文件：" + "；".join(extra) + "（只放 00–03）")

    texts = {}
    for name in FILES:
        p = pack / name
        if not p.exists():
            continue
        text = p.read_text(encoding="utf-8")
        texts[name] = text
        if not HEADER.search(text):
            warn.append(f"{name}：缺版本头（版本：YYYY-MM-DD）")
        miss = [k for k in FILES[name] if k not in text]
        if miss:
            bad.append(f"{name}：缺章节 " + "、".join(miss))
        if "{{" in text or "}}" in text:
            bad.append(f"{name}：模板变量未替换")
        n = len(re.findall(r"XXX|待填|TODO", text))
        if n:
            warn.append(f"{name}：仍有 {n} 处待填（XXX/待填）")

    zero = texts.get("00-先读这一页.md", "")
    if zero:
        for name, text in texts.items():
            if re.search(r"(?<!\d)1[3-9]\d{9}(?!\d)", text):
                bad.append(f"{name}：出现手机号（律师包不应带）")

    cj = Path(case_dir) / "case.json"
    data = {}
    if cj.exists():
        try:
            data = json.loads(cj.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            warn.append("case.json 无法解析，跳过数字核对")

    total = data.get("claims_total")
    if zero and isinstance(total, (int, float)) and total > 0:
        amount = f"{total:,.2f}"
        if amount not in zero.replace(" ", ""):
            bad.append(f"00 与 case.json 金额不一致：应出现 {amount}")
        elif MONEY.search(zero):
            pass

    deadlines = data.get("deadlines") or []
    if zero and deadlines:
        miss = []
        for d in deadlines:
            date = str(d.get("date", ""))
            short = date[5:] if len(date) >= 10 else date
            if date and date not in zero and short not in zero:
                miss.append(f"{d.get('label', '')}（{date}）")
        if miss:
            warn.append("00 时间表缺：" + "、".join(miss))

    if zero and cj.exists():
        try:
            if os.path.getmtime(cj) > os.path.getmtime(pack / "00-先读这一页.md"):
                warn.append("case.json 比 00 新：包可能已过期，需同步")
        except OSError:
            pass

    if bad:
        return ("❌", "9. 律师交接包内容", "\n".join((bad + warn)[:12]))
    if warn:
        return ("⚠️", "9. 律师交接包内容", "\n".join(warn[:12]))
    return ("✅", "9. 律师交接包内容", "四件齐、章节全、数字与期限对得上")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-dir", default=".")
    a = ap.parse_args()
    level, title, detail = evaluate(os.path.abspath(a.case_dir))
    print("律师交接包体检")
    print("=" * 56)
    print(f"{level} {title}")
    for line in detail.split("\n"):
        print(f"    {line}")
    print("=" * 56)
    sys.exit(1 if level == "❌" else 0)


if __name__ == "__main__":
    main()
