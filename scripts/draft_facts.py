#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""draft_facts.py — 问答式采集「事实与理由」，生成仲裁申请书事实段初稿。

解决什么：generate_docs 只出六段骨架，事实要整段手写；
本脚本问 15 个问题，把回答拼成结构化初稿，人只改措辞、不搭结构。

用法
    python3 scripts/draft_facts.py --case-dir .                    # 交互问答
    python3 scripts/draft_facts.py --case-dir . --answers a.json  # 非交互（AI/家人代答）
    python3 scripts/draft_facts.py --case-dir . --demo             # 演示（虚构示例）

输出：04_文书草稿/02_劳动仲裁/事实与理由-初稿.md
硬规矩：金额一律不写死——初稿里金额只出现"见请求 1/2"这类引用，
数值以 03_金额计算/计算数据.json + recalc 结果为准，避免初稿变第二个数据源。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

QUESTIONS = [
    ("入职", "入职日期、怎么入职的（offer／介绍／直接上班）？"),
    ("合同", "签过劳动合同吗？签了几次？最近一次到什么时候？"),
    ("岗位", "岗位是什么？主要工作内容？"),
    ("工资约定", "约定工资多少、发薪日哪天、怎么发（银行／现金／微信）？"),
    ("考勤", "怎么考勤（打卡机／APP／门禁／没有）？"),
    ("欠薪开始", "欠薪从哪个月开始？涉及几期？"),
    ("公司说法", "公司怎么解释欠薪（口头／书面／聊天记录）？原话大意？"),
    ("催讨", "你催讨过几次？什么方式？对方怎么回应？"),
    ("在职状态", "现在还在职吗？离职的话：何时、怎么离开的（辞退／辞职／协商）？"),
    ("社保公积金", "社保公积金正常缴吗？基数对不对？"),
    ("加班", "有没有加班？大概时长、有没有审批或记录？"),
    ("年假", "年假休过吗？还剩多少天？"),
    ("书面材料", "公司有没有出过欠条／结算单／还款承诺？"),
    ("解除通知", "有没有收到解除通知、处分决定、调岗降薪文件？"),
    ("补充", "还有什么想说的重要事实（一句话一件）？"),
]

SECTION_OF = {
    "入职": "一、入职与劳动关系",
    "合同": "一、入职与劳动关系",
    "岗位": "一、入职与劳动关系",
    "工资约定": "二、工资约定与支付惯例",
    "考勤": "二、工资约定与支付惯例",
    "欠薪开始": "三、拖欠经过与本方催讨",
    "公司说法": "三、拖欠经过与本方催讨",
    "催讨": "三、拖欠经过与本方催讨",
    "在职状态": "四、在职／离职状态",
    "社保公积金": "五、社保、公积金与加班年假情况",
    "加班": "五、社保、公积金与加班年假情况",
    "年假": "五、社保、公积金与加班年假情况",
    "书面材料": "六、书面确认与其他重要事实",
    "解除通知": "六、书面确认与其他重要事实",
    "补充": "六、书面确认与其他重要事实",
}

DEMO = {
    "入职": "2020-03-01，网上投递后面试入职",
    "合同": "签过两次，最近一次到期后未续签",
    "岗位": "行政专员，负责办公用品与会议安排",
    "工资约定": "每月 15 日银行转账发放",
    "考勤": "手机 APP 打卡",
    "欠薪开始": "2026 年 9 月起，三期",
    "公司说法": "口头说资金周转，先等等",
    "催讨": "微信催过三次，对方已读未回；发过一次书面催告",
    "在职状态": "尚在职",
    "社保公积金": "在职缴纳，基数按最低工资",
    "加班": "偶尔加班，无审批记录",
    "年假": "从未休过",
    "书面材料": "无",
    "解除通知": "无",
    "补充": "无",
}

OUT_REL = os.path.join("04_文书草稿", "02_劳动仲裁", "事实与理由-初稿.md")


def render(case_dir: Path, ans: dict, today: str) -> str:
    by_sec: dict[str, list[str]] = {}
    for key, _q in QUESTIONS:
        v = (ans.get(key) or "").strip()
        if not v or v in {"无", "没有", "不适用"}:
            continue
        sec = SECTION_OF[key]
        by_sec.setdefault(sec, []).append((key, v))

    order = ["一、入职与劳动关系", "二、工资约定与支付惯例", "三、拖欠经过与本方催讨",
             "四、在职／离职状态", "五、社保、公积金与加班年假情况", "六、书面确认与其他重要事实"]

    case = {}
    try:
        case = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    ap = case.get("applicant") or {}
    rd = case.get("respondent") or {}
    name = ap.get("name") or "申请人"
    comp = rd.get("name") or "被申请人"

    lines = [
        "# 事实与理由（初稿）",
        "",
        f"> 形成日：{today}｜状态：**初稿**——只搭结构、录事实，措辞与取舍由本人定。",
        f"> 主体：申请人（{name}）／被申请人（{comp}）。",
        "> 金额一律不写死：正文里只引用「见请求 N」；数值以 `03_金额计算/计算数据.json` 与 recalc 结果为准。",
        "",
    ]
    for sec in order:
        rows = by_sec.get(sec, [])
        if not rows:
            continue
        lines.append(f"## {sec}")
        lines.append("")
        for key, v in rows:
            lines.append(f"- **{key}**：{v}")
        lines.append("")

    lines += [
        "## 结尾段（写完事实后接这一段）",
        "",
        "综上所述，被申请人拖欠劳动报酬的事实有银行流水、个税申报记录、催告凭证等予以证实",
        "（证据编号见《仲裁证据清单》），申请人的各项请求于法有据，请仲裁委员会依法裁夺。",
        "",
        "---",
        "",
        "> 初稿由脚本生成，不构成法律意见；提交前逐段核对事实与证据编号是否一一对应。",
    ]
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description="问答式采集事实与理由初稿")
    ap.add_argument("--case-dir", default=".")
    ap.add_argument("--answers", help="答案 JSON 文件（键=问题字段名），非交互")
    ap.add_argument("--demo", action="store_true", help="写入虚构演示答案")
    a = ap.parse_args()

    case_dir = Path(a.case_dir).resolve()
    if not (case_dir / "case.json").exists():
        sys.exit(f"找不到 {case_dir / 'case.json'}")

    if a.demo:
        ans = dict(DEMO)
    elif a.answers:
        ans = json.loads(Path(a.answers).read_text(encoding="utf-8"))
    else:
        print("回答以下问题（回车跳过；写「无」也算跳过）：\n")
        ans = {}
        for key, q in QUESTIONS:
            try:
                v = input(f"{q}  ")
            except EOFError:
                v = ""
            ans[key] = v.strip()

    out = case_dir / OUT_REL
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(case_dir, ans, date.today().isoformat()), encoding="utf-8", newline="\n")
    filled = sum(1 for k, _ in QUESTIONS if (ans.get(k) or "").strip() not in {"", "无", "没有", "不适用"})
    print(f"已生成：{out}")
    print(f"有效事实 {filled}/{len(QUESTIONS)} 条；跳过的问题在初稿里留空，可手补。")


if __name__ == "__main__":
    main()
