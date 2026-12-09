#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""generate_docs.py — 从案卷数据生成仲裁申请书与证据清单（不再是纯 XXX 骨架）。

三种用法
    # ① 直接对一个案卷出件（推荐）：读 case.json + 03_金额计算/计算数据.json
    python3 scripts/generate_docs.py --case-dir . --out-dir 04_文书草稿/02_劳动仲裁

    # ② 只给一份 JSON（旧用法，字段最少）
    python3 scripts/generate_docs.py --input case.json --out-dir ./out

    # ③ 看示例
    python3 scripts/generate_docs.py --example

产出（中文标准名，符合 case-file-standard）
    仲裁申请书.md
    仲裁证据清单.md

设计原则
  1. 金额只从 03_金额计算/计算数据.json 经 recalc.compute() 取，脚本不写死任何案件数字；
  2. 法律依据优先取 计算数据.json 的 claim_definitions.claim_N.law，
     其次取 case.json.claims[].basis；
  3. 「事实与理由」不编事实：只生成分段结构与每段必须写清的要点清单，
     真实内容由当事人／代理人对证据填入；
  4. 生成物是草稿，提交前跑 recalc.py --check 与 check_case.py。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:
    import recalc as rc
except Exception:  # 允许单独拷走使用
    rc = None


def money(v) -> str:
    try:
        return f"{float(v):,.2f}"
    except (TypeError, ValueError):
        return str(v)


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


CN_NUM = "二三四五六七八九十"


def cn(n: int) -> str:
    """1=一（留给「劳动关系」那节），2..10 用中文，超出用数字。"""
    return CN_NUM[n - 2] if 2 <= n <= 10 else str(n)


def merge(case: dict, data: dict | None) -> list[dict]:
    """把 claims 与 recalc 结果合成出件所需的行。"""
    claims = case.get("claims") or []
    by_no = {int(c["no"]): c for c in claims if c.get("no") is not None}
    defs = (data or {}).get("claim_definitions", {})
    rows: list[dict] = []

    computed = {}
    if data and rc is not None:
        try:
            r = rc.compute(data)
            computed = {it["no"]: it for it in r["items"]}
            total = r["total"]
        except Exception:
            computed, total = {}, None
    else:
        total = None

    nos = sorted(set(by_no) | set(computed))
    for no in nos:
        c = by_no.get(no, {})
        it = computed.get(no, {})
        d = defs.get(f"claim_{no}", {})
        rows.append({
            "no": no,
            "item": c.get("item") or it.get("item") or d.get("item") or f"请求 {no}",
            "amount": c.get("amount", it.get("amount")),
            "formula": it.get("formula", ""),
            "law": d.get("law") or c.get("basis") or "（填法律依据）",
            "evidence": c.get("evidence") or "（填证据编号）",
            "months": it.get("months") or d.get("months") or [],
            "days": it.get("days"),
        })
    return rows, total


