"""书名等书目信息：在 book-index 仓（`Book/<id[-3]>/<id[-2]>/<id[-1]>/<id>-*.json` 的 title）。"""
from __future__ import annotations

import json
import os


def book_title(book_id, book_index=None, version_dir=None):
    """找不到返回空串。没给 book_index 时，试 book-text 仓旁边的 book-index（版本目录往上 6 层是 book-text 仓）。"""
    if not book_id or len(book_id) < 3:
        return ""
    roots = [book_index] if book_index else []
    if version_dir:
        bt = os.path.abspath(os.path.join(version_dir, *[".."] * 6))
        roots.append(os.path.join(os.path.dirname(bt), "book-index"))
    shard = os.path.join("Book", book_id[-3], book_id[-2], book_id[-1])
    for root in roots:
        d = os.path.join(root, shard)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.startswith(book_id + "-") and f.endswith(".json"):
                try:
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        return json.load(fh).get("title") or ""
                except (OSError, ValueError):
                    pass
    return ""
