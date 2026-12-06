"""核对：编译出来的版面（luatex-cn `ENABLE_EXPORT=1` 导出的 `*-layout.json`）与 char 比。

- digital：逐格比——每个字是否落在 char 记的页、列、格、夹注小列上。
- full：重排，格位不比；字做多重集比较，一字不能少，多出的只能是标点。
"""
from __future__ import annotations

import collections
import unicodedata

from ..data.cells import BOX, is_box, parse_key
from ..data.layout import halves


def _want_char(chapter, cell):
    return BOX if is_box(cell) else chapter.glyph.get(id(cell), cell["c"])


def verify_digital(chapter, layout_json, layout, *, pages=None, skip_fig=False):
    """→ {"cells": 总格数, "matched": 对上的格数, "extra": 版面多出的格数, "diffs": 前 20 处差异}。
    差异：(半叶, 列, 格, 小列, char 的字, 版面的字)。版心列、U+3000 占位不算。"""
    ncol = layout.n_column
    want = {}
    seq = list(halves(chapter.char, pages, layout.spread_ncol))
    for k, (_page, _half, page_cols, _mid) in enumerate(seq):
        for col in page_cols:
            for c in col.get("cells") or []:
                if skip_fig and c.get("fig") is not None:
                    continue                               # 行内图在 layout 里没有字
                _p, _c, g, ab = parse_key(c["a"])
                sub = {"a": 1, "b": 2}.get(ab)
                if c.get("lane") == "solo":
                    sub = 1                                # 单行夹注在 luatex-cn 版面里记作右小列
                want[(k, col["col"], g, sub)] = _want_char(chapter, c)
    got = {}
    for sp in layout_json.get("pages") or []:
        for col in sp.get("columns") or []:
            ci = col["col_index"]
            if ci == ncol:
                continue                                   # 版心
            k = 2 * sp["page_index"] + (0 if ci < ncol else 1)
            cno = ci + 1 if ci < ncol else ci - ncol
            for ch in col.get("characters") or []:
                if ch["char"] == "　":
                    continue
                r = ch["row_index"]
                g = r + 1 if r >= 0 else r
                sub = (ch.get("jiazhu") or {}).get("sub_col")
                got[(k, cno, g, sub)] = ch["char"]
    ok = sum(1 for key, v in want.items() if got.get(key) == v)
    diffs = [(f"{seq[key[0]][0]['page']}{seq[key[0]][1]}",) + key[1:] + (v, got.get(key))
             for key, v in want.items() if got.get(key) != v]
    return {"cells": len(want), "matched": ok, "extra": sum(1 for key in got if key not in want), "diffs": diffs[:20]}


def verify_full(chapter, layout_json, layout, *, pages=None, skip_fig=False):
    """→ {"chars": char 字数, "missing": {字: 缺几个}, "extra": {字: 多几个（非标点）}}。按 NFC 比。"""
    want = collections.Counter()
    for _page, _half, page_cols, _mid in halves(chapter.char, pages, layout.spread_ncol):
        for col in page_cols:
            for c in col.get("cells") or []:
                if skip_fig and c.get("fig") is not None:
                    continue
                want[unicodedata.normalize("NFC", _want_char(chapter, c))] += 1
    got = collections.Counter()
    for sp in layout_json.get("pages") or []:
        for col in sp.get("columns") or []:
            for ch in col.get("characters") or []:
                got[unicodedata.normalize("NFC", ch["char"])] += 1
    missing = want - got
    extra = {k: v for k, v in (got - want).items()
             if not unicodedata.category(k[0]).startswith("P") and k not in ("　", " ")}
    return {"chars": sum(want.values()), "missing": dict(missing), "extra": extra}


def passed(result):
    if "cells" in result:
        return result["matched"] == result["cells"] and not result["extra"]
    return not result["missing"] and not result["extra"]