def render_arbitration(case: dict, rows: list, total, today: str) -> str:
    a = case.get("applicant", {})
    r = case.get("respondent", {})
    facts = case.get("facts", "")
    n = len(rows)
    lines: list[str] = []
    A = lines.append

    A("# 劳动仲裁申请书")
    A("")
    A(f"> 状态：草稿（脚本生成结构，事实段待填）｜生成日期：{today}")
    A("> 提交前只改三处：身份证号、住址、电话；**金额一个字都不要手改**——"
      "先改 `03_金额计算/计算数据.json`，再跑 `recalc.py --check`。")
    A("> 请求项名称与法律依据见 `07_过程与策略/03_依据件/口径卡-现行.md` 第三节；"
      "证据编号以 `02_证据材料/证据清单.md` 为唯一来源。")
    A("")
    A("---")
    A("")
    A("## 申请人（劳动者）")
    A("")
    A("| 项目 | 内容 |")
    A("|---|---|")
    A(f"| 姓名 | {a.get('name', 'XXX')} |")
    A(f"| 性别 | {a.get('gender', '（提交版手填）')} |")
    A("| 出生日期 | （提交版手填，与身份证一致） |")
    A("| 身份证号 | （提交版手填） |")
    A("| 住址 | （提交版手填：实际居住地，能收仲裁文书） |")
    A(f"| 联系电话 | {a.get('phone', '（提交版手填）')} |")
    A("")
    A("## 被申请人（用人单位）")
    A("")
    A("| 项目 | 内容 |")
    A("|---|---|")
    A(f"| 单位名称 | {r.get('name', 'XXX')} |")
    A(f"| 统一社会信用代码 | {r.get('credit_code', 'XXX')} |")
    A(f"| 法定代表人 | {r.get('legal_rep', 'XXX')} |")
    A(f"| 住所 | {r.get('address', 'XXX')} |")
    A("| 联系电话 | 以企业信用信息公示报告载明为准 |")
    A("")
    A("## 仲裁请求")
    A("")
    for row in rows:
        span = f"，期间 {'、'.join(row['months'])}" if row["months"] else ""
        A(f"{row['no']}. 请求裁决被申请人支付申请人{row['item']}{span}，"
          f"**{money(row['amount'])} 元**；")
    A("")
    if total is not None:
        A(f"以上第 1 至 {n} 项合计 **{money(total)} 元**。")
        A("")
    A("## 请求清单表")
    A("")
    A("| 项 | 项目 | 计算公式 | 金额（元） | 法律依据 | 对应证据 |")
    A("|---|---|---|---:|---|---|")
    for row in rows:
        A(f"| {row['no']} | {row['item']} | {row['formula'] or '（见 赔偿计算.md）'} | "
          f"{money(row['amount'])} | {row['law']} | {row['evidence']} |")
    A("")
    A("## 事实与理由")
    A("")
    if facts:
        A(facts)
        A("")
    else:
        A("> 下面每段只写了「必须写什么」。**一句一个事实，每个事实后括注证据编号**；")
        A("> 没有证据支撑的话不要写；不确定的日期不要写。")
        A("")
        A("### 一、劳动关系与工资约定")
        A("")
        A("（待写：入职时间与方式、岗位与部门、书面合同签订与持有情况、")
        A("发薪日惯例及其出处、工资构成与申报口径。）")
        A("")
        for row in rows:
            A(f"### {cn(row['no'] + 1)}、{row['item']}")
            A("")
            A("（待写四件事：① 事实经过（时间、金额、对方行为）；")
            A("② 法律依据（对应条文要写到「条」）；③ 支撑证据编号；")
            A("④ 对方可能的抗辩与一句话回应。）")
            A("")
        A(f"### {cn(len(rows) + 2)}、关于仲裁时效")
        A("")
        A("（待写：在职／离职、时效起算点、是否属于「劳动报酬争议」的特殊规则。）")
        A("")
        A("### 综上")
        A("")
        A("（待写：三句以内收束——事实清楚、证据充分、请求依法应予支持。）")
        A("")
    A("## 此致")
    A("")
    A(f"{r.get('arbitration_commission') or 'XX 劳动人事争议仲裁委员会'}")
    A("")
    A("申请人（签名）：＿＿＿＿＿＿＿＿")
    A("")
    A("YYYY 年 MM 月 DD 日")
    A("")
    A("## 附件")
    A("")
    A(f"1. 本申请书副本 {max(1, int(case.get('respondent_count', 1)))} 份；")
    A("2. 证据清单 1 份、证据材料按清单套数；")
    A("3. 申请人身份证复印件 1 份（原件当场出示）；")
    A("4. 被申请人工商登记信息（国家企业信用信息公示系统报告）1 份；")
    A("5. 送达地址确认书 1 份。")
    A("")
    A("## 计算说明（附页，供仲裁庭核对）")
    A("")
    for row in rows:
        A(f"{row['no']}. **{row['item']}**：{row['formula'] or '（见赔偿计算.md）'} "
          f"＝ {money(row['amount'])} 元。")
    if total is not None:
        A("")
        A(f"以上合计 {money(total)} 元。")
    A("")
    A("> 免责声明：本文书为脚本生成的草稿，不构成法律意见；法条以最新官方文本为准，")
    A("> 提交前建议由执业律师复核。")
    return "\n".join(lines)


