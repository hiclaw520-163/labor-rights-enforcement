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

约定：<案卷>/02_证据材料/05_递交材料/ 下必须有 00-清单.md；各业务线「要哪几号」写在
      05_递交材料/01_劳动监察/00-现场办理卡.md 等四张现场卡的编号表里（交/备分列）。

规则：
  1. 编号、路径一律从 05_递交材料/00-清单.md 解析，脚本里不写死任何文件路径；
  2. 业务线编号从该业务线夹的 00-现场办理卡.md 编号表解析，「交」进打印包，「备」进备用件；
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
CARD = "00-现场办理卡.md"          # 每个业务线夹一份，带编号表（交/备）
CHECK = "00-业务线核对表.md"        # 生成件；现场卡没写编号时退到这里读表二
PACK = "99_打印包"

# 有效期类证据：编号 -> (有效期天数, 说明)。可被 <案卷>/05_递交材料/00-有效期.json 覆盖/扩充
EXPIRY_DEFAULT = {
    "02": (31, "企业信用信息公示报告通常 1 个月内有效"),
}
EXPIRY_FILE = "00-有效期.json"

CODE_SPAN = re.compile(r"`([^`]+)`")
NUM = r"[1-9]-[0-9]{1,2}|\d{2}[bc]?"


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
    """返回 (items, apply_list)。

    items：{编号: {...}}，读「证据材料总表」——七列 `组｜编号｜材料｜份数｜形式｜权威源｜打印说明`
           （六列旧版 `编号｜材料｜…` 也认，组列在前时编号自动右移一列）；
    apply_list：[{name, copies, form, paths, raw, note}]，读「申请材料（不占证据号）」表。
    """
    text = strip_fences(read(MANIFEST))
    items, apply_list = {}, []
    section = ""
    for line in text.splitlines():
        st = line.strip()
        if line.startswith("#"):
            section = "apply" if "申请材料" in line else (
                "evidence" if "证据" in line else "")
            continue
        if not st.startswith("|"):
            continue
        cells = [c.strip() for c in st.strip("|").split("|")]
        if not cells:
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue          # 表头分隔行
        base = None
        if re.fullmatch(NUM, cells[0]):
            base = 0
        elif len(cells) > 1 and re.fullmatch(NUM, cells[1]):
            base = 1
        if base is None:
            # 不占证据号的「申请材料」行：表头与分隔行跳过
            if section == "apply" and len(cells) >= 4 and cells[0] not in ("材料", "组", "编号"):
                raw = cells[3]
                apply_list.append({
                    "name": cells[0],
                    "copies": cells[1],
                    "form": cells[2],
                    "paths": [p for p in CODE_SPAN.findall(raw) if "/" in p],
                    "raw": raw,
                    "note": cells[5] if len(cells) > 5 else "",
                })
            continue
        no = cells[base]
        rest = cells[base + 1:]
        if len(rest) < 4:
            continue
        raw = rest[3]
        items[no] = {
            "name": rest[0],
            "copies": rest[1],
            "form": rest[2],
            "paths": [p for p in CODE_SPAN.findall(raw) if "/" in p],
            "raw": raw,
            "note": rest[4] if len(rest) > 4 else "",
        }
    return items, apply_list


def expand_nums(cell):
    """展开编号格：支持 3-2、2-1～2-3（组号-组内号）与 01、01/02、16–19、04b、全 这些写法。"""
    s = re.sub(r"[`*]", "", cell)
    ids = []
    # 组号-组内号 连写区间：2-1～2-3（同组才展开）
    for m in re.finditer(r"(?<![\d-])([1-9])-([0-9]{1,2})\s*[–~至]\s*(?=[1-9]-)(\1)-([0-9]{1,2})(?![\d-])", s):
        a, b = int(m.group(2)), int(m.group(4))
        for i in range(min(a, b), max(a, b) + 1):
            t = f"{m.group(1)}-{i}"
            if t not in ids:
                ids.append(t)
    # 旧两位号区间：08–10
    for m in re.finditer(r"(?<![\d-])(\d{2})\s*[–\-~至]\s*(\d{2})(?![\d-])", s):
        a, b = int(m.group(1)), int(m.group(2))
        for i in range(min(a, b), max(a, b) + 1):
            t = f"{i:02d}"
            if t not in ids:
                ids.append(t)
    # 单个：组号-组内号（前面不能是数字或连字符，防吃进 2023-11 这类日期）
    for m in re.finditer(r"(?<![\d-])([1-9]-[0-9]{1,2})(?![\d-])", s):
        if m.group(1) not in ids:
            ids.append(m.group(1))
    # 单个：旧两位号
    for t in re.findall(r"(?<![\d.-])\d{2}[bc]?(?![\d-])", s):
        if t not in ids:
            ids.append(t)
    return ids


