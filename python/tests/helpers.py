"""测试共用：读样本、拼章、临时版本目录。"""
import copy
import json
import os
import tempfile

from book_text_util.data.volume import Chapter
from book_text_util.luatex.context import Ctx
from book_text_util.luatex.options import TexOptions

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures")
# 与 npm 包共用的小样本（npm/test/cases/*/input.json：char／punct／entity／fig）
CASES = os.path.join(HERE, "..", "..", "npm", "test", "cases")


def load_fixture(name):
    with open(os.path.join(FIXTURES, name), encoding="utf-8") as f:
        return json.load(f)


def chapter(x, *, punct=True, entity=True, norm=None, root=""):
    """样本 dict（char、punct、entity、fig）→ 挂好层的 Chapter（深拷贝，测试间互不影响）。"""
    x = copy.deepcopy(x)
    ch = Chapter(entry={"file": "01", "title": x.get("title", "")}, char=x["char"], punct=x.get("punct"),
                 entity=x.get("entity"), norm=norm, fig=x.get("fig"), root=root)
    ch.attach(punct=punct, entity=entity)
    return ch


def ctx(x, **opts):
    o = TexOptions(**opts)
    return Ctx(chapter(x, punct=o.punct or o.mode == "full", entity=o.entity), o)


def version_dir(chapters, book_id="x"):
    """临时版本目录：chapters = {"01": 样本 dict, …} → 路径（调用方负责清理，或让系统删 /tmp）。"""
    d = tempfile.mkdtemp(prefix="btu-")
    index = {"book_id": book_id, "source": {"license": "CC BY-SA 4.0"}, "chapters": []}
    for f, x in chapters.items():
        e = {"file": f, "title": x.get("title", f"第{f}章"), "char_file": f"{f}.char.json"}
        for layer in ("punct", "entity", "norm", "fig"):
            if x.get(layer) is not None:
                e[f"{layer}_file"] = f"{f}.{layer}.json"
        index["chapters"].append(e)
        for layer in ("char", "punct", "entity", "norm", "fig"):
            if x.get(layer) is not None:
                with open(os.path.join(d, f"{f}.{layer}.json"), "w", encoding="utf-8") as fh:
                    json.dump(x[layer], fh, ensure_ascii=False)
    with open(os.path.join(d, "index.json"), "w", encoding="utf-8") as fh:
        json.dump(index, fh, ensure_ascii=False)
    return d
