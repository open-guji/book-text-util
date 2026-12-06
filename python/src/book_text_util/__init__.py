"""book-text-util（Python）：读 book-text 的 original 真源，做排版输出等处理。

模块：
- `book_text_util.data`    读数据：格位、版式、一个版本目录与它的各章、标点／专名挂到格上、书名
- `book_text_util.glyph`   字形：异体归一（norm.json）、繁→简（OpenCC）
- `book_text_util.luatex`  生成 luatex-cn 的 .tex（digital 分行版、full 分段版），编译后核对，整本一键检查

命令行：`python -m book_text_util luatex gen|verify|check …`（见 `python/README.md`）。
"""
__version__ = "0.1.0"
