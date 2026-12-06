# 例子

## 四库总目-卷一

《欽定四庫全書總目》（book-text `96mid1ogzk`）第 02 章（卷一）前 4 叶，地名双线：

| 文件 | 命令要点 | 说明 |
|---|---|---|
| `digital.tex` | `--mode digital` | 分行版：一行源码 = 原书一列，逐格复刻 |
| `full.tex`、`full.png` | `--mode full` | 分段版，**标点不占格**（缺省，句读画在字旁）。第 1 叶排出来与 digital 版逐像素相同 |
| `full-occupy.tex`、`full-occupy.png` | `--punct-style occupy` | 分段版，标点全出、各占一格（同样 4 叶排成 6 页） |
| `full-simp.tex`、`full-simp.png` | `--script simp` | 简体 |

重出（在 book-text 仓根目录）：

```bash
export PYTHONPATH=<book-text-util>/python/src
S=Book/g/z/k/96mid1ogzk/default
python3 -m book_text_util luatex gen $S --chapter 02 --mode digital --pages 1-4 --place-marks double -o digital.tex
python3 -m book_text_util luatex gen $S --chapter 02 --mode full    --pages 1-4 --place-marks double -o full.tex
python3 -m book_text_util luatex gen $S --chapter 02 --mode full    --pages 1-4 --place-marks double --punct-style occupy -o full-occupy.tex
python3 -m book_text_util luatex gen $S --chapter 02 --mode full    --pages 1-4 --place-marks double --script simp -o full-simp.tex
# 编译（字体目录 = luatex-cn 仓的 test/fonts）
OSFONTDIR=<luatex-cn>/test/fonts lualatex -halt-on-error full.tex
```

## api_example.py

用 Python 接口（`build_tex` ＋ `TexOptions`）做同样的事。
