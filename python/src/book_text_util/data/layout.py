"""版式：半叶列数、每列字数、对开扫描图；按读序逐半叶；版式溢出检查。"""
from __future__ import annotations

import collections
from dataclasses import dataclass

from .cells import grid_of


@dataclass
class PageLayout:
    n_column: int = 9          # 半叶列数
    n_char: int = 21           # 每列字数
    spread: bool = False       # 一张扫描图是整个对开叶（右半叶＋版心＋左半叶）
    n_char_share: float = 1.0  # 量每列字数时众数所占比例（detect_layout 填）

    @property
    def spread_ncol(self):
        """拆对开叶时的半叶列数；不拆为 None。"""
        return self.n_column if self.spread else None


def column_lengths(char, continued=None):
    """各列末格格号的计数。continued(格) → 该格后面不分段：给了就只数「文字接到下一列」的列（写满的列），
    标题、段末、目录条目之类的短列不算，量每列字数更准。"""
    grids = collections.Counter()
    for page in char.get("pages") or []:
        for c in page.get("columns") or []:
            cells = c.get("cells") or []
            if cells and (continued is None or continued(cells[-1])):
                grids[max(grid_of(x["a"]) for x in cells)] += 1
    return grids


def detect_layout(char, continued=None):
    """从 char 量版式：每半叶列数取各页最大列号的众数，每列字数取各列末格格号的众数（见 column_lengths）。
    一张扫描图是整个对开叶（列数为奇数且 ≥ 15，如 19 = 9 + 版心 + 9）时 spread，半叶列数 = (列数-1)/2。
    返回的 PageLayout 另带 n_char_share：众数占所数列的比例，低（如两三截排的目录卷）说明本章量不准。"""
    ncols = collections.Counter()
    for page in char.get("pages") or []:
        cs = [c["col"] for c in page.get("columns") or [] if c.get("cells")]
        if cs:
            ncols[max(cs)] += 1
    grids = column_lengths(char, continued)
    if continued is not None and not grids:
        grids = column_lengths(char)
    ncol = ncols.most_common(1)[0][0] if ncols else 9
    nchar, top = grids.most_common(1)[0] if grids else (21, 1)
    share = top / sum(grids.values()) if grids else 0.0
    if ncol >= 15 and ncol % 2 == 1:
        lay = PageLayout((ncol - 1) // 2, nchar, True)
    else:
        lay = PageLayout(ncol, nchar, False)
    lay.n_char_share = share
    return lay


def halves(char, pages=None, spread_ncol=None):
    """按读序逐半叶：(扫描页, 半叶标记, 该半叶的列（列号从 1 起）, 版心列)。
    spread_ncol：一张扫描图是整个对开叶时的半叶列数——右半叶第 1～n 列，第 n+1 列是版心，左半叶第 n+2～2n+1 列。"""
    for page in char.get("pages") or []:
        if pages and page["page"] not in pages:
            continue
        cols = page.get("columns") or []
        if not spread_ncol:
            yield page, "", cols, []
            continue
        n = spread_ncol
        yield page, "a", [c for c in cols if c["col"] <= n], [c for c in cols if c["col"] == n + 1]
        yield page, "b", [dict(c, col=c["col"] - n - 1) for c in cols if c["col"] > n + 1], []


def layout_overflow(char, ncol, pages=None, spread_ncol=None):
    """版式溢出：某半叶的列数多于 ncol（多是 char 列号标错，少数是原书本就挤了一列）。
    digital 版面每半叶只有 ncol 列，多出的列会挤到下一半叶，核对对不上。
    （某列格号大于每列字数不算：职名表之类两截排的页格号另计，版面照样放得下。）
    → ["p100 第10列（版式 9 列）", …]"""
    out = []
    for page, half, cols, _mid in halves(char, pages, spread_ncol):
        over = sorted({c["col"] for c in cols if c.get("cells") and c["col"] > ncol})
        if over:
            out.append(f"p{page['page']}{half} 第{'、'.join(map(str, over))}列（版式 {ncol} 列）")
    return out
