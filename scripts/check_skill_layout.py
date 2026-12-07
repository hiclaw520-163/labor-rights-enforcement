#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_skill_layout.py — 校验 Skill 自身的目录与命名是否守规矩。

规则见 SKILL.md 第八节「Skill 自身的目录与命名」。
它查的是"这个 Skill 仓库"的整齐度，不是案卷（案卷用 check_case.py）。

用法
    python3 scripts/check_skill_layout.py
    python3 scripts/check_skill_layout.py --skill-dir .

退出码：0 通过（可有警告）；1 有不合规。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

OK, WARN, BAD = "✅", "⚠️", "❌"

DIRS = {"references": "ref", "assets": "asset", "scripts": "script", "data": "data", "docs": "doc"}
ROOT_FILES = {"SKILL.md", "README.md"}

# 二级分组白名单：分组本身固定，组内文件扁平；未列入的子目录一律不合规
SUBDIRS = {
    # 案型卡 / 程序卡 / 规范卡 / 现场场景卡 / 判例要点卡
    "references": {"claims", "process", "norms", "scenes", "precedents"},
    "assets": {"templates", "checklists", "lawyer"},   # 文书模板 / 清单 / 律师包四件
}

KEBAB = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
SNAKE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
DATE = re.compile(r"20\d{6}")
BAD_WORDS = re.compile(
    r"(?<![a-z0-9])(?:final|new|copy|旧版|副本|最终|最新|新建)(?![a-z0-9])|v\d+", re.I)

ASSET_SUFFIX = ("-template", "-checklist", "-one-pager", "-list")


class Report:
    def __init__(self):
        self.rows, self.fails, self.warns = [], 0, 0

    def add(self, level, item, detail=""):
        if level == BAD:
            self.fails += 1
        elif level == WARN:
            self.warns += 1
        self.rows.append((level, item, detail))

    def show(self):
        print("Skill 目录与命名体检")
        print("=" * 60)
        for lv, item, detail in self.rows:
            print(f"{lv} {item}")
            for line in str(detail).split("\n"):
                if line:
                    print(f"    {line}")
        print("=" * 60)
        print(f"通过 {len(self.rows) - self.fails - self.warns}｜警告 {self.warns}｜失败 {self.fails}")
        return 1 if self.fails else 0


def check_root(root, r):
    dirs, files = [], []
    for p in sorted(root.iterdir()):
        if p.name.startswith("."):
            continue
        (dirs if p.is_dir() else files).append(p.name)
    extra_dirs = [d for d in dirs if d not in DIRS and d != "dist"]  # dist=分发构建产物
    extra_files = [f for f in files if f not in ROOT_FILES]
    if extra_dirs:
        r.add(BAD, "顶层有规范外目录", "；".join(extra_dirs) + "（只允许 references/assets/scripts/data/docs）")
    if extra_files:
        r.add(BAD, "顶层有规范外文件", "；".join(extra_files) + "（只允许 SKILL.md / README.md）")
    if not extra_dirs and not extra_files:
        r.add(OK, "顶层结构合规", "5 个目录 + SKILL.md/README.md")


SKIP_DIRS = ("__pycache__", ".git", ".screenshots", "dist")  # 产物缓存/本地目录，不参与体检


def check_flat(root, r):
    """references/assets 允许二级分组（白名单），其余目录必须扁平；分组下不得再套目录。"""
    bad, deeper = [], []
    for d in DIRS:
        p = root / d
        if not p.is_dir():
            r.add(BAD, f"缺目录 {d}/", "")
            continue
        allowed = SUBDIRS.get(d)
        for sub in p.iterdir():
            if not sub.is_dir() or sub.name in SKIP_DIRS:
                continue
            if allowed is None:
                bad.append(f"{d}/{sub.name}/")
            elif sub.name not in allowed:
                bad.append(f"{d}/{sub.name}/（白名单：{'/'.join(sorted(allowed))}）")
            else:
                for inner in sub.iterdir():
                    if inner.is_dir():
                        deeper.append(f"{d}/{sub.name}/{inner.name}/")
    if bad:
        r.add(BAD, "目录内出现白名单外子目录", "；".join(bad))
    if deeper:
        r.add(BAD, "分组下再套目录", "；".join(deeper) + "（最多两层）")
    if not bad and not deeper:
        groups = "；".join(f"{d}={'/'.join(sorted(s))}" for d, s in SUBDIRS.items())
        r.add(OK, "目录结构合规", f"扁平 + 二级分组白名单（{groups}）")


