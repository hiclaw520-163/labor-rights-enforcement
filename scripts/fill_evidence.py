#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
证据清单自动填充器
读取案卷 case.json 的争议类型，按「请求项 → 法律依据 → 所需证据」映射，
依据用户提交的证据状态（已有/缺失）自动生成正式证据清单（含缺口分析与三色标），
并回写 case.json 的 evidence_collected / evidence_pending。
产物两份：`02_证据材料/证据清单.md`（递交用法定十列：组/编号/名称/种类/来源/证明目的/项/页数/形式/权威源）
与 `02_证据材料/待收集材料清单.md`（内部匹配与缺口表，含法律依据与补强建议，不递交）。

用法示例：
    # 单个案卷目录（扁平布局时案卷目录就是仓库根，直接指向它）
    python3 scripts/fill_evidence.py --case-dir ./cases/维权案卷_张三_20250101
    python3 scripts/fill_evidence.py --case-dir .            # --flat 建的单案仓库

    # 从 JSON 状态文件批量填充
    python3 scripts/fill_evidence.py --case-dir ./cases/维权案卷_张三_20250101 \
        --status evidence_status.json

evidence_status.json 示例：
    {"工资银行流水": "已有原件", "考勤记录": "缺，需补强", "欠条": "无"}

说明：本脚本仅做证据组织辅助，不构成法律意见。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

# ---------------------------------------------------------------------------
# 证据映射：争议类型 → 请求项 → 所需证据
# 每条证据：名称 / 证明目的 / 对应请求项 / 主要法律依据 / 缺失时的补强建议
# ---------------------------------------------------------------------------

