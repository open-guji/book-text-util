from __future__ import annotations

from dataclasses import dataclass, field

MODES = ("digital", "full")
PUNCT_STYLES = ("judou", "occupy")
BOOK_MARKS = ("wavy", "brackets", "both")
PLACE_MARKS = ("single", "double")
HEADING_STYLES = ("section", "paragraph")


@dataclass
class TexOptions:
    """生成选项。`None` 的版式参数从 char 量。"""
    mode: str = "digital"
    pages: set | None = None             # 只出这些扫描页
    punct: bool = True                   # 出标点（digital 只出句读；full 见 punct_style）
    punct_style: str = "judou"           # full：judou 标点不占格（句读模式，古籍做法，缺省）；occupy 标点占一格
    entity: bool = True                  # 出专名号、书名号
    book_marks: str = "wavy"             # 书名：wavy 波浪线（去《》）；brackets 只出《》；both 都出（full 才有《》）
    place_marks: str = "single"          # 地名：single 同人名单直线；double 双线 \地名号（luatex-cn ≥ #262）
    heading_style: str = "section"       # full：二、三级标题用 \section／\subsection；paragraph 仍出独立段
    script: str = "orig"                 # orig 原书字；norm 通行繁体；simp 简体
    figures: bool = False                # 图片格出 \行内图（luatex-cn ≥ #257）；否则 □
    toc: bool = False                    # full：正文前出目录
    toc_depth: int = 2                   # 目录收到几级标题
    n_column: int | None = None
    n_char: int | None = None
    spread: bool | None = None           # 对开扫描图拆两个半叶；None = 自动
    template: str = "四库全书彩色"
    fonts: str = "TW-Kai, Jigmo, Jigmo2"
    title: str | None = None             # 书名；缺省从 book-index 取
    book_index: str | None = None        # book-index 仓目录
    extra_meta: dict = field(default_factory=dict)

    def __post_init__(self):
        for name, allowed in (("mode", MODES), ("punct_style", PUNCT_STYLES), ("book_marks", BOOK_MARKS),
                              ("place_marks", PLACE_MARKS), ("heading_style", HEADING_STYLES),
                              ("script", ("orig", "norm", "simp"))):
            if getattr(self, name) not in allowed:
                raise ValueError(f"{name}={getattr(self, name)!r}，只能是 {'／'.join(allowed)}")

    @property
    def judou(self):
        """正文标点走句读模式（不占格）：digital 一律；full 缺省。"""
        return self.mode == "digital" or self.punct_style == "judou"