def check_names(root, r):
    issues, warns = [], []
    for d, kind in DIRS.items():
        p = root / d
        if not p.is_dir():
            continue
        for f in sorted(p.rglob("*")):
            if not f.is_file() or f.name.startswith("."):
                continue
            if any(part in SKIP_DIRS for part in f.relative_to(p).parts[:-1]):
                continue
            name, stem, ext = f.name, f.stem, f.suffix.lower()
            rel = str(f.relative_to(root))
            if f.parent != p and not KEBAB.match(f.parent.name):
                issues.append(f"{rel}：子目录名应为小写连字符")
            if re.search(r"[\u4e00-\u9fa5]", name):
                issues.append(f"{rel}：含中文")
            if " " in name:
                issues.append(f"{rel}：含空格")
            if name != name.lower():
                issues.append(f"{rel}：含大写")
            if kind == "ref":
                if ext != ".md" or not KEBAB.match(stem):
                    issues.append(f"{rel}：应为小写连字符 .md")
                if DATE.search(stem):
                    issues.append(f"{rel}：references 不带日期")
            elif kind == "asset":
                if ext != ".md" or not KEBAB.match(stem):
                    issues.append(f"{rel}：应为小写连字符 .md")
                if not stem.endswith(ASSET_SUFFIX):
                    warns.append(f"{rel}：建议以 -template/-checklist/-one-pager 结尾")
                if DATE.search(stem):
                    issues.append(f"{rel}：assets 不带日期")
            elif kind == "script":
                if ext != ".py" or not SNAKE.match(stem):
                    issues.append(f"{rel}：应为小写 snake_case .py")
                if DATE.search(stem):
                    issues.append(f"{rel}：scripts 不带日期")
            elif kind == "data":
                if ext not in (".json", ".md") or not KEBAB.match(stem):
                    issues.append(f"{rel}：应为小写连字符 .json/.md")
            elif kind == "doc":
                if ext != ".md" or not KEBAB.match(stem):
                    issues.append(f"{rel}：应为小写连字符 .md")
                if DATE.search(stem):
                    issues.append(f"{rel}：docs 不带日期")
            if BAD_WORDS.search(stem):
                issues.append(f"{rel}：含禁用词（final/new/copy/v2/副本…）")
    if issues:
        r.add(BAD, f"命名不合规（{len(issues)} 处）", "\n".join(issues[:20]))
    if warns:
        r.add(WARN, f"命名建议（{len(warns)} 处）", "\n".join(warns[:10]))
    if not issues and not warns:
        r.add(OK, "文件命名合规", "references/assets/docs 连字符且不带日期；scripts 下划线")


def check_pairs(root, r):
    data = root / "data"
    if not data.is_dir():
        return
    stems = {p.stem for p in data.glob("*") if p.is_file()}
    lonely = [s for s in stems if not ((data / f"{s}.json").exists() or (data / f"{s}.md").exists())]
    if lonely:
        r.add(WARN, "data 下缺配对文件", "；".join(lonely))
    else:
        r.add(OK, "data 成对", "每个主题都有 .json 与 .md")


def check_counts(root, r):
    readme = (root / "README.md").read_text(encoding="utf-8")
    pairs = [
        (r"(\d+)\s*(?:个知识文件|张知识卡)", len(list((root / "references").rglob("*.md"))), "references"),
        (r"(\d+)\s*(?:个模板|件)[）)]?，分[三四五六]组", len(list((root / "assets").rglob("*.md"))), "assets"),
        (r"(\d+)\s*个可运行脚本", len(list((root / "scripts").glob("*.py"))), "scripts"),
    ]
    bad = []
    for pat, actual, label in pairs:
        m = re.search(pat, readme)
        if m and int(m.group(1)) != actual:
            bad.append(f"{label}：README 写 {m.group(1)}，实际 {actual}")
    if bad:
        r.add(BAD, "README 数量与实际不符", "\n".join(bad))
    else:
        r.add(OK, "README 数量与实际一致", "references/assets/scripts")


def check_links(root, r):
    pools = {"references": {p.name for p in (root / "references").rglob("*")},
             "assets": {p.name for p in (root / "assets").rglob("*")},
             "scripts": {p.name for p in (root / "scripts").rglob("*")}}
    bad = []
    scan = [root / "SKILL.md", root / "README.md",
            *(root / "references").rglob("*.md"), *(root / "assets").rglob("*.md")]
    for f in scan:
        text = f.read_text(encoding="utf-8")
        for m in re.finditer(r"(references|assets|scripts)/([A-Za-z0-9_./\-]+\.(?:md|py))", text):
            target = m.group(2).rsplit("/", 1)[-1]  # 允许带分组子目录，按文件名比对
            if target not in pools[m.group(1)]:
                bad.append(f"{f.relative_to(root)}: {m.group(0)}")
    if bad:
        r.add(BAD, "引用了不存在的文件", "\n".join(sorted(set(bad))[:15]))
    else:
        r.add(OK, "内部引用全部存在", "SKILL/README/references/assets")


def check_no_version_marks(root, r):
    """README / SKILL 只写当前状态；「（vX.Y 新增）」「某版起」这类施工痕迹必须搬进 docs/evolution.md。"""
    import re as _re
    pats = [
        (r"[（(]v\d+\.\d+", "（vX.Y …）"),
        (r"v\d+\.\d+\s*(?:新增|起|版引入|版新增)", "vX.Y 新增／起"),
        (r"[（(]\s*20\d\d[-\d]*\s*(?:新增|起)", "（YYYY 新增）"),
    ]
    hits = []
    for name in ("README.md", "SKILL.md"):
        pth = root / name
        if not pth.exists():
            continue
        for i, line in enumerate(pth.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            for pat, label in pats:
                if _re.search(pat, line):
                    hits.append(f"{name}:{i} [{label}] {line.strip()[:60]}")
                    break
    if hits:
        r.add(WARN, "7. README/SKILL 残留版本标记（" + str(len(hits)) + " 处）",
              "\n".join(hits[:10]) + "\n→ 历史写进 docs/evolution.md，正文只留当前规则")
    else:
        r.add(OK, "7. 无版本标记", "README/SKILL 只写当前状态，历史在 docs/evolution.md")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill-dir", default=str(Path(__file__).resolve().parent.parent))
    a = ap.parse_args()
    root = Path(a.skill_dir).resolve()
    r = Report()
    check_root(root, r)
    check_flat(root, r)
    check_names(root, r)
    check_pairs(root, r)
    check_counts(root, r)
    check_links(root, r)
    check_no_version_marks(root, r)
    sys.exit(r.show())


if __name__ == "__main__":
    main()
