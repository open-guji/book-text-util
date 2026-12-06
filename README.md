# book-text-util

古籍文本处理工具。两个包并列、互不依赖：

- [`npm/`](npm/)：TypeScript 包，供 [开源古籍网站](https://github.com/open-guji/kaiyuanguji-web) 与 Node 脚本共用；
- [`python/`](python/)：Python 包 `book_text_util`，排版输出——book-text 真源 → [luatex-cn](https://github.com/open-guji/luatex-cn) `.tex`（分行版、分段版），编译后逐格核对。

- 下载导出：char／punct／entity 三层 → guji-markdown（分行本、标点本、专名本）
- 版本对校：底本与对照本的现场字级比对与分类
- 字形转换：异体字归一、繁→简
- 排版输出（Python）：luatex-cn `.tex` 生成、核对、整本检查

文档见 [npm/README.md](npm/README.md)、[python/README.md](python/README.md)。`tools/export-golden.py` 用 book-text 的 Python 生成器重出导出测试的标准答案。
