#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""make_amount_sheet.py — 生成可打印的《请求金额与计算说明》。

只读：
    <案卷>/case.json
    <案卷>/03_金额计算/计算数据.json
只写：
    <案卷>/02_证据材料/05_递交材料/99_打印包/00-说明件/请求金额与计算说明.md
    （加 --pdf 时同名 .pdf）

设计原则
  1. 金额只从 计算数据.json 经 recalc.compute() 取，脚本里不写死任何案件数字；
  2. 法律依据从 计算数据.json 的 claim_definitions.claim_N.law 取，不在脚本里另抄一套；
  3. 生成物可删可重建，99_打印包/ 已在 .gitignore，不当作权威件。

用法
    python3 scripts/make_amount_sheet.py --case-dir .
    python3 scripts/make_amount_sheet.py --case-dir . --pdf
    python3 scripts/make_amount_sheet.py --case-dir . --out ./某处/说明.md
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import recalc as rc  # noqa: E402

DATA_REL = os.path.join("03_金额计算", "计算数据.json")
DEFAULT_OUT = os.path.join("02_证据材料", "05_递交材料", "99_打印包", "00-说明件",
                           "请求金额与计算说明.md")


def money(v) -> str:
    return f"{float(v):,.2f}"


def build(case_dir: Path) -> str:
    data = rc.load(rc.calc_path(case_dir, "计算数据.json"))
    case_path = case_dir / "case.json"
    case = rc.load(str(case_path)) if case_path.exists() else {}
    r = rc.compute(data)
    defs = data.get("claim_definitions", {})

    applicant = case.get("applicant", {}).get("name") or "申请人"
    respondent = case.get("respondent", {}).get("name") or "被申请人"

    lines: list[str] = []
    lines.append("# 请求金额与计算说明")
    lines.append("")
    lines.append(f"> {applicant} 诉 {respondent} ｜ 供窗口核对用，不构成法律意见")
    lines.append("> 本页由 `scripts/make_amount_sheet.py` 从 `03_金额计算/计算数据.json` 生成；"
                 "如与 `赔偿计算.md` 不一致，以重算结果为准（`recalc.py --check`）。")
    lines.append("")
    lines.append("## 一、请求项与计算式")
    lines.append("")
    lines.append("| 项 | 请求事项 | 计算式 | 金额（元） | 法律依据 |")
    lines.append("|---|---|---|---:|---|")
    for it in r["items"]:
        key = f"claim_{it['no']}"
        law = defs.get(key, {}).get("law", "—")
        lines.append(f"| {it['no']} | {it['item']} | {it['formula']} | {money(it['amount'])} | {law} |")
    lines.append("")
    lines.append(f"以上第 1 至 {len(r['items'])} 项合计 **{money(r['total'])} 元**。")
    lines.append("")

    lines.append("## 二、逐项拆解")
    lines.append("")
    for it in r["items"]:
        lines.append(f"### 第 {it['no']} 项 · {it['item']}")
        lines.append("")
        if it.get("months"):
            lines.append(f"- 计算区间：{'、'.join(it['months'])}")
        if it.get("payable") is not None:
            lines.append(f"- 应发合计：{money(it['payable'])} 元")
        if it.get("deducted") is not None and float(it["deducted"]) > 0:
            lines.append(f"- 已付抵扣：{money(it['deducted'])} 元（按先到期先抵）")
        if it.get("daily_wage"):
            lines.append(f"- 日工资：{money(it['daily_wage'])} 元/日（月基数 ÷ 21.75）")
            lines.append(f"- 折算单价：{money(it['per_day_paid'])} 元/日（含 200% 另行支付部分）")
            lines.append(f"- 天数：{it['days']} 天")
        if it.get("years"):
            for y in it["years"]:
                lines.append(f"- {y['year']}：均值 {money(y['mean'])} × {y['months']} 月 ＝ "
                             f"{money(y['expected'])}，实收 {money(y['actual'])}，差额 {money(y['diff'])}")
        lines.append(f"- **小计：{money(it['amount'])} 元**")
        lines.append("")

    opt = r.get("optional", {})
    if opt and int(opt.get("overtime_days") or 0) > 0:
        lines.append("## 三、可选项目（未并入上表合计）")
        lines.append("")
        lines.append(f"- 休息日/加班 {opt['overtime_days']} 天：{money(opt['overtime_amount'])} 元"
                     f"（{opt['formula']}）")
        lines.append("")

    variants = r.get("variants") or {}
    if variants:
        lines.append("## 四、条件触发的变体（未发生，不递）")
        lines.append("")
        lines.append("| 情形 | 请求 1 | 合计 | 说明 |")
        lines.append("|---|---:|---:|---|")
        for label, v in variants.items():
            if "error" in v:
                lines.append(f"| {label} | — | — | {v['error']} |")
            else:
                lines.append(f"| {label} | {money(v['claim_1'])} | {money(v['total'])} | {v.get('note', '')} |")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append("> 计算口径：月计薪天数 21.75；年假按未休天数 × 日工资 × 200% 另行支付；"
                 "停工停产按深圳规则差额补足。法条与地方标准以最新官方文本为准。")
    lines.append("> 本页为生成物，可删可重建，不作为案卷权威件。")
    return "\n".join(lines) + "\n"