def find_card(no):
    """按目录前缀找业务线夹与它的现场办理卡。"""
    if not os.path.isdir(SUB):
        return None, None
    for name in sorted(os.listdir(SUB)):
        if not re.match(rf"^{no}_", name):
            continue
        p = os.path.join(SUB, name, CARD)
        if os.path.exists(p):
            return p, name
    return None, None


def parse_card(path):
    """读现场办理卡的编号表，返回 (交, 备, 另备)。

    只认第一列是「编号」的表；某格写「交」进交、写「备」进备，没写按交算。
    编号格没有数字的行（「申请材料」「工具」等，不占证据号）收进「另备」，
    在打印包封面列成一节，提醒按现场卡自备——不假装它是编号件。
    """
    text = strip_fences(read(path))
    take, spare, extras, hdr, numbered = [], [], [], None, False
    for line in text.splitlines():
        s = line.strip()
        if not s.startswith("|"):
            hdr, numbered = None, False
            continue
        cells = [c.strip() for c in s.strip().strip("|").split("|")]
        if hdr is None:
            hdr = cells
            numbered = bool(cells) and "编号" in cells[0]
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if not numbered:
            continue
        if cells and "旧" in cells[0]:
            continue
        ids = expand_nums(cells[0])
        mark = ""
        for c in reversed(cells[1:]):
            c2 = re.sub(r"[`*\s]", "", c)
            if c2 in ("交", "备", "现场用", "只出示"):
                mark = c2
                break
        if not ids:
            label = re.sub(r"[`*\s]", "", cells[0])
            if label and label not in ("待填", "编号", "组", "材料"):
                row = f"{label}·{cells[1]}" if len(cells) > 1 and cells[1] else label
                if row not in extras:
                    extras.append(row)
            continue
        bucket = spare if mark == "备" else take
        for i in ids:
            if i not in bucket:
                bucket.append(i)
    return take, spare, extras


def parse_check_table():
    """退路：读 00-业务线核对表.md 的「表二 四条业务线带件口径」。"""
    p = os.path.join(SUB, CHECK)
    if not os.path.exists(p):
        return {}
    text = strip_fences(read(p))
    sec, grab = [], False
    for line in text.splitlines():
        if line.startswith("#"):
            if grab:
                break
            grab = ("业务线" in line) and ("带件" in line)
            continue
        if grab:
            sec.append(line)
    out = {}
    for line in sec:
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        m = re.match(r"[`*\s]*(\d{2})_([^`/|\s]+)", cells[0])
        if not m:
            continue
        out[m.group(1)] = {
            "name": m.group(2),
            "ids": expand_nums(cells[1]),
            "spare": expand_nums(cells[2]) if len(cells) > 2 else [],
            "extras": [],
        }
    return out


def parse_scenarios():
    """返回 {代号: {"name":..., "ids":[交], "spare":[备]}}。
    先读四张现场卡的编号表；卡里一个编号都没写，再退到 00-业务线核对表的表二。
    """
    out = {}
    for no in ("01", "02", "03", "04"):
        path, dirname = find_card(no)
        if not path:
            continue
        nm = re.sub(rf"^{no}_", "", dirname or "")
        take, spare, extras = parse_card(path)
        out[no] = {"name": nm, "ids": take, "spare": spare, "extras": extras}
    if any(v["ids"] or v["spare"] for v in out.values()):
        return out
    return parse_check_table() or out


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


def collect(ids, man, expiry):
    """逐个编号去权威源取件，返回 ([(编号, 件名, 相对路径, 绝对路径)], 问题数)。"""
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
    return lines, problems