def render_evidence(case: dict, rows: list) -> str:
    lines: list[str] = []
    A = lines.append
    A("# 仲裁证据清单")
    A("")
    A("> 编号以 `02_证据材料/证据清单.md` 为唯一来源；本表只按请求项归类，**不另编号**。")
    A("> 三色标：🔴 临近时效 / 🟡 需补强 / 🟢 齐备。")
    A("")
    A("| 项 | 对应请求 | 证据（编号＋名称） | 证明目的 | 页码 | 原件/复印件 | 状态 |")
    A("|---|---|---|---|---|---|---|")
    for row in rows:
        A(f"| {row['no']} | {row['item']} | {row['evidence']} | "
          f"（待写：这份证据证明什么） | （待填） | 复印件 | 🟡 需补强 |")
    A("")
    A("## 缺口与补强")
    A("")
    A("| 请求项 | 还缺什么 | 谁能提供 | 怎么补 |")
    A("|---|---|---|---|")
    for row in rows:
        A(f"| {row['item']} | （待写） | 本人／单位／机关 | 自补／申请调查取证 |")
    A("")
    A("> 状态定义：🔴 临近时效＝再不提交就过期；🟡 需补强＝有但不完整；🟢 齐备＝可直接提交。")
    A("> 免责声明：本文书为脚本生成的草稿，不构成法律意见。")
    return "\n".join(lines)


EXAMPLE_JSON = {
    "applicant": {"name": "XXX", "id": "XXX", "phone": "XXX", "address": "XXX"},
    "respondent": {"name": "XXX公司", "credit_code": "XXX", "legal_rep": "XXX", "address": "XXX"},
    "claims": [
        {"no": 1, "item": "拖欠工资", "amount": 24000, "basis": "《劳动合同法》第三十条",
         "evidence": "工资流水"},
        {"no": 2, "item": "违法解除赔偿金 2N", "amount": 16000, "basis": "《劳动合同法》第八十七条",
         "evidence": "解除通知"},
    ],
    "facts": "XXX（叙述入职、岗位、工资、争议经过）",
}


def main() -> None:
    ap = argparse.ArgumentParser(description="劳动维权文书生成器（生成 Markdown 文书）")
    ap.add_argument("--case-dir", help="案卷根目录（读 case.json 与 03_金额计算/计算数据.json）")
    ap.add_argument("--input", help="案件 JSON 文件路径（旧用法）")
    ap.add_argument("--out-dir", help="输出目录（--case-dir 时默认 04_文书草稿/02_劳动仲裁）")
    ap.add_argument("--example", action="store_true", help="打印示例 JSON 并退出")
    a = ap.parse_args()

    if a.example:
        print(json.dumps(EXAMPLE_JSON, ensure_ascii=False, indent=2))
        return

    today = __import__("datetime").date.today().isoformat()
    data = None

    if a.case_dir:
        case_dir = Path(a.case_dir).resolve()
        case_path = case_dir / "case.json"
        if not case_path.exists():
            sys.exit(f"找不到 {case_path}")
        case = load_json(case_path)
        data_path = Path("03_金额计算") / "计算数据.json"
        from recalc import calc_path as _calc_path
        data_path = Path(_calc_path(case_dir, "计算数据.json"))
        if data_path.exists():
            data = load_json(data_path)
        else:
            print("⚠️ 未找到 03_金额计算/计算数据.json：只出结构，不出公式与合计")
        out_dir = Path(a.out_dir) if a.out_dir else case_dir / "04_文书草稿" / "02_劳动仲裁"
    else:
        if a.input:
            case = load_json(a.input)
        else:
            case = EXAMPLE_JSON
        out_dir = Path(a.out_dir or "./out")

    rows, total = merge(case, data)
    out_dir.mkdir(parents=True, exist_ok=True)

    arb = out_dir / "仲裁申请书.md"
    evi = out_dir / "仲裁证据清单.md"
    arb.write_text(render_arbitration(case, rows, total, today), encoding="utf-8")
    evi.write_text(render_evidence(case, rows), encoding="utf-8")

    print(f"已生成：{arb}")
    print(f"已生成：{evi}")
    if total is not None:
        print(f"合计：{money(total)} 元（{len(rows)} 项）")
    print("下一步：① 逐段填「事实与理由」；② 核对证据编号；③ 跑 recalc.py --check 与 check_case.py")


if __name__ == "__main__":
    main()