EVIDENCE_MAP: dict[str, list[dict]] = {
    "wage": [
        {"item": "劳动合同", "kind": "书证", "source": "用人单位与劳动者各持一份", "group": "G", "purpose": "劳动关系存在及工资约定", "claim": "全部请求项", "basis": "《劳动合同法》第三十条", "tip": "没有合同可用工牌/入职登记/排班表替代证明劳动关系"},
        {"item": "工资银行流水", "kind": "书证", "source": "银行出具（含银行业务章）", "group": "1", "purpose": "工资标准与拖欠事实", "claim": "拖欠工资；计算基数", "basis": "《劳动合同法》第三十条", "tip": "到银行柜台打印并盖章，覆盖入职至最新月份"},
        {"item": "考勤记录", "kind": "电子数据", "source": "用人单位考勤系统导出／本人打卡截图", "group": "1", "purpose": "出勤与拖欠期间在岗事实", "claim": "拖欠工资", "basis": "《劳动争议司法解释一》第四十二条", "tip": "公司掌握考勤拒不提供的，由公司承担不利后果；先保留自己打卡截图"},
        {"item": "欠薪聊天记录/通知", "kind": "电子数据", "source": "即时通讯原始载体（手机）", "group": "1", "purpose": "公司承认欠薪及承诺还款时间", "claim": "拖欠工资", "basis": "《劳动合同法》第三十条", "tip": "保留原始载体（手机），必要时公证；有欠条的可直诉法院"},
        {"item": "社保缴费记录", "kind": "书证", "source": "社会保险经办机构", "group": "G", "purpose": "劳动关系辅助证明", "claim": "全部请求项", "basis": "原劳社部发〔2005〕12号", "tip": "粤省事/当地社保 APP 可下载参保证明"},
        {"item": "解除/终止证明", "kind": "书证", "source": "用人单位出具", "group": "G", "purpose": "劳动关系终止时间（时效起算）", "claim": "时效计算", "basis": "《劳动争议调解仲裁法》第二十七条", "tip": "离职时要求公司出具；公司拒开的，用最后工作日沟通记录佐证"},
    ],
    "termination": [
        {"item": "解除/辞退通知（书面）", "kind": "书证", "source": "用人单位出具", "group": "1", "purpose": "被解除事实及解除理由", "claim": "违法解除赔偿金 2N", "basis": "《劳动合同法》第四十八条、第八十七条", "tip": "解除合法性由用人单位举证；口头辞退需立即要求书面通知或录音"},
        {"item": "劳动合同", "kind": "书证", "source": "用人单位与劳动者各持一份", "group": "G", "purpose": "劳动关系及合同约定", "claim": "全部请求项", "basis": "《劳动合同法》第三十条", "tip": "无合同时按劳动关系三要素收集替代凭证"},
        {"item": "工资银行流水", "kind": "书证", "source": "银行出具（含银行业务章）", "group": "1", "purpose": "月工资基数（2N 计算基础）", "claim": "赔偿金 2N / N", "basis": "《劳动合同法》第四十七条", "tip": "取解除前 12 个月平均应发工资；奖金转账也保留"},
        {"item": "考勤记录", "kind": "电子数据", "source": "用人单位考勤系统导出／本人打卡截图", "group": "1", "purpose": "在职期间与加班事实", "claim": "赔偿金年限计算；加班费", "basis": "《劳动争议司法解释一》第四十二条", "tip": "被解除后立即导出，防止账号被停"},
        {"item": "工会相关记录", "kind": "书证", "source": "用人单位工会", "group": "1", "purpose": "解除未通知工会（如有工会）", "claim": "违法解除赔偿金 2N", "basis": "《劳动争议司法解释一》第四十七条", "tip": "公司建了工会但解除前未通知的，直接支持 2N（起诉前补正除外）"},
        {"item": "解除沟通录音/聊天记录", "kind": "视听资料", "source": "本人录制／原始设备留存", "group": "1", "purpose": "解除过程与公司理由", "claim": "违法解除赔偿金 2N", "basis": "《劳动合同法》第八十七条", "tip": "录音开头报时间地点人物；原始设备留存"},
    ],
    "double-wage": [
        {"item": "未签合同反证（工牌/入职登记/排班表）", "kind": "书证、物证", "source": "用人单位发放或制作", "group": "1", "purpose": "存在事实劳动关系", "claim": "二倍工资差额", "basis": "《劳动合同法》第八十二条", "tip": "三要素凭证越多越好；第(一)(三)(四)项凭证由单位举证"},
        {"item": "工资银行流水", "kind": "书证", "source": "银行出具（含银行业务章）", "group": "1", "purpose": "用工事实及工资支付主体", "claim": "二倍工资差额；计算基数", "basis": "《劳动合同法》第八十二条", "tip": "显示公司账户/法定代表人转账最有利"},
        {"item": "考勤记录", "kind": "电子数据", "source": "用人单位考勤系统导出／本人打卡截图", "group": "1", "purpose": "用工起始时间（确定二倍工资起算点）", "claim": "二倍工资差额", "basis": "《劳动合同法实施条例》第六条", "tip": "起算点=用工满 1 个月次日，务必固定入职日期证据"},
        {"item": "工作沟通记录", "kind": "电子数据", "source": "工作邮箱／工作群", "group": "1", "purpose": "持续提供劳动的事实", "claim": "二倍工资差额", "basis": "原劳社部发〔2005〕12号", "tip": "工作群/邮件按月备份，注意 1 年仲裁时效（广东按月分段）"},
    ],
    "enforcement": [
        {"item": "生效裁决书/判决书", "kind": "书证", "source": "仲裁委员会／人民法院", "group": "G", "purpose": "执行依据", "claim": "强制执行", "basis": "《民事诉讼法》执行编", "tip": "向作出生效文书的机构申请生效证明"},
        {"item": "生效证明", "kind": "书证", "source": "仲裁委员会／人民法院", "group": "G", "purpose": "文书已生效（申请执行必备）", "claim": "强制执行", "basis": "《劳动争议调解仲裁法》第五十条", "tip": "仲裁裁决生效证明向仲裁委申请；判决向原审法院申请"},
        {"item": "被执行人财产线索", "kind": "书证", "source": "公开渠道查询、本人调查", "group": "G", "purpose": "可供执行的财产", "claim": "强制执行", "basis": "《民事诉讼法》执行编", "tip": "银行/微信支付宝/房车/股权/到期债权/农民工工资保证金专户"},
        {"item": "送达地址信息", "kind": "书证", "source": "公开渠道查询", "group": "G", "purpose": "执行程序送达", "claim": "程序性材料", "basis": "《民事诉讼法》", "tip": "被执行人经营地/法定代表人住址，尽量附地图定位截图"},
    ],
    "criminal": [
        {"item": "欠薪事实证据（台账/工资表/流水）", "kind": "书证", "source": "用人单位制作、银行出具", "group": "G", "purpose": "拖欠金额与人数", "claim": "拒不支付劳动报酬罪控告", "basis": "《刑法》第二百七十六条之一", "tip": "整理成欠薪台账：姓名/金额/期间，便于人社与公安核查"},
        {"item": "人社责令支付文书", "kind": "书证", "source": "人力资源社会保障部门", "group": "G", "purpose": "行政责令前置程序已履行", "claim": "刑事移送前提", "basis": "《刑法》第二百七十六条之一", "tip": "先向人社投诉，拿到责令支付决定书；逾期不付是刑事立案关键"},
        {"item": "逃匿/转移财产线索", "kind": "书证", "source": "公开渠道查询、本人调查", "group": "G", "purpose": "逃避支付行为", "claim": "拒不支付劳动报酬罪控告", "basis": "最高法欠薪刑事司法解释第二条", "tip": "隐匿财产/恶意清偿/逃跑藏匿/销毁账目等，尽量固定线索来源"},
        {"item": "员工名册与联系方式", "kind": "书证", "source": "本人整理、同事提供", "group": "G", "purpose": "集体控告的证人基础", "claim": "拒不支付劳动报酬罪控告", "basis": "《刑法》第二百七十六条之一", "tip": "群体性欠薪达到数额较大标准更容易立案，联合其他员工"},
    ],
    "lawyer": [
        {"item": "委托代理合同", "kind": "书证", "source": "律师事务所", "group": "G", "purpose": "代理关系与收费约定", "claim": "律师费由公司承担", "basis": "《深圳经济特区和谐劳动关系促进条例》第五十八条", "tip": "合同须写明具体金额与支付节点；不得含变相风险代理条款"},
        {"item": "增值税发票", "kind": "书证", "source": "律师事务所开具", "group": "G", "purpose": "费用实际发生", "claim": "律师费由公司承担", "basis": "《深圳经济特区和谐劳动关系促进条例》第五十八条", "tip": "抬头与案卷当事人一致；发票与合同金额对应"},
        {"item": "对公转账凭证", "kind": "书证", "source": "银行", "group": "G", "purpose": "费用实际支付", "claim": "律师费由公司承担", "basis": "《深圳经济特区和谐劳动关系促进条例》第五十八条", "tip": "只转律所对公账户；三件套缺一主张不被采信"},
    ],
}

