"""夹注比正文密的列：逐列压进本列（\夹注[n-char-per-col=N]）。"""
import unittest

from book_text_util.luatex.full import _dense_rows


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


if __name__ == "__main__":
    unittest.main()
