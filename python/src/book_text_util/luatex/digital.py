"""digital（分行版，`ltc-guji-digital`）：一张扫描图 = 一个半叶，一行源码 = 原书一列。

格位照 char 的 `a`（页:列:格）摆：首格格号定缩进（`\\缩进[N]`，抬头负格 → 负缩进），列中格号跳空补
`\\空格`，双行夹注 `\\双列{\\右小列{…}\\左小列{…}}`，单行小注 `\\单行夹注{…}`。没有字的列出 `\\空格{}`
占位，每页补满列数再 `\\换半页`。标点只出句读（句读模式画在字右下，不占格）。
"""
from __future__ import annotations

from ..data.cells import cell_lane, grid_dist, grid_of, indent_of, next_grid, runs
from ..data.layout import halves
from .context import JUDOU_MARKS

SPACE = r"\空格{}"


def _cell(ctx, cell, pad=""):
    i = ctx.L.index(cell)
    post = "".join(m for m in ctx.L.after.get(i, ()) if m in JUDOU_MARKS) if ctx.opts.punct else ""
    return (cell, pad, ctx.glyph_tex(cell), post)


def _lane_items(ctx, cells, g):
    """一串同道的格 → (items, 下一格格号)；格号跳空处补 \\空格。"""
    items = []
    for c in cells:
        gc = grid_of(c["a"])
        items.append(_cell(ctx, c, SPACE * max(grid_dist(g, gc), 0)))
        g = next_grid(gc)
    return items, g


def column_tex(ctx, column):
    """一列 → 一行源码。"""
    cells = column.get("cells") or []
    if not cells:
        return ""
    first = grid_of(cells[0]["a"])
    head = rf"\缩进[{indent_of(first)}]" if indent_of(first) else ""
    body, g = [], first                        # g：下一格应在的格号
    for kind, rc in runs(cells):
        if kind == "jz":
            start = min(grid_of(c["a"]) for c in rc)
            body.append(SPACE * max(grid_dist(g, start), 0))
            right, _ = _lane_items(ctx, [c for c in rc if cell_lane(c) == "jz_r"], start)
            left, _ = _lane_items(ctx, [c for c in rc if cell_lane(c) == "jz_l"], start)
            body.append(r"\双列{\右小列{" + ctx.join(right) + r"}\左小列{" + ctx.join(left) + "}}")
            g = next_grid(max(grid_of(c["a"]) for c in rc))
        else:
            items, g = _lane_items(ctx, rc, g)
            txt = ctx.join(items)
            body.append(r"\单行夹注{" + txt + "}" if kind == "solo" else txt)
    return ctx.chapter_marker(cells) + head + "".join(body)


def render(ctx, layout):
    """一章 → 正文源码（不含文件头）。"""
    out = []
    ncol = layout.n_column
    for page, half, page_cols, mid in halves(ctx.ch.char, ctx.opts.pages, layout.spread_ncol):
        cols = {c["col"]: c for c in page_cols}
        last = max([ncol] + list(cols))
        out.append(f"% p{page['page']}{half}" + (f"（叶 {page['label']}）" if page.get("label") else "")
                   + ("（版心：" + "".join(x["c"] for c in mid for x in c.get("cells") or []) + "）" if mid else ""))
        for n in range(1, last + 1):
            col = cols.get(n)
            if col is None or col.get("kind") in ("blank", "figure"):
                out.append(SPACE)                  # 空列占一列（obeylines 下空行不出列）
            else:
                out.append(column_tex(ctx, col))
        out.append(r"\换半页")
    if out and out[-1] == r"\换半页":
        out.pop()                                  # 末页不再换半页，免得多出一张空页
    return "\n".join(out)
