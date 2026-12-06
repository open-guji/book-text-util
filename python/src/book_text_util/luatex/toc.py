"""full 的目录：一级标题（卷）一行，二级标题（类）低一格。只列名目，不出页码（luatex-cn 还没有目录命令）。"""
from __future__ import annotations

from ..data.cells import is_jiazhu
from ..glyph import convert_text
from .context import esc


def heading_text(ctx, i):
    """没有 label 的标题：取标题首格起到分段符为止的正文字（不含夹注），至多 31 字。"""
    out = []
    for c in ctx.L.cells[i:]:
        if is_jiazhu(c):
            break
        out.append(ctx.char(c))
        if ctx.L.index(c) in ctx.L.breaks or len(out) > 30:
            break
    return "".join(out)


def toc_tex(ctxs, script="orig"):
    lines = [r"\section{" + convert_text("目錄", script) + "}"]
    for ctx in ctxs:
        L = ctx.L
        for i in sorted(L.headings):
            h = L.headings[i]
            lvl = len(h.get("mark", ""))
            if lvl > 2 or h.get("toc") is False:
                continue
            text = h.get("label") or heading_text(ctx, i)
            if text:
                lines.append(r"\begin{段落}[indent=" + str(lvl - 1) + "]" + esc(text) + "%")
                lines.append(r"\end{段落}")
    return "\n".join(lines) + "\n"
