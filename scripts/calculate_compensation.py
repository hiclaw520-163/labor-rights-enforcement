#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
劳动补偿计算器
输入入职日/离职日/月工资，读取 data/regional-profile.json 的地方数据，
输出 N / N+1 / 2N / 二倍工资差额；可选参数同次计算加班费与未休年假工资。

用法示例：
    python3 calculate_compensation.py --hire 2020-01-01 --leave 2022-12-31 --salary 8000
    python3 calculate_compensation.py --hire 2020-01-01 --leave 2022-12-31 --salary 8000 \
        --profile ../data/regional-profile.json
    python3 calculate_compensation.py --hire 2020-01-01 --leave 2022-12-31 --salary 8000 \
        --overtime-weekday-hours 20 --overtime-restday-hours 16 \
        --overtime-holiday-hours 8 --annual-leave-days 5

说明：
    - 本脚本仅做金额估算，不构成法律意见。
    - 社平工资、3 倍封顶值、加班倍数均来自 regional-profile.json，切换地区只需替换该文件。
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path
from typing import Optional

DEFAULT_PROFILE = Path(__file__).resolve().parent.parent / "data" / "regional-profile.json"


def load_profile(path: Path) -> dict:
    """读取地方数据源；失败时给出明确提示。"""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"错误：找不到地方数据文件 {path}", file=sys.stderr)
        print("请确认 data/regional-profile.json 存在，或用 --profile 指定路径。", file=sys.stderr)
        raise SystemExit(1)
    except json.JSONDecodeError as e:
        print(f"错误：地方数据文件 JSON 解析失败：{e}", file=sys.stderr)
        raise SystemExit(1)


def parse_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def months_between(start: date, end: date) -> float:
    """计算两日期之间的月数（近似，用于补偿年限）。"""
    return (end.year - start.year) * 12 + (end.month - start.month) + (end.day - start.day) / 30.0


