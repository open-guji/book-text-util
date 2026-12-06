"""核对：拿造出来的 layout.json 测 digital 逐格、full 逐字。"""
import unittest

from book_text_util.data.layout import PageLayout
from book_text_util.luatex.verify import passed, verify_columns, verify_digital, verify_full

from ..helpers import chapter

CHAR = {"pages": [{"page": 1, "columns": [
    {"col": 1, "cells": [{"a": "1:1:1", "c": "天"}, {"a": "1:1:2", "c": "地"},
                         {"a": "1:1:3a", "c": "玄"}, {"a": "1:1:3b", "c": "黃"}]},
    {"col": 2, "cells": [{"a": "1:2:-1", "c": "聖"}]},
]}]}
NINE = PageLayout(9, 21, False)


def layout_json(chars, page_index=0):
    """[(列下标, 行下标, 字, 小列)] → luatex-cn 导出的 layout.json 形状。"""
    cols = {}
    for ci, r, ch, sub in chars:
        e = {"char": ch, "row_index": r}
        if sub:
            e["jiazhu"] = {"sub_col": sub}
        cols.setdefault(ci, []).append(e)
    return {"pages": [{"page_index": page_index,
                       "columns": [{"col_index": ci, "characters": v} for ci, v in cols.items()]}]}


GOOD = [(0, 0, "天", None), (0, 1, "地", None), (0, 2, "玄", 1), (0, 2, "黃", 2), (1, -1, "聖", None)]


class ColumnsTest(unittest.TestCase):
    """分段版逐列对齐原书。"""

    def test_aligned(self):
        r = verify_columns(chapter({"char": CHAR}), layout_json(GOOD + [(0, 3, "。", None)]), NINE)
        self.assertEqual((r["columns"], r["col_matched"], r["col_diffs"]), (2, 2, []))   # 句读不算

    def test_shifted_column(self):
        bad = GOOD[:4] + [(1, 0, "聖", None)]
        r = verify_columns(chapter({"char": CHAR}), layout_json(bad), NINE)
        self.assertEqual(r["col_matched"], 1)
        self.assertEqual(r["col_diffs"], [("1", 2, "起-1 聖", "起1 聖")])

    def test_leading_blank_halves(self):
        """章首两个空白半叶生成时略去：原书第 3 个半叶对版面第 1 个半叶。"""
        char = {"pages": [{"page": 1, "columns": []}, {"page": 2, "columns": []}] + CHAR["pages"]}
        r = verify_columns(chapter({"char": char}), layout_json(GOOD), NINE)
        self.assertEqual(r["col_matched"], 2)


class VerifyTest(unittest.TestCase):
    def test_digital_ok(self):
        r = verify_digital(chapter({"char": CHAR}), layout_json(GOOD), NINE)
        self.assertEqual((r["cells"], r["matched"], r["extra"]), (5, 5, 0))
        self.assertTrue(passed(r))

    def test_digital_shifted(self):
        bad = GOOD[:4] + [(1, 0, "聖", None)]                 # 抬头字落到第 1 格
        r = verify_digital(chapter({"char": CHAR}), layout_json(bad), NINE)
        self.assertEqual((r["matched"], r["extra"]), (4, 1))
        self.assertEqual(r["diffs"], [("1", 2, -1, None, "聖", None)])
        self.assertFalse(passed(r))

    def test_full(self):
        lj = layout_json([(0, 0, "天", None), (0, 1, "地", None), (0, 2, "。", None), (1, 0, "玄", None),
                          (1, 1, "黃", None), (1, 2, "聖", None)])
        r = verify_full(chapter({"char": CHAR}), lj, NINE)
        self.assertTrue(passed(r))                          # 多出标点不算
        lj["pages"][0]["columns"][0]["characters"].pop(0)
        r = verify_full(chapter({"char": CHAR}), lj, NINE)
        self.assertEqual(r["missing"], {"天": 1})


if __name__ == "__main__":
    unittest.main()
