"""full 的目录：一级标题（卷）一行，二级标题（篇、类）低一格。只列名目，不出页码（luatex-cn 还没有目录命令）。

目录本身（一级标题是「…目錄」「總目…」）下的条目不再收进目录页；一级标题去掉书名只留卷名。
"""
from __future__ import annotations

from ..glyph import convert_text
from .context import esc


def toc_entries(ctx, depth=2):
    """→ [(级, 文字)]。"""
    out, in_catalog = [], False
    L = ctx.L
    for i in sorted(L.headings):
        h = L.headings[i]
        lvl = len(h.get("mark", ""))
        if lvl == 1:
            in_catalog = ctx.is_catalog(i)
        if lvl > depth or h.get("toc") is False or in_catalog:
            continue
        text = (ctx.volume_label(i) if lvl == 1 else h.get("label")) or ctx.heading_text(i)
        if text:
            out.append((lvl, text))
    return out


def toc_tex(ctxs, script="orig", depth=2):
    lines = [r"\section{" + convert_text("目錄", script) + "}"]
    for ctx in ctxs:
        for lvl, text in toc_entries(ctx, depth):
            lines.append(r"\begin{段落}[indent=" + str(lvl - 1) + "]" + esc(text) + "%")
            lines.append(r"\end{段落}")
    return "\n".join(lines) + "\n"