STATUS_COLOR = {
    "已有原件": "🟢 齐备",
    "已有复印件": "🟡 需补强（建议补原件或加盖来源章）",
    "缺，需补强": "🟡 需补强",
    "无": "🔴 缺失",
}


def normalize_status(raw: str) -> str:
    for key in STATUS_COLOR:
        if key in raw:
            return key
    if raw.strip() in ("y", "Y", "是", "有"):
        return "已有原件"
    return "无"


def load_case(case_dir: Path) -> dict:
    p = case_dir / "case.json"
    if not p.exists():
        print(f"错误：{p} 不存在，请先运行 init_case.py 建卷。", file=sys.stderr)
        raise SystemExit(1)
    return json.loads(p.read_text(encoding="utf-8"))


def interactive_status(evidence: list[dict]) -> dict[str, str]:
    print("逐项登记证据状态（回车=无；可输入：已有原件 / 已有复印件 / 缺，需补强 / 无）\n")
    status: dict[str, str] = {}
    for e in evidence:
        while True:
            raw = input(f"  {e['item']}：").strip()
            if not raw:
                raw = "无"
            norm = normalize_status(raw)
            if norm in STATUS_COLOR:
                status[e["item"]] = norm
                break
            print("  无法识别，请重新输入。")
    return status


def _group_code(entry: dict, claim_count: int) -> str:
    """组别：映射里写 "1" 表示服务第 1 个请求项，超出实际请求项数回落 G（通用）。"""
    g = str(entry.get("group", "G"))
    if g.isdigit():
        n = int(g)
        return chr(64 + n) if 1 <= n <= max(claim_count, 1) else "G"
    return g


