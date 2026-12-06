"""full（分段版，`ltc-guji`）：语义排版，按 punct 分段、出标题，排版引擎自己排列。

每段的缩进、首行缩进从 char 量出（段首列首格、续列首格的众数）；段内某列比本段缩进高（提行抬头）出
`\\抬头[N]`；列中留白出 `\\空抬`；同段相邻的双行夹注合成一条 `\\夹注{…}`；单行小注 `\\单行夹注{…}`；
卷级标题另出 `\\章节标记{…}` 供版心换卷名；二、三级标题出 `\\section`／`\\subsection`。

标点：缺省句读模式（古籍标点不占格，只出 。，、；：？！ 画在字旁）；`punct_style="occupy"` 改为标点全出、各占一格。
"""
from __future__ import annotations

import collections

from ..data.cells import cell_lane, grid_dist, grid_of, indent_of, next_grid, runs
from ..data.layout import halves
from .context import JUDOU_MARKS, esc


def paragraphs(ctx, layout):
    """按读序把格切成段：[{heading, cols: [(列, [格…])…], page}]。段末 = punct 的分段符。对开扫描图跳过版心列。"""
    L = ctx.L
    paras, cur = [], None
    for page, _half, page_cols, _mid in halves(ctx.ch.char, ctx.opts.pages, layout.spread_ncol):
        for column in page_cols:
            cells = column.get("cells") or []
            if not cells:
                continue
            seg = None
            for c in cells:
                i = L.index(c)
                if cur is None:
                    cur = {"heading": L.headings.get(i), "cols": [], "page": page["page"]}
                    paras.append(cur)
                    seg = None
                if seg is None:
                    seg = (column, [])
                    cur["cols"].append(seg)
                seg[1].append(c)
                if i in L.breaks:
                    cur, seg = None, None
    return paras


def _cell(ctx, cell):
    """→ (格, 前标点, 字, 后标点)"""
    L, o = ctx.L, ctx.opts
    i = L.index(cell)
    drop = ctx.drop_book_brackets
    pre = "".join(m for m in L.before.get(i, ()) if not (m == "《" and drop and L.is_work_edge(i, 0)))
    post = "".join(m for m in L.after.get(i, ()) if not (m == "》" and drop and L.is_work_edge(i, 1)))
    if o.judou:
        pre = ""
        post = "".join(m for m in post if m in JUDOU_MARKS)
    if not o.punct:
        pre = post = ""
    return (cell, esc(pre), ctx.glyph_tex(cell), esc(post))


def paragraph_tex(ctx, para):
    """一段 → (段落选项, 段落正文)。"""
    cols = para["cols"]
    firsts = [grid_of(cells[0]["a"]) for _col, cells in cols]
    first_indent = indent_of(firsts[0])
    if cols[0][1][0] is not (cols[0][0].get("cells") or [None])[0]:
        first_indent = None                            # 段从列中起（上一段在同列结束）：不另设首行缩进
    rest = [indent_of(g) for g in firsts[1:]] or [first_indent if first_indent is not None else 0]
    indent = collections.Counter(rest).most_common(1)[0][0]
    parts, pend_jz, pend_body = [], [], []    # 跨列的正文／夹注先攒着，整段接上再包专名，专名不在换列处断开

    def flush_jz():
        if pend_jz:
            parts.append(r"\夹注{" + ctx.join(pend_jz) + "}")
            pend_jz.clear()

    def flush_body():
        if pend_body:
            parts.append(ctx.join(pend_body))
            pend_body.clear()

    for ci, (_column, cells) in enumerate(cols):
        g0 = grid_of(cells[0]["a"])
        if ci > 0 and indent_of(g0) < indent:          # 段内提行抬头（ci>0 的段落片都从列首开始）
            flush_jz()
            flush_body()
            parts.append(rf"\抬头[{-indent_of(g0)}]")
        g = g0
        for kind, rc in runs(cells):
            if kind == "jz":
                flush_body()
                ordered = [c for c in rc if cell_lane(c) == "jz_r"] + [c for c in rc if cell_lane(c) == "jz_l"]
                pend_jz.extend(_cell(ctx, c) for c in ordered)
                g = next_grid(max(grid_of(c["a"]) for c in rc))
                continue
            flush_jz()
            items = []
            for c in rc:
                gc = grid_of(c["a"])
                gap = grid_dist(g, gc)
                if gap > 0 and items:            # 列中留白（挪抬）；列首留白已由缩进表示
                    items.append((None, "", r"\空抬{}" * gap, ""))
                items.append(_cell(ctx, c))
                g = next_grid(gc)
            if kind == "solo":
                flush_body()
                parts.append(r"\单行夹注{" + ctx.join(items) + "}")
            else:
                pend_body.extend(items)
    flush_body()
    flush_jz()
    opt = f"indent={indent}" + (f", first-indent={first_indent}" if first_indent not in (None, indent) else "")
    return opt, "".join(parts)


def render(ctx, layout):
    """一章 → 正文源码（不含文件头）。"""
    out = []
    for para in paragraphs(ctx, layout):
        h = para["heading"]
        opt, body = paragraph_tex(ctx, para)
        out.append(f"% p{para['page']}" + (f" 标题{len(h['mark'])}级" if h else ""))
        marker = ctx.chapter_marker(para["cols"][0][1][:1]) if h and len(h["mark"]) == 1 else ""
        if marker:
            out.append(marker)                     # 版心换卷名（\chapter 在正文里会出一列字）
        cmd = {2: r"\section", 3: r"\subsection"}.get(len(h["mark"])) if h and ctx.opts.heading_style == "section" \
            else None
        if cmd:                                    # 二、三级标题走 luatex-cn 的标题样式
            out.append(cmd + "{" + body + "}")
        else:
            out.append(r"\begin{段落}[" + opt + "]")
            out.append(body + "%")
            out.append(r"\end{段落}")
        out.append("")
    return "\n".join(out)
