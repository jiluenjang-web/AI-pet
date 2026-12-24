"""FakeRetriever（甲）：不呼叫任何 API 的檢索替身，給乙開發和跑測試。

分數 = 問句的字詞（中文單字＋雙字、英文單字）有多少比例出現在段落的
section、text、patterns 裡；問句直接寫到段落標的證型時再加分。分數在 0–1。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from petrag.contracts import Chunk, RetrievalQuery, RetrievedChunk
from petrag.embedding.hashing import tokens
from petrag.retrieval.merge import merge_results

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PATH = ROOT / "fixtures" / "chunks.jsonl"
PATTERN_BONUS = 0.3


def load_chunks(path: str | Path) -> list[Chunk]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(l) for l in lines if l.strip()]


class FakeRetriever:
    def __init__(self, path: str | Path = DEFAULT_PATH, per_query_k: int = 5,
                 chunks: list[Chunk] | None = None):
        self.chunks = chunks if chunks is not None else load_chunks(path)
        self.per_query_k = per_query_k
        self._index = [(c, set(tokens(c["section"] + " " + c["text"] + " " +
                                      " ".join(c.get("patterns", []))))) for c in self.chunks]

    @classmethod
    def from_config(cls, cfg: dict[str, Any]) -> "FakeRetriever":
        r = cfg.get("retrieval", {})
        path = Path(r.get("fixtures", DEFAULT_PATH))
        if not path.is_absolute() and not path.exists():
            path = ROOT / path
        return cls(path=path, per_query_k=int(r.get("per_query_k", 5)))

    def _score(self, q: str, chunk: Chunk, grams: set[str]) -> float:
        qg = set(tokens(q))
        if not qg:
            return 0.0
        score = len(qg & grams) / len(qg)
        if any(p in q for p in chunk.get("patterns", [])):
            score += PATTERN_BONUS
        return round(min(score, 1.0), 4)

    def retrieve(self, queries: list[RetrievalQuery], top_n: int = 8) -> list[RetrievedChunk]:
        hits = []
        for q in queries:
            scored = [(c, self._score(q["q"], c, g)) for c, g in self._index if c["kb"] == q["kb"]]
            scored = [x for x in scored if x[1] > 0]
            scored.sort(key=lambda x: (-x[1], x[0]["chunk_id"]))
            hits.extend(scored[:self.per_query_k])
        return merge_results(queries, hits, top_n)
