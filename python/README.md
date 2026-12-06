# book-text-util（Python）

读 [book-text](https://github.com/open-guji/book-text) 的 `original` 真源（char／punct／entity／norm／fig），
生成 [luatex-cn](https://github.com/open-guji/luatex-cn) 能编译的 `.tex`，编译后与 char 逐格（逐字）核对。

与同仓 `npm/`（TypeScript 包：网站用的导出 guji-markdown、版本对校、字形转换）并列，互不依赖；
两边共用 `npm/test/cases/*/input.json` 这批小样本。

## 结构

```
python/
├── pyproject.toml
├── src/book_text_util/
│   ├── cli.py              命令行：python -m book_text_util luatex gen|verify|check
│   ├── data/               读数据（与排版无关，以后别的输出也用）
│   │   ├── cells.py        格位 key「页:列:格[ab]」、lane、一列切成正文／小注／夹注
│   │   ├── layout.py       版式：半叶列数、每列字数、对开扫描图拆半叶、版式溢出检查
│   │   ├── layers.py       标点（含分段、标题）、专名按 u 挂到格上
│   │   ├── volume.py       版本目录（index.json）与章：选章、读各层
│   │   └── bookindex.py    书名（book-index）
│   ├── glyph/script.py     字形：异体归一（norm.json）、繁→简（OpenCC）
│   └── luatex/             生成 luatex-cn .tex
│       ├── options.py      TexOptions：全部生成选项
│       ├── context.py      一章的渲染上下文：字形、图、专名线标、TeX 转义
│       ├── digital.py      分行版（ltc-guji-digital）
│       ├── full.py         分段版（ltc-guji）
│       ├── toc.py          目录
│       ├── document.py     整份：选章、量版式、文件头、拼章 → build_tex()
│       ├── verify.py       核对：digital 逐格、full 逐字＋逐列对齐原书
│       └── check.py        整本一键：生成、lualatex 编译、核对、出表
├── tests/                  unittest；golden/ 是共用样本的 .tex 标准答案
└── examples/               真书小样（.tex、预览图）与接口用法
```

加新输出格式（如 HTML、Word）时，在 `src/book_text_util/` 下另开一个与 `luatex/` 平级的包，只依赖 `data/`、`glyph/`。

## 用法

不用安装，`PYTHONPATH=<本仓>/python/src` 即可；也可 `pip install -e python`（简体加 `[simp]`）。

```bash
# 生成（版本目录 = book-text 的 Book/<c1>/<c2>/<c3>/<id>/<版本>）
python -m book_text_util luatex gen <版本目录> --chapter 02 --mode digital -o d.tex
python -m book_text_util luatex gen <版本目录> --chapter 02 --mode full    -o f.tex
python -m book_text_util luatex gen <版本目录> --chapter all --mode full --toc --script simp -o book.tex
# 编译（要 TeX Live + luatex-cn；字体目录用 luatex-cn 仓的 test/fonts）
OSFONTDIR=<luatex-cn>/test/fonts ENABLE_EXPORT=1 lualatex -halt-on-error d.tex
# 核对（拿编译导出的 d-layout.json）
python -m book_text_util luatex verify <版本目录> --chapter 02 --mode digital d-layout.json
# 整本：逐章生成两版、编译、核对，出 Markdown 表
python -m book_text_util luatex check <版本目录> --fonts-dir <luatex-cn>/test/fonts --work out/ --json report.json
```

常用选项：`--pages 1-36`、`--punct-style judou|occupy`、`--place-marks single|double`、`--book-marks wavy|brackets|both`、
`--script orig|norm|simp`、`--figures`、`--heading-style section|paragraph`、`--n-column`／`--n-char`／`--spread`、
`--template`、`--fonts`、`--book-index`（取书名）。`-h` 看全部。

### 标点

古籍标点不占格。full 版缺省 `--punct-style judou`：文件头出 `\句读模式`，只出 。，、；：？！ 画在字旁，
引号、书名号不出（书名改用波浪线）。要现代排印那样标点各占一格，用 `--punct-style occupy`（`\正常标点模式`）。
digital 版一律句读。

### 分段版与原书逐列对齐

full 版是语义排版（段落、夹注由 luatex-cn 自己排），但同样的每列字数下要与原书**逐半叶、逐列**对齐：每列的字、
起格、夹注左右小列都一样。生成器为此照 char 补出：段间空列（`\begin{段落}\空抬\end{段落}`）与空半叶（`\换半页`）、
章首空白页略去（只留奇偶）；标题缩进照原书量（`\sectionSetup`）；列中分段接排（原书不另起列的不分段）；
上一列没写满就换列处 `\抬头[N]` 定起格；列首、列中留空出 `\空抬`；夹注小列补空格让引擎劈在原书的位置；
超格列（职名表挤排）压进 `\填充文本框`。每列字数只数「写满接到下一列」的列，目录卷量不准时按全书量。

`verify`／`check` 的 full 另报「逐列对齐原书 m / n 列」并列出没对齐的列。已知对不齐的：一列里夹注加正文多过每列字数
（职名表），引擎会挤到下一列，此后整章错位；数据里分段、小列标错的个别列。

## 接口

```python
from book_text_util.luatex import TexOptions, build_tex, verify_digital
r = build_tex("<版本目录>", "02", TexOptions(mode="full", place_marks="double"))
r.tex, r.layout, r.warnings, r.overflow
```

## 开发

```bash
cd python
PYTHONPATH=src python3 -m unittest discover -s tests -t .   # 全部测试
PYTHONPATH=src python3 tests/update_golden.py               # 改了生成规则后重出 tests/golden/
```

改了生成规则，golden 的 .tex 会变：重出后在 PR 里逐个看改动是否都是预期的。
