#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""import_legacy.py — 把旧维权资料库按映射导入标准案卷（通用版）。

为什么需要它：旧库通常是一堆按年份/主题堆的文件夹（01_合同、02_工资…），
标准案卷是 01–06 固定结构。手工搬会丢路径引用，搬完点不开。

设计原则
1. 只复制，不动旧库；旧库原样冻结，可回滚。
2. 保留文件名与子目录名（文件名本身是引用锚点）。
3. 文本里的旧路径前缀按映射重写，长前缀优先，避免 `01_合同/` 被 `01/` 抢先。
4. 目标已存在则跳过，绝不覆盖。
5. 每次生成 `.migration/import-report.json`，可审计。

用法
    # 第一步：扫描旧库顶层，生成映射草稿（人工改空值/改错值）
    python3 scripts/import_legacy.py --src ../旧库 --init-mapping mapping.json
    # 第二步：看会做什么
    python3 scripts/import_legacy.py --src ../旧库 --dest . --mapping mapping.json --dry-run
    # 第三步：执行
    python3 scripts/import_legacy.py --src ../旧库 --dest . --mapping mapping.json --apply

mapping.json 结构
{
  "dirs":  {"01_合同与关系": "02_证据材料/01_合同与关系"},
  "files": {"AGENTS.md": "07_过程与策略/AGENTS-旧版.md"},
  "skip":  ["node_modules", ".git", "__pycache__"]
}
`dirs` 的值留空表示"不导入该目录"。
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

TEXT_SUFFIX = {".md", ".txt", ".html", ".csv", ".json"}
SKIP_DEFAULT = {".git", ".DS_Store", "__pycache__", "node_modules", ".venv"}

# 生成映射草稿时的粗建议（只做提示，最终以人工填写为准）
HINTS = [
    (("合同", "劳动", "工资", "薪", "考勤", "到岗", "社保", "个税", "流水", "证据", "记录", "确认"),
     "02_证据材料/"),
    (("方案", "计划", "策略", "复盘", "笔记", "口径", "选项"), "07_过程与策略/"),
    (("文书", "陈述", "申请", "投诉", "答辩", "起诉"), "04_文书草稿/"),
    (("时间线", "进度", "行动"), "06_行动时间线/"),
    (("模板", "话术"), "07_过程与策略/可分享模板/"),
    (("费用", "发票", "律师费"), "05_费用台账/"),
    (("金额", "计算", "赔偿", "时效"), "03_金额计算/"),
    (("身份", "主体", "当事人"), "01_当事人信息/"),
]


def suggest(name: str) -> str:
    for keys, prefix in HINTS:
        if any(k in name for k in keys):
            return prefix + name
    return ""


def iter_files(src: Path, skip: set[str]):
    for p in sorted(src.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(src)
        if any(part in skip for part in rel.parts):
            continue
        if p.suffix == ".pyc":
            continue
        yield p, rel


def rewrite_text(text: str, dir_map: dict[str, str], short: bool) -> tuple[str, int]:
    n = 0
    pairs = [(f"{k}/", f"{v}/") for k, v in dir_map.items() if v]
    for a, b in sorted(pairs, key=lambda x: -len(x[0])):
        c = text.count(a)
        if c:
            text = text.replace(a, b)
            n += c
    if short:
        # 只改反引号里的 `02/xxx`，避免误伤「12/05」这类日期
        by_num = {k[:2]: v for k, v in dir_map.items() if v and re.match(r"^\d{2}", k)}

        def sub(m: re.Match) -> str:
            nonlocal n
            key = m.group(1)
            if key in by_num:
                n += 1
                return "`" + by_num[key] + "/"
            return m.group(0)

        text = re.sub(r"`(\d{2})/(?=[\w\u4e00-\u9fa5])", sub, text)
    return text, n


def build_mapping(src: Path, out: Path) -> None:
    dirs = {}
    for p in sorted(src.iterdir()):
        if p.is_dir() and p.name not in SKIP_DEFAULT:
            dirs[p.name] = suggest(p.name)
    files = {}
    for p in sorted(src.iterdir()):
        if p.is_file() and p.name not in SKIP_DEFAULT and p.suffix.lower() in TEXT_SUFFIX:
            files[p.name] = ""
    data = {"dirs": dirs, "files": files, "skip": sorted(SKIP_DEFAULT)}
    out.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"映射草稿已写入：{out}")
    print("请逐项确认 dirs/files 的目标路径；留空＝不导入。改完再跑 --dry-run。")


