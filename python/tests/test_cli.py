"""命令行：gen 写文件、verify 退出码。"""
import contextlib
import io
import os
import shutil
import tempfile
import unittest

from book_text_util.cli import main

from .helpers import load_fixture, version_dir

X = load_fixture("zixia.json")


class CliTest(unittest.TestCase):
    def setUp(self):
        self.d = version_dir({"01": X})
        self.out = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d)
        shutil.rmtree(self.out)

    def run_cli(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            rc = main(list(args))
        return rc, buf.getvalue()

    def test_gen(self):
        for mode in ("digital", "full"):
            p = os.path.join(self.out, f"{mode}.tex")
            rc, out = self.run_cli("luatex", "gen", self.d, "--chapter", "01", "--mode", mode, "--title", "書",
                                   "-o", p)
            self.assertEqual(rc, 0)
            self.assertIn("写出", out)
            with open(p, encoding="utf-8") as f:
                self.assertIn(r"\begin{document}", f.read())

    def test_verify_fails_on_empty_layout(self):
        lj = os.path.join(self.out, "x-layout.json")
        with open(lj, "w", encoding="utf-8") as f:
            f.write('{"pages": []}')
        rc, out = self.run_cli("luatex", "verify", self.d, "--chapter", "01", "--mode", "digital", lj)
        self.assertEqual(rc, 1)
        self.assertIn("格位核对", out)


if __name__ == "__main__":
    unittest.main()
