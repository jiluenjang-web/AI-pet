"""Embedding 抽象層介面（甲）。

    embed(texts, task) -> list[list[float]]

task 只有 "document"（建索引）和 "query"（查詢）兩種，由各家實作翻成自己的寫法。
回傳的向量都已經 L2 正規化，長度等於 dim。
"""
from __future__ import annotations

import math
from typing import Any, Literal, Protocol

Task = Literal["document", "query"]


class EmbeddingError(RuntimeError):
    """embedding 失敗，例如缺金鑰、API 錯誤或重試後仍忙碌。"""


class Embedder(Protocol):
    provider: str
    model: str
    dim: int

    def embed(self, texts: list[str], task: Task) -> list[list[float]]: ...


def l2_normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    return [v / norm for v in vec] if norm else list(vec)


def make_embedder(cfg: dict[str, Any]) -> Embedder:
    """依 config 的 embedding 區塊建立實作。"""
    e = cfg.get("embedding", {})
    provider = e.get("provider", "gemini")
    model = e.get("model")
    dim = int(e.get("dim", 768))
    if provider == "gemini":
        from petrag.embedding.gemini import GeminiEmbedder
        if not model or model == "TBD":
            raise EmbeddingError("config 的 embedding.model 還沒填")
        return GeminiEmbedder(model=model, dim=dim,
                              batch_size=int(e.get("batch_size", 50)),
                              attempts=int(e.get("api_attempts", 5)))
    if provider == "hash":
        from petrag.embedding.hashing import HashEmbedder
        return HashEmbedder(dim=dim)
    raise EmbeddingError(f"不支援的 embedding.provider：{provider}（可用 gemini、hash）")
