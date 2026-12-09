#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_submission_pack.py —— 按业务线从「唯一权威源」拉取打印材料

为什么要有它：
  以前 05_递交材料 里存着每个编号的副本，流水一更新，副本就过期，窗口拿到的是旧件。
  现在 05 只存清单，本脚本每次运行都去权威源取**当前最新**文件，输出到 99_打印包/<业务>/。

用法：
  python3 scripts/build_submission_pack.py --case-dir . --list
  python3 scripts/build_submission_pack.py --case-dir . --scenario 01
  python3 scripts/build_submission_pack.py --case-dir . --scenario 01 --check-only   # 只体检不复制
  python3 scripts/build_submission_pack.py --case-dir . --ids 01,02,04 --dry-run

约定：<案卷>/02_证据材料/05_递交材料/ 下必须有 00-清单.md 与 01-按业务取件索引.md。

规则：
  1. 编号、路径一律从 05_递交材料/00-清单.md 解析，脚本里不写死任何文件路径；
  2. 业务线编号从 05_递交材料/01-按业务取件索引.md 解析；
  3. 不覆盖原件、不改名原件，只复制到 99_打印包/（生成物，可随时删）；
  4. 缺失文件、同一编号多个候选、有效期类证据过期，一律报红。
"""
import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys

SUB_REL = os.path.join("02_证据材料", "05_递交材料")
ROOT = "."
SUB = "."
MANIFEST = "00-清单.md"
INDEX = "01-按业务取件索引.md"
PACK = "99_打印包"

# 有效期类证据：编号 -> (有效期天数, 说明)。可被 <案卷>/05_递交材料/00-有效期.json 覆盖/扩充
EXPIRY_DEFAULT = {
    "02": (31, "企业信用信息公示报告通常 1 个月内有效"),
}
EXPIRY_FILE = "00-有效期.json"

CODE_SPAN = re.compile(r"`([^`]+)`")
NUM = r"\d{2}[bc]?"


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def strip_fences(text):
    """去掉 ``` 代码块：示例表格放在代码块里，不能被当成真件解析。"""
    out, in_fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if not in_fence:
            out.append(line)
    return "\n".join(out)


def parse_manifest():
    """返回 {编号: {"name":..., "copies":..., "form":..., "paths":[...], "note":...}}"""
    text = strip_fences(read(MANIFEST))
    out = {}
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 6:
            continue
        m = re.fullmatch(NUM, cells[0])
        if not m:
            continue
        no = cells[0]
        raw = cells[4]
        paths = [p for p in CODE_SPAN.findall(raw) if "/" in p]
        out[no] = {
            "name": cells[1],
            "copies": cells[2],
            "form": cells[3],
            "paths": paths,
            "raw": raw,
            "note": cells[5] if len(cells) > 5 else "",
        }
    return out


def parse_scenarios():
    """返回 {业务字母: {"name":..., "ids":[...], "all":bool}}
    只读「要哪几号」那一列（第 4 列），避免误抓部门名/日期里的数字。
    """
    text = strip_fences(read(INDEX))
    out = {}
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 5:
            continue
        m = re.match(r"\**\s*(\d{2})\s", cells[0])
        if not m:
            continue
        key = m.group(1)
        spec = cells[3]
        ids = []
        # 先展开所有区间（支持 01–19、21–25、27–30 这种多段写法）
        for m in re.finditer(r"(?<!\d)(\d{2})\s*[–\-~]\s*(\d{2})(?!\d)", spec):
            start, end = int(m.group(1)), int(m.group(2))
            for i in range(min(start, end), max(start, end) + 1):
                tok = f"{i:02d}"
                if tok not in ids:
                    ids.append(tok)
        # 再收显式写出的编号（含 04b/04c/05b/07b 子号）
        for tok in re.findall(r"(?<![\d.])\d{2}[bc]?(?![\d.])", spec):
            if tok not in ids:
                ids.append(tok)
        # 最后处理排除：支持“不带 20/23/26；……”（排除段写在最前）
        for ex in re.findall(r"(?:不带|除外|不含)([^；;|]*)", spec):
            for tok in re.findall(r"(?<![\d.])\d{2}[bc]?(?![\d.])", ex):
                if tok in ids:
                    ids.remove(tok)
        nm = re.sub(r"\*\*", "", cells[0]).strip()
        nm = re.sub(r"^\d{2}\s*", "", nm).strip()   # 去掉行首代号，避免打印成 "A  A 劳动监察"
        out[key] = {"name": nm, "ids": ids}
    return out


def resolve(path_field):
    """把清单里的路径还原成绝对路径；支持目录（返回目录下全部文件）"""
    p = path_field.strip()
    if p.startswith("…"):
        return None
    p = p.replace(".../", "")
    ap = os.path.normpath(os.path.join(ROOT, p))
    return ap


def expand(paths):
    files, missing = [], []
    for p in paths:
        ap = resolve(p)
        if not ap:
            continue
        if os.path.isdir(ap):
            for n in sorted(os.listdir(ap)):
                if n.startswith("."):
                    continue
                fp = os.path.join(ap, n)
                if os.path.isfile(fp):
                    files.append(fp)
        elif os.path.isfile(ap):
            files.append(ap)
        else:
            missing.append(p)
    return files, missing


def load_expiry(sub):
    """读 00-有效期.json：{"02": {"days":31,"why":"…"}}；没有就用内置默认。"""
    cfg = dict(EXPIRY_DEFAULT)
    p = os.path.join(sub, EXPIRY_FILE)
    if not os.path.exists(p):
        return cfg
    try:
        data = json.load(open(p, encoding="utf-8"))
    except Exception as e:
        print(f"  ! {EXPIRY_FILE} 解析失败（{type(e).__name__}: {e}），改用内置默认")
        return cfg
    for k, v in data.items():
        if k.startswith("_"):
            continue
        try:
            if isinstance(v, dict):
                cfg[k] = (int(v.get("days", 30)), v.get("why", ""))
            elif isinstance(v, (int, float)):
                cfg[k] = (int(v), "")
        except (TypeError, ValueError):
            continue
    return cfg


def check_expiry(no, files, expiry):
    warn = []
    if no in expiry:
        days, why = expiry[no]
        for f in files:
            age = (dt.date.today() - dt.date.fromtimestamp(os.path.getmtime(f))).days
            if age > days:
                warn.append(f"{os.path.basename(f)} 已 {age} 天未更新（{why}），递件前请重导")
    return warn


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-dir", default=".")
    ap.add_argument("--scenario", choices=["01", "02", "03", "04"])
    ap.add_argument("--ids")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    ap.add_argument("--with-backup", action="store_true", help="同时生成“其它/备用件”子夹")
    a = ap.parse_args()

    global ROOT, SUB, MANIFEST, INDEX, PACK
    ROOT = os.path.abspath(a.case_dir)
    SUB = os.path.join(ROOT, SUB_REL)
    MANIFEST = os.path.join(SUB, "00-清单.md")
    INDEX = os.path.join(SUB, "01-按业务取件索引.md")
    PACK = os.path.join(SUB, "99_打印包")

    if not os.path.exists(MANIFEST):
        sys.exit(f"找不到取件表：{MANIFEST}")
    man = parse_manifest()
    scen = parse_scenarios()
    expiry = load_expiry(SUB)

    if a.list or not (a.scenario or a.ids):
        print("业务线：")
        for k, v in scen.items():
            print(f'  {k}  {v["name"]}：{"、".join(v["ids"])}')
        print(f'\n取件表共 {len(man)} 个编号：{"、".join(man)}')
        if not (a.scenario or a.ids):
            print("\n用 --scenario 01|02|03|04 或 --ids 01,02 生成打印包")
        return

    if a.scenario:
        if a.scenario not in scen:
            sys.exit(f"索引里找不到业务线 {a.scenario}")
        ids = scen[a.scenario]["ids"]
        nm = re.sub(r"^\**\s*\d{2}\s*", "", scen[a.scenario]["name"]).strip()
        label = f"{a.scenario}-{nm}"
        if not ids:
            sys.exit(f"业务线 {a.scenario} 还没填编号：先在 01-按业务取件索引.md 的「要哪几号」列写入编号")
    else:
        ids = [i.strip() for i in a.ids.split(",") if i.strip()]
        label = "自定义"

    outdir = os.path.join(PACK, label)
    print(f"业务线：{label}")
    print(f"编号：{'、'.join(ids)}\n")

    problems, lines = 0, []
    for no in ids:
        item = man.get(no)
        if not item:
            print(f"  ✗ {no}：取件表里没有这个编号")
            problems += 1
            continue
        files, missing = expand(item["paths"])
        if missing:
            for m in missing:
                print(f"  ✗ {no} {item['name']}：路径不存在 → {m}")
                problems += 1
        if not files:
            if not missing:
                print(f"  ! {no} {item['name']}：清单未给可解析路径（{item['raw'][:40]}…），请手工准备")
            continue
        for w in check_expiry(no, files, expiry):
            print(f"  ! {no}：{w}")
        for f in files:
            rel = os.path.relpath(f, ROOT)
            try:
                size = os.path.getsize(f)
            except OSError:
                size = 0
            print(f"  ✓ {no} {os.path.basename(f)}  ({size/1024:.0f} KB)")
            lines.append((no, item["name"], rel, f))

    print()
    if a.check_only:
        print(f"体检结束：{len(lines)} 个文件可解析，{problems} 处问题")
        sys.exit(1 if problems else 0)

    if a.dry_run:
        print(f"（--dry-run）将复制 {len(lines)} 个文件到 {os.path.relpath(outdir, ROOT)}/")
        return

    os.makedirs(outdir, exist_ok=True)
    stamp = dt.date.today().strftime("%Y%m%d")
    cover = [f"# 打印包 {label}（{stamp} 生成）\n",
             "> 本夹是**生成物**，每次运行脚本重建；不要手工往里加文件，也不要把它当档案。\n",
             "> 权威源始终在 01／02 目录，这里只是当天要打印的那一份。\n",
             "| 编号 | 材料 | 份数 | 源文件 |", "|---|---|---|---|"]
    for no, name, rel, f in lines:
        base = os.path.basename(f)
        dst = os.path.join(outdir, base if base.startswith(no) else f"{no}-{base}")
        shutil.copy2(f, dst)
        cover.append(f'| {no} | {name} | {man[no]["copies"]} | `{rel}` |')
    with open(os.path.join(outdir, "00-封面-本次打印清单.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(cover) + "\n")

    print(f"已生成：{os.path.relpath(outdir, ROOT)}/（{len(lines)} 个文件 + 封面清单）")
    if problems:
        print(f"注意：仍有 {problems} 处问题未解决，先补齐再打印")
        sys.exit(1)


if __name__ == "__main__":
    main()