"""full（分段版，`ltc-guji`）：语义排版，按 punct 分段、出标题，排版引擎自己排列。

每段的缩进、首行缩进从 char 量出（段首列首格、续列首格的众数）；段内某列比本段缩进高（提行抬头）出
`\\抬头[N]`；列中留白出 `\\空抬`；同段相邻的双行夹注合成一条 `\\夹注{…}`；单行小注 `\\单行夹注{…}`；
卷级标题另出 `\\章节标记{…}` 供版心换卷名；二、三级标题出 `\\section`／`\\subsection`。

标点：缺省句读模式（古籍标点不占格，只出 。，、；：？！ 画在字旁）；`punct_style="occupy"` 改为标点全出、各占一格。
"""
from __future__ import annotations

import collections

from ..data.cells import cell_lane, grid_dist, grid_of, indent_of, is_nested, next_grid, runs
from ..data.layout import halves
from .context import JUDOU_MARKS, esc


def paragraphs(ctx, layout):
    """按读序把格切成段：[{heading, cols: [(列, [格…])…], page, start, end, mid_start}]。段末 = punct 的分段符。
    start／end：段首、段末所在的（第几个半叶, 列号）；mid_start：段从列中起（上一段在同列结束）。对开扫描图跳过版心列。"""
    L = ctx.L
    paras, cur = [], None
    blank = 0                                       # 上一个有字的列之后、原书空着的列数
    seen = False                                    # 前面已有有字的半叶
    for k, (page, half, page_cols, _mid) in enumerate(halves(ctx.ch.char, ctx.opts.pages, layout.spread_ncol)):
        prev_col = 0
        filled = [c["col"] for c in page_cols if c.get("cells")]
        if seen and not filled:
            blank += layout.n_column                # 整个半叶空着：空一整个半叶的列数
            continue
        if seen:
            # 本半叶第一个有字的列之前、列首空列照出（含 char 里明列的空列）；上一半叶末的空位已在上一半叶处理时记入
            blank += max(filled[0] - 1, 0)
        for column in page_cols:
            cells = column.get("cells") or []
            if not cells:
                if not seen:
                    blank += 1                      # 章首之前的空列
                elif prev_col and column["col"] > filled[-1]:
                    pass                            # 半叶末的空列：下面统一按「列数 - 末列号」算
                elif prev_col:
                    blank += 1                      # 两个有字的列之间 char 明列的空列
                continue
            if prev_col:
                blank += max(column["col"] - prev_col - 1 - sum(1 for c2 in page_cols
                             if not c2.get("cells") and prev_col < c2["col"] < column["col"]), 0)   # 列号跳过的（明列的空列上面已数）
            prev_col = column["col"]
            if not seen:
                seen = True
            seg = None
            for j, c in enumerate(cells):
                i = L.index(c)
                if cur is None:
                    cur = {"heading": L.headings.get(i), "cols": [], "page": page["page"],
                           "start": (k, column["col"]), "mid_start": c is not cells[0]}
                    paras.append(cur)
                    seg = None
                if seg is None:
                    seg = (column, [])
                    cur["cols"].append(seg)
                    cur.setdefault("blank_before", []).append(blank)
                blank = 0
                seg[1].append(c)
                cur["end"] = (k, column["col"])
                if i in L.breaks or j == len(cells) - 1 and cur.get("break_at_col_end"):
                    tail = cells[j + 1:]
                    if tail:
                        # 分段在列中、同列后面还有字：原书接排（表文的分节、条目标题后的「内府藏本」小注、
                        # 职名表），排版引擎却总是另起一列，所以接到本段、到列末再分段。
                        # 分段落在专名中间的多半是数据错，记一条警告。
                        cur["break_at_col_end"] = True
                        e0, e1 = L.ent_of.get(i), L.ent_of.get(L.index(tail[0]))
                        if e0 and e1 and e0[0] == e1[0]:
                            L.warn.append(f"p{page['page']}{half} 第{column['col']}列：分段落在专名"
                                          f"「{e0[1].get('text') or ''}」中间（{c['c']}|{tail[0]['c']}）")
                        continue
                    cur, seg = None, None
        if prev_col:
            blank += max(layout.n_column - prev_col, 0)   # 半叶末写不满（前言页每页 6 列、正文 9 列）：接排会把下一半叶的字顶进来，空位照出
    return paras


