"""一章的渲染上下文：字形、图、专名线标、TeX 转义。digital、full 共用。"""
from __future__ import annotations

from ..data.cells import is_box, is_jiazhu

JUDOU_MARKS = set("。，、；：？！")          # 句读模式只认这些（画在字旁，不占格）
_TEX_SPECIAL = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "%": r"\%", "#": r"\#",
                "$": r"\$", "&": r"\&", "_": r"\_", "^": r"\^{}", "~": r"\~{}"}


def esc(s):
    """TeX 转义（逐字）。"""
    return "".join(_TEX_SPECIAL.get(ch, ch) for ch in s)


class Ctx:
    def __init__(self, chapter, opts):
        self.ch = chapter
        self.L = chapter.layers
        self.opts = opts
        self.figs = chapter.figure_paths() if opts.figures else {}
        self.line_cmds = {"work": r"\书名号"}
        if opts.place_marks == "double":
            self.line_cmds["place"] = r"\地名号"
        self.drop_book_brackets = opts.book_marks == "wavy" and opts.entity
        self.book_title = ""                   # 书名（build_tex 填）：推卷名时去掉标题里的书名
        self.skipped_halves = 0                # full：章首略去的空白半叶数（偶数），核对时原书半叶号减去它
        self.overfull = []                     # full：装进填充文本框的超格列（原书挤排），build_tex 报出

    # ── 字 ──
    def char(self, cell):
        """一格要排的字：字形转换后的字，没转换就是原字。"""
        return self.ch.glyph.get(id(cell), cell["c"])

    def glyph_tex(self, cell):
        """一格的字（不含标点）。图片格有图文件时出 \\行内图，否则出 ▣；无法识别字出 〓；阙文出 \\缺字。"""
        if cell.get("fig") is not None:
            if cell["fig"] in self.figs:
                return r"\行内图{" + self.figs[cell["fig"]] + "}"
            return "▣"
        if cell.get("unk") is not None:
            return "〓"
        if is_box(cell):
            return r"\缺字{}"
        return esc(self.char(cell))

    # ── 专名 ──
    def line_cmd(self, e):
        return self.line_cmds.get(e.get("type"), r"\专名号")

    def wrap_entities(self, items):
        """items：[(格, 前标点, 字, 后标点)]，同一个容器（一列正文的一段／一个小列）里的格，读序。
        相邻且属同一专名的格包进一个专名号／书名号命令；专名首字前的标点、末字后的标点留在命令外。"""
        L = self.L
        out, k = [], 0
        while k < len(items):
            cell, pre, core, post = items[k]
            ent = L.ent_of.get(L.index(cell)) if cell is not None else None
            if ent is None:
                out.append(pre + core + post)
                k += 1
                continue
            j = k
            while j < len(items) and items[j][0] is not None and \
                    (L.ent_of.get(L.index(items[j][0])) or (None,))[0] == ent[0]:
                j += 1
            seg = items[k:j]
            inner = "".join((p if n else "") + c + (q if n < len(seg) - 1 else "")
                            for n, (_c, p, c, q) in enumerate(seg))
            out.append(seg[0][1] + self.line_cmd(ent[1]) + "{" + inner + "}" + seg[-1][3])
            k = j
        return "".join(out)

    def join(self, items):
        return self.wrap_entities(items) if self.opts.entity else "".join(p + c + q for _c, p, c, q in items)

    # ── 版心 ──
    # ── 标题 ──
    def heading_text(self, i):
        """标题首格起到分段符为止的正文字（不含夹注），至多 31 字。"""
        out = []
        for c in self.L.cells[i:]:
            if is_jiazhu(c):
                break
            out.append(self.char(c))
            if self.L.index(c) in self.L.breaks or len(out) > 30:
                break
        return "".join(out)

    def volume_label(self, i):
        """一级标题的卷名（版心、目录用）：punct 给了 label 用 label；没有就从标题字推——
        去掉开头的书名（「欽定全唐文卷一」→「卷一」，「欽定全唐文總目三」→「總目三」），
        不以书名开头的取「卷」字起（「欽定四庫全書總目卷一」→「卷一」）；都不像卷名（如「太宗」）给 None。"""
        h = self.L.headings.get(i) or {}
        if h.get("label"):
            return h["label"]
        t = self.heading_text(i)
        for title in (self.book_title, "欽定" + self.book_title, "钦定" + self.book_title):
            if self.book_title and t.startswith(title) and len(t) > len(title):
                return t[len(title):]
        k = t.find("卷")
        return t[k:] if k >= 0 else None

    def is_catalog(self, i):
        """一级标题是目录（「…目錄」「總目三」）：其下的二级标题是目录条目，不进目录页。"""
        t = self.volume_label(i) or self.heading_text(i)
        return any(w in t for w in ("目錄", "目录", "總目", "总目"))

    # ── 版心 ──
    def chapter_marker(self, cells):
        """一级标题的首字 → `\章节标记{卷名}`：版心换卷名，叶码从 1 重新起算。"""
        for c in cells:
            i = self.L.index(c)
            h = self.L.headings.get(i)
            if h and len(h.get("mark", "")) == 1:
                label = self.volume_label(i)
                return r"\章节标记{" + esc(label) + "}" if label else ""
        return ""