def build_xlsx(case_dir: Path, out_x: Path) -> None:
    """出 Excel 台账：请求项一行一记录，含计算式/金额/法律依据，给律师勾稽用。"""
    import openpyxl
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter

    data = rc.load(rc.calc_path(case_dir, "计算数据.json"))
    case_path = case_dir / "case.json"
    case = rc.load(str(case_path)) if case_path.exists() else {}
    r = rc.compute(data)
    defs = data.get("claim_definitions", {})

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "请求金额台账"
    bold = Font(bold=True)
    heads = ["项", "请求事项", "计算式", "金额（元）", "法律依据"]
    ws.append(heads)
    for c in ws[1]:
        c.font = bold
        c.alignment = Alignment(horizontal="center")
    for it in r["items"]:
        key = f"claim_{it['no']}"
        law = defs.get(key, {}).get("law", "—")
        ws.append([it["no"], it["item"], it["formula"], float(it["amount"]), law])
    ws.append(["", "合计", "", float(r["total"]), ""])
    last = ws.max_row
    for c in ws[last]:
        c.font = bold
    ws[f"D{last}"].number_format = "#,##0.00"
    for row in range(2, last + 1):
        ws[f"D{row}"].number_format = "#,##0.00"
    for i, w in enumerate((6, 22, 46, 14, 28), start=1):
        ws.column_dimensions[get_column_letter(i)].width = w

    # 第二张：逐项拆解
    ws2 = wb.create_sheet("逐项拆解")
    ws2.append(["项", "字段", "值"])
    for c in ws2[1]:
        c.font = bold
    for it in r["items"]:
        rows = [("请求事项", it["item"]), ("计算式", it["formula"])]
        if it.get("months"):
            rows.append(("计算区间", "、".join(it["months"])))
        if it.get("payable") is not None:
            rows.append(("应发合计", float(it["payable"])))
        if it.get("deducted") is not None and float(it["deducted"]) > 0:
            rows.append(("已付抵扣", float(it["deducted"])))
        if it.get("daily_wage"):
            rows += [("日工资", float(it["daily_wage"])),
                     ("折算单价", float(it["per_day_paid"])),
                     ("天数", int(it["days"]))]
        if it.get("years"):
            for y in it["years"]:
                rows.append((f"{y['year']} 均值×月数", f"{y['mean']} × {y['months']} = {y['expected']}"))
                rows.append((f"{y['year']} 实收/差额", f"{y['actual']} / {y['diff']}"))
        rows.append(("小计", float(it["amount"])))
        for k, v in rows:
            ws2.append([f"第 {it['no']} 项", k, v])
    ws2.column_dimensions["A"].width = 10
    ws2.column_dimensions["B"].width = 22
    ws2.column_dimensions["C"].width = 40

    out_x.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_x)


def main() -> None:
    ap = argparse.ArgumentParser(description="生成《请求金额与计算说明》")
    ap.add_argument("--case-dir", default=".")
    ap.add_argument("--out", help=f"输出 .md 路径（默认 {DEFAULT_OUT}）")
    ap.add_argument("--pdf", action="store_true", help="同时用 md_to_pdf 出 PDF")
    ap.add_argument("--xlsx", action="store_true",
                    help="同时出 Excel 台账（同名 .xlsx，逐项一行含公式列）")
    a = ap.parse_args()

    case_dir = Path(a.case_dir).resolve()
    data_file = rc.calc_path(case_dir, "计算数据.json")
    if not os.path.exists(data_file):
        sys.exit(f"找不到 {data_file}\n提示：金额的唯一源是 03_金额计算/计算数据.json")

    out = Path(a.out) if a.out else case_dir / DEFAULT_OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build(case_dir), encoding="utf-8")
    print(f"已生成：{out}")

    if a.xlsx:
        out_x = out.with_suffix(".xlsx")
        try:
            build_xlsx(case_dir, out_x)
            print(f"已生成：{out_x}")
        except ImportError:
            print("未装 openpyxl，跳过 --xlsx：pip install openpyxl 后重试")

    if a.pdf:
        import subprocess
        subprocess.run([sys.executable, str(HERE / "md_to_pdf.py"), str(out)], check=False)


if __name__ == "__main__":
    main()
