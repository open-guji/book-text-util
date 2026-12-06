"""与 npm 包共用的小样本（npm/test/cases/*/input.json）逐字节比对 .tex 标准答案（tests/golden/<样本>/）。

改了生成规则：跑 `python3 tests/update_golden.py` 重出答案，在 PR 里看 .tex 的改动是否都是预期的。
"""
import os
import unittest

from .. import update_golden


class CasesTest(unittest.TestCase):
    def test_golden(self):
        cases = update_golden.cases()
        self.assertGreater(len(cases), 5)
        for name in cases:
            for fname, tex in update_golden.render_case(name).items():
                with self.subTest(case=name, file=fname):
                    path = os.path.join(update_golden.GOLDEN, name, fname)
                    with open(path, encoding="utf-8") as f:
                        self.assertEqual(tex, f.read(), f"{name}/{fname} 与标准答案不同；预期的改动请跑 update_golden.py")


if __name__ == "__main__":
    unittest.main()
