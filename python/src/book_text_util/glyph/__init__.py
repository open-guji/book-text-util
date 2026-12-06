"""字形转换：原书字 → 通行繁体（norm 异体归一）／简体（再经 OpenCC t2s）。一格一字，格位不动。"""
from .script import SCRIPTS, build_glyph_map, convert_text

__all__ = ["SCRIPTS", "build_glyph_map", "convert_text"]
