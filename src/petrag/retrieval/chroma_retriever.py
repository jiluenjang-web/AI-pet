"""ChromaRetriever（甲）：真正的向量檢索，實作 contracts.Retriever。"""
from __future__ import annotations

from typing import Any

from petrag.contracts import RetrievalError, RetrievalQuery, RetrievedChunk
from petrag.embedding import Embedder, EmbeddingError, make_embedder
from petrag.embedding.hashing import HashEmbedder
from petrag.retrieval.merge import merge_results
from petrag.store.chroma_store import ChromaStore, read_index_meta

REBUILD_HINT = "請執行 python -m petrag.indexing.build_index 重建索引"


def check_index(cfg: dict[str, Any]) -> None:
    """索引不存在，或和 config 的 embedding 設定不一致，就 raise RetrievalError。"""
    ch = cfg.get("chroma", {})
    meta = read_index_meta(ch.get("path", "./chroma"))
    if meta is None:
        raise RetrievalError(f"找不到索引（{ch.get('path', './chroma')}/index_meta.json）。{REBUILD_HINT}")
    e = cfg.get("embedding", {})
    provider = e.get("provider", "gemini")
    model = HashEmbedder.model if provider == "hash" else e.get("model")
    want = (provider, model, int(e.get("dim", 768)), ch.get("collection", "tcvm_kb"))
    have = (meta.embedding_provider, meta.embedding_model, meta.dim, meta.collection)
    if want != have:
        raise RetrievalError(f"索引是用 {have} 建的，設定是 {want}，兩者不一致。{REBUILD_HINT}")


class ChromaRetriever:
    def __init__(self, store: ChromaStore, embedder: Embedder, per_query_k: int = 5):
        self.store = store
        self.embedder = embedder
        self.per_query_k = per_query_k

    @classmethod
    def from_config(cls, cfg: dict[str, Any]) -> "ChromaRetriever":
        check_index(cfg)
        ch = cfg.get("chroma", {})
        try:
            store = ChromaStore(ch.get("path", "./chroma"), ch.get("collection", "tcvm_kb"))
            embedder = make_embedder(cfg)
        except EmbeddingError as e:
            raise RetrievalError(str(e)) from e
        except Exception as e:   # collection 不存在等
            raise RetrievalError(f"打不開索引：{e}。{REBUILD_HINT}") from e
        return cls(store, embedder, int(cfg.get("retrieval", {}).get("per_query_k", 5)))

    def retrieve(self, queries: list[RetrievalQuery], top_n: int = 8) -> list[RetrievedChunk]:
        if not queries:
            return []
        try:
            vecs = self.embedder.embed([q["q"] for q in queries], task="query")
        except EmbeddingError as e:
            raise RetrievalError(str(e)) from e
        hits = []
        try:
            for q, v in zip(queries, vecs):
                hits.extend(self.store.search(v, k=self.per_query_k, where={"kb": q["kb"]}))
        except Exception as e:
            raise RetrievalError(f"向量庫查詢失敗：{e}") from e
        return merge_results(queries, hits, top_n)
