#!/usr/bin/env python3
"""用 Python 接口生成 .tex：四库总目卷一前 4 叶，full 版（标点不占格）与 digital 版。

    PYTHONPATH=src python3 examples/api_example.py <book-text>/Book/g/z/k/96mid1ogzk/default out/
"""
import os
import sys

from book_text_util.luatex import TexOptions, build_tex
from book_text_util.data import parse_pages


def main(version_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    for mode in ("digital", "full"):
        r = build_tex(version_dir, "02", TexOptions(mode=mode, pages=parse_pages("1-4"), place_marks="double",
                                                  title="欽定四庫全書總目"))
        path = os.path.join(out_dir, f"{mode}.tex")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(r.tex)
        print(path, f"版式 {r.layout.n_column}×{r.layout.n_char}", f"警告 {len(r.warnings)} 条")


if __name__ == "__main__":
    main(*sys.argv[1:3])
