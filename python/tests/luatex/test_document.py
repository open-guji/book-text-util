"""整份 .tex：文件头、标点模式、多章、目录、版式溢出、选项检查。"""
import shutil
import unittest

from book_text_util.luatex import TexOptions, build_tex

from ..helpers import load_fixture, version_dir

X = dict(load_fixture("zixia.json"), title="卷一")


class DocumentTest(unittest.TestCase):
    def setUp(self):
        self.d = version_dir({"01": X, "02": X})

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_digital_header(self):
        r = build_tex(self.d, "01", TexOptions(mode="digital", title="子夏易傳"))
        self.assertIn(r"\documentclass[四库全书彩色]{ltc-guji-digital}", r.tex)
        self.assertIn(r"\contentSetup{n-column=4, n-char-per-col=12}", r.tex)   # 从 char 量（只数写满接下列的列）
        self.assertIn(r"\句读模式", r.tex)
        self.assertIn(r"\title{子夏易傳}", r.tex)
        self.assertTrue(r.tex.endswith("\\end{正文}\n\\end{document}\n"))
        self.assertEqual(r.warnings, [])

    def test_full_punct_mode(self):
        r = build_tex(self.d, "01", TexOptions(mode="full", n_column=9, n_char=21))
        self.assertIn(r"\句读模式", r.tex)                    # 缺省：标点不占格
        self.assertIn("% punct: 句读（标点不占格）", r.tex)
        r = build_tex(self.d, "01", TexOptions(mode="full", punct_style="occupy"))
        self.assertIn(r"\正常标点模式", r.tex)

    def test_multi_chapter(self):
        r = build_tex(self.d, "all", TexOptions(mode="digital", n_column=9))
        self.assertEqual(len(r.chapters), 2)
        self.assertIn("% ===== 章 02：卷一 =====", r.tex)
        self.assertEqual(r.tex.count(r"\换半页"), 1)          # 各章从新的半叶起
        r = build_tex(self.d, "01-02", TexOptions(mode="full", toc=True))
        self.assertIn(r"\section{目錄}", r.tex)
        self.assertIn("% volume: 01～02（2 章）", r.tex)

    def test_overflow(self):
        r = build_tex(self.d, "01", TexOptions(mode="digital", n_column=3))
        self.assertEqual(r.overflow, ["01 p3 第4列（版式 3 列）"])

    def test_bad_option(self):
        with self.assertRaises(ValueError):
            TexOptions(mode="pdf")


if __name__ == "__main__":
    unittest.main()
