"""Loader：讀知識庫原始檔（甲）。

我們的知識庫是自行改寫的繁中摘要（shared-contract 第 7 節的決定），放在
data/kb/{A,B}/*.md。每個檔案開頭是 YAML front matter，記錄出處與預設 metadata：

    ---
    code: ccd                     # chunk_id 的章節代碼
    source: 作者 (年). 篇名. 期刊. doi（繁中摘要）
    species: [dog]                # 選填
    lang: zh-TW
    ---

書籍原文（PDF）只放 data/raw/ 供人工對照，不進 git，也不直接建索引。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

FRONT_MATTER = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.S)


@dataclass
class SourceDoc:
    path: Path
    kb: str                      # "A" 或 "B"，由所在資料夾決定
    meta: dict[str, Any] = field(default_factory=dict)
    body: str = ""


class LoaderError(ValueError):
    pass


def load_doc(path: Path, kb: str) -> SourceDoc:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = FRONT_MATTER.match(text)
    if not m:
        raise LoaderError(f"{path}: 缺少 front matter（--- 開頭的 YAML 區塊）")
    try:
        meta = yaml.safe_load(m.group(1)) or {}
    except yaml.YAMLError as e:
        raise LoaderError(f"{path}: front matter 不是合法的 YAML（含冒號的值要加引號）：{e}") from e
    for key in ("code", "source"):
        if not meta.get(key):
            raise LoaderError(f"{path}: front matter 缺少 {key}")
    return SourceDoc(path=path, kb=kb, meta=meta, body=text[m.end():])


def load_kb_dir(root: str | Path) -> list[SourceDoc]:
    """讀 root/A/*.md 與 root/B/*.md，依檔名排序，結果可重現。"""
    root = Path(root)
    docs = []
    for kb in ("A", "B"):
        for path in sorted((root / kb).glob("*.md")):
            docs.append(load_doc(path, kb))
    if not docs:
        raise LoaderError(f"{root} 底下找不到 A/*.md 或 B/*.md")
    return docs
