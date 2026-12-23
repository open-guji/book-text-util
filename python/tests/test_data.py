"""data：格位、版式、版本目录、标点专名挂格、书名。"""
import json
import os
import shutil
import tempfile
import unittest

from book_text_util.data import (Layers, cell_lane, detect_layout, format_pages, grid_dist, halves, indent_of,
                                 layout_overflow, parse_key, parse_pages, runs)
from book_text_util.data.bookindex import book_title
from book_text_util.data.cells import FormatError
from book_text_util.data.volume import VersionDir

from .helpers import load_fixture, version_dir

X = load_fixture("zixia.json")


def spread_page(n=19):
    return {"page": 1, "columns": [{"col": k, "cells": [{"a": f"1:{k}:1", "c": "字", "u": k}]}
                                   for k in range(1, n + 1)]}


class CellsTest(unittest.TestCase):
    def test_key(self):
        self.assertEqual(parse_key("7:1:3a"), (7, 1, 3, "a"))
        self.assertEqual(parse_key("7:1:-1"), (7, 1, -1, ""))
        self.assertEqual(parse_key("17:1:5ba"), (17, 1, 5, "ba"))          # 夹注嵌套小注（char v0.7）
        self.assertEqual(cell_lane({"a": "17:1:5ba"}), "jz_l")             # 嵌套小注按外层那一行算
        self.assertEqual(cell_lane({"a": "17:1:6aa"}), "jz_r")
        with self.assertRaises(FormatError):
            parse_key("7:1:0")

    def test_grid(self):
        self.assertEqual(grid_dist(-1, 2), 2)          # 没有第 0 格：-1 之后是 1
        self.assertEqual(grid_dist(1, 4), 3)
        self.assertEqual([indent_of(g) for g in (1, 3, -1)], [0, 2, -1])

    def test_lane_and_runs(self):
        cells = X["char"]["pages"][0]["columns"][1]["cells"]
        self.assertEqual(cell_lane(cells[4]), "jz_r")
        self.assertEqual([k for k, _ in runs(cells)], ["main", "jz", "main"])
        # b 之后又来 a：另起一段夹注
        cs = [{"a": "1:1:1a", "c": "甲"}, {"a": "1:1:1b", "c": "乙"}, {"a": "1:1:2a", "c": "丙"}]
        self.assertEqual([len(r) for _k, r in runs(cs)], [2, 1])


class LayoutTest(unittest.TestCase):
    def test_detect(self):
        lay = detect_layout(X["char"])
        self.assertFalse(lay.spread)
        lay = detect_layout({"pages": [spread_page()]})
        self.assertEqual((lay.n_column, lay.n_char, lay.spread), (9, 1, True))

    def test_detect_full_columns_only(self):
        """只数写满接下列的列：短列（标题、段末、目录条目）多也量得准。"""
        cols = [{"col": 1, "cells": [{"a": f"1:1:{g}", "c": "甲"} for g in range(1, 6)]}] + \
               [{"col": n, "cells": [{"a": f"1:{n}:1", "c": "乙"}]} for n in range(2, 5)]
        char = {"pages": [{"page": 1, "columns": cols}]}
        self.assertEqual(detect_layout(char).n_char, 1)
        lay = detect_layout(char, continued=lambda c: c["a"] == "1:1:5")
        self.assertEqual((lay.n_char, lay.n_char_share), (5, 1.0))

    def test_halves(self):
        hs = list(halves({"pages": [spread_page()]}, None, 9))
        self.assertEqual([h[1] for h in hs], ["a", "b"])
        self.assertEqual([c["col"] for c in hs[1][2]], list(range(1, 10)))   # 左半叶列号从 1 起
        self.assertEqual([c["col"] for c in hs[0][3]], [10])                  # 版心列

    def test_overflow(self):
        self.assertEqual(layout_overflow({"pages": [spread_page()]}, 9, None, 9), [])
        self.assertEqual(layout_overflow({"pages": [spread_page(10)]}, 9), ["p1 第10列（版式 9 列）"])

    def test_pages(self):
        self.assertEqual(parse_pages("1-3,7"), {1, 2, 3, 7})
        self.assertIsNone(parse_pages(""))
        self.assertEqual(format_pages({1, 2, 3, 7, 9, 10}), "1-3,7,9-10")


class LayersTest(unittest.TestCase):
    def test_attach(self):
        L = Layers(X["char"], X["punct"], X["entity"])
        self.assertEqual(L.warn, [])
        self.assertEqual(len(L.breaks), 1)
        i = next(i for i, c in enumerate(L.cells) if c["a"] == "3:2:6")
        self.assertEqual(L.after[i], ["，"])
        self.assertEqual(len({k for k, _e in L.ent_of.values()}), 1)

    def test_u_wins_over_anchor(self):
        char = {"pages": [{"page": 1, "columns": [{"col": 1, "cells": [
            {"a": "1:1:1", "c": "甲", "u": 10}, {"a": "1:1:2", "c": "乙", "u": 11}]}]}]}
        L = Layers(char, {"punctuations": [{"u": 11, "anchor": "1:1:1", "mark": "。"}]})
        self.assertEqual(dict(L.after), {1: ["。"]})

    def test_missing_anchor_warns(self):
        L = Layers(X["char"], {"punctuations": [{"anchor": "9:9:9", "mark": "。"}]})
        self.assertEqual(len(L.warn), 1)


class VersionDirTest(unittest.TestCase):
    def setUp(self):
        self.d = version_dir({"01": X, "02": X, "03": X})
        p = os.path.join(self.d, "index.json")
        with open(p, encoding="utf-8") as f:
            idx = json.load(f)
        idx["chapters"].append({"file": "04"})          # 没有 char 的章
        with open(p, "w", encoding="utf-8") as f:
            json.dump(idx, f)

    def tearDown(self):
        shutil.rmtree(self.d)

    def test_select(self):
        vd = VersionDir(self.d)
        self.assertEqual([c["file"] for c in vd.select("all")], ["01", "02", "03"])
        self.assertEqual([c["file"] for c in vd.select("01-02,03")], ["01", "02", "03"])
        with self.assertRaises(KeyError):
            vd.select("04")

    def test_load(self):
        vd = VersionDir(self.d)
        ch = vd.load(vd.select("02")[0])
        self.assertEqual(ch.file, "02")
        self.assertIsNotNone(ch.punct)
        self.assertIsNone(ch.norm)
        self.assertEqual(vd.license, "CC BY-SA 4.0")


class BookTitleTest(unittest.TestCase):
    def test_book_index(self):
        root = tempfile.mkdtemp()
        try:
            d = os.path.join(root, "Book", "g", "z", "k")
            os.makedirs(d)
            with open(os.path.join(d, "96mid1ogzk-某書.json"), "w", encoding="utf-8") as f:
                json.dump({"title": "某書"}, f, ensure_ascii=False)
            self.assertEqual(book_title("96mid1ogzk", root), "某書")
            self.assertEqual(book_title("nothere", root), "")
        finally:
            shutil.rmtree(root)


if __name__ == "__main__":
    unittest.main()
