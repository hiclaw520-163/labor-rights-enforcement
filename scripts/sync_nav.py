#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sync_nav.py — 把 case.json 的最新数字刷进「导航件」，避免仪表盘停在旧值。

改哪些（只改锚点区域，幂等，可反复跑）
    根 README.md / 案卷说明.md 的「本案状态」表：现在在哪一步、主张金额、文书状态
    律师交接包/00-先读这一页.md 的「五个数字」表：现在欠的、主主张合计

不改哪些
    事实、请求项文字、时间表、红线——这些要人写，脚本不猜。

用法
    python3 scripts/sync_nav.py --case-dir .
    python3 scripts/sync_nav.py --case-dir . --dry-run
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

DATA_REL = os.path.join("03_金额计算", "计算数据.json")


def money(v) -> str:
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return "0.00"


def load(p: Path):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def compute_numbers(case_dir: Path, case: dict):
    """优先用 recalc 算；算不了就退回 case.json 的 claims。"""
    try:
        import recalc as rc
        data = load(Path(rc.calc_path(case_dir, "计算数据.json")))
        r = rc.compute(data)
        items = {it["no"]: it["amount"] for it in r["items"]}
        return money(items.get(1, 0)), money(r["total"]), len(r["items"])
    except Exception:
        claims = case.get("claims") or []
        first = claims[0]["amount"] if claims else 0
        return money(first), money(case.get("claims_total") or 0), len(claims)


def stage_of(case_dir: Path, total: float) -> tuple[str, str]:
    docs = [p for p in (case_dir / "04_文书草稿").rglob("*.md") if p.name != "README.md"]
    submission = case_dir / "02_证据材料" / "05_递交材料" / "00-清单.md"
    has_manifest = submission.exists() and re.search(
        r"^\|\s*\d{2}\s*\|", submission.read_text(encoding="utf-8", errors="ignore"), re.M)
    if docs and total > 0:
        return "阶段③：文书已备（金额已核，待递交）", f"已出 {len(docs)} 份（`04_文书草稿/`）"
    if total > 0:
        return "阶段②：金额已核（待出文书）", "未开始（见 `04_文书草稿/`）"
    if has_manifest:
        return "阶段②：材料已登记（待核金额）", "未开始（见 `04_文书草稿/`）"
    return "阶段①：信息收集（任务级视图见 `任务规划.md`）", "未开始（见 `04_文书草稿/`）"


def window_of(case: dict) -> str:
    """从 case.json.deadlines 取递交窗口：优先含「仲裁」的那条，否则取第一条硬期限。"""
    ds = case.get("deadlines") or []
    for d in ds:
        if "仲裁" in (d.get("label") or ""):
            return f"{d.get('date', '')} 前立案"
    hard = [d for d in ds if d.get("hard")]
    if hard:
        d = hard[0]
        return f"{d.get('date', '')}（{d.get('label', '')}）"
    return "待定（时效核查后回填）"


def patch_file(p: Path, pairs, dry: bool) -> list[str]:
    if not p.exists():
        return []
    s = p.read_text(encoding="utf-8")
    done = []
    for pat, repl, label in pairs:
        new, n = re.subn(pat, repl, s, count=1)
        if n:
            s = new
            done.append(label)
    if done and not dry:
        p.write_text(s, encoding="utf-8")
    return done


def main() -> None:
    ap = argparse.ArgumentParser(description="把 case.json 的数字刷进导航件")
    ap.add_argument("--case-dir", default=".")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    case_dir = Path(a.case_dir).resolve()
    cj = case_dir / "case.json"
    if not cj.exists():
        sys.exit(f"找不到 {cj}")
    case = load(cj)
    total = float(case.get("claims_total") or 0)
    claim1, total_s, n = compute_numbers(case_dir, case)
    stage, doc_state = stage_of(case_dir, total)
    win = window_of(case)

    nav = None
    for name in ("案卷说明.md", "README.md"):
        if (case_dir / name).exists():
            nav = case_dir / name
            break
    if nav:
        pairs = [
            (r"\| 现在在哪一步 \| [^|\n]+ \|",
             f"| 现在在哪一步 | {stage} |", "阶段"),
            (r"\| 主张金额 \| 以 `case\.json\.claims_total` 为准（当前 [\d,\.]*）",
             f"| 主张金额 | 以 `case.json.claims_total` 为准（当前 {total_s}）", "主张金额"),
            (r"\| 递件窗口 \| [^|\n]+ \|",
             f"| 递件窗口 | {win} |", "递件窗口"),
            (r"\| 文书状态 \| [^|\n]+ \|",
             f"| 文书状态 | {doc_state} |", "文书状态"),
        ]
        done = patch_file(nav, pairs, a.dry_run)
        print(f"{nav.name}：{'、'.join(done) if done else '无匹配锚点'}")
    else:
        print("未找到 案卷说明.md / README.md")

    lp = case_dir / "律师交接包" / "00-先读这一页.md"
    if lp.exists():
        hard = [d for d in (case.get("deadlines") or []) if d.get("hard")]
        hardest = min((d.get("date", "") for d in hard), default="") or "—"
        pairs = [
            (r"\|[^|\n]*\|\s*现在欠[^\n|]*\|",
             f"| {claim1} 元 | 现在欠的工资 |", "欠薪数"),
            (r"\|[^|\n]*\|\s*主主张合计[^\n|]*\|",
             f"| {total_s} 元 | 主主张合计 |", "合计数"),
            (r"\|[^|\n]*\|\s*备选方案金额[^\n|]*\|",
             "| — | 备选方案金额（如有） |", "备选方案"),
            (r"\|[^|\n]*\|\s*最硬的时效截止日[^\n|]*\|",
             f"| {hardest} | 最硬的时效截止日 |", "最硬时效"),
            (r"\|[^|\n]*\|\s*若解除，N 的月数[^\n|]*\|",
             "| 见 `03_金额计算/赔偿计算.md` | 若解除，N 的月数 |", "N 的月数"),
        ]
        done = patch_file(lp, pairs, a.dry_run)
        print(f"律师包首页：{'、'.join(done) if done else '无匹配锚点'}")
    else:
        print("未找到 律师交接包/00-先读这一页.md")

    print(f"同步完成：主张 {total_s}（{n} 项），第 1 项 {claim1}")


if __name__ == "__main__":
    main()
