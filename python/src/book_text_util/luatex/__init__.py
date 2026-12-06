"""book-text → luatex-cn 的 .tex。

- digital（分行版，`ltc-guji-digital`）：一行源码 = 原书一列，逐格复刻版面，可逐格核对。
- full（分段版，`ltc-guji`）：按 punct 分段、出标题，排版引擎自己排列。

高层：`build_tex(version_dir, chapters, TexOptions(...))` → `TexResult`；核对：`verify_digital`／`verify_full`；
整本一键（生成、编译、核对）：`check.check_book`。设计见 book-text `docs/design/2026-12-book-text生成luatex-cn.md`。
"""
from .document import TexResult, build_tex
from .options import TexOptions
from .verify import verify_digital, verify_full

__all__ = ["TexOptions", "TexResult", "build_tex", "verify_digital", "verify_full"]
