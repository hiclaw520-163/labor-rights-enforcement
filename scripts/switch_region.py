#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""switch_region.py — 切换地区口径：把预设写入 data/regional-profile.json。

用法
    python3 scripts/switch_region.py --list                 # 看有哪些预设
    python3 scripts/switch_region.py --city 北京            # 切到北京
    python3 scripts/switch_region.py --city 北京 --case-dir ./你的案卷   # 同时改案卷 case.json 的 region

规矩
    1. 只改「数据卡」：数据字段（最低工资/平均工资/封顶）从预设取；
    2. 地方性法规字段（工资支付条例、律师费上限、风险代理禁令…）一律置为
       「须按本地规定核实」占位——预设没核实过的，宁可空着不能抄错；
    3. 切完必须人工核对 regional-profile.md 的来源与日期，再跑一次全案文书重生成。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROFILES = HERE.parent / "data" / "regional-profiles.json"
TARGET = HERE.parent / "data" / "regional-profile.json"

NEED_LOCAL = {
    "overtime", "wage_payment_regulation", "double_wage", "lawyer_fee",
    "legal_aid", "court_fees", "social_insurance",
}
PLACEHOLDER = "须按本地现行规定核实后填写"


def load(p: Path):
    return json.loads(p.read_text(encoding="utf-8-sig"))


def main() -> None:
    ap = argparse.ArgumentParser(description="切换地区口径")
    ap.add_argument("--city", help="城市名，如 北京")
    ap.add_argument("--case-dir", help="可选：同步改案卷 case.json 的 region 字段")
    ap.add_argument("--list", action="store_true", help="列出可用预设")
    a = ap.parse_args()

    presets = load(PROFILES)["presets"]

    if a.list or not a.city:
        print("可用预设：")
        for name, v in presets.items():
            mw = v.get("minimum_wage", {})
            print(f"  {name}：月最低工资 {mw.get('monthly')}（{mw.get('effective_from')}）")
        print("\n用法：python3 scripts/switch_region.py --city 北京")
        return

    if a.city not in presets:
        sys.exit(f"没有「{a.city}」的预设。可用：{'、'.join(presets)}\n"
                 "其他城市：python3 scripts/switch_region.py --city 空模板，再自己填数。")

    preset = presets[a.city]
    cur = load(TARGET) if TARGET.exists() else {}

    # 数据字段：取预设
    cur["region"] = preset["region"]
    cur["region"]["currency"] = "CNY"
    cur["region"]["verified_at"] = load(PROFILES).get("verified_at")
    cur["minimum_wage"] = preset["minimum_wage"]
    cur["avg_monthly_wage"] = preset["avg_monthly_wage"]

    # 法规字段：非深圳一律占位
    for key in NEED_LOCAL:
        if a.city == "深圳":
            continue  # 深圳的现行字段保留不动
        cur[key] = {"note": PLACEHOLDER}

    TARGET.write_text(json.dumps(cur, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已切换：{TARGET.name} → {a.city}")
    print(f"  最低工资 {preset['minimum_wage'].get('monthly')} 元/月；"
          f"月社平口径 {preset['avg_monthly_wage'].get('monthly')} 元")
    if a.city != "深圳":
        print(f"  注意：地方性法规字段已置为「{PLACEHOLDER}」，切换后必须逐项核实再填。")

    # 可选：同步案卷
    if a.case_dir:
        cj = Path(a.case_dir) / "case.json"
        if cj.exists():
            c = load(cj)
            c["region"] = a.city
            c["region_profile"] = "data/regional-profile.json"
            cj.write_text(json.dumps(c, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            print(f"  已同步案卷：{cj}")
        else:
            print(f"  案卷不存在：{cj}（跳过）")


if __name__ == "__main__":
    main()
