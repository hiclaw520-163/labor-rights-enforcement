#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""list_blank_fields.py —— 把 04_文书草稿 里的待手填项收成一张「手填一页纸」

用法：
  python3 scripts/list_blank_fields.py --case-dir .                # 打印到屏幕
  python3 scripts/list_blank_fields.py --case-dir . --out 07_过程与策略/01_方案与清单/05-底稿与打印/手填一页纸.md
  python3 scripts/list_blank_fields.py --case-dir . --strict       # 有空白时退出码 1

识别：`（提交版手填）`、`XXX`、`＿＿＿＿`（全角下划线）、`____`（4 个以上半角）、`（待填）`。
只输出「文书／行号／字段名／怎么填」，**不复制文书里的其他内容，不写任何案件数值**。
不扫 README.md，不扫代码块内示例。
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from datetime import date

PATTERNS = [
    ("（提交版手填）", re.compile("（提交版手填）")),
    ("XXX", re.compile("XXX")),
    ("全角空线", re.compile("＿{2,}")),
    ("半角空线", re.compile("_{3,}")),
    ("（待填）", re.compile("（待填）")),
]

HINTS = [
    (("身份证", "证件号"), "18 位，逐份核对，尤其送达地址确认书"),
    (("电话", "手机", "联系方式"), "能接听的号码，几条线用同一个"),
    (("地址", "住址", "通讯", "送达"), "能收 EMS，精确到门牌"),
    (("签名", "签字"), "手签，与身份证一致"),
    (("日期", "时间"), "递件当天手写，不预填"),
    (("社保", "电脑号"), "社保电脑号，见参保证明"),
    (("公积金", "账号"), "公积金账号，见 i深圳／粤省事"),
    (("出生"), "与身份证一致"),
    (("姓名", "申请人", "劳动者"), "与身份证一致"),
    (("信用代码", "统一社会"), "18 位，与公示报告一致"),
    (("单位", "公司", "被申请人"), "全称，与公示报告一致"),
    (("银行", "卡号"), "开户行＋账号"),
]


def clean_label(line: str, start: int) -> str:
    prefix = line[:start].rstrip(" 　|｜")
    prefix = re.sub(r"[`*_]", "", prefix)
    seg = re.split(r"[：:｜|]", prefix)[-1]
    if not seg.strip():
        prefix = prefix.rstrip("：:｜| ")
        seg = re.split(r"[：:｜|]", prefix)[-1]
    seg = seg.strip()
    if not seg:
        return "空白项"
    token = re.split(r"[\s\u3000]+", seg)[-1].strip(" 　-—*`")
    if token in ("年", "月", "日"):
        return "日期"
    if 0 < len(token) <= 30:
        return token
    return "空白项"


def hint_for(label: str) -> str:
    for keys, hint in HINTS:
        if any(k in label for k in keys):
            return hint
    return "按证件／凭证填写"


def strip_code_blocks(text: str) -> str:
    """去掉 ``` 围起来的示例块，保留行号（用空行占位）。"""
    out, fenced = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            out.append("")
            continue
        out.append("" if fenced else line)
    return "\n".join(out)


def scan(case_dir: str):
    doc_dir = os.path.join(case_dir, "04_文书草稿")
    result = {}
    if not os.path.isdir(doc_dir):
        return result
    for base, _, files in os.walk(doc_dir):
        for name in sorted(files):
            if not name.endswith(".md") or name.lower() == "readme.md":
                continue
            path = os.path.join(base, name)
            rel = os.path.relpath(path, case_dir).replace("\\", "/")
            try:
                text = open(path, encoding="utf-8", errors="ignore").read()
            except OSError:
                continue
            text = strip_code_blocks(text)
            rows = {}
            for no, line in enumerate(text.splitlines(), 1):
                for kind, pat in PATTERNS:
                    for m in pat.finditer(line):
                        label = clean_label(line, m.start())
                        rows.setdefault(no, {"labels": [], "kinds": set()})
                        if label not in rows[no]["labels"]:
                            rows[no]["labels"].append(label)
                        rows[no]["kinds"].add(kind)
            if rows:
                result[rel] = rows
    return result


def render(case_dir: str, data: dict) -> str:
    total = sum(len(v) for v in data.values())
    lines = [
        "# 手填一页纸（自动生成）",
        "",
        f"> 生成日期：{date.today().isoformat()}｜来源：`04_文书草稿/` 扫描｜共 {len(data)} 份文书、{total} 行含待填项",
        "> 用途：一次坐下来把所有空白填完，不必反复翻文件。**本页不含案件数值，只列字段与写法。**",
        "",
        "## 一、汇总",
        "",
        "| 文书 | 含待填项的行数 |",
        "|---|---:|",
    ]
    for rel in sorted(data):
        lines.append(f"| `{rel}` | {len(data[rel])} |")
    lines += ["", "## 二、逐份填写", ""]
    for rel in sorted(data):
        lines.append(f"### {rel}")
        lines.append("")
        lines.append("| 行 | 空白项 | 写什么 |")
        lines.append("|---:|---|---|")
        for no in sorted(data[rel]):
            labels = "、".join(data[rel][no]["labels"]) or "空白项"
            hints = "；".join(sorted({hint_for(x) for x in data[rel][no]["labels"]}, key=len, reverse=True))
            lines.append(f"| {no} | {labels} | {hints or '按证件／凭证填写'} |")
        lines.append("")
    lines += [
        "## 三、三条一致性规矩",
        "",
        "1. **姓名、身份证号、手机号、通讯地址**在所有文书里必须一字不差；窗口核对的是同一人，写法不同会被要求重填。",
        "2. 地址只用一个：**能收 EMS 的那个**；仲裁、监察、社保、公积金几条线都用同一地址。",
        "3. 签名用同一支黑色签字笔，签在提交的原件上，**不要签在复印件上**。",
        "",
        "## 四、日期与复印件",
        "",
        "- 申请书类日期：**递件当天手写**，不要提前填，也不要打印上去。",
        "- 身份证复印件：正反面印在同一页 A4，不裁剪、不缩放；多印两张备用。",
        "",
        "## 五、填完自检",
        "",
        "- [ ] 每份该签的地方都签了，没有漏签；",
        "- [ ] 身份证号 18 位，逐份核对（最容易在送达地址确认书上抄错一位）；",
        "- [ ] 社保电脑号、公积金账号已从截图抄到文书，截图已入卷；",
        "- [ ] 要交的文书日期都留空，笔已放进袋子。",
        "",
        "---",
        "",
        "> 本页由脚本生成，只做形式检查，不构成法律意见；窗口要求以现场公示为准。",
        "",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--case-dir", default=".")
    ap.add_argument("--out", help="写入指定路径（相对 --case-dir 解析）；省略则打印")
    ap.add_argument("--strict", action="store_true", help="存在待填项时退出码 1")
    a = ap.parse_args()
    root = os.path.abspath(a.case_dir)
    if not os.path.isdir(root):
        sys.exit(f"找不到案卷目录：{root}")
    data = scan(root)
    text = render(root, data)
    if a.out:
        out = a.out if os.path.isabs(a.out) else os.path.join(root, a.out)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print(f"已写入 {out}（{len(data)} 份文书）")
    else:
        print(text)
    if a.strict and data:
        sys.exit(1)


if __name__ == "__main__":
    main()