def _cell(ctx, cell):
    """→ (格, 前标点, 字, 后标点)"""
    L, o = ctx.L, ctx.opts
    i = L.index(cell)
    drop = ctx.drop_book_brackets
    pre = "".join(m for m in L.before.get(i, ()) if not (m == "《" and drop and L.is_work_edge(i, 0)))
    post = "".join(m for m in L.after.get(i, ()) if not (m == "》" and drop and L.is_work_edge(i, 1)))
    if o.judou:
        pre = ""
        post = "".join(m for m in post if m in JUDOU_MARKS)
    if not o.punct:
        pre = post = ""
    return (cell, esc(pre), ctx.glyph_tex(cell), esc(post))


def _jiazhu_items(ctx, rc, n_char=None):
    """一列里的一段双行小注 → 右小列、左小列接起来的字（格内项）。
    排版引擎把小注从中间劈开（右小列取一半、单数时多一字），原书却不一定平分：小列中间留的空格照出
    `\空抬`，短的那一小列末尾补空格，好让引擎劈在原书的位置（「無卷數　浙江｜汪啟淑家藏本」）。"""
    start = min(grid_of(c["a"]) for c in rc)
    lanes = []
    for lane in ("jz_r", "jz_l"):
        items, g = [], start
        lane_cells = [c for c in rc if cell_lane(c) == lane]
        if not any(is_nested(c) for c in lane_cells):
            lane_cells.sort(key=lambda c: grid_of(c["a"]))
        # 含嵌套小注（夹注里再夹双行小注）的一行：cells 数组顺序就是读序，不按格号排；
        # 嵌套小注 luatex-cn 排不了双行套双行，先按外层这一行顺着排成小字，嵌套段后外层接着数（起始格＋较长那行的字数）
        for c in lane_cells:
            gc = grid_of(c["a"])
            if is_nested(c):
                items.append(_cell(ctx, c))
                g = max(g, next_grid(gc))
                continue
            items.extend([(None, "", r"\空抬{}", "")] * max(grid_dist(g, gc), 0))
            items.append(_cell(ctx, c))
            g = next_grid(gc)
        lanes.append(items)
    a, b = lanes
    if n_char and max(grid_of(c["a"]) for c in rc) >= n_char and len(a) > len(b):
        # 小注写到列末、余下接到下一列：本列左小列要和右小列一样长（「…碑文幷｜序」幷在右小列、左小列空），
        # 否则引擎把下一列的字也劈进这一列
        b = b + [(None, "", r"\空抬{}", "")] * (len(a) - len(b))
    elif len(a) > len(b) + 1:                        # 含只有右小列的小注（「并序」两字排一小列）
        b = b + [(None, "", r"\空抬{}", "")] * (len(a) - len(b) - 1)
    elif len(b) > len(a):
        a = a + [(None, "", r"\空抬{}", "")] * (len(b) - len(a))
    return a + b


def _squeeze(tex, n):
    """整列压紧：这段正文的格高 = 列高 ÷ n（需 luatex-cn 的 \\样式[n-char-per-col]）；n 为 None 不包。"""
    return rf"\样式[n-char-per-col={n}]{{{tex}}}" if n else tex


