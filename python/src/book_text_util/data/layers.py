"""把 punct（标点、分段、标题）、entity（专名）挂到 char 的格上。

定位以 `u` 为准（guji-format 00 §4.7）：标点按 `u`，专名按 `u_start`／`u_end`，没有 u 才退回格位 anchor。
"""
from __future__ import annotations

import collections

from .cells import iter_cells


class Layers:
    def __init__(self, char, punct=None, entity=None):
        self.cells = [cell for _p, _col, cell in iter_cells(char)]
        self.pos = {id(c): i for i, c in enumerate(self.cells)}
        by_u = {c["u"]: i for i, c in enumerate(self.cells) if "u" in c}
        by_a = {c["a"]: i for i, c in enumerate(self.cells)}

        def idx(u, a):
            if u is not None and u in by_u:
                return by_u[u]
            return by_a.get(a)

        self.before = collections.defaultdict(list)   # 格下标 → [标点]
        self.after = collections.defaultdict(list)
        self.breaks = set()                            # 段末格下标
        self.headings = {}                             # 标题首格下标 → 标点条目
        self.warn = []
        for p in (punct or {}).get("punctuations") or []:
            i = idx(p.get("u"), p.get("anchor"))
            if i is None:
                self.warn.append(f"标点 {p.get('anchor')} 找不到格")
                continue
            kind = p.get("kind", "point")
            if kind == "break":
                self.breaks.add(i)
            elif kind == "heading":
                self.headings[i] = p
            elif p.get("pos", "after") == "before":
                self.before[i].append(p["mark"])
            else:
                self.after[i].append(p["mark"])
        # 同一字上的先后同 rich（spec 03 §四·4）：before 里「在《前；after 里》最先
        for i in self.before:
            self.before[i].sort(key=lambda m: m == "《")
        for i in self.after:
            self.after[i].sort(key=lambda m: m != "》")

        self.ent_of = {}                               # 格下标 → (实体序号, 实体)
        ents = (entity or {}).get("entities") or []
        for k, e in enumerate(ents):
            s = idx(e.get("u_start"), (e.get("anchor") or {}).get("start"))
            t = idx(e.get("u_end"), (e.get("anchor") or {}).get("end"))
            if s is None or t is None or t < s:
                self.warn.append(f"实体 {e.get('id')} 起止找不到格")
                continue
            for i in range(s, t + 1):
                self.ent_of.setdefault(i, (k, e))     # 不嵌套；重叠时先到先得
        spans = collections.defaultdict(list)
        for i, (k, _e) in self.ent_of.items():
            spans[k].append(i)
        self.work_spans = {(min(v), max(v)) for k, v in spans.items() if ents[k].get("type") == "work"}

    def index(self, cell):
        return self.pos[id(cell)]

    def is_work_edge(self, i, side):
        """格 i 是书名（work 实体）的首字（side=0）或末字（side=1）。"""
        return any(span[side] == i for span in self.work_spans)
