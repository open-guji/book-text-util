from __future__ import annotations

from ..data.cells import is_box

SCRIPTS = {"orig": "", "norm": "通行繁体（异体归一）", "simp": "简体（异体归一＋OpenCC t2s）"}


def _opencc():
    try:
        from opencc import OpenCC            # pip install opencc
    except ImportError as e:                 # pragma: no cover
        raise SystemExit("出简体要装 opencc：pip install opencc（或 pip install 'book-text-util[simp]'）") from e
    return OpenCC("t2s")


def build_glyph_map(char, norm, script):
    """→ ({id(格): 改出的字}, 异体归一格数, 简化格数)。
    - norm：照 norm.json 的异体 → 通行字（按 u，没有 u 退回格位 a；原字 c 要对得上）；
    - simp：先异体归一，再 OpenCC t2s。按列整串转换（词组更准），转换前后字数相同才逐格对回，
      否则逐字转换。"""
    glyph = {}
    if script == "orig":
        return glyph, 0, 0
    cells = [c for p in char.get("pages") or [] for col in p.get("columns") or [] for c in col.get("cells") or []]
    by_u = {c["u"]: c for c in cells if "u" in c}
    by_a = {c["a"]: c for c in cells}
    n_norm = n_simp = 0
    for it in (norm or {}).get("items") or []:
        c = by_u.get(it.get("u")) or by_a.get(it.get("a"))
        if c is not None and c.get("c") == it.get("c") and it.get("t") and c.get("fig") is None:
            glyph[id(c)] = it["t"]
            n_norm += 1
    if script != "simp":
        return glyph, n_norm, 0
    cc = _opencc()
    for page in char.get("pages") or []:
        for column in page.get("columns") or []:
            cs = [c for c in column.get("cells") or [] if not is_box(c)]
            src = [glyph.get(id(c), c["c"]) for c in cs]
            whole = cc.convert("".join(src))
            per = list(whole) if len(whole) == len("".join(src)) and all(len(x) == 1 for x in src) else None
            for k, c in enumerate(cs):
                t = per[k] if per else cc.convert(src[k])
                if t != src[k]:
                    glyph[id(c)] = t
                    n_simp += 1
    return glyph, n_norm, n_simp


def convert_text(s, script):
    """标题、书名等元数据跟着转简体（通行繁体不动：norm 只挂在格上）。"""
    if script != "simp" or not s:
        return s
    return _opencc().convert(s)
