"""glyph：异体归一、简体。"""
import importlib.util
import unittest

from book_text_util.glyph import build_glyph_map, convert_text

from .helpers import load_fixture

X = load_fixture("zixia.json")


def has_opencc():
    return importlib.util.find_spec("opencc") is not None


class GlyphTest(unittest.TestCase):
    def test_orig(self):
        self.assertEqual(build_glyph_map(X["char"], None, "orig"), ({}, 0, 0))

    def test_norm(self):
        first = X["char"]["pages"][0]["columns"][0]["cells"][0]
        norm = {"items": [{"a": first["a"], "c": first["c"], "t": "孑"},
                          {"a": first["a"], "c": "不對", "t": "X"}]}          # 原字对不上的不改
        glyph, n_norm, n_simp = build_glyph_map(X["char"], norm, "norm")
        self.assertEqual((n_norm, n_simp), (1, 0))
        self.assertEqual(glyph[id(first)], "孑")

    @unittest.skipUnless(has_opencc(), "没装 opencc")
    def test_simp(self):
        glyph, _n, n_simp = build_glyph_map(X["char"], None, "simp")
        self.assertGreater(n_simp, 0)
        self.assertIn("续", glyph.values())
        self.assertEqual(convert_text("續文", "simp"), "续文")
        self.assertEqual(convert_text("續文", "norm"), "續文")


if __name__ == "__main__":
    unittest.main()
