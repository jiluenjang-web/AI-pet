"""Gemini embedding 實作（甲）。

- gemini-embedding-001：一次送一批文字，用 task_type（RETRIEVAL_DOCUMENT / RETRIEVAL_QUERY）。
- gemini-embedding-2：不收 task_type，改在文字前加前綴；而且一次送多段會合成一個向量，
  所以要一段一段送。目前 config 用 001，2 的寫法先備著。
  參考 https://ai.google.dev/gemini-api/docs/embeddings

維度小於 3072 時官方建議自己正規化，這裡一律做 L2 正規化。
遇到 429 或 5xx 會指數退避重試。
"""
from __future__ import annotations

import os
import time
from typing import Any

from petrag.embedding.base import EmbeddingError, Task, l2_normalize

TASK_TYPE = {"document": "RETRIEVAL_DOCUMENT", "query": "RETRIEVAL_QUERY"}
RETRY_CODES = {429, 500, 502, 503, 504}


def _prefix(text: str, task: Task) -> str:
    if task == "query":
        return f"task: search result | query: {text}"
    return f"title: none | text: {text}"


class GeminiEmbedder:
    provider = "gemini"

    def __init__(self, model: str, dim: int = 768, batch_size: int = 50, attempts: int = 5,
                 client: Any = None, sleep=time.sleep):
        self.model = model
        self.dim = dim
        self.batch_size = batch_size
        self.attempts = attempts
        self._sleep = sleep
        self._uses_prefix = model.startswith("gemini-embedding-2")
        if client is None:
            key = os.environ.get("GEMINI_API_KEY")
            if not key:
                raise EmbeddingError("沒有 GEMINI_API_KEY，請放進 .env")
            from google import genai
            client = genai.Client(api_key=key)
        self._client = client

    def embed(self, texts: list[str], task: Task) -> list[list[float]]:
        if task not in TASK_TYPE:
            raise ValueError(f"task 只能是 document 或 query，收到 {task}")
        if not texts:
            return []
        if self._uses_prefix:
            batches = [[_prefix(t, task)] for t in texts]   # 2 版要一段一段送
        else:
            batches = [texts[i:i + self.batch_size] for i in range(0, len(texts), self.batch_size)]
        out: list[list[float]] = []
        for batch in batches:
            out.extend(self._call(batch, task))
        if len(out) != len(texts):
            raise EmbeddingError(f"送出 {len(texts)} 段，只拿回 {len(out)} 個向量")
        return out

    def _call(self, batch: list[str], task: Task) -> list[list[float]]:
        from google.genai import types
        cfg: dict[str, Any] = {"output_dimensionality": self.dim}
        if not self._uses_prefix:
            cfg["task_type"] = TASK_TYPE[task]
        delay = 2.0
        for attempt in range(1, self.attempts + 1):
            try:
                res = self._client.models.embed_content(
                    model=self.model, contents=batch, config=types.EmbedContentConfig(**cfg))
                return [l2_normalize(list(e.values)) for e in res.embeddings]
            except Exception as e:   # google-genai 的 APIError 有 .code
                code = getattr(e, "code", None)
                if code in RETRY_CODES and attempt < self.attempts:
                    self._sleep(delay)
                    delay = min(delay * 2, 60)
                    continue
                raise EmbeddingError(f"Gemini embedding 失敗（{code or type(e).__name__}）：{e}") from e
        raise EmbeddingError("Gemini embedding 重試次數用完")
