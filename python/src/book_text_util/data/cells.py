"""char 的格：格位 key「页:列:格[ab]」、lane、按读序遍历、一列切成正文／小注／夹注几段。

与 book-text `scripts/book-text/original_char.py` 同口径（`cell_lane`、`iter_cells`、`_runs`）。
"""
from __future__ import annotations

import re

_KEY = re.compile(r"^(\d+):(\d+):(-?[1-9]\d*)([ab]?)$")
BOX = "□"


class FormatError(ValueError):
    """char 里有不认识的写法。"""


def parse_key(a):
    """"7:1:3a" → (页 7, 列 1, 格 3, 小列 "a")；小列没有时为 ""。"""
    m = _KEY.match(a)
    if not m:
        raise FormatError(f"格位 {a!r} 不合 页:列:格[ab]")
    return int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4)


def grid_of(a):
    return parse_key(a)[2]


def grid_dist(g0, g1):
    """格 g0 到格 g1 之间隔几格（没有第 0 格：-1 的下一格是 1）。"""
    d = g1 - g0
    if g0 < 0 < g1:
        d -= 1
    return d


def next_grid(g):
    return 1 if g == -1 else g + 1


def indent_of(g):
    """首格格号 → luatex-cn 缩进格数（格 1 → 0；格 3 → 2；抬头格 -1 → -1）。"""
    return g - 1 if g >= 1 else g


def is_box(cell):
    """阙文、无法识别字、图片格：没有可排的字，出 □（图片另有 \\行内图）。"""
    return bool(cell.get("lacuna")) or cell.get("unk") is not None or cell.get("fig") is not None


def cell_lane(cell):
    """格的 lane：显式 `lane` 优先，否则按格位后缀 a／b 推出夹注（jz_r／jz_l），其余为 main。"""
    lane = cell.get("lane")
    if lane:
        return lane
    a = cell["a"]
    if a.endswith("a"):
        return "jz_r"
    if a.endswith("b"):
        return "jz_l"
    return "main"


def is_jiazhu(cell):
    return cell_lane(cell) in ("jz_r", "jz_l")


def iter_cells(char):
    """按读序逐格：(page, column, cell)。"""
    for page in char.get("pages") or []:
        for column in page.get("columns") or []:
            for cell in column.get("cells") or []:
                yield page, column, cell


def runs(cells):
    """一列的格 → [(kind, [cell…])]，kind 为 main／solo／jz；jz 一段 = 连续的 a 再连续的 b。"""
    out = []
    for cell in cells:
        lane = cell_lane(cell)
        kind = "jz" if lane in ("jz_r", "jz_l") else lane
        if kind not in ("main", "solo", "jz"):
            raise FormatError(f"{cell['a']}: 不认识的 lane {lane!r}")
        if out and out[-1][0] == kind:
            if kind == "jz" and lane == "jz_r" and cell_lane(out[-1][1][-1]) == "jz_l":
                out.append((kind, [cell]))           # b 之后又来 a：新一段夹注
            else:
                out[-1][1].append(cell)
        else:
            out.append((kind, [cell]))
    return out
