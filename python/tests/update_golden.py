#!/usr/bin/env python3
"""重出 .tex 标准答案：npm/test/cases/<样本>/input.json → tests/golden/<样本>/{digital,full,full-occupy}.tex。

    cd python && PYTHONPATH=src python3 tests/update_golden.py
"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from book_text_util.luatex import TexOptions, build_tex  # noqa: E402

CASES = os.path.join(HERE, "..", "..", "npm", "test", "cases")
GOLDEN = os.path.join(HERE, "golden")
VARIANTS = {
    "digital.tex": dict(mode="digital"),
    "full.tex": dict(mode="full"),                              # 缺省：标点不占格
    "full-occupy.tex": dict(mode="full", punct_style="occupy"),  # 标点各占一格
}


def cases():
    return sorted(d for d in os.listdir(CASES) if os.path.isfile(os.path.join(CASES, d, "input.json")))


def render_case(name):
    """→ {文件名: .tex}。样本写进临时版本目录再走 build_tex，与真用法同路。"""
    with open(os.path.join(CASES, name, "input.json"), encoding="utf-8") as f:
        x = json.load(f)
    d = tempfile.mkdtemp(prefix="btu-case-")
    try:
        entry = {"file": "001", "title": name, "char_file": "001.char.json"}
        for layer in ("char", "punct", "entity", "fig"):
            if x.get(layer) is not None:
                entry[f"{layer}_file"] = f"001.{layer}.json"
                with open(os.path.join(d, f"001.{layer}.json"), "w", encoding="utf-8") as f:
                    json.dump(x[layer], f, ensure_ascii=False)
        with open(os.path.join(d, "index.json"), "w", encoding="utf-8") as f:
            json.dump({"book_id": "case", "chapters": [entry]}, f, ensure_ascii=False)
        return {fname: build_tex(d, "001", TexOptions(title="樣本", n_column=9, n_char=21, **kw)).tex
                for fname, kw in VARIANTS.items()}
    finally:
        shutil.rmtree(d)


def main():
    for name in cases():
        os.makedirs(os.path.join(GOLDEN, name), exist_ok=True)
        for fname, tex in render_case(name).items():
            with open(os.path.join(GOLDEN, name, fname), "w", encoding="utf-8", newline="\n") as f:
                f.write(tex)
        print(name)


if __name__ == "__main__":
    main()