def calc_work_years(months: float) -> float:
    """
    依据《劳动合同法》第四十七条折算工作年限：
    - 每满 1 年 → 1 个月工资
    - 6 个月以上不满 1 年 → 按 1 年
    - 不满 6 个月 → 0.5 个月
    返回折算后的"月数"（即 N 的系数）。
    """
    full_years = int(months // 12)
    remainder = months % 12
    n_months = full_years * 1.0
    if remainder >= 6:
        n_months += 1.0
    elif remainder > 0:
        n_months += 0.5
    return n_months


def calc_double_wage_months(hire: date) -> int:
    """
    依据《劳动合同法》第八十二条，二倍工资差额期间：
    用工满 1 个月次日起至满 1 年前一日，最长 11 个月。
    """
    return 11  # 最长 11 个月；实际以"未签合同"持续期间与用工时长综合判断


def calc_compensation(
    hire: date,
    leave: date,
    salary: float,
    cap: float,
) -> dict:
    months = months_between(hire, leave)
    work_years_coef = calc_work_years(months)

    effective_salary = min(salary, cap)
    capped_years = min(work_years_coef, 12.0)

    n = effective_salary * capped_years
    two_n = 2 * n
    n_plus_1 = n + effective_salary  # 代通知金 +1（仅第四十条情形）

    double_wage_months = calc_double_wage_months(hire)
    double_wage = salary * double_wage_months

    return {
        "work_months": round(months, 2),
        "work_years_coef": work_years_coef,
        "capped_years": capped_years,
        "effective_salary": effective_salary,
        "salary_capped": salary > cap,
        "N": round(n, 2),
        "2N": round(two_n, 2),
        "N+1": round(n_plus_1, 2),
        "double_wage_months": double_wage_months,
        "double_wage": round(double_wage, 2),
    }


def calc_overtime(monthly_salary: float, profile: dict,
                  weekday_h: float, restday_h: float, holiday_h: float) -> dict:
    """加班费 = 小时工资 × 倍数 × 小时数（倍数取 profile.overtime，缺省 1.5/2/3）。"""
    ot = profile.get("overtime", {})
    divisor = ot.get("daily_wage_divisor", 21.75)
    daily = monthly_salary / divisor
    hourly = daily / 8
    parts = {
        "工作日延时": hourly * ot.get("weekday_rate", 1.5) * weekday_h,
        "休息日": hourly * ot.get("restday_rate", 2.0) * restday_h,
        "法定节假日": hourly * ot.get("holiday_rate", 3.0) * holiday_h,
    }
    return {
        "daily": daily,
        "hourly": hourly,
        "parts": parts,
        "total": sum(parts.values()),
    }


def calc_annual_leave(monthly_salary: float, days: float, divisor: float = 21.75) -> dict:
    """未休年假工资：300% 口径含正常工资，可主张差额为额外 200%。"""
    daily = monthly_salary / divisor
    return {
        "daily": daily,
        "extra_200": daily * 2 * days,
        "total_300": daily * 3 * days,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="劳动补偿计算器（估算，不构成法律意见）")
    parser.add_argument("--hire", required=True, help="入职日期 YYYY-MM-DD")
    parser.add_argument("--leave", required=True, help="离职日期 YYYY-MM-DD")
    parser.add_argument("--salary", required=True, type=float, help="月工资（元）")
    parser.add_argument("--profile", default=str(DEFAULT_PROFILE), help="地方数据 JSON 路径")
    parser.add_argument("--cap-salary", type=float, default=None, help="自定义封顶月工资（覆盖 profile）")
    parser.add_argument("--overtime-weekday-hours", type=float, default=0.0, help="工作日延时加班小时数（月）")
    parser.add_argument("--overtime-restday-hours", type=float, default=0.0, help="休息日加班小时数（月）")
    parser.add_argument("--overtime-holiday-hours", type=float, default=0.0, help="法定节假日加班小时数（月）")
    parser.add_argument("--annual-leave-days", type=float, default=0.0, help="应休未休年假天数")
    args = parser.parse_args()

    profile = load_profile(Path(args.profile))
    avg_info = profile.get("avg_monthly_wage", {})
    region_name = profile.get("region", {}).get("name", "未知地区")
    verified_at = profile.get("region", {}).get("verified_at", "未标注")

    cap = args.cap_salary if args.cap_salary is not None else avg_info.get("triple_cap")
    if not cap:
        print("错误：profile 缺少 avg_monthly_wage.triple_cap，且未提供 --cap-salary。", file=sys.stderr)
        raise SystemExit(1)

    hire = parse_date(args.hire)
    leave = parse_date(args.leave)
    if leave <= hire:
        print("错误：离职日期必须晚于入职日期")
        return

    r = calc_compensation(hire, leave, args.salary, cap)

    print("=" * 48)
    print("劳动补偿估算结果（不构成法律意见，仅供参考）")
    print("=" * 48)
    print(f"入职日期        : {args.hire}")
    print(f"离职日期        : {args.leave}")
    print(f"月工资（元）    : {args.salary}")
    print(f"地区            : {region_name}（数据核实 {verified_at}）")
    print(f"社平工资（元/月）: {avg_info.get('on_job_2025', '—')}")
    print(f"封顶月薪（元）  : {cap}")
    print("-" * 48)
    print(f"工作月数        : {r['work_months']} 个月")
    print(f"折算年限系数 N  : {r['work_years_coef']}")
    print(f"封顶后年限      : {r['capped_years']}")
    print(f"计薪基数（元/月）: {r['effective_salary']}")
    if r["salary_capped"]:
        print("  （月工资超过上年度职工月均工资 3 倍，已按封顶值计算）")
    print("-" * 48)
    print(f"经济补偿 N      : {r['N']} 元")
    print(f"违法解除赔偿 2N : {r['2N']} 元")
    print(f"合法解除 N+1    : {r['N+1']} 元")
    print(f"二倍工资差额    : {r['double_wage']} 元（{r['double_wage_months']} 个月）")

    has_overtime = any((args.overtime_weekday_hours, args.overtime_restday_hours,
                        args.overtime_holiday_hours))
    if has_overtime:
        ot = calc_overtime(args.salary, profile, args.overtime_weekday_hours,
                           args.overtime_restday_hours, args.overtime_holiday_hours)
        print("-" * 48)
        print(f"日工资（÷21.75）: {ot['daily']:.2f} 元｜小时工资 {ot['hourly']:.2f} 元")
        for label, v in ot["parts"].items():
            print(f"加班费·{label:<6}: {v:.2f} 元")
        print(f"加班费合计      : {ot['total']:.2f} 元")
    if args.annual_leave_days > 0:
        al = calc_annual_leave(args.salary, args.annual_leave_days)
        print("-" * 48)
        print(f"未休年假 {args.annual_leave_days:g} 天   : 额外主张 {al['extra_200']:.2f} 元"
              f"（200% 差额；300% 口径合计 {al['total_300']:.2f} 元）")

    print("=" * 48)
    print("提示：2N 与 +1 不能并存；加班倍数与封顶标准须核实现行规定。")


if __name__ == "__main__":
    main()
