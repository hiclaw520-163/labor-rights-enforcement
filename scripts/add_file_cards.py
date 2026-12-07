#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""add_file_cards.py — 给案卷里的"过程文本"批量加统一「案卷文件卡」（通用版）。

用途：旧资料搬进来、或案卷跑久了，会出现一堆同名不同版的笔记。
在每个文本标题下加一行卡，写明它现在的身份，避免三个月后把过期页当现行结论用。

只加卡、不改正文；幂等（已有卡就跳过）；取件台（05）与律师包不加卡。

用法
    python3 scripts/add_file_cards.py --case-dir . --dry-run
    python3 scripts/add_file_cards.py --case-dir . --apply
    python3 scripts/add_file_cards.py --case-dir . --apply \
        --absorb-map absorb.json      # 可选：关键词 → 结论并入哪份标准件
    python3 scripts/add_file_cards.py --case-dir . --apply --index   # 顺带生成对照表

absorb.json 结构（不给则卡上不写"结论已并入"）
{"口径": "07_过程与策略/口径卡-现行.md", "时效": "03_金额计算/时效核查.md"}
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

MARK = "案卷文件卡"

# 标准件：Skill 规定产物，是唯一权威，不加卡（文件名通用，跨案适用）
STANDARD_NAMES = {
    "README.md", "案卷说明.md", "case.json", "任务规划.md", "迁移方案.md",
    "申请人信息.md", "被申请人信息.md",
    "00-材料索引.md", "证据清单.md", "待收集材料清单.md",
    "赔偿计算.md", "时效核查.md", "费用台账.md", "行动时间线.md",
    "口径卡-现行.md", "00-规范件与依据件对照表.md",
    "00-先读这一页.md", "01-委托须知与红线.md",
    "02-材料交付与保密清单.md", "03-要律师回答的问题.md",
    "仲裁申请书.md", "劳动监察投诉书.md", "调查取证申请书.md",
    "送达地址确认书.md", "民事起诉状.md", "强制执行申请书.md",
}

SKIP_DIRS = {"00_待归类", "02_证据材料/05_递交材料", "律师交接包", "08_辅助工具", ".migration"}
SKIP_WORDS = ("日志", "_模板", "本夹说明", "本夹放什么")


def classify(rel: str) -> tuple[str, str, str]:
    """返回 (类型, 状态, 归类)。只按路径判断，跨案通用。"""
    name = rel.rsplit("/", 1)[-1]
    if "过期" in rel or "旧版" in name:
        return "过期页", "已过期（勿照做）", "07_过程与策略"
    if "可分享模板" in rel:
        return "可复用模板", "现行（可复用）", "07_过程与策略"
    if name.endswith(".txt") and "本夹" in name:
        return "夹说明", "现行", "随所在目录"
    if rel.startswith("02_证据材料/"):
        return "证据夹内页", "现行（随证择用）", "02_证据材料"
    if rel.startswith("07_过程与策略/"):
        return "策略笔记", "已并入（本页只存过程）", "07_过程与策略"
    if rel.startswith("06_行动时间线/"):
        return "历史进度页", "历史记录（只查不改）", "06_行动时间线"
    if rel.startswith("04_文书草稿/"):
        return "文书", "现行", "04_文书草稿"
    return "其他", "现行", "—"


def date_of(name: str) -> str:
    m = re.search(r"(20\d{6})", name)
    return f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}" if m else ""


def absorbed(name: str, amap: dict[str, str]) -> str:
    for k, v in amap.items():
        if k in name:
            return v
    return ""


def card(rel: str, amap: dict[str, str]) -> str:
    typ, status, bucket = classify(rel)
    parts = [f"**{MARK}**", f"类型：{typ}", f"状态：{status}"]
    d = date_of(rel.rsplit("/", 1)[-1])
    if d:
        parts.append(f"形成：{d}")
    parts.append(f"归类：{bucket}")
    tgt = absorbed(rel.rsplit("/", 1)[-1], amap)
    if tgt:
        parts.append(f"结论已并入：{tgt}")
    return "> " + " ｜ ".join(parts) + "\n\n"


def walk(root: Path):
    for p in sorted(root.rglob("*")):
        if p.is_dir() or p.suffix.lower() not in (".md", ".txt"):
            continue
        rel = p.relative_to(root).as_posix()
        if any(part.startswith(".") for part in rel.split("/")):
            continue
        if any(rel == d or rel.startswith(d + "/") for d in SKIP_DIRS):
            continue
        if p.name in STANDARD_NAMES:
            continue
        if any(w in p.name for w in SKIP_WORDS):
            continue
        yield p, rel


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-dir", default=".")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--absorb-map", help="关键词→标准件 的 JSON")
    ap.add_argument("--index", action="store_true", help="生成 00-规范件与依据件对照表.md")
    a = ap.parse_args()
    if not (a.apply or a.dry_run):
        ap.error("必须指定 --dry-run 或 --apply")

    root = Path(a.case_dir).resolve()
    amap = {}
    if a.absorb_map:
        amap = json.loads(Path(a.absorb_map).read_text(encoding="utf-8"))

    rows, added, skipped = [], 0, 0
    for p, rel in walk(root):
        head = p.read_text(encoding="utf-8")[:1200]
        if MARK in head:
            skipped += 1
        elif a.apply:
            body = p.read_text(encoding="utf-8")
            lines = body.split("\n", 1)
            if lines[0].startswith("# "):
                new = lines[0] + "\n\n" + card(rel, amap) + (lines[1].lstrip("\n") if len(lines) > 1 else "")
            else:
                new = card(rel, amap) + body
            p.write_text(new, encoding="utf-8")
            added += 1
        rows.append((rel, *classify(rel), date_of(rel.rsplit("/", 1)[-1]), absorbed(rel.rsplit("/", 1)[-1], amap)))

    if a.apply and a.index:
        write_index(root, rows)
    print(f"扫到 {len(rows)} 份文本｜新增卡 {added}｜已有卡跳过 {skipped}")


def write_index(root: Path, rows: list) -> None:
    order = ["证据夹内页", "策略笔记", "历史进度页", "文书", "可复用模板", "夹说明", "过期页", "其他"]
    lines = [
        "# 规范件与依据件对照表", "", "> 自动生成，勿手改。标准件是唯一权威；依据件只存过程；过期页勿照做。", "",
        "| 文件 | 类型 | 状态 | 形成 | 结论已并入 |", "|---|---|---|---|---|",
    ]
    for rel, typ, status, _bucket, d, tgt in rows:
        lines.append(f"| `{rel}` | {typ} | {status} | {d or '—'} | {tgt or '—'} |")
    lines += ["", "| 类型 | 份数 |", "|---|---|"]
    for o in order:
        c = sum(1 for r in rows if r[1] == o)
        if c:
            lines.append(f"| {o} | {c} |")
    lines += ["", f"> 生成时间：{datetime.now():%Y-%m-%d %H:%M}｜共 {len(rows)} 份", ""]
    out = root / "07_过程与策略" / "00-规范件与依据件对照表.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"对照表：{out}")


if __name__ == "__main__":
    main()
