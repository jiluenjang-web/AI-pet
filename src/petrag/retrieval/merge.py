"""合併多句查詢的結果（Fake 與 Chroma 共用）。"""
from __future__ import annotations

from collections.abc import Iterable

from petrag.contracts import Chunk, RetrievalQuery, RetrievedChunk

MIN_PER_KB = 2   # 同時查 A、B 時，兩邊各至少保留幾段（role-a-retrieval 第 6 步）


def merge_results(queries: list[RetrievalQuery],
                  hits: Iterable[tuple[Chunk, float]], top_n: int) -> list[RetrievedChunk]:
    """依 chunk_id 去重（保留最高分），依 score 由高到低取 top_n。

    queries 同時有 A 和 B 時，兩邊各保底 MIN_PER_KB 段（該邊結果夠的話），
    避免某一邊被分數較高的另一邊擠掉。
    """
    best: dict[str, RetrievedChunk] = {}
    for chunk, score in hits:
        cid = chunk["chunk_id"]
        if cid not in best or score > best[cid]["score"]:
            best[cid] = {**chunk, "score": float(score)}   # type: ignore[typeddict-item]
    ranked = sorted(best.values(), key=lambda c: (-c["score"], c["chunk_id"]))
    if top_n <= 0:
        return []
    kbs = {q["kb"] for q in queries}
    picked: list[RetrievedChunk] = []
    if len(kbs) > 1:
        floor = min(MIN_PER_KB, top_n // len(kbs))
        for kb in sorted(kbs):
            picked.extend([c for c in ranked if c["kb"] == kb][:floor])
    chosen = {c["chunk_id"] for c in picked}
    for c in ranked:
        if len(picked) >= top_n:
            break
        if c["chunk_id"] not in chosen:
            picked.append(c)
            chosen.add(c["chunk_id"])
    return sorted(picked, key=lambda c: (-c["score"], c["chunk_id"]))
