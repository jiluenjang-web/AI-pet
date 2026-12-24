"""VectorStore：Chroma 本機持久化（甲）。

一個 collection 放 A、B 兩個知識庫，用 metadata 的 kb 欄位過濾。
Chroma 的 metadata 只收純量，所以整段 Chunk 存成 JSON 字串（chunk_json），查出來原樣還原。
距離用 cosine，score = 1 - distance，夾在 0–1 之間。
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from petrag.contracts import Chunk

META_FILE = "index_meta.json"


@dataclass
class IndexMeta:
    embedding_provider: str
    embedding_model: str
    dim: int
    collection: str
    chunk_count: int
    kb_counts: dict[str, int]
    built_at: str


def read_index_meta(path: str | Path) -> IndexMeta | None:
    p = Path(path) / META_FILE
    if not p.exists():
        return None
    return IndexMeta(**json.loads(p.read_text(encoding="utf-8")))


def write_index_meta(path: str | Path, meta: IndexMeta) -> None:
    p = Path(path) / META_FILE
    p.write_text(json.dumps(asdict(meta), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ChromaStore:
    def __init__(self, path: str | Path, collection: str, create: bool = False):
        import chromadb
        from chromadb.config import Settings
        self.path = Path(path)
        if create:
            self.path.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(self.path), settings=Settings(anonymized_telemetry=False))
        if create:
            self._col = self._client.get_or_create_collection(
                collection, metadata={"hnsw:space": "cosine"})
        else:
            self._col = self._client.get_collection(collection)

    def count(self) -> int:
        return self._col.count()

    def ids(self) -> set[str]:
        return set(self._col.get(include=[])["ids"])

    def upsert(self, chunks: list[Chunk], vectors: list[list[float]]) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("chunks 和 vectors 數量不同")
        if not chunks:
            return
        self._col.upsert(
            ids=[c["chunk_id"] for c in chunks],
            embeddings=vectors,
            documents=[c["text"] for c in chunks],
            metadatas=[{"kb": c["kb"], "chunk_json": json.dumps(c, ensure_ascii=False)}
                       for c in chunks],
        )

    def delete(self, ids: list[str]) -> None:
        if ids:
            self._col.delete(ids=ids)

    def search(self, vec: list[float], k: int, where: dict[str, Any] | None = None
               ) -> list[tuple[Chunk, float]]:
        """回傳 [(chunk, score)]，score 越大越相關。"""
        n = self.count()
        if n == 0:
            return []
        res = self._col.query(query_embeddings=[vec], n_results=min(k, n), where=where,
                              include=["metadatas", "distances"])
        out = []
        for meta, dist in zip(res["metadatas"][0], res["distances"][0]):
            chunk = json.loads(meta["chunk_json"])
            score = max(0.0, min(1.0, 1.0 - float(dist)))
            out.append((chunk, round(score, 4)))
        return out
