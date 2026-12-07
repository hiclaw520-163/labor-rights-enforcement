#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
地方数据源校验器
校验 data/regional-profile.json 及全 Skill 的一致性：
  1. JSON 可解析、必填字段齐全；
  2. 所有 references/ 与 assets/ 中的 {{字段路径}} 占位符均可解析；
  3. region.verified_at 是否过期（超过 check_months 个月给出提醒）。

用法示例：
    python3 scripts/check_profile.py
    python3 scripts/check_profile.py --check-months 3

退出码：0 = 全部通过；1 = 存在错误。
说明：本脚本仅供数据自检，不构成法律意见。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILE_PATH = ROOT / "data" / "regional-profile.json"

REQUIRED_FIELDS = [
    "region.name",
    "region.province",
    "region.verified_at",
    "minimum_wage.monthly",
    "minimum_wage.hourly_part_time",
    "minimum_wage.effective_from",
    "avg_monthly_wage.on_job_2025",
    "avg_monthly_wage.triple_cap",
    "overtime.weekday_rate",
    "overtime.restday_rate",
    "overtime.holiday_rate",
    "wage_payment_regulation.name",
    "double_wage.local_limitation",
    "lawyer_fee.risk_fee_prohibited",
    "lawyer_fee.employer_pays_cap",
    "legal_aid.hotline_legal",
    "court_fees.arbitration_fee",
    "court_fees.litigation_fee_per_case",
]

# 说明文档中的示例占位符，不参与解析校验
EXAMPLE_TOKENS = {"...", "字段路径"}


def load_profile(path: Path) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[错误] 找不到数据源文件：{path}", file=sys.stderr)
        raise SystemExit(1)
    except json.JSONDecodeError as e:
        print(f"[错误] JSON 解析失败：{e}", file=sys.stderr)
        raise SystemExit(1)


def resolve(profile: dict, dotted: str):
    cur = profile
    for part in dotted.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return None
    return cur


def collect_md_files() -> list[Path]:
    files = [ROOT / "SKILL.md", ROOT / "README.md", ROOT / "data" / "regional-profile.md"]
    files += sorted((ROOT / "references").rglob("*.md"))
    files += sorted((ROOT / "assets").rglob("*.md"))
    return [f for f in files if f.exists()]


def main() -> int:
    parser = argparse.ArgumentParser(description="地方数据源一致性校验")
    parser.add_argument("--profile", default=str(PROFILE_PATH), help="数据源 JSON 路径")
    parser.add_argument("--check-months", type=int, default=6, help="核实日期过期阈值（月），默认 6")
    args = parser.parse_args()

    profile_path = Path(args.profile)
    profile = load_profile(profile_path)
    errors: list[str] = []
    warns: list[str] = []

    # 1) 必填字段
    missing_required = [f for f in REQUIRED_FIELDS if resolve(profile, f) is None]
    if missing_required:
        errors.append(f"缺少必填字段：{missing_required}")
    else:
        print(f"[通过] 必填字段齐全（{len(REQUIRED_FIELDS)} 项）")

    # 2) 占位符可解析
    placeholder_total = 0
    missing_tokens: list[tuple[str, str]] = []
    for f in collect_md_files():
        for m in re.finditer(r"\{\{([^}]+)\}\}", f.read_text(encoding="utf-8")):
            token = m.group(1).strip()
            if token in EXAMPLE_TOKENS:
                continue
            placeholder_total += 1
            if resolve(profile, token) is None:
                missing_tokens.append((token, str(f.relative_to(ROOT))))
    if missing_tokens:
        errors.append(f"占位符无法解析：{missing_tokens}")
    else:
        print(f"[通过] 占位符全部可解析（{placeholder_total} 处）")

    # 3) 核实日期新鲜度
    verified_at = str(resolve(profile, "region.verified_at") or "")
    m = re.match(r"(\d{4})-(\d{2})", verified_at)
    if m:
        v_date = datetime(int(m.group(1)), int(m.group(2)), 1, tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        months_old = (now.year - v_date.year) * 12 + (now.month - v_date.month)
        if months_old > args.check_months:
            warns.append(
                f"数据核实于 {verified_at}（约 {months_old} 个月前），"
                f"超过 {args.check_months} 个月阈值：地方数字（最低工资/社平工资等）须重新核对官方公布"
            )
        else:
            print(f"[通过] 数据核实于 {verified_at}（{months_old} 个月前，未超过阈值）")
    else:
        warns.append(f"region.verified_at 格式应为 YYYY-MM，当前为：{verified_at!r}")

    # 结果输出
    print("-" * 48)
    for w in warns:
        print(f"[提醒] {w}")
    for e in errors:
        print(f"[错误] {e}")
    if errors:
        print("结果：未通过")
        return 1
    print("结果：全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
