"""一鍵重建索引（甲）。

    python -m petrag.indexing.build_index                 # 讀 config.yaml，建 Chroma 索引
    python -m petrag.indexing.build_index --dry-run       # 只切塊和檢查，不呼叫 API
    python -m petrag.indexing.build_index --dry-run --dump fixtures/chunks.jsonl

流程：讀 data/kb → 切塊 → 檢查格式 → embed「section + text」→ upsert 到 Chroma
→ 刪掉已經不存在的舊段落 → 寫 chroma/index_meta.json。
換 embedding 模型或 dim 時，整個 collection 會先刪掉再重建。
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from petrag.config import load_config
from petrag.contracts import Chunk
from petrag.indexing.chunker import chunk_docs, validate_chunks
from petrag.indexing.loader import load_kb_dir

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_KB = ROOT / "data" / "kb"


def embed_input(chunk: Chunk) -> str:
    return f"{chunk['section']}\n{chunk['text']}"


def dump_jsonl(chunks: list[Chunk], path: str | Path) -> None:
    lines = [json.dumps(c, ensure_ascii=False) for c in chunks]
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def load_chunks(kb_dir: str | Path = DEFAULT_KB) -> tuple[list[Chunk], list[str]]:
    chunks = chunk_docs(load_kb_dir(kb_dir))
    warnings = validate_chunks(chunks)
    return chunks, warnings


def build(cfg: dict[str, Any], chunks: list[Chunk], log=print) -> dict[str, Any]:
    from petrag.embedding import make_embedder
    from petrag.store.chroma_store import (ChromaStore, IndexMeta, now_iso, read_index_meta,
                                           write_index_meta)
    ch = cfg.get("chroma", {})
    path = Path(ch.get("path", "./chroma"))
    collection = ch.get("collection", "tcvm_kb")
    embedder = make_embedder(cfg)
    old = read_index_meta(path)
    if old and (old.embedding_model, old.dim, old.collection) != \
            (embedder.model, embedder.dim, collection):
        log(f"embedding 設定改變（{old.embedding_model}/{old.dim} → {embedder.model}/{embedder.dim}），整批重建")
        shutil.rmtree(path)
    store = ChromaStore(path, collection, create=True)
    batch = int(cfg.get("embedding", {}).get("batch_size", 50))
    for i in range(0, len(chunks), batch):
        part = chunks[i:i + batch]
        vecs = embedder.embed([embed_input(c) for c in part], task="document")
        store.upsert(part, vecs)
        log(f"已寫入 {min(i + batch, len(chunks))}/{len(chunks)} 段")
    stale = sorted(store.ids() - {c["chunk_id"] for c in chunks})
    store.delete(stale)
    if stale:
        log(f"刪除已不存在的段落：{', '.join(stale)}")
    meta = IndexMeta(embedding_provider=embedder.provider, embedding_model=embedder.model,
                     dim=embedder.dim, collection=collection, chunk_count=store.count(),
                     kb_counts=dict(Counter(c["kb"] for c in chunks)), built_at=now_iso())
    write_index_meta(path, meta)
    return meta.__dict__


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="重建知識庫 A、B 的向量索引")
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--kb-dir", default=str(DEFAULT_KB))
    ap.add_argument("--dry-run", action="store_true", help="只切塊和檢查，不呼叫 API")
    ap.add_argument("--dump", help="把切好的段落寫成 jsonl，例如 fixtures/chunks.jsonl")
    args = ap.parse_args(argv)

    chunks, warnings = load_chunks(args.kb_dir)
    counts = Counter(c["kb"] for c in chunks)
    print(f"切出 {len(chunks)} 段（A {counts['A']}、B {counts['B']}）")
    for w in warnings:
        print("提醒：", w)
    if args.dump:
        dump_jsonl(chunks, args.dump)
        print(f"已寫出 {args.dump}")
    if args.dry_run:
        return 0
    cfg = load_config(args.config)
    meta = build(cfg, chunks)
    print("完成：", json.dumps(meta, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
