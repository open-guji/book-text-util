"""一个版本目录（book-text `Book/<c1>/<c2>/<c3>/<id>/<版本>/`）与它的各章。"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field

from .layers import Layers


def _load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def parse_pages(spec):
    """"1-36,40" → {1,…,36,40}；空 → None（全部）。"""
    if not spec:
        return None
    out = set()
    for part in str(spec).split(","):
        if "-" in part:
            a, b = part.split("-")
            out.update(range(int(a), int(b) + 1))
        elif part.strip():
            out.add(int(part))
    return out


def format_pages(pages):
    """{1,…,36,40} → "1-36,40"（parse_pages 的反过程）。"""
    if not pages:
        return ""
    xs, out = sorted(pages), []
    lo = prev = xs[0]
    for x in xs[1:] + [None]:
        if x is not None and x == prev + 1:
            prev = x
            continue
        out.append(str(lo) if lo == prev else f"{lo}-{prev}")
        if x is not None:
            lo = prev = x
    return ",".join(out)


@dataclass
class Chapter:
    """一章（一册）：index.json 的章条目和读进来的各层。"""
    entry: dict
    char: dict
    punct: dict | None = None
    entity: dict | None = None
    norm: dict | None = None
    fig: dict | None = None
    root: str = ""                       # 版本目录，解析 fig 的图文件路径用
    layers: Layers | None = None
    glyph: dict = field(default_factory=dict)   # id(格) → 改出的字（字形转换）

    @property
    def file(self):
        return self.entry.get("file")

    @property
    def title(self):
        return self.entry.get("title") or ""

    def attach(self, *, punct=True, entity=True):
        """挂标点、专名（不要的层传 False）。"""
        self.layers = Layers(self.char, self.punct if punct else None, self.entity if entity else None)
        return self.layers

    def figure_paths(self):
        """fig id → 图文件绝对路径（文件存在的才算）。"""
        out = {}
        for f in (self.fig or {}).get("figures") or []:
            path = os.path.join(self.root, f.get("file") or "")
            if f.get("file") and os.path.exists(path):
                out[f["id"]] = os.path.abspath(path).replace(os.sep, "/")
        return out


class VersionDir:
    """book-text 一个版本目录：`index.json` ＋ 各章 `NNN.char.json`、`.punct.json`、`.entity.json`、`.norm.json`、`.fig.json`。"""

    def __init__(self, root):
        self.root = root
        self.index = _load_json(os.path.join(root, "index.json"))

    @property
    def book_id(self):
        return self.index.get("book_id")

    @property
    def license(self):
        return (self.index.get("source") or {}).get("license")

    def chapters_with_char(self):
        return [c for c in self.index.get("chapters") or [] if c.get("char_file")]

    def select(self, spec):
        """02／01,03／01-05／all → 有 char 的章条目（按 index 顺序）。"""
        chs = self.chapters_with_char()
        if spec == "all":
            return chs
        files = [c["file"] for c in chs]
        want = []
        for part in str(spec).split(","):
            part = part.strip()
            if "-" in part:
                lo, hi = part.split("-", 1)
                if lo not in files or hi not in files:
                    raise KeyError(f"找不到章 {part}")
                want += files[files.index(lo):files.index(hi) + 1]
            elif part:
                want.append(part)
        out = []
        for f in want:
            c = next((c for c in self.index.get("chapters") or [] if c.get("file") == f), None)
            if c is None or not c.get("char_file"):
                raise KeyError(f"章 {f} 不存在或没有 char")
            out.append(c)
        return out

    def load(self, entry):
        """读一章各层（没有的层为 None）。fig.json 缺省找 `<file>.fig.json`。"""
        def get(key, default=None):
            f = entry.get(key) or default
            p = os.path.join(self.root, f) if f else None
            return _load_json(p) if p and os.path.exists(p) else None

        return Chapter(entry=entry, char=get("char_file"), punct=get("punct_file"), entity=get("entity_file"),
                       norm=get("norm_file"), fig=get("fig_file", f"{entry.get('file')}.fig.json"), root=self.root)
