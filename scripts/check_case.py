#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_case.py — 案卷体检：把"能不能直接递"变成可跑的检查。

用法：
    python3 scripts/check_case.py --case-dir .        # 体检当前目录
    python3 scripts/check_case.py --case-dir ./某案卷 --strict   # 有警告也返回非 0

检查 15 项：
  1. case.json 结构（申请人/被申请人/请求项/合计）
  2. 请求项求和是否等于 claims_total
  2b. 文书里的「以上…合计」是否等于 claims_total
  3. 证据编号是否连续（缺号、重号）
  4. 文书里引用的证据编号是否存在
  5. 待手填占位符统计（提交前必须清零或明确只留个人信息）
  6. 核心文档内部链接是否可解析
  7. 时效关键日期是否出现在时间线（读 case.json 的 deadlines）
  8. 命名与目录、律师包四件、00_待归类/ 是否积压
  9. 律师交接包内容（四件章节/版本头/金额与期限同步）
 10. 外发件脱敏扫描
 11. 单一数据源与金额复算（05 不存副本、03 四件齐、recalc 对账）
 12. 取件表权威源可达（00-清单.md 每一号的路径是否存在、是否一号挂两文件）
 13. 文件归位（02 是否混入方案/话术/测算/研判等过程件）
 14. 闭环导航件（README 状态仪表盘／任务规划.md／办理主线.md 是否在）
 15. 同夹第二份说明页（N8：README 之外还有一份导航/说明页即提示并入）

