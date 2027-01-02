"""甲：Retriever 實作（doc/spec/retrieval.md〈介面〉）。

- FakeRetriever：讀 fixtures/chunks.jsonl，用字面比對打分數，不呼叫 API、不需要 chromadb。
- ChromaRetriever：真正的向量檢索。用到時才 import chromadb。
- make_retriever(cfg)：依 config 的 retrieval.impl（fake | chroma）建立。
"""
from __future__ import annotations

from typing import Any

from petrag.retrieval.fake import FakeRetriever

__all__ = ["FakeRetriever", "ChromaRetriever", "make_retriever"]


def __getattr__(name: str):
    if name == "ChromaRetriever":
        from petrag.retrieval.chroma_retriever import ChromaRetriever
        return ChromaRetriever
    raise AttributeError(name)


def make_retriever(cfg: dict[str, Any]):
    impl = cfg.get("retrieval", {}).get("impl", "fake")
    if impl == "chroma":
        from petrag.retrieval.chroma_retriever import ChromaRetriever
        return ChromaRetriever.from_config(cfg)
    if impl == "fake":
        return FakeRetriever.from_config(cfg)
    raise ValueError(f"retrieval.impl 只能是 fake 或 chroma，收到 {impl}")
