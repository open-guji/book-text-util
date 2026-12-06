"""full：分段、缩进、夹注合并、抬头、专名、标题样式、标点不占格／占格、目录。"""
import copy
import unittest

from book_text_util.data.layout import PageLayout
from book_text_util.luatex import full
from book_text_util.luatex.toc import toc_entries, toc_tex

from ..helpers import ctx, load_fixture

X = load_fixture("zixia.json")
NINE = PageLayout(9, 21, False)


def with_quotes():
    """加一对引号、一个书名号：检查不占格时只留句读。"""
    x = copy.deepcopy(X)
    x["punct"]["punctuations"] += [
        {"anchor": "3:2:3", "mark": "「", "kind": "point", "pos": "before"},
        {"anchor": "3:2:5", "mark": "」", "kind": "point", "pos": "after"},
    ]
    return x


class FullTest(unittest.TestCase):
    def test_paragraphs(self):
        tex = full.render(ctx(X, mode="full"), NINE)
        self.assertIn("子夏易傳十一卷%", tex)
        self.assertIn(r"\begin{段落}[indent=2]", tex)
        # 夹注合成一条；跨列的专名不断开；提一格的列出 \抬头
        self.assertIn(r"內府藏本，\夹注{舊本題卜子夏撰}", tex)
        self.assertIn(r"\专名号{王弼續文}；", tex)
        self.assertIn(r"\抬头[-1]國初諸家。", tex)

    def test_punct_not_occupy_by_default(self):
        """古籍标点不占格：缺省只出句读，引号等去掉（文件头是 \\句读模式）。"""
        tex = full.render(ctx(with_quotes(), mode="full"), NINE)
        self.assertNotIn("「", tex)
        self.assertNotIn("」", tex)
        self.assertIn("內府藏本，", tex)

    def test_punct_occupy(self):
        tex = full.render(ctx(with_quotes(), mode="full", punct_style="occupy"), NINE)
        self.assertIn("「內府藏」本，", tex)

    def test_no_entity(self):
        tex = full.render(ctx(X, mode="full", entity=False), NINE)
        self.assertIn("王弼續文；", tex)

    def test_heading_style(self):
        x = copy.deepcopy(X)
        x["punct"]["punctuations"].append({"anchor": "3:1:1", "mark": "##", "kind": "heading", "pos": "before"})
        self.assertIn(r"\section{子夏易傳十一卷}", full.render(ctx(x, mode="full"), NINE))
        self.assertNotIn(r"\section", full.render(ctx(x, mode="full", heading_style="paragraph"), NINE))

    def test_book_brackets(self):
        x = copy.deepcopy(X)
        x["entity"]["entities"][0]["type"] = "work"
        x["punct"]["punctuations"] += [
            {"anchor": "3:2:11", "mark": "《", "kind": "point", "pos": "before"},
            {"anchor": "3:3:4", "mark": "》", "kind": "point", "pos": "after"}]
        wavy = full.render(ctx(x, mode="full", punct_style="occupy"), NINE)
        self.assertIn(r"\书名号{王弼續文}", wavy)
        self.assertNotIn("《", wavy)
        both = full.render(ctx(x, mode="full", punct_style="occupy", book_marks="both"), NINE)
        self.assertIn("《", both)

    def test_toc(self):
        x = copy.deepcopy(X)
        x["punct"]["punctuations"].append(
            {"anchor": "3:1:1", "mark": "#", "kind": "heading", "pos": "before", "label": "卷一"})
        tex = toc_tex([ctx(x, mode="full")])
        self.assertIn(r"\section{目錄}", tex)
        self.assertIn(r"\begin{段落}[indent=0]卷一%", tex)


if __name__ == "__main__":
    unittest.main()


class HeadingLabelTest(unittest.TestCase):
    """一级标题没有 label 时从标题字推卷名（全唐文这类）；目录本身的条目不进目录页。"""

    def make(self):
        x = copy.deepcopy(X)
        x["punct"]["punctuations"] = [p for p in x["punct"]["punctuations"] if p["kind"] != "break"] + [
            {"anchor": "3:1:1", "mark": "#", "kind": "heading", "pos": "before"},
            {"anchor": "3:1:7", "mark": "", "kind": "break"},
            {"anchor": "3:2:3", "mark": "##", "kind": "heading", "pos": "before"},
            {"anchor": "3:2:6", "mark": "", "kind": "break"}]
        return x

    def test_label_from_text(self):
        c = ctx(self.make(), mode="full")
        c.book_title = "子夏易傳"
        i = c.L.index(c.ch.char["pages"][0]["columns"][0]["cells"][0])
        self.assertEqual(c.volume_label(i), "十一卷")             # 去掉书名
        c.book_title = "某書"
        self.assertEqual(c.volume_label(i), "卷")                 # 不以书名开头：取「卷」字起
        self.assertIn(r"\章节标记{卷}", full.render(c, NINE))

    def test_catalog_not_in_toc(self):
        x = self.make()
        x["char"]["pages"][0]["columns"][0]["cells"][-1]["c"] = "錄"
        x["char"]["pages"][0]["columns"][0]["cells"][-2]["c"] = "目"
        c = ctx(x, mode="full")
        self.assertTrue(c.is_catalog(0))
        self.assertEqual(toc_entries(c), [])                      # 「…目錄」下的条目不进目录页
        c2 = ctx(self.make(), mode="full")
        self.assertEqual([lvl for lvl, _t in toc_entries(c2)], [1, 2])
        self.assertEqual(toc_entries(c2, depth=1), [(1, "卷")])
