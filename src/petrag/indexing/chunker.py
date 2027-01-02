"""Chunker：依標題切塊並標 metadata（甲）。

每個 `## 標題` 是一段，標題下一行用 HTML 註解標 metadata：

    ## 犬認知功能障礙 > 心脾氣虛 > 表現與舌脈
    <!-- id: 002 | topics: 臟腑, 舌診 | patterns: 心脾氣虛 -->

- `id` 必填，三位數字，和檔案的 code 組成 chunk_id（例如 A-ccd-002）。
  id 寫在檔案裡，所以內容改寫或重新切塊後 chunk_id 不會變。
- `topics`、`patterns`、`species` 選填，逗號分隔。species 沒寫就用 front matter 的值。
- 標題路徑用「 > 」分隔，直接當作 Chunk 的 section。

摘要是人工改寫、一段一個主題，所以不做前後重疊。
"""
from __future__ import annotations

import re
from collections.abc import Iterable

from petrag import vocab
from petrag.contracts import Chunk
from petrag.indexing.loader import SourceDoc

TOPICS = ["五行", "陰陽", "舌診", "望診", "八綱", "臟腑", "食療原則", "營養需求", "食材", "禁忌"]
SPECIES = ["dog", "cat"]
LANGS = ["zh-TW", "en"]

SOFT_LIMIT = {"zh-TW": 500, "en": 350}   # 超過只警告
HARD_LIMIT = {"zh-TW": 800, "en": 550}   # 超過就報錯（doc/spec/retrieval.md〈Chunk〉）

HEADING = re.compile(r"^##\s+(.+?)\s*$", re.M)
META = re.compile(r"\A\s*<!--(.*?)-->\s*", re.S)


class ChunkError(ValueError):
    pass


def text_length(text: str, lang: str) -> int:
    """中文算字數（不含空白），英文算 words。"""
    if lang == "en":
        return len(text.split())
    return len(re.sub(r"\s+", "", text))


def _split_list(value: str) -> list[str]:
    return [v.strip() for v in value.split(",") if v.strip()]


def _parse_meta(raw: str, where: str) -> dict[str, str]:
    meta = {}
    for part in raw.split("|"):
        if not part.strip():
            continue
        if ":" not in part:
            raise ChunkError(f"{where}: metadata 要寫成 key: value，收到「{part.strip()}」")
        key, value = part.split(":", 1)
        meta[key.strip()] = value.strip()
    return meta


def chunk_doc(doc: SourceDoc) -> list[Chunk]:
    code = doc.meta["code"]
    lang = doc.meta.get("lang", "zh-TW")
    default_species = doc.meta.get("species")
    heads = list(HEADING.finditer(doc.body))
    chunks: list[Chunk] = []
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(doc.body)
        block = doc.body[h.end():end]
        where = f"{doc.path.name}「{h.group(1)}」"
        m = META.match(block)
        if not m:
            raise ChunkError(f"{where}: 標題下一行要有 <!-- id: 001 | ... --> metadata")
        meta = _parse_meta(m.group(1), where)
        if not re.fullmatch(r"\d{3}", meta.get("id", "")):
            raise ChunkError(f"{where}: id 要是三位數字")
        text = block[m.end():].strip()
        chunk: Chunk = {
            "chunk_id": f"{doc.kb}-{code}-{meta['id']}",
            "kb": doc.kb,               # type: ignore[typeddict-item]
            "source": doc.meta["source"],
            "section": h.group(1).strip(),
            "lang": lang,
            "text": text,
        }
        if "topics" in meta:
            chunk["topics"] = _split_list(meta["topics"])
        if "patterns" in meta:
            chunk["patterns"] = _split_list(meta["patterns"])
        species = _split_list(meta["species"]) if "species" in meta else default_species
        if species:
            chunk["species"] = list(species)
        chunks.append(chunk)
    return chunks


def validate_chunks(chunks: Iterable[Chunk], patterns: list[str] | None = None) -> list[str]:
    """檢查格式；有錯就 raise ChunkError，回傳警告清單（例如超過建議長度）。"""
    patterns = vocab.load_list("patterns") if patterns is None else patterns
    seen: set[str] = set()
    errors, warnings = [], []
    for c in chunks:
        cid = c["chunk_id"]
        if not re.fullmatch(r"[AB]-[a-z0-9]+-\d{3}", cid):
            errors.append(f"{cid}: chunk_id 格式要是 {{kb}}-{{章節代碼}}-{{三位序號}}")
        if cid in seen:
            errors.append(f"{cid}: chunk_id 重複")
        seen.add(cid)
        if c["lang"] not in LANGS:
            errors.append(f"{cid}: lang 只能是 {LANGS}")
        if not c["text"].strip():
            errors.append(f"{cid}: text 是空的")
        n = text_length(c["text"], c["lang"])
        if n > HARD_LIMIT[c["lang"]]:
            errors.append(f"{cid}: text 有 {n}，超過硬上限 {HARD_LIMIT[c['lang']]}")
        elif n > SOFT_LIMIT[c["lang"]]:
            warnings.append(f"{cid}: text 有 {n}，超過建議的 {SOFT_LIMIT[c['lang']]}")
        for t in c.get("topics", []):
            if t not in TOPICS:
                errors.append(f"{cid}: topic「{t}」不在共用列舉值裡")
        for p in c.get("patterns", []):
            if p not in patterns:
                errors.append(f"{cid}: 證型「{p}」不在 vocab/patterns.txt")
        for s in c.get("species", []):
            if s not in SPECIES:
                errors.append(f"{cid}: species 只能是 {SPECIES}")
    if errors:
        raise ChunkError("\n".join(errors))
    return warnings


def chunk_docs(docs: Iterable[SourceDoc]) -> list[Chunk]:
    out: list[Chunk] = []
    for d in docs:
        out.extend(chunk_doc(d))
    return out
