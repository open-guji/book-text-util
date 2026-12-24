"""夹注比正文密的列：逐列压进本列（\夹注[n-char-per-col=N]）。"""
import unittest

from book_text_util.data.layout import PageLayout
from book_text_util.luatex import full
from book_text_util.luatex.full import _dense_rows

from ..helpers import ctx


def _jz(s, e):
    return [{"a": f"1:1:{g}a"} for g in range(s, e + 1)]


class DenseRowsTest(unittest.TestCase):
    def test_normal_column_untouched(self):
        self.assertIsNone(_dense_rows(_jz(12, 20), 20))        # 末格没超每列字数

    def test_dense_column(self):
        # 脈經卷一 13 页：正文 11 格，夹注 12～24 格共 13 行，剩 9 个整格 → 20×13÷9 进一位 = 29
        self.assertEqual(_dense_rows(_jz(12, 24), 20), 29)

    def test_tail_main_after_note(self):
        # 史記 03 页 88 第 4 列：夹注 1～21 行，列底还跟着正文「韓徵」2 字 → 21 行压进 19 格，21×21÷19 进一位 = 24
        self.assertEqual(_dense_rows(_jz(1, 21), 21, tail=2), 24)
        self.assertIsNone(_dense_rows(_jz(1, 19), 21, tail=2))   # 夹注+列底正文刚好放得下

    def test_no_n_char(self):
        self.assertIsNone(_dense_rows(_jz(12, 24), None))


class SqueezeTest(unittest.TestCase):
    def test_squeeze_wrap(self):
        from book_text_util.luatex.full import _squeeze
        self.assertEqual(_squeeze("甲乙", 24), r"\样式[n-char-per-col=24]{甲乙}")
        self.assertEqual(_squeeze("甲乙", None), "甲乙")


def _col_sample(cells):
    """一页一列的样本：cells = [(格号字符串, 字)]。"""
    return {"title": "t", "char": {"pages": [{"page": 1, "columns": [
        {"col": 1, "cells": [{"a": f"1:1:{a}", "c": c} for a, c in cells]}]}]}}


class ColumnRenderTest(unittest.TestCase):
    """真书两类列（12-24 回放）的整段生成：夹注比正文密、超格列里夹着夹注。"""

    def test_dense_note_with_tail_main(self):
        # 史記卷三 88 页第 4 列：夹注 21 行（右 21、左 18 字）加列底正文「韓徵」（22、23 格），每列 21 字
        cells = [(f"{g}a", "甲") for g in range(1, 22)] + [(f"{g}b", "乙") for g in range(1, 19)]
        cells += [("22", "韓"), ("23", "徵")]
        tex = full.render(ctx(_col_sample(cells), mode="full"), PageLayout(1, 21, False))
        self.assertIn(r"\夹注[n-char-per-col=24]{", tex)          # 21 行压进 19 格
        self.assertTrue(tex.index("韓") > tex.index(r"\夹注"))     # 列底正文在夹注之后
        self.assertNotIn(r"\样式[n-char-per-col", tex)             # 夹注自己能放下，不整列压

    def test_squeezed_column_with_note_in_middle(self):
        # 脈經卷二 69 页第 5 列：正文 14 字 + 夹注 2 行（15、16 格）+ 正文 7 字，共 23 格压在 20 字列高里
        cells = [(str(g), "甲") for g in range(1, 15)] + [("15a", "一"), ("16a", "本"), ("15b", "云"), ("16b", "不")]
        cells += [(str(g), "乙") for g in range(17, 24)]
        tex = full.render(ctx(_col_sample(cells), mode="full"), PageLayout(1, 20, False))
        self.assertIn(r"\样式[n-char-per-col=24]{", tex)          # 整列压紧：N = 最大格号 23 + 1
        self.assertIn(r"\夹注[n-char-per-col=24]{", tex)
        self.assertEqual(tex.count(r"\样式[n-char-per-col=24]{"), 2)  # 夹注前后各一段正文


if __name__ == "__main__":
    unittest.main()