def _dense_rows(rc, n_char, tail=0):
    """夹注比正文密的列（原书这一页夹注字小、挤得下更多行，如脈經卷一 13 页「伏脉」条夹注 13 行放进 9 个整格）：
    夹注从第 s 格起写到第 e 格，e 超过每列字数 n_char 时，这段夹注每小列行数 = n_char × 行数 ÷ 剩下的格数（进一位），
    用 \夹注[n-char-per-col=N] 压进本列；没超返回 None（照常，不另设）。"""
    if not n_char:
        return None
    gs = [grid_of(c["a"]) for c in rc]
    s, e = min(gs), max(gs)
    room = n_char - (s - 1) - tail      # 夹注能用的整格数：扣掉列首留空和列底还跟着的正文字（史記「韓徵」）
    if e + tail <= n_char or room < 1 or s > n_char:
        return None
    return -(-n_char * (e - s + 1) // room)


def paragraph_tex(ctx, para, n_char=None):
    """一段 → (缩进, 首行缩进（同缩进时 None）, 段落正文)。n_char：每列字数，给了才认「上一列没写满就换列」。"""
    cols = para["cols"]
    firsts = [grid_of(cells[0]["a"]) for _col, cells in cols]
    first_indent = indent_of(firsts[0])
    if cols[0][1][0] is not (cols[0][0].get("cells") or [None])[0]:
        first_indent = None                            # 段从列中起（上一段在同列结束）：不另设首行缩进
    rest = [indent_of(g) for g in firsts[1:]] or [first_indent if first_indent is not None else 0]
    # 段落缩进取续列起格的众数，抬头列（伸进天头）不算：抬头多的段（御纂、表文）众数会落到 -1
    indent = collections.Counter([r for r in rest if r >= 0] or rest).most_common(1)[0][0]
    parts, pend_jz, pend_body = [], [], []    # 跨列的正文／夹注先攒着，整段接上再包专名，专名不在换列处断开

    jz_opt = [None]                                 # 待出的这段夹注要不要另设每小列行数（本列夹注比正文密）

    def flush_jz():
        if pend_jz:
            opt = f"[n-char-per-col={jz_opt[0]}]" if jz_opt[0] else ""
            parts.append(r"\夹注" + opt + "{" + ctx.join(pend_jz) + "}")
            pend_jz.clear()
        jz_opt[0] = None

    def flush_body():
        if pend_body:
            parts.append(ctx.join(pend_body))
            pend_body.clear()

    prev_last = None
    blank_before = para.get("blank_before") or [0] * len(cols)
    for ci, (_column, cells) in enumerate(cols):
        g0 = grid_of(cells[0]["a"])
        short = prev_last is not None and n_char and prev_last < n_char
        blanks = blank_before[ci] if ci > 0 else 0     # 段内原书留了整列空白：照出空列
        if blanks > 0:
            flush_jz()
            flush_body()
            parts.append(r"\抬头[0]\空抬{}" * blanks)
            short = True
        prev_last = max(grid_of(c["a"]) for c in cells)
        if ci > 0 and (indent_of(g0) < indent or short):
            # 段内提行抬头，或上一列没写满就换列（表文在抬头字前提行、平抬）：照原书在这里另起一列、定起格
            # （ci>0 的段落片都从列首开始）
            flush_jz()
            flush_body()
            parts.append(rf"\抬头[{-indent_of(g0)}]")
        elif ci > 0 and indent_of(g0) > indent:        # 续列列首比段落缩进低：列首留空，补空格
            flush_jz()                                  # 上一列的夹注先收口，空格才落在本列列首，不跑到夹注前面
            pend_body.append((None, "", r"\空抬{}" * (indent_of(g0) - indent), ""))
        g = g0
        if n_char and prev_last > n_char and all(cell_lane(c) == "main" for c in cells):
            # 超格的列（职名表等原书挤排、一列多过每列字数）：整列装进填充文本框，压在本列，不挤到下一列
            flush_jz()
            flush_body()
            items = []
            for c in cells:
                gc = grid_of(c["a"])
                if grid_dist(g, gc) > 0 and items:
                    items.append((None, "", r"\空抬{}" * grid_dist(g, gc), ""))
                items.append(_cell(ctx, c))
                g = next_grid(gc)
            parts.append(rf"\填充文本框[{n_char - max(indent_of(g0), 0)}]{{" + ctx.join(items) + "}")
            ctx.overfull.append(f"p{para['page']} 第{_column['col']}列（{len(cells)} 字）")
            continue
        # 超格列里夹着夹注（脈經卷二 69 页：正文 21 字 + 夹注 2 格，共 23 格压在 20 字的列高里）：
        # 整列等比压紧，正文用 \样式[n-char-per-col=N]、夹注用 \夹注[n-char-per-col=N]，N 比最大格号多留 1 格，
        # 吸收引擎在夹注前后各留的余量；纯正文的超格列另走上面的填充文本框
        sq = prev_last + 1 if n_char and prev_last > n_char and any(cell_lane(c) in ("jz_r", "jz_l") for c in cells) else None
        col_runs = runs(cells)
        if sq and any(k == "jz" and _dense_rows(rc, n_char, sum(len(r2) for k2, r2 in col_runs[i + 1:] if k2 == "main"))
                      for i, (k, rc) in enumerate(col_runs)):
            sq = None                                   # 夹注自己已经比正文密（上面的夹注密列办法能放下），不再整列压
        for ri, (kind, rc) in enumerate(col_runs):
            gap = grid_dist(g, min(grid_of(c["a"]) for c in rc))
            if ri > 0 and gap > 0:                 # 两段之间列中留白（挪抬）；列首留白已由缩进表示
                flush_jz()
                pend_body.append((None, "", _squeeze(r"\空抬{}" * gap, sq), ""))
            if kind == "jz":
                flush_body()
                need = sq or _dense_rows(rc, n_char, sum(len(r2) for k2, r2 in col_runs[ri + 1:] if k2 == "main"))
                if pend_jz and need != jz_opt[0]:
                    flush_jz()                      # 本列夹注行距与上一列不同，各出一个 \夹注
                jz_opt[0] = need
                pend_jz.extend(_jiazhu_items(ctx, rc, n_char))
                g = next_grid(max(grid_of(c["a"]) for c in rc))
                continue
            flush_jz()
            items = []
            for c in rc:
                gc = grid_of(c["a"])
                gap = grid_dist(g, gc)
                if gap > 0 and items:            # 段内列中留白
                    items.append((None, "", r"\空抬{}" * gap, ""))
                items.append(_cell(ctx, c))
                g = next_grid(gc)
            if kind == "solo":
                flush_body()
                parts.append(r"\单行夹注{" + ctx.join(items) + "}")
            elif sq:
                pend_body.append((None, "", _squeeze(ctx.join(items), sq), ""))
            else:
                pend_body.extend(items)
    flush_body()
    flush_jz()
    if first_indent == indent:
        first_indent = None
    return indent, first_indent, "".join(parts)


def para_opt(indent, first_indent):
    return f"indent={indent}" + (f", first-indent={first_indent}" if first_indent is not None else "")


BLANK_COLUMN = r"\begin{段落}\空抬\end{段落}% 空列"


def gap_tex(prev_end, start, ncol):
    """上一段末（半叶, 列）到本段首之间原书留的空：整半叶空、半叶末空列出 `\换半页`，列空出空列。
    排版引擎换段本来就另起一列，所以紧接的下一列不算空。"""
    (pk, pc), (k, c) = prev_end, start
    out = []
    if k > pk:
        if pc < ncol:
            out.append(r"\换半页")
        for _ in range(k - pk - 1):                # 整半叶空（空白页）：连着两个 \换半页 只换一次，中间垫一空列
            out += [BLANK_COLUMN, r"\换半页"]
        out.extend([BLANK_COLUMN] * (c - 1))
    elif k == pk and c > pc + 1:
        out.extend([BLANK_COLUMN] * (c - pc - 1))
    return out


def render(ctx, layout):
    """一章 → 正文源码（不含文件头）。段与段之间原书留的空列、空半叶照出，好让分段版与原书逐列对齐。"""
    out = []
    paras = paragraphs(ctx, layout)
    # 章首的空白页（书衣、护叶的扫描图）不排；只留奇偶，好让正文仍从原书那一面（右／左半叶）起
    k0 = paras[0]["start"][0] if paras else 0
    ctx.skipped_halves = k0 - k0 % 2
    prev_end = (ctx.skipped_halves - 1, layout.n_column)
    sec_indent = {}                                # 标题级 → 当前 \sectionSetup 的缩进
    for para in paras:
        h = para["heading"]
        indent, first_indent, body = paragraph_tex(ctx, para, layout.n_char)
        if not para["mid_start"]:
            out.extend(gap_tex(prev_end, para["start"], layout.n_column))
        prev_end = para["end"]
        out.append(f"% p{para['page']}" + (f" 标题{len(h['mark'])}级" if h else ""))
        marker = ctx.chapter_marker(para["cols"][0][1][:1]) if h and len(h["mark"]) == 1 else ""
        if marker:
            out.append(marker)                     # 版心换卷名（\chapter 在正文里会出一列字）
        level = len(h["mark"]) if h else 0
        cmd = {2: r"\section", 3: r"\subsection"}.get(level) if ctx.opts.heading_style == "section" else None
        if cmd and first_indent is None and indent >= 0 and not para["mid_start"]:   # 抬头的标题走段落
            key = {2: "section-indent", 3: "subsection-indent"}[level]
            if sec_indent.get(level) != indent:    # 标题缩进照原书量（luatex-cn 缺省 1、2 格）
                out.append(rf"\sectionSetup{{{key}={indent}}}")
                sec_indent[level] = indent
            out.append(cmd + "{" + body + "}")
        else:
            # 段首抬头（「御定…」条目标题）：luatex-cn 的段落缩进、首行缩进不认负数，段首改出 \抬头
            if first_indent is not None and first_indent < 0:
                body, first_indent = rf"\抬头[{-first_indent}]" + body, None
            elif first_indent is None and indent < 0:
                body, indent = rf"\抬头[{-indent}]" + body, 0
            out.append(r"\begin{段落}[" + para_opt(indent, first_indent) + "]")
            out.append(body + "%")
            out.append(r"\end{段落}")
        out.append("")
    return "\n".join(out)
