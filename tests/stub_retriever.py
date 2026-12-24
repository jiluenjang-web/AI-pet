"""測試用的 retriever 替身。甲的 FakeRetriever 交出來後，整合測試改用它。

用「問句與段落共有的字數」當分數，不呼叫任何 API。
"""
import json
from pathlib import Path

from petrag.contracts import RetrievalError

SAMPLE = Path(__file__).parent / "data" / "chunks_sample.jsonl"


class StubRetriever:
    def __init__(self, path: Path = SAMPLE, fail: bool = False):
        self.chunks = [json.loads(l) for l in path.read_text("utf-8").splitlines() if l.strip()]
        self.fail = fail
        self.calls = []

    def retrieve(self, queries, top_n=8):
        self.calls.append(queries)
        if self.fail:
            raise RetrievalError("索引不存在")
        best = {}
        for q in queries:
            words = set(q["q"].replace(" ", ""))
            for c in self.chunks:
                if c["kb"] != q["kb"]:
                    continue
                overlap = len(words & set(c["section"] + c["text"]))
                if overlap == 0:
                    continue
                score = round(overlap / max(len(words), 1), 3)
                if score > best.get(c["chunk_id"], {}).get("score", -1):
                    best[c["chunk_id"]] = {**c, "score": min(score, 1.0)}
        return sorted(best.values(), key=lambda c: -c["score"])[:top_n]
