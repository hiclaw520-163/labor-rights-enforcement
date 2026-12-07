#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""triage_inbox.py — 扫 `00_待归类/`，给出归类建议（只建议，不搬）。

配合 `00_待归类/README.md` 的五步流程：先看这张表，再由 AI/人确认、移动、
改名、补证据编号、写台账。

用法
    python3 scripts/triage_inbox.py --case-dir .
    python3 scripts/triage_inbox.py --case-dir . --json

输出：文件名｜类型｜建议去向｜依据｜备注（超期/过大）
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

INBOX = "00_待归类"
KEEP = {"README.md", "00-归类台账.md"}

RULES = [
    (("劳动合同", "合同", "协议", "offer", "续签", "聘用", "入职登记"), "02_证据材料/01_合同与关系", "合同与关系"),
    (("流水", "银行", "工资", "薪资", "个税", "纳税", "社保", "公积金", "发放", "欠薪"),
     "02_证据材料/02_工资与欠薪", "工资与欠薪"),
    (("考勤", "打卡", "排班", "出勤", "到岗", "加班", "请假", "门禁", "oa"), "02_证据材料/03_到岗与履职", "到岗与考勤"),
    (("通知", "函", "邮件", "回复", "确认", "承诺", "聊天", "微信", "钉钉", "谈话"),
     "02_证据材料/04_书面确认", "书面确认"),
    (("回执", "受理", "送达", "立案", "快递", "签收"), "06_行动时间线/01_回执与通知", "回执与通知（回执归 06，不进 05）"),
    (("计算", "金额", "赔偿", "时效", "年假", "补偿", "基数"), "03_金额计算", "金额与时效"),
    (("申请书", "投诉书", "起诉状", "答辩", "陈述", "代理词", "确认书"), "04_文书草稿", "文书"),
    (("发票", "收据", "律师费", "付款", "转账", "委托合同"), "05_费用台账", "费用与票据"),
    (("时间线", "进度", "行动记录"), "06_行动时间线", "行动记录"),
    (("方案", "计划", "策略", "笔记", "复盘", "模板", "话术", "旧版", "口径"),
     "07_过程与策略", "过程与策略"),
]

EXT_HINT = {
    ".pdf": ("02_证据材料（先定材料组）", "PDF 多为证据/文书，需看内容定组"),
    ".png": ("02_证据材料（先定材料组）", "图片多为截图证据"),
    ".jpg": ("02_证据材料（先定材料组）", "图片多为截图证据"),
    ".jpeg": ("02_证据材料（先定材料组）", "图片多为截图证据"),
    ".xlsx": ("03_金额计算 或 02_证据材料", "表格：含金额计算→03，原始导出→02"),
    ".xls": ("03_金额计算 或 02_证据材料", "表格：含金额计算→03，原始导出→02"),
    ".csv": ("03_金额计算 或 02_证据材料", "表格：含金额计算→03，原始导出→02"),
    ".docx": ("04_文书草稿 或 07_过程与策略", "文档：成稿文书→04，草稿/笔记→07"),
    ".doc": ("04_文书草稿 或 07_过程与策略", "文档：成稿文书→04，草稿/笔记→07"),
    ".md": ("07_过程与策略", "文本笔记"),
    ".txt": ("07_过程与策略", "文本笔记"),
    ".mp3": ("02_证据材料（录音）", "录音属证据，需记录制时间与设备"),
    ".m4a": ("02_证据材料（录音）", "录音属证据，需记录制时间与设备"),
    ".wav": ("02_证据材料（录音）", "录音属证据，需记录制时间与设备"),
}

STALE_DAYS = 7
BIG_MB = 50


def suggest(name: str) -> tuple[str, str]:
    low = name.lower()
    for keys, target, why in RULES:
        if any(k in low for k in keys):
            return target, why
    ext = os.path.splitext(name)[1].lower()
    if ext in EXT_HINT:
        return EXT_HINT[ext]
    return "待人工判断", "无关键词命中"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-dir", default=".")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    inbox = Path(a.case_dir).resolve() / INBOX
    if not inbox.is_dir():
        raise SystemExit(f"没有收件箱：{inbox}（先跑 init_case.py）")

    rows = []
    now = time.time()
    for p in sorted(inbox.rglob("*")):
        if p.is_dir() or p.name in KEEP or p.name.startswith("."):
            continue
        rel = p.relative_to(inbox).as_posix()
        ext = p.suffix.lower()
        target, why = suggest(p.name)
        days = int((now - p.stat().st_mtime) // 86400)
        size_mb = p.stat().st_size / 1048576
        note = []
        if days > STALE_DAYS:
            note.append(f"已放 {days} 天")
        if size_mb > BIG_MB:
            note.append(f"{size_mb:.0f}MB，先压缩/切片")
        rows.append({"file": rel, "type": ext or "(无扩展名)", "target": target,
                     "why": why, "note": "；".join(note)})

    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return

    print(f"收件箱：{inbox}")
    if not rows:
        print("✅ 空（只剩 README 与台账）")
        return
    print(f"待归类 {len(rows)} 份\n")
    print("| 文件 | 类型 | 建议去向 | 依据 | 备注 |")
    print("|---|---|---|---|---|")
    for r in rows:
        print(f"| `{r['file']}` | {r['type']} | {r['target']} | {r['why']} | {r['note'] or '—'} |")
    print("\n> 只是建议：证据类要定材料组并补编号（只往后补），文书类先看是否已成稿。")


if __name__ == "__main__":
    main()
