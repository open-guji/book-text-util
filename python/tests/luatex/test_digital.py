"""digital：一列一行、缩进、夹注、句读、专名、版心标记、行内图、空列、换半页。"""
import copy
import unittest

from book_text_util.data.layout import PageLayout
from book_text_util.luatex import digital

from ..helpers import ctx, load_fixture

X = load_fixture("zixia.json")
NINE = PageLayout(9, 21, False)


class DigitalTest(unittest.TestCase):
    def test_columns(self):
        lines = digital.render(ctx(X, mode="digital"), NINE).splitlines()
        self.assertEqual(lines[0], "% p3")
        self.assertEqual(lines[1], "子夏易傳十一卷")
        # 低两格 → \缩进[2]；夹注右列先读；只出句读；跨列人名每列各包一段
        self.assertTrue(lines[2].startswith(r"\缩进[2]內府藏本，\双列{\右小列{舊本題"), lines[2])
        self.assertIn(r"\左小列{卜子夏撰}", lines[2])
        self.assertTrue(lines[2].endswith(r"\专名号{王弼}"), lines[2])
        self.assertEqual(lines[3], r"\缩进[2]\专名号{續文}；")
        self.assertEqual(lines[4], r"\缩进[1]國初諸家。")
        self.assertEqual(lines[5:], [r"\空格{}"] * 5)          # 一页补满 9 列
        self.assertNotIn(r"\换半页", "\n".join(lines))           # 末页不出 \换半页

    def test_no_punct_no_entity(self):
        tex = digital.render(ctx(X, mode="digital", punct=False, entity=False), NINE)
        self.assertNotIn("，", tex)
        self.assertNotIn(r"\专名号", tex)

    def test_two_pages(self):
        x = copy.deepcopy(X)
        p2 = copy.deepcopy(x["char"]["pages"][0])
        p2["page"] = 4
        for col in p2["columns"]:
            for c in col["cells"]:
                c["a"] = "4" + c["a"][1:]
                c.pop("u", None)
        x["char"]["pages"].append(p2)
        tex = digital.render(ctx(x, mode="digital", entity=False), NINE)
        self.assertEqual(tex.count(r"\换半页"), 1)
        self.assertIn("% p4", tex)

    def test_chapter_marker_and_figure(self):
        x = copy.deepcopy(X)
        x["punct"]["punctuations"].append(
            {"anchor": "3:1:1", "mark": "#", "kind": "heading", "pos": "before", "label": "卷一　經部一"})
        x["char"]["pages"][0]["columns"][3]["cells"][0]["fig"] = "f3-4-1"
        c = ctx(x, mode="digital", figures=True)
        c.figs = {"f3-4-1": "/x/fig/01/f3-4-1.png"}
        lines = digital.render(c, NINE).splitlines()
        # 一级标题所在列开头出 \章节标记：版心换卷名、叶码重起
        self.assertEqual(lines[1], r"\章节标记{卷一　經部一}子夏易傳十一卷")
        self.assertTrue(lines[4].startswith(r"\缩进[1]\行内图{/x/fig/01/f3-4-1.png}"), lines[4])
        c.figs = {}
        self.assertIn(r"\缺字{}", digital.render(c, NINE))       # 没有图文件出 □

    def test_place_marks(self):
        x = copy.deepcopy(X)
        x["entity"]["entities"][0]["type"] = "place"
        self.assertIn(r"\专名号{續文}", digital.render(ctx(x, mode="digital"), NINE))
        self.assertIn(r"\地名号{續文}", digital.render(ctx(x, mode="digital", place_marks="double"), NINE))


if __name__ == "__main__":
    unittest.main()
