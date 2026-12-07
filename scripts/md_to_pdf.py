#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""md_to_pdf.py — 把 Markdown 转成 A4 可打印 PDF（中文友好、表格不裁边）。

用途：案卷里的文书草稿、清单、手册要打印递件，统一走这一个脚本，
不再每卷各写一份 md→pdf（一次性脚本一旦复制进案卷，就成了私有分支）。

用法
    python3 scripts/md_to_pdf.py 输入.md
    python3 scripts/md_to_pdf.py 输入.md 输出.pdf
    python3 scripts/md_to_pdf.py 目录/ --out 目录/pdf      # 批量：目录下所有 .md
    python3 scripts/md_to_pdf.py 输入.md --font 9 --landscape

依赖：本机 Chrome 或 Edge（无头打印），不装任何 Python 包。
      找不到浏览器时退出码 2，并提示改用「打印为 PDF」人工出件。
"""
from __future__ import annotations

import argparse
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

CSS = """
@page { size: A4 %(orient)s; margin: 12mm 10mm 14mm 10mm; }
* { box-sizing: border-box; }
body { font-family: %(fonts)s; font-size: %(font)spt; line-height: 1.55;
       color: #111; margin: 0; }
h1 { font-size: 1.45em; margin: 0 0 6pt; padding-bottom: 4pt; border-bottom: 1.5pt solid #333; }
h2 { font-size: 1.2em; margin: 12pt 0 5pt; padding-left: 5pt; border-left: 3pt solid #666; }
h3 { font-size: 1.05em; margin: 9pt 0 4pt; }
h4 { font-size: 1em; margin: 7pt 0 3pt; }
p { margin: 3pt 0; text-align: justify; }
blockquote { margin: 4pt 0; padding: 4pt 8pt; background: #f3f3f3;
             border-left: 2pt solid #999; font-size: 0.92em; }
ul, ol { margin: 3pt 0 3pt 16pt; padding: 0; }
li { margin: 1pt 0; }
table { width: 100%%; border-collapse: collapse; margin: 6pt 0; font-size: 0.86em;
        page-break-inside: auto; }
table.fixed { table-layout: fixed; }
tr { page-break-inside: avoid; }
thead { display: table-header-group; }
th, td { border: 0.5pt solid #888; padding: 3pt 4pt; vertical-align: top;
         word-break: break-word; }
th { background: #eaeaea; font-weight: 600; text-align: left; }
tr:nth-child(even) td { background: #fafafa; }
hr { border: none; border-top: 0.5pt solid #bbb; margin: 8pt 0; page-break-after: avoid; }
code { font-family: Consolas, Menlo, monospace; font-size: 0.9em; background: #f2f2f2;
       padding: 0 2pt; }
pre { background: #f7f7f7; border: 0.5pt solid #ddd; padding: 5pt; font-size: 0.86em;
      white-space: pre-wrap; word-break: break-word; }
"""

FONT_STACK = ('"Microsoft YaHei", "PingFang SC", "Hiragino Sans GB", '
              '"Noto Sans CJK SC", "Source Han Sans SC", "Heiti SC", sans-serif')


def find_browser() -> str | None:
    """按平台找 Chrome / Edge，不写死任何机器路径。"""
    env = os.environ
    cands: list[str] = []
    if sys.platform == "darwin":
        cands += [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        ]
    elif sys.platform.startswith("win"):
        for base in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            root = env.get(base)
            if not root:
                continue
            cands += [
                os.path.join(root, "Google", "Chrome", "Application", "chrome.exe"),
                os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe"),
            ]
    else:
        cands += ["/usr/bin/google-chrome", "/usr/bin/chromium",
                  "/usr/bin/chromium-browser", "/snap/bin/chromium"]
    for c in cands:
        if os.path.exists(c):
            return c
    for name in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        p = shutil.which(name)
        if p:
            return p
    return None


def inline(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    return text


def is_table_sep(line: str) -> bool:
    return bool(re.match(r"^\|?[\s:\-\|]+\|?$", line)) and "-" in line


def split_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def convert(md: str) -> str:
    lines = md.splitlines()
    out: list[str] = []
    i, pending_cols = 0, None
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped:
            i += 1
            continue

        if stripped.startswith("```"):
            i += 1
            buf = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(html.escape(lines[i]))
                i += 1
            i += 1
            out.append("<pre>" + "\n".join(buf) + "</pre>")
            continue

        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            level = len(m.group(1))
            out.append(f"<h{level}>{inline(m.group(2))}</h{level}>")
            i += 1
            continue

        m = re.match(r"^<!--\s*cols:\s*([\d\s,\.]+)-->\s*$", stripped)
        if m:
            pending_cols = [x.strip() for x in m.group(1).split(",") if x.strip()]
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and is_table_sep(lines[i + 1]):
            header = split_row(lines[i])
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append(split_row(lines[i]))
                i += 1
            cols, pending_cols = pending_cols, None
            t = ['<table class="fixed"><thead><tr>' if cols else "<table><thead><tr>"]
            if cols and len(cols) == len(header):
                t += [f'<th style="width:{w}%">{inline(c)}</th>' for w, c in zip(cols, header)]
            else:
                t += [f"<th>{inline(c)}</th>" for c in header]
            t.append("</tr></thead><tbody>")
            for r in rows:
                t.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            t.append("</tbody></table>")
            out.append("".join(t))
            continue

        if re.match(r"^[-*]\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i].strip()):
                items.append(inline(re.sub(r"^[-*]\s+", "", lines[i].strip())))
                i += 1
            out.append("<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < len(lines) and re.match(r"^\d+\.\s+", lines[i].strip()):
                items.append(inline(re.sub(r"^\d+\.\s+", "", lines[i].strip())))
                i += 1
            out.append("<ol>" + "".join(f"<li>{x}</li>" for x in items) + "</ol>")
            continue

        if stripped.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                buf.append(inline(re.sub(r"^>\s*", "", lines[i].strip())))
                i += 1
            out.append("<blockquote>" + "<br>".join(buf) + "</blockquote>")
            continue

        if re.match(r"^([-*_])\1{2,}$", stripped):
            out.append("<hr>")
            i += 1
            continue

        buf = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(
            r"^(#{1,4}\s|\||[-*]\s|\d+\.\s|>|```)", lines[i].strip()
        ):
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>" + inline(" ".join(buf)) + "</p>")
    return "\n".join(out)


def render(src: Path, dst: Path, browser: str, font: str, landscape: bool) -> None:
    md = src.read_text(encoding="utf-8")
    body = convert(md)
    css = CSS % {"font": font, "orient": "landscape" if landscape else "portrait",
                 "fonts": FONT_STACK}
    doc = (f'<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">'
           f"<title>{html.escape(src.name)}</title><style>{css}</style></head>"
           f"<body>{body}</body></html>")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8")
    tmp.write(doc)
    tmp.close()
    try:
        subprocess.run(
            [browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
             f"--print-to-pdf={dst.resolve()}", Path(tmp.name).as_uri()],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    finally:
        os.unlink(tmp.name)
    print(f"已生成：{dst}（{dst.stat().st_size / 1024:.0f} KB）")


def main() -> None:
    ap = argparse.ArgumentParser(description="Markdown → A4 可打印 PDF")
    ap.add_argument("src", help="输入 .md 文件，或包含 .md 的目录")
    ap.add_argument("dst", nargs="?", help="输出 .pdf（文件输入时可省略）")
    ap.add_argument("--out", help="批量模式输出目录（默认与源同目录）")
    ap.add_argument("--font", default="9.5", help="正文字号，默认 9.5")
    ap.add_argument("--landscape", action="store_true", help="横版（宽表用）")
    a = ap.parse_args()

    browser = find_browser()
    if not browser:
        sys.exit("找不到 Chrome / Edge，无法无头打印。\n"
                 "处理办法：①装 Chrome 或 Edge；②或用浏览器的「打印为 PDF」人工出件。")

    src = Path(a.src)
    if src.is_dir():
        out_dir = Path(a.out) if a.out else src
        files = sorted(p for p in src.glob("*.md") if not p.name.startswith("."))
        if not files:
            sys.exit(f"{src} 下没有 .md")
        for f in files:
            render(f, out_dir / f"{f.stem}.pdf", browser, a.font, a.landscape)
        return

    if not src.exists():
        sys.exit(f"找不到 {src}")
    dst = Path(a.dst) if a.dst else src.with_suffix(".pdf")
    render(src, dst, browser, a.font, a.landscape)


if __name__ == "__main__":
    main()
