"""命令行：python -m book_text_util luatex gen|verify|check …"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .data.volume import VersionDir, parse_pages
from .luatex.options import BOOK_MARKS, HEADING_STYLES, PLACE_MARKS, PUNCT_STYLES, TexOptions


def _tex_args(p):
    p.add_argument("version_dir", help="book-text 的版本目录（含 index.json），如 Book/g/z/k/96mid1ogzk/default")
    p.add_argument("--pages", help="只出这些扫描页，如 1-36")
    p.add_argument("--n-column", type=int, help="半叶列数；缺省从 char 量")
    p.add_argument("--n-char", type=int, help="每列字数；缺省从 char 量")
    p.add_argument("--spread", choices=("auto", "yes", "no"), default="auto",
                   help="一张扫描图是整个对开叶时拆两个半叶；auto：列数为奇数且 ≥15 时算")
    p.add_argument("--template", default="四库全书彩色", help="luatex-cn 模板（文档类选项）")
    p.add_argument("--fonts", default="TW-Kai, Jigmo, Jigmo2")
    p.add_argument("--punct-style", choices=PUNCT_STYLES, default="judou",
                   help="full 的标点：judou 不占格（句读模式，缺省，古籍做法）；occupy 标点全出、各占一格")
    p.add_argument("--no-punct", action="store_true")
    p.add_argument("--no-entity", action="store_true")
    p.add_argument("--book-marks", choices=BOOK_MARKS, default="wavy",
                   help="书名：wavy 波浪线（去《》）、brackets 只出《》、both 都出")
    p.add_argument("--place-marks", choices=PLACE_MARKS, default="single",
                   help="地名：single 单直线；double 双线 \\地名号")
    p.add_argument("--heading-style", choices=HEADING_STYLES, default="section")
    p.add_argument("--script", choices=("orig", "norm", "simp"), default="orig",
                   help="字形：orig 原书；norm 通行繁体；simp 简体（要 pip install opencc）")
    p.add_argument("--figures", action="store_true", help="图片格出 \\行内图（接 fig.json）；缺省出 □")
    p.add_argument("--title", help="书名；缺省从 book-index 取")
    p.add_argument("--book-index", default=os.environ.get("BOOK_INDEX"),
                   help="book-index 仓目录；缺省看环境变量 BOOK_INDEX，再看 book-text 仓旁边")


def _opts(a, mode):
    return TexOptions(
        mode=mode, pages=parse_pages(a.pages), punct=not a.no_punct, punct_style=a.punct_style,
        entity=not a.no_entity, book_marks=a.book_marks, place_marks=a.place_marks,
        heading_style=a.heading_style, script=a.script, figures=a.figures, toc=getattr(a, "toc", False), toc_depth=getattr(a, "toc_depth", 2),
        n_column=a.n_column, n_char=a.n_char, spread=None if a.spread == "auto" else a.spread == "yes",
        template=a.template, fonts=a.fonts, title=a.title, book_index=a.book_index)


def cmd_gen(a):
    from .luatex.document import build_tex
    r = build_tex(a.version_dir, a.chapter, _opts(a, a.mode))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(r.tex)
    for file, n_norm, n_simp in r.stats:
        print(f"{file} 字形转换（{a.script}）：异体归一 {n_norm} 格，简化 {n_simp} 格", file=sys.stderr)
    for o in r.overflow[:20]:
        print("版式溢出:", o, file=sys.stderr)
    for w in r.warnings[:20]:
        print("警告:", w, file=sys.stderr)
    print(f"写出 {a.out}（{a.mode}，{len(r.chapters)} 章，{len(r.tex)} 字节；警告 {len(r.warnings)} 条）")
    return 0


def cmd_verify(a):
    from .luatex.document import prepare, resolve_layout
    from .luatex.verify import passed, verify_columns, verify_digital, verify_full
    opts = _opts(a, a.mode)
    vd = VersionDir(a.version_dir)
    entries = vd.select(a.chapter)
    if len(entries) != 1:
        raise SystemExit("verify 只认一章")
    chs, _ = prepare(vd, entries, opts)
    layout = resolve_layout(chs[0], opts, vd)
    with open(a.layout_json, encoding="utf-8") as f:
        lj = json.load(f)
    skip_fig = opts.figures and bool(chs[0].figure_paths())
    if a.mode == "digital":
        v = verify_digital(chs[0], lj, layout, pages=opts.pages, skip_fig=skip_fig)
        print(f"格位核对：char {v['cells']} 格，版面对上 {v['matched']} 格"
              f"（{v['matched'] / max(v['cells'], 1):.4%}），版面多出 {v['extra']} 格")
        for d in v["diffs"]:
            print("  差异 半叶{} 列{} 格{} 小列{}：char「{}」版面「{}」".format(*d))
    else:
        v = verify_full(chs[0], lj, layout, pages=opts.pages, skip_fig=skip_fig)
        print(f"逐字核对：char {v['chars']} 字，版面缺 {sum(v['missing'].values())} 字，"
              f"多出非标点 {sum(v['extra'].values())} 字")
        v.update(verify_columns(chs[0], lj, layout, pages=opts.pages, skip_fig=skip_fig))
        print(f"逐列对齐原书：{v['col_matched']} / {v['columns']} 列")
        for d in v["col_diffs"]:
            print("  {} 第{}列\n    原书 {}\n    排出 {}".format(*d))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(v, f, ensure_ascii=False, indent=1)
    return 0 if passed(v) else 1


def cmd_check(a):
    from .luatex.check import check_book
    lines = []

    def out(s):
        print(s, flush=True)
        lines.append(s)

    results = check_book(a.version_dir, _opts(a, "digital"), a.work, chapters=a.chapters,
                         modes=tuple(a.modes.split(",")), fonts_dir=a.fonts_dir, out=out)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=1)
    if any(r["status"] == "编译失败" for r in results):
        return 2
    return 0 if all(r["status"] == "通过" for r in results) else 1


def build_parser():
    ap = argparse.ArgumentParser(prog="python -m book_text_util", description=__doc__)
    sub = ap.add_subparsers(dest="group", required=True)
    lt = sub.add_parser("luatex", help="生成 luatex-cn .tex、核对、整本检查")
    lsub = lt.add_subparsers(dest="cmd", required=True)

    g = lsub.add_parser("gen", help="生成 .tex")
    _tex_args(g)
    g.add_argument("--chapter", required=True, help="章：02；多章 01,03 或 01-05；全书 all")
    g.add_argument("--mode", choices=("digital", "full"), required=True)
    g.add_argument("--toc", action="store_true", help="full：正文前出目录")
    g.add_argument("--toc-depth", type=int, default=2, help="目录收到几级标题（缺省 2）")
    g.add_argument("-o", "--out", required=True)
    g.set_defaults(func=cmd_gen)

    v = lsub.add_parser("verify", help="拿编译导出的 layout.json（ENABLE_EXPORT=1）核对一章")
    _tex_args(v)
    v.add_argument("--chapter", required=True)
    v.add_argument("--mode", choices=("digital", "full"), required=True)
    v.add_argument("layout_json")
    v.add_argument("-o", "--out", help="核对结果另存 JSON")
    v.set_defaults(func=cmd_verify)

    c = lsub.add_parser("check", help="整本：逐章生成两版、编译、核对，出 Markdown 表")
    _tex_args(c)
    c.add_argument("--chapters", default="all")
    c.add_argument("--modes", default="digital,full")
    c.add_argument("--work", default="luatex-check", help="放 .tex、.pdf、核对结果的目录")
    c.add_argument("--fonts-dir", help="字体目录（传给 lualatex 的 OSFONTDIR），如 <luatex-cn>/test/fonts")
    c.add_argument("--json", help="结果另存 JSON")
    c.set_defaults(func=cmd_check)
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    return a.func(a)