def _form_text(st: str) -> str:
    if st == "已有原件":
        return "交 1 份（原件自留）"
    if st == "缺，需补强":
        return "交 1 份（待补强）"
    return "交 1 份"


def render_legal(label: str, evidence: list[dict], status: dict[str, str],
                 claim_count: int) -> str:
    """递交用证据清单：法定十列，只放可递交字段，不写策略、不写缺口。"""
    today = date.today().isoformat()
    lines = [
        f"# 证据清单（{label}）｜候选草稿",
        "",
        f"> 生成日期：{today}；**这是候选表，不是最终递交件**。编号按脚本内材料顺序临时生成；定稿前必须按 `references/norms/evidence-numbering.md` 以证明对象重编组、重排组内号，再跑 `check_case.py`。",
        "> **编号顺序＝装订顺序**；页脚只标「第 X 页／共 N 页」，证据号不上纸。",
        "> 表内只写可递交字段：证明目的、证据种类与来源写得越具体，越不容易被质疑来源不明。"
        "规则见 `references/norms/evidence-binding.md`。",
        "",
        "| 组（候选） | 编号（候选） | 名称 | 证据种类 | 证据来源 | 证明目的 | 项 | 页数 | 形式 | 权威源（唯一） |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    group_order: list[str] = []
    counters: dict[str, int] = {}
    for e in evidence:
        st = status.get(e["item"], "无")
        if st == "无":
            continue
        key = str(e.get("group", "G"))
        if key not in group_order:
            group_order.append(key)
        g = str(group_order.index(key) + 1)
        counters[g] = counters.get(g, 0) + 1
        claim = "全部" if "全部" in e["claim"] else e["claim"]
        lines.append(
            "| {g} | {no} | {item} | {kind} | {src} | {purpose} | {claim} | 待填 | {form} | 待填：`02_证据材料/<材料组>/…` |".format(
                g=g, no=f"{g}-{counters[g]}", item=e["item"], kind=e["kind"],
                src=e["source"], purpose=e["purpose"], claim=claim, form=_form_text(st))
        )
    lines += [
        "",
        "> 每条证据的「页数」按权威源实际页数填（PDF 页数／图片张数），填错一处，之后所有页码连错；",
        "> 填完把每件件页数抄进《装订与页码表》，累加得出全册总页数。",
        "",
        "---",
        "",
        "> 免责声明：本清单由脚本生成，不构成法律意见；以最新官方文本为准。",
    ]
    return "\n".join(lines)


def render_worklist(label: str, evidence: list[dict], status: dict[str, str]) -> str:
    """内部匹配与缺口表：含法律依据、状态、补强建议，不递交、不对外。"""
    today = date.today().isoformat()
    lines = [
        f"# 待收集材料清单（{label}）",
        "",
        f"> 生成日期：{today}；**内部件，不递交、不外发**（含法律依据与补强策略）。",
        "> 三色标：🟢 齐备 / 🟡 需补强 / 🔴 缺失。递交用清单见同夹 `证据清单.md`。",
        "",
        "| 序号 | 证据名称 | 证据种类 | 证明目的 | 对应请求项 | 主要法律依据 | 状态 | 缺口/需补强说明 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    gaps, need, idx = [], [], 0
    for e in evidence:
        st = status.get(e["item"], "无")
        if st == "无":
            gaps.append(e)
            continue
        if st == "缺，需补强":
            need.append(e)
        idx += 1
        tip = "—" if st == "已有原件" else f"建议：{e['tip']}"
        lines.append(
            f"| {idx} | {e['item']} | {e['kind']} | {e['purpose']} | {e['claim']} | {e['basis']} | {STATUS_COLOR[st]} | {tip} |"
        )

    lines += ["", "## 缺口分析（递件前必须处理）", ""]
    if not gaps and not need:
        lines.append("无缺失证据，全部齐备。")
    else:
        if gaps:
            lines += ["**完全缺失（🔴）**——不补齐不能递：", "",
                      "| 缺失证据 | 影响的请求项 | 补强建议 |", "|---|---|---|"]
            for e in gaps:
                lines.append(f"| {e['item']} | {e['claim']} | {e['tip']} |")
        if need:
            lines += ["", "**需补强（🟡）**——已登记但状态为「缺，需补强」，递交前逐项处理：", "",
                      "| 待补强证据 | 影响的请求项 | 补强建议 |", "|---|---|---|"]
            for e in need:
                lines.append(f"| {e['item']} | {e['claim']} | {e['tip']} |")

    lines += [
        "",
        "## 举证责任提示",
        "",
        "- 解除/辞退/减少劳动报酬/计算工作年限争议：由**用人单位**负举证责任（《劳动争议司法解释一》第四十四条）。",
        "- 加班费：劳动者先举证加班事实；公司掌握考勤拒不提供的，公司承担不利后果（同解释第四十二条）。",
        "",
        "---",
        "",
        "> 免责声明：本清单由脚本生成，不构成法律意见；以最新官方文本为准。",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="证据清单自动填充器")
    parser.add_argument("--case-dir", required=True, help="案卷目录（含 case.json）")
    parser.add_argument("--status", help="证据状态 JSON 文件路径；缺省进入交互式")
    args = parser.parse_args()

    case_dir = Path(args.case_dir)
    case = load_case(case_dir)
    dispute = case.get("dispute_type", "wage")
    label = case.get("dispute_label", dispute)
    evidence = EVIDENCE_MAP.get(dispute)
    if not evidence:
        print(f"错误：争议类型 {dispute!r} 无证据映射。", file=sys.stderr)
        raise SystemExit(1)

    if args.status:
        raw = json.loads(Path(args.status).read_text(encoding="utf-8"))
        status = {k: normalize_status(v) for k, v in raw.items()}
    else:
        status = interactive_status(evidence)

    # 写两份：递交用法定十列（02/证据清单.md）＋内部匹配与缺口表（02/待收集材料清单.md）
    out_path = case_dir / "02_证据材料" / "证据清单.md"
    out_path.write_text(
        render_legal(label, evidence, status, len(case.get("claims") or [])), encoding="utf-8")
    work_path = case_dir / "02_证据材料" / "待收集材料清单.md"
    work_path.write_text(render_worklist(label, evidence, status), encoding="utf-8")

    # 回写 case.json
    collected = [e["item"] for e in evidence if status.get(e["item"], "无") != "无"]
    pending = [e["item"] for e in evidence if status.get(e["item"], "无") == "无"]
    case["evidence_collected"] = collected
    case["evidence_pending"] = pending
    if not pending:
        case["status"] = "证据齐备，可生成文书"
    (case_dir / "case.json").write_text(
        json.dumps(case, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"证据清单已生成：{out_path}")
    print(f"待收集材料清单已生成：{work_path}")
    print(f"已收集 {len(collected)} 项，缺失 {len(pending)} 项；case.json 已同步更新。")
    if pending:
        print("缺失项（详见清单「缺口分析」）：")
        for p in pending:
            print(f"  - {p}")


if __name__ == "__main__":
    main()
