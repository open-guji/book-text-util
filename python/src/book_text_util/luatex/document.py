"""整份 .tex：选章、量版式、字形转换、挂层、文件头、各章正文、目录。"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..data.bookindex import book_title
from ..data.layout import PageLayout, column_lengths, detect_layout, layout_overflow
from ..data.volume import VersionDir, format_pages
from ..glyph import SCRIPTS, build_glyph_map, convert_text
from . import digital, full
from .context import Ctx, esc
from .toc import toc_tex

GENERATOR = "book-text-util book_text_util.luatex"


@dataclass
class TexResult:
    tex: str
    layout: PageLayout
    chapters: list                         # [Chapter]
    warnings: list = field(default_factory=list)
    overflow: list = field(default_factory=list)
    stats: list = field(default_factory=list)   # 字形转换统计 [(章, 异体归一格数, 简化格数)]
    skipped_halves: int = 0                # full：第一章章首略去的空白半叶数（逐列核对时对齐用）


def _continued(ch):
    """挂好层的章 → continued(格)：该格后不分段（文字接到下一列）。没挂层返回 None。"""
    L = getattr(ch, "layers", None)
    if L is None or not getattr(L, "breaks", None):
        return None
    return lambda cell: L.index(cell) not in L.breaks


def book_n_char(vd, sample=5):
    """全书的每列字数：均匀抽几章，数写满的列（见 column_lengths），取众数。"""
    import collections
    entries = vd.chapters_with_char()
    if not entries:
        return None
    step = max(1, len(entries) // sample)
    grids = collections.Counter()
    for e in entries[::step][:sample]:
        ch = vd.load(e)
        ch.attach(punct=True, entity=False)
        grids.update(column_lengths(ch.char, _continued(ch)))
    return grids.most_common(1)[0][0] if grids else None


def resolve_layout(ch, opts, vd=None):
    """版式：选项给了用选项，没给从 char 量。ch：挂好层的章（Chapter）或 char dict。
    本章量不准（每列字数的众数不到所数列的一半，如两三截排的目录卷）且给了 vd 时，每列字数改按全书量。"""
    char = ch if isinstance(ch, dict) else ch.char
    d = detect_layout(char, None if isinstance(ch, dict) else _continued(ch))
    ncol = opts.n_column or d.n_column
    spread = d.spread if opts.spread is None else opts.spread
    if spread and not d.spread and ncol >= 15:
        ncol = (ncol - 1) // 2
    nchar = opts.n_char or d.n_char
    if not opts.n_char and vd is not None and d.n_char_share < 0.5:
        nchar = book_n_char(vd) or nchar
    return PageLayout(ncol, nchar, spread)


def prepare(vd, entries, opts):
    """读各章、字形转换、挂层 → ([Chapter], 统计)。"""
    chapters, stats = [], []
    for e in entries:
        ch = vd.load(e)
        if opts.script != "orig":
            ch.glyph, n_norm, n_simp = build_glyph_map(ch.char, ch.norm, opts.script)
            stats.append((ch.file, n_norm, n_simp))
            for p in (ch.punct or {}).get("punctuations") or []:
                if p.get("label"):
                    p["label"] = convert_text(p["label"], opts.script)
        punct = opts.punct or opts.mode == "full"       # full 不出标点时仍要分段、标题
        ch.attach(punct=punct, entity=opts.entity)
        chapters.append(ch)
    return chapters, stats


def preamble(opts, meta, layout):
    cls = "ltc-guji-digital" if opts.mode == "digital" else "ltc-guji"
    lines = [f"% 由 {GENERATOR} 生成（{opts.mode}），不手改。"]
    for k, v in meta.items():
        if v:
            lines.append(f"% {k}: {v}")
    lines += [
        rf"\documentclass[{opts.template}]{{{cls}}}",
        r"\contentSetup{n-column=" + str(layout.n_column) + ", n-char-per-col=" + str(layout.n_char) + "}",
        r"\设置字体族{" + opts.fonts + "}",
        r"\句读模式" if opts.judou else r"\正常标点模式",
        r"\title{" + esc(meta["title"]) + "}",
        r"\chapter{" + esc(meta.get("chapter_title") or "") + "}",
        r"\begin{document}",
        r"\begin{正文}",
    ]
    return "\n".join(lines)


def _meta(vd, chapters, opts, layout):
    one = chapters[0].entry if len(chapters) == 1 else None
    first = chapters[0].entry
    return {
        "title": convert_text(opts.title or book_title(vd.book_id, opts.book_index, vd.root), opts.script),
        "chapter_title": convert_text((one or first).get("title") or "", opts.script),
        "script": SCRIPTS.get(opts.script, ""),
        "punct": "" if opts.mode == "digital" else
                 ("句读（标点不占格）" if opts.judou else "标点全出、各占一格"),
        "book_id": vd.book_id,
        "volume": one["file"] if one else f"{first['file']}～{chapters[-1].file}（{len(chapters)} 章）",
        "text_version": one.get("text_version") if one else "",
        "punct_version": one.get("punct_version") if one else "",
        "entity_version": one.get("entity_version") if one else "",
        "versions": "" if one else "；".join(
            f"{c.file} 文{c.entry.get('text_version') or '-'}/点{c.entry.get('punct_version') or '-'}"
            f"/名{c.entry.get('entity_version') or '-'}" for c in chapters),
        "pages": format_pages(opts.pages) if opts.pages else (one.get("pages") if one else ""),
        "license": vd.license,
        "n_column": layout.n_column, "n_char": layout.n_char,
        "spread": "对开扫描图（拆成两个半叶）" if layout.spread else "",
        "template": opts.template,
        **opts.extra_meta,
    }


def build_tex(version_dir, chapters, opts):
    """version_dir：路径或 VersionDir；chapters：章选择串（"02"／"01-05"／"all"）或 index 章条目列表。"""
    vd = version_dir if isinstance(version_dir, VersionDir) else VersionDir(version_dir)
    entries = vd.select(chapters) if isinstance(chapters, str) else list(chapters)
    chs, stats = prepare(vd, entries, opts)
    layout = resolve_layout(chs[0], opts, vd)            # 版式按第一章量（全书版式一致）
    meta = _meta(vd, chs, opts, layout)
    ctxs = [Ctx(ch, opts) for ch in chs]
    for ctx in ctxs:
        ctx.book_title = meta["title"]
    render = digital.render if opts.mode == "digital" else full.render
    bodies = []
    for ctx in ctxs:
        body = render(ctx, layout)
        if len(ctxs) > 1:
            body = f"% ===== 章 {ctx.ch.file}：{ctx.ch.title} =====\n" + body
        bodies.append(body)
    body = ("\n\\换半页\n" if opts.mode == "digital" else "\n").join(bodies)   # 各章从新的半叶起
    if opts.toc and opts.mode == "full":
        body = toc_tex(ctxs, opts.script, opts.toc_depth) + "\n" + body
    tex = preamble(opts, meta, layout) + "\n" + body + "\n" + \
        r"\end{正文}" + "\n" + r"\end{document}" + "\n"
    overflow = [f"{c.file} {o}" for c in chs
                for o in layout_overflow(c.char, layout.n_column, opts.pages, layout.spread_ncol)]
    warnings = [w for c in chs for w in c.layers.warn]
    warnings += [f"{ctx.ch.file} 超格列装进填充文本框：{o}" for ctx in ctxs for o in ctx.overfull]
    return TexResult(tex=tex, layout=layout, chapters=chs, warnings=warnings,
                     overflow=overflow, stats=stats, skipped_halves=ctxs[0].skipped_halves)
