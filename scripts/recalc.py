#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""recalc.py —— 金额重算与对账（只读 <案卷>/03_金额计算/计算数据.json）

用法：
  python3 scripts/recalc.py --case-dir .            # 打印逐项推导与合计
  python3 scripts/recalc.py --case-dir . --check     # 额外与 case.json 的 claims 对账；固定项还会与 params 复算比对
  python3 scripts/recalc.py --case-dir . --json      # 只输出机器可读结果

约定：案卷里必须有 03_金额计算/计算数据.json（结构见 references/norms/calculation.md 末节）。
固定项可在 claim_definitions 里写 "fixed_check": "overtime"：脚本按 params 的加班参数复算，
与 fixed_amount 不一致时 --check 失败、--write 拒绝写入。

纪律：
  1. 除 --write 外不写任何文件，只算与比对；
  2. 数字一律来自 03_金额计算/计算数据.json，脚本里不写死任何案件金额；
  3. 改完数据必须跑 --check，通过后再改 case.json 或文书。
"""
import argparse
import json
import os
import sys
from decimal import Decimal, ROUND_HALF_UP

DATA_REL = os.path.join("03_金额计算", "计算数据.json")


def calc_path(case_dir, name="计算数据.json"):
    """定位 03_金额计算 下的文件：平铺名优先，其次任意两位数字前缀。

    案卷把这一层按 00–05 排序命名时（`01-计算数据.json`、`02-赔偿计算.md`…），
    平铺名找不到就退到 `NN-` 前缀版；两套命名脚本都认，文件不必改名。
    """
    base = os.path.join(str(case_dir), "03_金额计算")
    p = os.path.join(base, name)
    if os.path.exists(p):
        return p
    try:
        for f in sorted(os.listdir(base)):
            if len(f) > 3 and f[:2].isdigit() and f[2] == "-" and f[3:] == name:
                return os.path.join(base, f)
    except OSError:
        pass
    return p
CASE_REL = "case.json"


def q(x):
    """四舍五入到分，全程 Decimal，避免浮点误差"""
    return Decimal(str(x)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def compute(data):
    p = data["params"]
    out = {"items": [], "params": {}}

    days = Decimal(str(p["monthly_days"]))
    wage = {m["month"]: m for m in data["wage_months"]}

    # ---- 请求 1：工资差额 ----
    defs = data["claim_definitions"]["claim_1"]
    payable = sum(Decimal(str(wage[m]["payable"])) for m in defs["months"])
    paid = Decimal("0")
    if defs.get("deduct_payments"):
        paid = sum(
            Decimal(str(x["amount"]))
            for x in data["payments"]
            if x.get("allocated_to") in defs["months"]
        )
    claim1 = q(payable - paid)
    out["items"].append({
        "no": 1,
        "item": defs["item"],
        "months": defs["months"],
        "payable": str(q(payable)),
        "deducted": str(q(paid)),
        "amount": str(claim1),
        "formula": " + ".join(f'{wage[m]["payable"]:,.2f}' for m in defs["months"])
                   + (f' − {paid:,.2f}' if paid else ""),
    })

    # ---- 请求 2：未休年假 ----
    al = data["annual_leave"]
    # 年假可用独立的 pay_base（12 个月平均）；没有时回退到 daily_wage_base（兼容旧卷）
    base = Decimal(str(al.get("pay_base", al["daily_wage_base"])))
    daily = base / days
    rate = Decimal(str(p["annual_leave_pay_rate"]))
    per_day = daily * rate
    total_days = sum(y["days"] for y in al["years"] if y["year"] in al["claimed_years"])
    claim2 = q(per_day * total_days)
    if "claim_2" in data["claim_definitions"]:
        out["items"].append({
            "no": 2,
            "item": data["claim_definitions"]["claim_2"]["item"],
            "daily_wage": str(q(daily)),
            "per_day_paid": str(q(per_day)),
            "days": total_days,
            "amount": str(claim2),
            "formula": f"{base:,.4f} ÷ {days} = {daily:,.4f}；× {rate*100:.0f}% = {per_day:,.4f}/日；× {total_days} 天（末位按未舍入值连乘）",
        })

    # ---- 请求 3：春节停工差额 ----
    yy = []
    s3 = Decimal("0")
    for y in data["spring_festival"]:
        prev = Decimal(str(y["prev_paid"]))
        nxt = Decimal(str(y["next_paid"]))
        actual = sum(Decimal(str(a)) for a in y["actual_paid"])
        months_covered = len(y["actual_paid"])  # 跨月年度按月数放大应得
        mean = (prev + nxt) / 2
        expected = mean * months_covered
        diff = q(expected - actual)
        s3 += diff
        yy.append({
            "year": y["year"],
            "prev": str(q(prev)), "next": str(q(nxt)),
            "mean": str(q(mean)), "months": months_covered,
            "expected": str(q(expected)), "actual": str(q(actual)),
            "diff": str(diff),
        })
    claim3 = q(s3)
    if "claim_3" in data["claim_definitions"]:
        out["items"].append({
            "no": 3,
            "item": data["claim_definitions"]["claim_3"]["item"],
            "years": yy,
            "amount": str(claim3),
            "formula": " + ".join(f'{x["diff"]}' for x in yy)
                       + "（各年＝前后月到账均值 − 该年春节实收）",
        })

    # ---- 加班参数先算出来：固定项若声明 fixed_check=overtime，要用它复算 ----
    ot_days = Decimal(str(p.get("overtime_days", 0)))
    ot_base = Decimal(str(p.get("overtime_monthly_base", al.get("daily_wage_base", 0)) or 0))
    ot_rate = Decimal(str(p.get("overtime_rate", 2.0)))
    ot_per_day = ot_base / days * ot_rate

    # ---- 固定金额项（如律师费法定上限）：不套公式，按上限列示 ----
    fixed_total = Decimal("0")
    fixed_defs = []
    for key, dfn in data.get("claim_definitions", {}).items():
        parts = key.split("_")
        if len(parts) == 2 and parts[0] == "claim" and parts[1].isdigit() and "fixed_amount" in dfn:
            fixed_defs.append((int(parts[1]), dfn))
    for no, dfn in sorted(fixed_defs):
        amt = q(dfn["fixed_amount"])
        fixed_total += amt
        check = dfn.get("fixed_check")
        if check:
            default_formula = f"固定金额 {amt:,.2f}（按 {check} 参数校验）"
        else:
            default_formula = f"固定金额 {amt:,.2f}（法定上限，不计算）"
        item = {
            "no": no,
            "item": dfn["item"],
            "amount": str(amt),
            "formula": dfn.get("formula", default_formula),
            "fixed": True,
        }
        if check:
            if check == "overtime":
                expected = q(ot_per_day * ot_days)
                item["fixed_check"] = {
                    "kind": check,
                    "expected": str(expected),
                    "actual": str(amt),
                    "ok": expected == amt,
                }
            else:
                item["fixed_check"] = {
                    "kind": check,
                    "error": f"未知 fixed_check：{check}（目前只支持 overtime）",
                }
        out["items"].append(item)

    total = q(claim1 + claim2 + claim3 + fixed_total)
    out["total"] = str(total)

    # ---- 可选：加班（参数已在固定项之前算好）----
    out["optional"] = {
        "overtime_days": int(ot_days),
        "overtime_amount": str(q(ot_per_day * ot_days)),
        "formula": f"{q(ot_per_day):,.2f} × {int(ot_days)} 天",
    }

    # ---- 变体：由 data["variant_rules"] 驱动，脚本不写死任何月份 ----
    # 规则形如 {"label":"某期补齐后","drop_months":["YYYY-MM"],"add_months":["YYYY-MM"],"note":"…"}
    # drop：该月退出请求，已付款总额改抵剩余月份（先到期先抵）
    # add ：某期到期未发，把该月应发并入请求 1
    variants = {}
    total_paid = sum(Decimal(str(x["amount"])) for x in data["payments"])
    for rule in data.get("variant_rules", []):
        drop = set(rule.get("drop_months", []))
        add = [m for m in rule.get("add_months", []) if m not in drop]
        months = [m for m in defs["months"] if m not in drop] + add
        missing = [m for m in months if m not in wage]
        if missing:
            variants[rule.get("label", "未命名")] = {"error": f"wage_months 缺月份：{'、'.join(missing)}"}
            continue
        vpay = sum(Decimal(str(wage[m]["payable"])) for m in months)
        v1 = q(vpay - (total_paid if defs.get("deduct_payments") else Decimal("0")))
        variants[rule.get("label", "未命名")] = {
            "claim_1": str(v1),
            "total": str(q(v1 + claim2 + claim3 + fixed_total)),
            "months": months,
            "note": rule.get("note", ""),
        }
    out["variants"] = variants
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-dir", default=".")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--write", action="store_true",
                    help="把重算出的请求项与合计写回 case.json（claims/claims_total）")
    a = ap.parse_args()
    root = os.path.abspath(a.case_dir)
    DATA = calc_path(root, "计算数据.json")
    CASE = os.path.join(root, CASE_REL)

    if not os.path.exists(DATA):
        sys.exit(f"找不到 {DATA}\n提示：先按 references/norms/calculation.md 末节建 计算数据.json")
    r = compute(load(DATA))

    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return

    print("=" * 60)
    print("本案金额重算（源：03_金额计算/计算数据.json）")
    print("=" * 60)
    for it in r["items"]:
        print(f'\n[{it["no"]}] {it["item"]}')
        print(f'    公式：{it["formula"]}')
        print(f'    金额：{it["amount"]} 元')
        chk = it.get("fixed_check")
        if chk:
            if chk.get("error"):
                print(f'    固定项校验：配置错误——{chk["error"]}')
            else:
                mark = "✓" if chk["ok"] else "✗"
                print(f'    固定项校验（{chk["kind"]}）：公式 {chk["expected"]} {mark} fixed_amount {chk["actual"]}')
        if it.get("years"):
            for y in it["years"]:
                print(f'      {y["year"]}：均值 {y["mean"]} × {y["months"]} 月 = {y["expected"]} − 实收 {y["actual"]} = {y["diff"]}')
    print(f'\n合计：{r["total"]} 元')
    print(f'可选加班 {r["optional"]["overtime_days"]} 天：{r["optional"]["overtime_amount"]} 元（{r["optional"]["formula"]}）')
    print("\n变体：")
    for k, v in r["variants"].items():
        print(f'  {k}：请求 1 改 {v["claim_1"]}，合计 {v["total"]}')

    if a.write:
        bad_fixed = [it for it in r["items"]
                     if it.get("fixed_check") and not it["fixed_check"].get("ok")]
        if bad_fixed:
            print("\n--write 中止：以下固定项与参数不一致，先改 fixed_amount 或参数：")
            for it in bad_fixed:
                chk = it["fixed_check"]
                print(f'  请求 {it["no"]}：公式 {chk.get("expected", "—")} ≠ fixed_amount {chk.get("actual", "—")}')
            sys.exit(1)
        if not os.path.exists(CASE):
            print(f"\n--write：找不到 {CASE}，未写入")
        else:
            c = load(CASE)
            c["claims"] = [{"no": it["no"], "item": it["item"], "amount": it["amount"]}
                           for it in r["items"]]
            c["claims_total"] = r["total"]
            with open(CASE, "w", encoding="utf-8") as f:
                json.dump(c, f, ensure_ascii=False, indent=2)
                f.write("\n")
            print(f"\n--write：已把 {len(r['items'])} 项请求与合计 {r['total']} 写回 case.json")
            print("  下一步：跑 scripts/sync_nav.py --case-dir . 刷新仪表盘与律师包首页")

    if not a.check:
        return

    print("\n" + "-" * 60)
    print("对账 case.json …")
    if not os.path.exists(CASE):
        print("  跳过：没有 case.json")
        return
    c = load(CASE)
    if not c.get("claims") and not c.get("claims_total"):
        print("  case.json 还没有请求项（新卷属正常）；本次只算不比对")
        return
    bad = 0
    cmap = {}
    for x in c.get("claims", []):
        no = x.get("no")
        if no is None:
            print(f"  ✗ 请求项缺编号字段 no（item={x.get('item', '未命名')!r}）：case.json.claims 每条需含 no 与 amount")
            bad += 1
        elif x.get("amount") is None:
            print(f"  ✗ 请求 {no} 缺 amount")
            bad += 1
        else:
            cmap[int(no)] = Decimal(str(x["amount"]))
    for it in r["items"]:
        n = it["no"]
        got = Decimal(it["amount"])
        if n not in cmap:
            print(f"  ✗ 请求 {n} 在 case.json 里缺失")
            bad += 1
        elif q(cmap[n]) != got:
            print(f"  ✗ 请求 {n}：计算 {got} ≠ case.json {cmap[n]}")
            bad += 1
        else:
            print(f"  ✓ 请求 {n}：{got}")
        chk = it.get("fixed_check")
        if chk:
            if chk.get("error"):
                print(f"  ✗ 请求 {n} 固定项校验配置错误：{chk['error']}")
                bad += 1
            elif not chk["ok"]:
                print(f"  ✗ 请求 {n} 固定项与参数不一致（{chk['kind']}）："
                      f"公式 {chk['expected']} ≠ fixed_amount {chk['actual']}")
                bad += 1
            else:
                print(f"  ✓ 固定项校验（{chk['kind']}）：{chk['expected']} = fixed_amount {chk['actual']}")
    total_json = c.get("claims_total")
    if total_json is not None and q(total_json) != Decimal(r["total"]):
        print(f"  ✗ 合计：计算 {r['total']} ≠ case.json {total_json}")
        bad += 1
    else:
        print(f"  ✓ 合计：{r['total']}")
    print("-" * 60)
    if bad:
        print(f"对账失败 {bad} 处：先改 计算数据.json 或 case.json，再重跑")
        sys.exit(1)
    print("对账通过")


if __name__ == "__main__":
    main()