def load_mapping(path: Path) -> tuple[dict, dict, set]:
    data = json.loads(path.read_text(encoding="utf-8"))
    dirs = {k: v for k, v in data.get("dirs", {}).items() if v}
    files = {k: v for k, v in data.get("files", {}).items() if v}
    skip = set(data.get("skip", [])) | SKIP_DEFAULT
    return dirs, files, skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="旧库根目录（只读）")
    ap.add_argument("--dest", default=".", help="新案卷根目录（默认当前目录）")
    ap.add_argument("--mapping", help="映射 JSON；不给则只做统计")
    ap.add_argument("--init-mapping", help="扫描旧库顶层，生成映射草稿到该文件")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--short-refs", action="store_true",
                    help="同时改写反引号里的短写 `02/xxx`（旧库常见）")
    a = ap.parse_args()

    src = Path(a.src).resolve()
    dest = Path(a.dest).resolve()
    if not src.is_dir():
        raise SystemExit(f"旧库不存在：{src}")
    if a.init_mapping:
        build_mapping(src, Path(a.init_mapping))
        return
    if not (a.dry_run or a.apply):
        ap.error("必须指定 --dry-run 或 --apply（或先 --init-mapping）")

    dirs, files, skip = ({}, {}, SKIP_DEFAULT) if not a.mapping else load_mapping(Path(a.mapping))

    plan, skipped = [], []
    for p, rel in iter_files(src, skip):
        top = rel.parts[0]
        if len(rel.parts) == 1:
            dst = dest / files[top] if top in files else None
        else:
            dst = dest / dirs[top] / Path(*rel.parts[1:]) if top in dirs else None
        if dst is None:
            skipped.append(str(rel))
        else:
            plan.append((p, dst))

    total = sum(p.stat().st_size for p, _ in plan)
    print(f"旧库文件：{len(plan) + len(skipped)}｜计划导入：{len(plan)}（{total / 1048576:.1f} MB）｜不导入：{len(skipped)}")
    if not a.mapping:
        print("未给 --mapping：只统计，不搬。先 --init-mapping 生成草稿。")
        return
    for s in skipped[:10]:
        print(f"   跳过 {s}")

    if a.dry_run:
        print("\n[dry-run] 未写盘。加 --apply 执行。")
        return

    copied, rewritten = 0, []
    for p, dst in plan:
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.exists():
            print(f"跳过（已存在，不覆盖）：{dst.relative_to(dest)}")
            continue
        shutil.copy2(p, dst)
        copied += 1
        if dst.suffix.lower() in TEXT_SUFFIX:
            try:
                text = dst.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                continue
            new, n = rewrite_text(text, dirs, a.short_refs)
            if n:
                dst.write_text(new, encoding="utf-8")
                rewritten.append({"file": str(dst.relative_to(dest)), "replacements": n})

    log = dest / ".migration"
    log.mkdir(exist_ok=True)
    (log / "import-report.json").write_text(json.dumps({
        "source": str(src), "copied": copied, "skipped_sources": skipped,
        "dir_map": dirs, "file_map": files, "rewritten": rewritten,
        "total_rewrites": sum(r["replacements"] for r in rewritten),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n完成：复制 {copied} 个；改写 {len(rewritten)} 个文本、"
          f"{sum(r['replacements'] for r in rewritten)} 处引用。")
    print(f"报告：{log / 'import-report.json'}")


if __name__ == "__main__":
    main()