退出码：0 全通过（可有警告）；1 有 ❌；--strict 时警告也返回 1。
"""

import argparse
import json
import os
import re
import sys

OK, WARN, BAD = "✅", "⚠️", "❌"


class Report:
    def __init__(self):
        self.rows = []
        self.fails = 0
        self.warns = 0

    def add(self, level, item, detail=""):
        if level == BAD:
            self.fails += 1
        elif level == WARN:
            self.warns += 1
        self.rows.append((level, item, detail))

    def show(self):
        print("\n案卷体检报告")
        print("=" * 66)
        for lv, item, detail in self.rows:
            print(f"{lv} {item}")
            if detail:
                for line in str(detail).split("\n"):
                    print(f"    {line}")
        print("=" * 66)
        print(f"通过 {len(self.rows) - self.fails - self.warns}｜警告 {self.warns}｜失败 {self.fails}")
        return 1 if self.fails else 0


def find(case_dir, *names):
    for n in names:
        p = os.path.join(case_dir, n)
        if os.path.exists(p):
            return p
    return None


def check_case_json(case_dir, r):
    p = os.path.join(case_dir, "case.json")
    if not os.path.exists(p):
        r.add(BAD, "1. case.json 不存在", "先跑 scripts/init_case.py 建卷")
        return None
    try:
        d = json.load(open(p, encoding="utf-8"))
    except Exception as e:
        r.add(BAD, "1. case.json 解析失败", str(e))
        return None

    need = ["applicant", "respondent", "claims", "claims_total"]
    miss = [k for k in need if k not in d]
    if miss:
        r.add(BAD, "1. case.json 缺字段", "缺：" + "、".join(miss))
    else:
        r.add(OK, "1. case.json 结构完整", "申请人／被申请人／请求项／合计 均在")

    # 2. 求和
    try:
        s = round(sum(float(c["amount"]) for c in d["claims"]), 2)
        t = round(float(d["claims_total"]), 2)
        if abs(s - t) < 0.01:
            r.add(OK, "2. 请求项求和一致", f"{s:,.2f} = claims_total {t:,.2f}")
        else:
            r.add(BAD, "2. 请求项求和与合计不符", f"各项和 {s:,.2f} ≠ 合计 {t:,.2f}")
    except Exception as e:
        r.add(BAD, "2. 请求项金额无法求和", str(e))
        return d

    # 2b. 文书里的"以上…合计"必须等于 claims_total（防止手改一处）
    doc_dir = os.path.join(case_dir, "04_文书草稿")
    if os.path.isdir(doc_dir):
        grand = re.compile(r"以上[^\n。]{0,20}?合计[^\d]{0,12}([\d,]+(?:\.\d{1,2})?)")
        bad_total, seen = [], 0
        for base, _, fs in os.walk(doc_dir):
            for f in fs:
                if not f.endswith(".md"):
                    continue
                txt = open(os.path.join(base, f), encoding="utf-8").read()
                for m in grand.finditer(txt):
                    seen += 1
                    try:
                        amt = float(m.group(1).replace(",", ""))
                    except ValueError:
                        continue
                    if abs(amt - float(d.get("claims_total", 0))) >= 0.01:
                        bad_total.append(f"{f}：{m.group(1)}")
        if bad_total:
            r.add(BAD, "2b. 文书总结论金额与合计不符",
                  "\n".join(sorted(set(bad_total))) + f"\ncase.json claims_total＝{d.get('claims_total')}")
        elif seen:
            r.add(OK, "2b. 文书总结论金额一致", f"扫到 {seen} 处「以上…合计」")

    # 2c. 申请人姓名写法一致（防"海/涛"这类形近字串名）
    correct = str(d.get("applicant", {}).get("name", "")).strip()
    if correct:
        name_pat = re.compile(
            r"(?:投诉人|申请人|劳动者|姓名)\s*[：:]\s*([\u4e00-\u9fa5·]{2,6})"
        )
        roots = [os.path.join(case_dir, "04_文书草稿"), os.path.join(case_dir, "律师交接包")]
        bad_names, checked = [], 0
        for root in roots:
            if not os.path.isdir(root):
                continue
            for base, _, fs in os.walk(root):
                for f in fs:
                    if not f.endswith(".md"):
                        continue
                    txt = open(os.path.join(base, f), encoding="utf-8").read()
                    for m in name_pat.finditer(txt):
                        name = m.group(1)
                        # 占位符与"申请人（劳动者）"一类标题不算
                        if name in {"签名", "劳动者", "本人", "姓名"} or set(name) <= {"＿", "_", "×"}:
                            continue
                        checked += 1
                        if name != correct:
                            bad_names.append(f"{os.path.relpath(os.path.join(base, f), case_dir)}：{name}")
        if bad_names:
            r.add(BAD, "2c. 申请人姓名写法不一致",
                  "正确写法：" + correct + "\n" + "\n".join(sorted(set(bad_names))[:10]))
        elif checked:
            r.add(OK, "2c. 申请人姓名写法一致", f"扫了 {checked} 处署名/称谓，均为「{correct}」")
    return d


def load_evidence_ids(path):
    txt = open(path, encoding="utf-8").read()
    # 兼容三种清单首列：
    #   | 3-2 | …（分组编号，现行）
    #   | 01 | …（旧连续编号）
    #   | G | 3-2 | …（首列是组名，第二列才是编号）
    ids = re.findall(
        r"^\|\s*(?:[A-Za-z]{1,2}\s*\|\s*)?\*{0,2}"
        r"([1-9]-\d{1,2}|\d{1,2}[a-c]?)\*{0,2}\s*\|",
        txt, re.M)
    return txt, ids


def check_numbering(case_dir, r):
    p = find(case_dir, "02_证据材料/证据清单.md", "证据清单.md")
    if not p:
        r.add(WARN, "3. 未找到证据清单", "跳过编号连续性检查")
        return set()
    txt, ids = load_evidence_ids(p)
    if not ids:
        r.add(WARN, "3. 证据清单未识别到编号行", "检查表格是否为 | 编号 | 开头")
        return set()

    group_ids = [i for i in ids if re.fullmatch(r"[1-9]-\d{1,2}", i)]
    legacy_ids = [i for i in ids if re.fullmatch(r"\d{1,2}[a-c]?", i)]

    if group_ids and legacy_ids:
        r.add(BAD, "3. 证据编号混用两套",
              "同一份清单同时出现「组号-组内号」与旧连续号。现行只允许 1-1～n-m；旧号只能留在历史映射表。")
        return set(group_ids)

    if group_ids:
        dup = sorted({i for i in group_ids if group_ids.count(i) > 1})
        groups: dict[int, list[int]] = {}
        for i in group_ids:
            g, n = (int(x) for x in i.split("-"))
            groups.setdefault(g, []).append(n)

        missing_groups = [g for g in range(1, max(groups) + 1) if g not in groups]
        missing_items = []
        for g, nums in sorted(groups.items()):
            top = max(nums)
            missing = [n for n in range(1, top + 1) if n not in nums]
            if missing:
                missing_items.append(f"第{g}组缺：" + "、".join(f"{g}-{n}" for n in missing))

        if dup:
            r.add(BAD, "3. 证据编号重号", "重：" + "、".join(dup))
        if missing_groups:
            r.add(BAD, "3. 证据组号缺号", "缺组：" + "、".join(str(g) for g in missing_groups))
        if missing_items:
            r.add(BAD, "3. 证据组内缺号", "\n".join(missing_items))
        if not dup and not missing_groups and not missing_items:
            r.add(OK, "3. 证据编号分组连续",
                  f"共 {len(group_ids)} 件、{len(groups)} 组（1-1～{max(groups)}-{max(groups[max(groups)])}），无缺号无重号")
        return set(group_ids)

    # 旧连续编号：保留兼容，只对历史卷使用；新卷应走分组编号
    bases = [int(re.match(r"\d+", i).group()) for i in legacy_ids]
    top = max(bases)
    present = set(bases)
    missing = [n for n in range(1, top + 1) if n not in present]
    dup = sorted({i for i in legacy_ids if legacy_ids.count(i) > 1})
    if missing:
        r.add(BAD, "3. 证据编号缺号", "缺：" + "、".join(f"{n:02d}" for n in missing))
    if dup:
        r.add(BAD, "3. 证据编号重号", "重：" + "、".join(dup))
    if not missing and not dup:
        r.add(WARN, "3. 证据编号为旧连续号", f"共 {top} 个主号；新卷应改用「组号-组内号」")
    return {f"{n:02d}" for n in present}


def check_refs(case_dir, r, evidence_ids):
    doc_dir = os.path.join(case_dir, "04_文书草稿")
    if not os.path.isdir(doc_dir):
        r.add(WARN, "4. 未找到 04_文书草稿/", "跳过文书引用检查")
        return
    bad = []
    files = 0
    for base, _, fs in os.walk(doc_dir):
        for f in fs:
            if not f.endswith(".md"):
                continue
            files += 1
            txt = open(os.path.join(base, f), encoding="utf-8").read()
            # 代码块里是示例写法，不是真实引用，先剔除再查
            txt = re.sub(r"```.*?```", "", txt, flags=re.S)
            for m in re.finditer(r"证据\s*([1-9]-\d{1,2}|\d{1,2}[a-c]?)", txt):
                n = m.group(1)
                if evidence_ids and n not in evidence_ids:
                    bad.append(f"{f} → 证据 {n}")
    if bad:
        r.add(BAD, "4. 文书引用了不存在的证据编号", "\n".join(sorted(set(bad))[:10]))
    else:
        r.add(OK, "4. 文书引用编号均可解析", f"扫了 {files} 份文书")


def check_placeholders(case_dir, r):
    doc_dir = os.path.join(case_dir, "04_文书草稿")
    if not os.path.isdir(doc_dir):
        return
    hits = []
    for base, _, fs in os.walk(doc_dir):
        for f in fs:
            if not f.endswith(".md"):
                continue
            if f.lower() == "readme.md":
                continue  # 目录说明里的示例占位不算待填
            txt = open(os.path.join(base, f), encoding="utf-8").read()
            n = 0
            for line in txt.splitlines():
                marks = line.count("（提交版手填）") + line.count("XXX") + line.count("＿＿＿＿")
                if not marks:
                    continue
                # 身份证号／电话／签名／日期／地址／工号 后面的空位是递交时手写的，
                # 电子件按脱敏要求留空，不算「忘填」
                if re.search(r"(身份证号|联系电话|电话|签名|日期|地址|号码|工号)", line):
                    continue
                n += marks
            if n:
                hits.append(f"{f}：{n} 处")
    if hits:
        r.add(WARN, "5. 存在待手填占位符", "\n".join(hits) + "\n提交前手写补齐，电子件保持空")
    else:
        r.add(OK, "5. 无未填占位符", "可直接打印")


def check_links(case_dir, r):
    targets = [
        "README.md",
        "02_证据材料/证据清单.md",
        "04_文书草稿/README.md",
        "律师交接包/00-先读这一页.md",
    ]
    bad, total = [], 0
    skill_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    # skill 卡片可能位于 references/、assets/ 的二级分组内（v1.7 起），按文件名递归索引
    skill_names = set()
    for sub in ("references", "assets", "data"):
        d = os.path.join(skill_root, sub)
        if os.path.isdir(d):
            skill_names.update(f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f)))
            for base_dir, _dirs, files in os.walk(d):
                skill_names.update(files)
    pat = re.compile(r"\[[^\]]*\]\(([^)]+)\)|`([^`]+\.(?:md|pdf|jpg|png|json))`")
    for t in targets:
        p = os.path.join(case_dir, t)
        if not os.path.exists(p):
            continue
        txt = open(p, encoding="utf-8").read()
        # 代码块里是格式示例，不是真引用；不剥掉会把模板示例当成断链
        txt = re.sub(r"```[\s\S]*?```", "", txt)
        for m in pat.finditer(txt):
            ref = (m.group(1) or m.group(2) or "").strip()
            if ref.startswith(("http", "#", "mailto")):
                continue
            ref = ref.split("#")[0]
            if not ref or any(c in ref for c in "*…{}<>|（）"):
                continue
            if ref.startswith("assets/"):
                continue  # skill 模板，不在案卷内
            base = os.path.basename(ref)
            if base in skill_names:
                continue  # 指向 skill 卡片（含二级分组内）
            total += 1
            cand = [os.path.join(case_dir, ref), os.path.join(os.path.dirname(p), ref)]
            if not any(os.path.exists(c) for c in cand):
                bad.append(f"{t} → {ref}")
    if bad:
        r.add(WARN, "6. 核心文档有断链", "\n".join(sorted(set(bad))[:10]))
    else:
        r.add(OK, "6. 核心文档链接可解析", f"检查 {total} 处引用")


def check_naming(case_dir, r):
    """第八项：文件与目录命名（防"每个案子一套排版"）。细则见 references/norms/case-file-standard.md。"""
    before = len(r.rows)
    root_dirs = {"00_待归类", "01_当事人信息", "02_证据材料", "03_金额计算", "04_文书草稿",
                 "05_费用台账", "06_行动时间线", "07_过程与策略", "律师交接包", "08_辅助工具", "99_临时"}
    root_files = {"README.md", "案卷说明.md", "case.json", "任务规划.md", "迁移方案.md",
                  "00-新会话启动卡.md"}

    extra_dirs, extra_files = [], []
    for e in sorted(os.listdir(case_dir)):
        if e.startswith("."):
            continue
        full = os.path.join(case_dir, e)
        if os.path.isdir(full):
            if e not in root_dirs:
                extra_dirs.append(e)
        elif e not in root_files:
            extra_files.append(e)
    if extra_dirs:
        r.add(WARN, "根目录有白名单外的目录", "；".join(extra_dirs) + "（扩展只允许 07_过程与策略／08_辅助工具／律师交接包；99_临时 为打印临时区）")
    if extra_files:
        r.add(WARN, "根目录有白名单外的文件", "；".join(extra_files) + "（散落文件请归入对应编号目录）")

    bad_words = re.compile(r"副本|最终版|最终稿|最新版|修订版|修改版|未命名|新建文档|copy|final|(?<!\d)\(\d+\)|（\d+）", re.I)
    hits, spaces = [], []
    for base, dirs, files in os.walk(case_dir):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        rel_dir = os.path.relpath(base, case_dir)
        # 证据原件不在此列：文件名本身是证据内容的一部分（如"OA新建流程"），改名反而伤证据
        if rel_dir.split(os.sep)[0] == "02_证据材料":
            continue
        for f in files:
            if f.startswith("."):
                continue
            if bad_words.search(f):
                hits.append(os.path.relpath(os.path.join(base, f), case_dir))
            if " " in f or "\u3000" in f:
                spaces.append(os.path.relpath(os.path.join(base, f), case_dir))
    if hits:
        r.add(BAD, f"文件名含禁用词（{len(hits)} 个）", "\n".join(hits[:8]) + ("\n…" if len(hits) > 8 else ""))
    if spaces:
        r.add(WARN, f"文件名含空格（{len(spaces)} 个）", "\n".join(spaces[:5]))

    inbox = os.path.join(case_dir, "00_待归类")
    if not os.path.isdir(inbox):
        r.add(WARN, "缺 00_待归类/ 收件箱", "旧卷升级：新建该目录 + README.md + 00-归类台账.md（v1.4 起为骨架一部分）")
    if os.path.isdir(inbox):
        keep = {"README.md", "00-归类台账.md"}
        items = [x for x in sorted(os.listdir(inbox)) if not x.startswith(".") and x not in keep]
        ledger = os.path.join(inbox, "00-归类台账.md")
        ltxt = open(ledger, encoding="utf-8").read() if os.path.exists(ledger) else ""
        def _logged(x):
            if x in ltxt:
                return True
            # 台账可能记的是「企业微信截图_xxx.png（实际文件名 yyy）」，按文件名里的数字段认
            tok = os.path.splitext(x.split("_")[-1])[0]
            return len(tok) >= 6 and tok in ltxt
        pending = [x for x in items if not _logged(x)]
        logged = [x for x in items if _logged(x)]
        if pending:
            r.add(WARN, f"待归类材料（{len(pending)} 份）", "；".join(pending[:6]) + ("…" if len(pending) > 6 else ""))
        elif logged:
            r.add(OK, "待归类材料", f"{len(logged)} 份已在归类台账登记（含待定），不计积压")

    pack = os.path.join(case_dir, "律师交接包")
    if os.path.isdir(pack):
        need = ["00-先读这一页.md", "01-委托须知与红线.md",
                "02-材料交付与保密清单.md", "03-要律师回答的问题.md"]
        got = sorted(x for x in os.listdir(pack) if not x.startswith("."))
        missing = [n for n in need if n not in got]
        extra = [n for n in got if n not in need]
        if missing:
            r.add(BAD, "律师交接包缺件", "缺：" + "；".join(missing) + "（四件顺序不可调）")
        if extra:
            r.add(WARN, "律师交接包有多余文件", "；".join(extra) + "（只放 00–03 四件）")
    if len(r.rows) == before:
        r.add(OK, "命名与目录符合规范", "根目录白名单／文件名／律师交接包四件 均通过")


def check_placement(case_dir, r):
    """第十三节：文件归位（02 只放证据与证据说明，不放方案/测算/研判等过程件）。"""
    before = len(r.rows)
    ev = os.path.join(case_dir, "02_证据材料")
    groups = ["01_合同与关系", "02_工资与欠薪", "03_到岗与履职", "04_书面确认"]
    std = {"README.md", "证据清单.md", "待收集材料清单.md", "本夹放什么.txt"}
    word = re.compile(
        r"方案|话术|测算|估算|预算|路径|攻略|指引|模板|对账|复盘|推演|研判|分析|口径|策略|"
        r"SOP|操作步骤|去哪办|怎么办|怎么弄|核对|梳理|清算|待查|实测|意味着|风险核查|条款摘要",
        re.I,
    )
    okmark = re.compile(r"证据说明|说明页")
    typebad = re.compile(r"类型[：:]\s*[^｜|\n]*(策略|方案|话术|测算|分析|研判|复盘|模板|指引)")
    suspects, wrongcard = [], []
    ev_list = os.path.join(ev, "证据清单.md")
    try:
        ev_text = open(ev_list, encoding="utf-8", errors="ignore").read()
    except OSError:
        ev_text = ""

    for g in groups:
        base = os.path.join(ev, g)
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for f in files:
                if not f.lower().endswith((".md", ".txt")) or f.startswith("."):
                    continue
                if f in std or f in ev_text or re.match(r"^(?:[A-Z]\d{2}|\d{2})[a-z]?-", f) or okmark.search(f):
                    continue
                rel = os.path.relpath(os.path.join(root, f), case_dir)
                if word.search(f):
                    suspects.append(rel)
                p = os.path.join(root, f)
                try:
                    head = "\n".join(open(p, encoding="utf-8", errors="ignore").read().splitlines()[:20])
                except OSError:
                    continue
                m = re.search(r"归类[：:]\s*`?([0-9]{2}_[^`\s｜|]+)", head)
                if (m and not m.group(1).startswith("02_")) or typebad.search(head):
                    wrongcard.append(rel)

    # 第十五节（N8）：每个二级夹只留一份 README 作说明入口
    dupdesc = []
    for g in groups:
        base = os.path.join(ev, g)
        if not os.path.isdir(base):
            continue
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            if "README.md" not in files:
                continue
            for f in files:
                if f.lower() in {"00-本夹导航.md", "00-这夹怎么用.md", "00-查询说明.md",
                                 "本夹放什么.txt", "本夹放什么.md"}:
                    dupdesc.append(os.path.relpath(os.path.join(root, f), case_dir))
    if dupdesc:
        r.add(WARN, f"15. 同夹双说明页（N8，{len(dupdesc)} 份）",
              "；".join(dupdesc[:8]) + " → 内容并入该夹 README.md 后删除，并同步全库引用")

    if suspects or wrongcard:
        detail = []
        if suspects:
            detail.append("疑似过程件：" + "；".join(suspects[:8]) + ("…" if len(suspects) > 8 else ""))
        if wrongcard:
            detail.append("文头卡与所在夹不符：" + "；".join(wrongcard[:6]) + ("…" if len(wrongcard) > 6 else ""))
        detail.append("按 case-file-standard 第十三节四问判定：证据留 02（说明页加 -证据说明），方案/测算/研判迁 07")
        r.add(WARN, f"13. 证据夹疑似混入过程件（{len(set(suspects + wrongcard))} 份）", "\n".join(detail))
    if len(r.rows) == before:
        r.add(OK, "13. 文件归位", "02 未见方案/话术/测算/研判类过程件")


def check_nav_docs(case_dir, r):
    """第十四节：闭环导航件存在性（README 仪表盘／任务规划／办理主线）。缺了补建即可。"""
    missing = []
    readme = os.path.join(case_dir, "README.md")
    if not os.path.exists(readme):
        readme = os.path.join(case_dir, "案卷说明.md")  # --flat 布局
    if os.path.exists(readme):
        head = open(readme, encoding="utf-8", errors="ignore").read()[:3000]
        if "本案状态" not in head:
            missing.append("README.md 缺「本案状态」仪表盘（规范第十四节）")
    else:
        missing.append("根 README.md／案卷说明.md 不存在")
    for rel, name in (("任务规划.md", "任务规划"),
                      ("06_行动时间线/办理主线.md", "办理主线"),
                      ("06_行动时间线/00-指挥台.md", "指挥台")):
        if not os.path.exists(os.path.join(case_dir, rel)):
            missing.append(f"{rel} 不存在（init_case.py 可生成骨架）")
    _hb = [os.path.join("06_行动时间线", n) for n in
           ("案件办理手册.md", "03-案件办理手册.md")]
    if not any(os.path.exists(os.path.join(case_dir, x)) for x in _hb):
        missing.append("06_行动时间线/案件办理手册.md（init_case.py 可生成；旧名 03-案件办理手册.md 也算）")

    if missing:
        r.add(WARN, "14. 闭环导航件不齐（" + str(len(missing)) + " 处）", "\n".join(missing))
    else:
        r.add(OK, "14. 闭环导航件", "README 仪表盘／任务规划／办理主线 均在")


def check_timeline(case_dir, r):
    """时效节点从 case.json 的 deadlines 读，不在脚本里写死任何案件的日期。"""
    p = find(case_dir, "06_行动时间线/行动时间线.md", "行动时间线.md")
    if not p:
        r.add(WARN, "7. 未找到 行动时间线.md", "跳过时效节点检查")
        return
    txt = open(p, encoding="utf-8").read().replace("/", "-")
    cj = find(case_dir, "case.json")
    deadlines = []
    if cj:
        try:
            deadlines = json.load(open(cj, encoding="utf-8")).get("deadlines") or []
        except (json.JSONDecodeError, OSError):
            deadlines = []
    if not deadlines:
        r.add(WARN, "7. case.json 未定义 deadlines", "填 [{label,date}] 后本项才能校验时效节点")
        return
    miss = []
    for d in deadlines:
        date = str(d.get("date", "")).replace("/", "-")
        if not date:
            continue
        short = date[5:] if len(date) >= 10 else date
        if date not in txt and short not in txt:
            miss.append(f"{d.get('label', '未命名')}（{date}）")
    if miss:
        r.add(WARN, "7. 时间线缺关键期限", "缺：" + "、".join(miss))
    else:
        r.add(OK, "7. 时间线含全部关键期限", f"核对了 {len(deadlines)} 个节点")


SENSITIVE_PATTERNS = [
    ("身份证号（18 位完整）", re.compile(
        r"(?<!\d)\d{6}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:[0-2]\d|3[01])\d{3}[\dXx](?!\d)")),
    ("手机号（11 位完整）", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("银行卡号（16–19 位连续数字）", re.compile(r"(?<!\d)\d{16,19}(?!\d)")),
]

# GB 32100-2015 统一社会信用代码：18 位，含字母的场合必然命中；全数字巧合时按此排除
CREDIT_CODE = re.compile(
    r"(?<![0-9A-Za-z])[0-9A-HJ-NPQRTUWXY]{2}\d{6}[0-9A-HJ-NPQRTUWXY]{10}(?![0-9A-Za-z])")


def check_desensitize(case_dir, r):
    """第 10 项：外发件脱敏扫描。只扫待外发的文本目录（04_文书草稿、律师交接包），
    抓完整身份证号/手机号/银行卡号；证据原件按 L1 允许完整，不在扫描范围。
    统一社会信用代码属脱敏例外（必须完整保留），其所在区段不计入卡号命中。"""
    targets = ["04_文书草稿", "律师交接包"]
    hits, scanned = [], 0
    for root in targets:
        base = os.path.join(case_dir, root)
        if not os.path.isdir(base):
            continue
        for dirpath, _dirs, files in os.walk(base):
            for fn in files:
                if not fn.lower().endswith((".md", ".txt")):
                    continue
                p = os.path.join(dirpath, fn)
                try:
                    lines = open(p, encoding="utf-8", errors="ignore").read().splitlines()
                except OSError:
                    continue
                scanned += 1
                rel = os.path.relpath(p, case_dir)
                for i, line in enumerate(lines, 1):
                    spans = [(m.start(), m.end()) for m in CREDIT_CODE.finditer(line)]
                    for label, pat in SENSITIVE_PATTERNS:
                        # 信用代码豁免只作用于卡号类：纯数字 18 位串身份证与信用代码同形，
                        # 但身份证带出生日期段校验，格式更specific，宁可报警不漏报
                        exempt = "银行卡号" in label
                        for m in pat.finditer(line):
                            if exempt and any(a <= m.start() < b for a, b in spans):
                                continue  # 命中落在信用代码区段内，豁免
                            hits.append(f"{rel}:{i}：{label}")
    if hits:
        r.add(WARN, "10. 外发件疑似含未脱敏信息",
              "\n".join(hits[:10]) + "\n照 norms/desensitization.md 逐字段表处理后再外发"
              "（身份证前 6 后 4／卡号后 4／手机前 3 后 4；原件另存 -脱敏版，不覆盖原文件）")
    else:
        r.add(OK, "10. 外发件脱敏扫描通过", f"扫了 {scanned} 份文本（04_文书草稿＋律师交接包）")



def check_single_source(case_dir, r):
    """第 11 项：单一数据源与金额可复算。

    两件事：
    A. 05_递交材料 只许放清单/说明类文本，出现证据副本（pdf/jpg/png/zip…）即报错；
    B. 03_金额计算 四件是否齐；有 计算数据.json 就现场复算，与 case.json.claims 比对。
    """
    problems, notes = [], []

    # ---- A. 05 不许存证据副本 ----
    sub = os.path.join(case_dir, "02_证据材料", "05_递交材料")
    if os.path.isdir(sub):
        evidence_ext = (".pdf", ".jpg", ".jpeg", ".png", ".gif", ".heic", ".zip",
                        ".mp4", ".mov", ".mp3", ".wav", ".xlsx", ".docx")
        copies = []
        for dirpath, dirs, files in os.walk(sub):
            dirs[:] = [x for x in dirs if x != "99_打印包"]  # 打印包是生成物，豁免
            for fn in files:
                if fn.lower().endswith(evidence_ext):
                    copies.append(os.path.relpath(os.path.join(dirpath, fn), case_dir))
        if copies:
            problems.append(
                "05_递交材料 里有 %d 个证据副本（应只放清单/现场卡/核对表/说明，递件时用 "
                "scripts/build_submission_pack.py 现取）：\n%s"
                % (len(copies), "\n".join(copies[:8]) + ("\n…" if len(copies) > 8 else ""))
            )
        else:
            notes.append("05 无证据副本")

    # ---- B. 03 四件 + 复算 ----
    calc = os.path.join(case_dir, "03_金额计算")
    required = ["计算数据.json", "计算来源与口径.md", "赔偿计算.md", "时效核查.md"]
    if os.path.isdir(calc):
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import recalc as _rc
        # 平铺名与 `NN-` 前缀两种命名都认（案卷把这一层按 00–05 排序命名）
        missing = [x for x in required if not os.path.exists(_rc.calc_path(case_dir, x))]
        if missing:
            problems.append("03_金额计算 缺：" + "、".join(missing)
                            + "（四层结构见 norms/calculation.md 第十二节）")
        data = _rc.calc_path(case_dir, "计算数据.json")
        if os.path.exists(data):
            try:
                from decimal import Decimal
                r2 = _rc.compute(_rc.load(data))
                case_json = os.path.join(case_dir, "case.json")
                claims = {}
                total = None
                if os.path.exists(case_json):
                    c = _rc.load(case_json)
                    claims = {int(x["no"]): Decimal(str(x["amount"]))
                              for x in c.get("claims", []) if x.get("amount") is not None}
                    total = c.get("claims_total")
                diffs = []
                for it in r2["items"]:
                    n, got = it["no"], Decimal(it["amount"])
                    if n in claims and _rc.q(claims[n]) != got:
                        diffs.append(f"请求 {n}：计算 {got} ≠ case.json {claims[n]}")
                if total is not None and _rc.q(total) != Decimal(r2["total"]):
                    diffs.append(f"合计：计算 {r2['total']} ≠ case.json {total}")
                if diffs:
                    problems.append("金额对账不通过（先改 计算数据.json 再跑 recalc.py）：\n"
                                    + "\n".join(diffs))
                else:
                    notes.append(f"金额复算通过（合计 {r2['total']}）")
            except Exception as e:
                notes.append(f"复算跳过（{type(e).__name__}: {e}）")

    # ---- C. 口径卡不得写金额（口径卡是"事实与程序"卡，不是第二个数据源）----
    card = os.path.join(case_dir, "07_过程与策略", "03_依据件", "口径卡-现行.md")
    if os.path.exists(card):
        import re as _re
        text = open(card, encoding="utf-8", errors="ignore").read()
        money_hits = []
        for m in _re.finditer(r"(?<![\d.])(?:\d{1,3}(?:,\d{3})+\.\d{2}|\d{5,}\.\d{2})(?![\d])", text):
            money_hits.append(m.group(0))
        if money_hits:
            problems.append(
                "口径卡出现金额写法（本卡只写事实与程序，数字必须在 03）："
                + "、".join(sorted(set(money_hits))[:6])
            )
        else:
            notes.append("口径卡无金额写法")

    if problems:
        r.add(BAD, "11. 单一数据源与金额复算", "\n".join(problems))
    else:
        r.add(OK, "11. 单一数据源与金额复算", "；".join(notes))

def _load_card_parser():
    """借用 build_submission_pack.parse_card 读现场卡的编号表（同目录脚本，纯函数）。"""
    import sys
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        if here not in sys.path:
            sys.path.insert(0, here)
        from build_submission_pack import parse_card
        return parse_card
    except Exception:
        return None


def check_submission_manifest(case_dir, r):
    """第 12 项：取件表可达性。

    05_递交材料/00-清单.md 是递件的唯一入口；权威源路径写错、文件被移走，
    到窗口才发现就晚了。本项逐行核路径是否存在（目录算通过），并查同一文件被两个编号占用。
    """
    sub = os.path.join(case_dir, "02_证据材料", "05_递交材料")
    if not os.path.isdir(sub):
        return
    man = os.path.join(sub, "00-清单.md")
    if not os.path.exists(man):
        r.add(WARN, "12. 取件表", "05 下没有 00-清单.md（老案卷可忽略；新案卷由 init_case 生成）")
        return

    text = open(man, encoding="utf-8").read()
    in_fence, rows, malformed = False, {}, []
    apply_rows, section = {}, ""
    for line in text.splitlines():
        if line.startswith("#"):
            section = "apply" if "申请材料" in line else (
                "evidence" if "证据" in line else "")
            continue
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue                    # 表头分隔行
        base = None
        if cells and re.fullmatch(r"(?:[1-9]-\d{1,2}|\d{2}[bc]?)", cells[0]):
            base = 0                    # 六列：编号｜材料｜份数｜形式｜权威源｜打印说明
        elif len(cells) > 1 and re.fullmatch(r"(?:[1-9]-\d{1,2}|\d{2}[bc]?)", cells[1]):
            base = 1                    # 七列：组｜编号｜材料｜…
        if base is None:
            # 申请材料表：不占证据号，但递件当天照样要带，路径也得能取到
            if section == "apply" and len(cells) >= 4 and cells[0] not in ("材料", "组", "编号"):
                apply_rows[cells[0]] = [
                    p for p in re.findall(r"`([^`]+)`", cells[3]) if "/" in p]
            continue
        if len(cells) - base < 6:
            malformed.append(f"{cells[base]}：只有 {len(cells) - base} 列")
            continue
        paths = [p for p in re.findall(r"`([^`]+)`", cells[base + 4]) if "/" in p]
        rows[cells[base]] = paths

    if malformed:
        r.add(BAD, "12. 取件表权威源可达",
              "以下行不足六列，脚本读不到权威源（七列表头：组｜编号｜材料｜份数｜形式｜权威源（唯一）｜打印说明；"
              "六列旧版：编号｜材料｜…）：\n" + "\n".join(malformed[:8]))
        return

    if not rows:
        r.add(WARN, "12. 取件表", "00-清单.md 还没有登记任何编号（建卷骨架为空，属正常起步状态）")
        return

    missing, empty, owner = [], [], {}
    dup = []
    for name, paths in apply_rows.items():
        for p in paths:
            if not os.path.exists(os.path.normpath(os.path.join(case_dir, p))):
                missing.append(f"申请材料·{name} → {p}")
    for no, paths in rows.items():
        if not paths:
            empty.append(no)
        for p in paths:
            ap = os.path.normpath(os.path.join(case_dir, p))
            if not os.path.exists(ap):
                missing.append(f"{no} → {p}")
            if p in owner and owner[p] != no:
                dup.append(f"{owner[p]} 与 {no} 都指向 {p}")
            owner.setdefault(p, no)

    notes = [f"{len(rows)} 个编号，权威源全部可达"]
    if empty:
        notes.append("未给路径：" + "、".join(empty))

    # 四张现场办理卡：卡在不在、卡里的编号清单有没有
    stray, absent = [], []
    parser = _load_card_parser()
    for no in ("01", "02", "03", "04"):
        hit = None
        for name in sorted(os.listdir(sub)):
            if re.match(rf"^{no}_", name):
                p = os.path.join(sub, name, "00-现场办理卡.md")
                hit = p if os.path.exists(p) else None
                break
        if not hit or parser is None:
            absent.append(no)
            continue
        take, spare, _extra = parser(hit)
        if not (take or spare):
            notes.append(f"{no} 现场卡还没写编号")
            continue
        for tok in take + spare:
            if tok not in rows:
                stray.append(f"{no} 卡里的 {tok}")
    if absent:
        notes.append("缺现场办理卡：" + "、".join(absent))
    if stray:
        notes.append("卡里有清单没有的编号：" + "、".join(stray[:8]))

    if missing:
        r.add(BAD, "12. 取件表权威源可达", "以下路径不存在（改了名或移了位）：\n"
              + "\n".join(missing[:10]) + ("\n…" if len(missing) > 10 else ""))
    elif dup:
        r.add(WARN, "12. 取件表权威源可达", "；".join(notes) + "\n同一文件挂了两个编号：" + "；".join(dup))
    else:
        r.add(OK, "12. 取件表权威源可达", "；".join(notes))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-dir", default=".")
    ap.add_argument("--strict", action="store_true", help="警告也算失败")
    a = ap.parse_args()
    d = os.path.abspath(a.case_dir)
    print(f"体检目录：{d}")
    r = Report()
    check_case_json(d, r)
    ids = check_numbering(d, r)
    check_refs(d, r, ids)
    check_placeholders(d, r)
    check_links(d, r)
    check_timeline(d, r)
    check_naming(d, r)
    check_placement(d, r)
    try:
        import check_lawyer_pack as _lp
        lv, item, detail = _lp.evaluate(d)
        r.add(lv, item, detail)
    except Exception as e:  # 缺脚本时不影响其余检查
        r.add(WARN, "9. 律师交接包内容", f"跳过（{type(e).__name__}）")
    check_desensitize(d, r)
    check_single_source(d, r)
    check_submission_manifest(d, r)
    check_nav_docs(d, r)
    code = r.show()
    if a.strict and r.warns:
        code = 1
    sys.exit(code)


if __name__ == "__main__":
    main()
