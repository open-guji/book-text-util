"""整本一键：逐章生成 digital、full → lualatex 编译（-halt-on-error，导出 layout）→ 核对 → Markdown 表。

要 lualatex（TeX Live）和 luatex-cn；字体目录经 OSFONTDIR 传给 lualatex。
"""
from __future__ import annotations

import dataclasses
import json
import os
import re
import subprocess
import time

from ..data.cells import FormatError
from ..data.volume import VersionDir
from .document import build_tex
from .verify import passed, verify_columns, verify_digital, verify_full


def compile_tex(tex_path, *, fonts_dir=None, timeout=1800):
    """lualatex 编译（在 tex 所在目录）。→ (成功, 页数, 秒数, 出错时日志末尾)。"""
    env = dict(os.environ, ENABLE_EXPORT="1")
    if fonts_dir:
        env["OSFONTDIR"] = fonts_dir
    d, name = os.path.split(os.path.abspath(tex_path))
    t0 = time.time()
    p = subprocess.run(["lualatex", "-interaction=nonstopmode", "-halt-on-error", name], cwd=d, env=env,
                       capture_output=True, text=True, errors="replace", timeout=timeout)
    secs = time.time() - t0
    m = re.search(r"Output written on .*?\((\d+) pages?", p.stdout)
    ok = p.returncode == 0 and m is not None
    return ok, int(m.group(1)) if m else 0, secs, "" if ok else "\n".join(p.stdout.splitlines()[-15:])


def check_chapter(vd, entry, mode, opts, work, *, fonts_dir=None):
    """一章一种版：生成、编译、核对。→ 结果 dict（status：通过／有差异／编译失败）。"""
    o = dataclasses.replace(opts, mode=mode)
    try:
        r = build_tex(vd, [entry], o)
    except FormatError as e:                       # char 里有不认识的写法：这一章记数据问题，不拖垮整本
        return {"chapter": entry["file"], "mode": mode, "overflow": [], "pages": 0, "seconds": 0,
                "status": "数据格式错误", "log": str(e)}
    base = os.path.join(work, f"{entry['file']}-{mode}")
    with open(base + ".tex", "w", encoding="utf-8", newline="\n") as f:
        f.write(r.tex)
    res = {"chapter": entry["file"], "mode": mode, "overflow": r.overflow}
    ok, pages, secs, log = compile_tex(base + ".tex", fonts_dir=fonts_dir)
    res.update(pages=pages, seconds=round(secs, 1))
    if not ok:
        res.update(status="编译失败", log=log)
        return res
    with open(base + "-layout.json", encoding="utf-8") as f:
        lj = json.load(f)
    verify = verify_digital if mode == "digital" else verify_full
    v = verify(r.chapters[0], lj, r.layout, pages=o.pages, skip_fig=o.figures and bool(r.chapters[0].figure_paths()))
    res.update(v, status="通过" if passed(v) else "有差异")
    if mode == "full":                             # 分段版另逐列比对齐原书
        res.update(verify_columns(r.chapters[0], lj, r.layout, pages=o.pages, skipped_halves=r.skipped_halves,
                                  skip_fig=o.figures and bool(r.chapters[0].figure_paths())))
    with open(base + "-verify.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    return res


def summary_line(r):
    if r["status"] == "编译失败":
        detail = "编译失败"
    elif r["status"] == "数据格式错误":
        detail = "char 格式错误：" + r["log"]
    elif r["mode"] == "digital":
        detail = f"{r['matched']} / {r['cells']} 格（{r['matched'] / max(r['cells'], 1):.2%}），版面多出 {r['extra']} 格"
        if r.get("overflow"):
            detail += "；char 版式溢出：" + "；".join(r["overflow"][:3])
    else:
        detail = f"{r['chars']} 字，缺 {sum(r['missing'].values())}，多出非标点 {sum(r['extra'].values())}"
        if "columns" in r:
            detail += f"；逐列对齐原书 {r['col_matched']} / {r['columns']} 列"
    return f"| {r['chapter']} | {r['mode']} | {r['status']} | {r['pages']} 页，{r['seconds']} 秒 | {detail} |"


def check_book(version_dir, opts, work, *, chapters="all", modes=("digital", "full"), fonts_dir=None, out=print):
    """逐章逐版检查，边做边打印表行。→ 结果列表。"""
    vd = VersionDir(version_dir)
    os.makedirs(work, exist_ok=True)
    out("| 章 | 版 | 结果 | 编译 | 核对 |")
    out("|---|---|---|---|---|")
    results = []
    for entry in vd.select(chapters):
        for mode in modes:
            r = check_chapter(vd, entry, mode, opts, work, fonts_dir=fonts_dir)
            results.append(r)
            out(summary_line(r))
    for r in results:
        if r.get("diffs"):
            out(f"\n{r['chapter']} {r['mode']} 前 {len(r['diffs'])} 处差异：")
            for d in r["diffs"]:
                out("  半叶{} 列{} 格{} 小列{}：char「{}」版面「{}」".format(*d))
        if r.get("col_diffs"):
            out(f"\n{r['chapter']} {r['mode']} 前 {len(r['col_diffs'])} 列没对齐原书：")
            for d in r["col_diffs"]:
                out("  {} 第{}列\n    原书 {}\n    排出 {}".format(*d))
        if r.get("log"):
            out(f"\n{r['chapter']} {r['mode']} 编译日志末尾：\n{r['log']}")
    return results
