"""full：分段、缩进、夹注合并、抬头、专名、标题样式、标点不占格／占格、目录。"""
import copy
import unittest

from book_text_util.data.layout import PageLayout
from book_text_util.luatex import full
from book_text_util.luatex.toc import toc_entries, toc_tex

from ..helpers import ctx, load_fixture

X = load_fixture("zixia.json")
NINE = PageLayout(9, 12, False)   # 样本第 2 列写满到第 12 格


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
        self.assertIn(r"內府藏本，\夹注{舊本題\空抬{}卜子夏撰}", tex)   # 右小列 3 字、左小列 4 字：右小列补一空格，引擎才劈在原处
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


def col(page, n, cells):
    """一列：cells = [(格位, 字)…]，格位如 "3"、"7a"。"""
    return {"col": n, "cells": [{"a": f"{page}:{n}:{g}", "c": c} for g, c in cells]}


def book(pages, breaks=(), headings=()):
    """pages = {页: [列…]}；breaks／headings：段末格、标题首格的 anchor。"""
    return {"char": {"pages": [{"page": p, "columns": cs} for p, cs in pages.items()]},
            "punct": {"punctuations": [{"anchor": a, "mark": "", "kind": "break"} for a in breaks] +
                      [{"anchor": a, "mark": m, "kind": "heading", "pos": "before"} for a, m in headings]},
            "entity": {"entities": []}}


SMALL = PageLayout(3, 4, False)      # 半叶 3 列、每列 4 字


class AlignTest(unittest.TestCase):
    """分段版要与原书逐列对齐：空列、空半叶、列中分段、没写满就换列、列首留空、超格列、标题缩进。"""

    def test_gap_tex(self):
        self.assertEqual(full.gap_tex((0, 1), (0, 2), 3), [])                     # 紧接下一列
        self.assertEqual(full.gap_tex((0, 1), (0, 3), 3), [full.BLANK_COLUMN])    # 中间空一列
        self.assertEqual(full.gap_tex((0, 2), (1, 1), 3), [r"\换半页"])          # 半叶末空列
        self.assertEqual(full.gap_tex((0, 3), (1, 1), 3), [])                     # 上半叶写满
        self.assertEqual(full.gap_tex((0, 3), (2, 2), 3),                         # 空一个半叶，再空一列
                         [full.BLANK_COLUMN, r"\换半页", full.BLANK_COLUMN])

    def test_blank_half_and_columns(self):
        x = book({1: [col(1, 1, [("1", "甲"), ("2", "乙")])],
                  2: [col(2, 2, [("1", "丙")])]},
                 breaks=["1:1:2", "2:2:1"])
        tex = full.render(ctx(x, mode="full"), SMALL)
        self.assertEqual(tex.count(r"\换半页"), 1)
        self.assertEqual(tex.count("% 空列"), 1)
        self.assertLess(tex.index(r"\换半页"), tex.index("丙"))

    def test_mid_column_break_runs_on(self):
        """列中分段、同列后面还有字：原书接排，接到本段、列末再分段。"""
        x = book({1: [col(1, 1, [("1", "甲"), ("2", "乙"), ("3", "丙"), ("4", "丁")]),
                      col(1, 2, [("1", "戊")])]},
                 breaks=["1:1:2", "1:1:4", "1:2:1"])
        paras = full.paragraphs(ctx(x, mode="full"), SMALL)
        self.assertEqual(["".join(c["c"] for _col, cs in p["cols"] for c in cs) for p in paras], ["甲乙丙丁", "戊"])

    def test_break_inside_name_warns(self):
        x = book({1: [col(1, 1, [("1", "知"), ("2", "魏"), ("3", "了"), ("4", "翁")])]}, breaks=["1:1:2", "1:1:4"])
        x["entity"]["entities"] = [{"id": "e1", "type": "people", "text": "魏了翁",
                                    "anchor": {"start": "1:1:2", "end": "1:1:4"}}]
        c = ctx(x, mode="full")
        full.paragraphs(c, SMALL)
        self.assertTrue(any("魏了翁" in w for w in c.L.warn))

    def test_short_column_forces_break(self):
        """上一列没写满就换列（表文在抬头字前提行）：另起一列，定起格。"""
        x = book({1: [col(1, 1, [("2", "甲"), ("3", "乙"), ("4", "丙")]),
                      col(1, 2, [("2", "丁"), ("3", "戊")]),
                      col(1, 3, [("2", "己"), ("3", "庚"), ("4", "辛")])]},
                 breaks=["1:3:4"])
        tex = full.render(ctx(x, mode="full"), SMALL)
        self.assertIn(r"丙丁戊\抬头[-1]己", tex)

    def test_lower_column_start_padded(self):
        x = book({1: [col(1, 1, [("2", "甲"), ("3", "乙"), ("4", "丙")]),
                      col(1, 2, [("3", "丁"), ("4", "戊")]),
                      col(1, 3, [("2", "己"), ("3", "庚"), ("4", "辛")]),
                      col(1, 4, [("2", "壬")])]},
                 breaks=["1:4:2"])
        tex = full.render(ctx(x, mode="full"), PageLayout(5, 4, False))
        self.assertIn(r"丙\空抬{}丁戊", tex)

    def test_overfull_column_textbox(self):
        x = book({1: [col(1, 1, [("1", "甲"), ("2", "乙"), ("3", "丙"), ("4", "丁"), ("5", "戊")])]},
                 breaks=["1:1:5"])
        c = ctx(x, mode="full")
        tex = full.render(c, SMALL)
        self.assertIn(r"\填充文本框[4]{甲乙丙丁戊}", tex)
        self.assertEqual(len(c.overfull), 1)

    def test_section_indent_measured(self):
        x = book({1: [col(1, 1, [("2", "易"), ("3", "類")]), col(1, 2, [("3", "甲")])]},
                 breaks=["1:1:3", "1:2:1"], headings=[("1:1:2", "##")])
        tex = full.render(ctx(x, mode="full"), SMALL)
        self.assertIn("\\sectionSetup{section-indent=1}\n\\section{易類}", tex)


if __name__ == "__main__":
    unittest.main()
