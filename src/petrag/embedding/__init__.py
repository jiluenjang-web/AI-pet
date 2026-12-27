"""甲：Embedding 抽象層。呼叫端只用 make_embedder(cfg) 和 Embedder.embed()。"""
from petrag.embedding.base import Embedder, EmbeddingError, Task, make_embedder

__all__ = ["Embedder", "EmbeddingError", "Task", "make_embedder"]