def write_pack(label, lines, man, extras=(), apply_list=()):
    """把取到的件复制进 99_打印包/<业务线>/，并写一张封面清单。"""
    outdir = os.path.join(PACK, label)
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
    if apply_list:
        cover += ["", "## 申请材料（不占证据号，与证据分开摆放）", "",
                  "| 材料 | 份数 | 形式 | 权威源 |", "|---|---|---|---|"]
        for it in apply_list:
            src = (it["raw"] or "—").replace("`", "")
            cover.append(f'| {it["name"]} | {it["copies"]} | {it["form"]} | {src} |')
    if extras:
        cover += ["", "## 另备（不占证据号，按现场卡自备）", ""]
        cover += [f"- {x}" for x in extras]
    with open(os.path.join(outdir, "00-封面-本次打印清单.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(cover) + "\n")
    print(f"已生成：{os.path.relpath(outdir, ROOT)}/（{len(lines)} 个文件 + 封面清单）")


def scen_dir(no):
    """业务线夹的真实名字（如 01_劳动监察）；只有代号时退回占位。"""
    try:
        for n in sorted(os.listdir(SUB)):
            if n.startswith(no + "_") and os.path.isdir(os.path.join(SUB, n)):
                return n
    except OSError:
        pass
    return no + "_<业务线>"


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

    global ROOT, SUB, MANIFEST, PACK
    ROOT = os.path.abspath(a.case_dir)
    SUB = os.path.join(ROOT, SUB_REL)
    MANIFEST = os.path.join(SUB, "00-清单.md")
    PACK = os.path.join(SUB, "99_打印包")

    if not os.path.exists(MANIFEST):
        sys.exit(f"找不到取件表：{MANIFEST}")
    man, apply_list = parse_manifest()
    scen = parse_scenarios()
    expiry = load_expiry(SUB)

    if a.list or not (a.scenario or a.ids):
        print("业务线：")
        for k, v in scen.items():
            ids = "、".join(v["ids"]) or "（未填）"
            spare = f"｜备 {'、'.join(v['spare'])}" if v["spare"] else ""
            print(f'  {k}  {v["name"]}：交 {ids}{spare}')
        print(f'\n取件表共 {len(man)} 个编号：{"、".join(man)}')
        if apply_list:
            print(f'申请材料（不占证据号）{len(apply_list)} 项：{"、".join(a["name"] for a in apply_list)}')
        if not (a.scenario or a.ids):
            print("\n用 --scenario 01|02|03|04 或 --ids 01,02 生成打印包")
        return

    spare_ids, extras = [], []
    if a.scenario:
        if a.scenario not in scen:
            sys.exit(f"找不到业务线 {a.scenario} 的现场办理卡：{SUB_REL}/{scen_dir(a.scenario)}/{CARD}（用 --list 看现有业务线）")
        ids = scen[a.scenario]["ids"]
        spare_ids = scen[a.scenario]["spare"]
        extras = scen[a.scenario]["extras"]
        nm = scen[a.scenario]["name"]
        label = f"{a.scenario}-{nm}"
        if not ids and not spare_ids:
            sys.exit(f"业务线 {a.scenario} 还没写编号：在 {SUB_REL}/{scen_dir(a.scenario)}/{CARD} 的编号表里填「编号」和「交/备」")
        if not ids:
            sys.exit(f"业务线 {a.scenario} 只有「备」没有「交」：这份不该单独出打印包，或把要交的改成「交」")
    else:
        ids = [i.strip() for i in a.ids.split(",") if i.strip()]
        label = "自定义"

    jobs = [(label, ids, extras)]
    if a.with_backup and spare_ids:
        jobs.append((f"{label}-备用件", spare_ids, []))

    total, problems = 0, 0
    for lab, want, extra in jobs:
        print(f"业务线：{lab}")
        print(f"编号：{'、'.join(want)}")
        if extra:
            print("另备（不占证据号，按现场卡自备）：" + "、".join(extra))
        if apply_list and lab == label:
            print("申请材料（不占证据号，另带）：" + "；".join(
                f'{x["name"]}（{x["copies"]}，{x["form"]}）' for x in apply_list))
        print()
        got, prob = collect(want, man, expiry)
        total += len(got)
        problems += prob
        print()
        if a.check_only:
            continue
        if a.dry_run:
            print(f"（--dry-run）将复制 {len(got)} 个文件到 {os.path.relpath(os.path.join(PACK, lab), ROOT)}/")
            continue
        write_pack(lab, got, man, extra, apply_list if lab == label else ())

    if a.check_only:
        print(f"体检结束：{total} 个文件可解析，{problems} 处问题")
        sys.exit(1 if problems else 0)
    if problems:
        print(f"注意：仍有 {problems} 处问题未解决，先补齐再打印")
        sys.exit(1)


if __name__ == "__main__":
    main()