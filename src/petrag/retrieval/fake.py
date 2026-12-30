"""FakeRetriever（甲）：不呼叫任何 API 的檢索替身，給乙開發、跑測試，也是 Demo 的預設檢索。

分數（v0.77 起）：
- 字面比對用 BM25：中文單字＋雙字、英文單字；常見字（貓、狗、舌）權重自動變低，長段落不再佔便宜。
  再除以這句問句可能拿到的最高分，讓分數落在 0–1。
- 問句先依 vocab/synonyms.txt 補上同義詞（例如「體重控制」也找「減重」「肥胖」）；
  「淡白舌」「白膩苔」也用「舌淡白」「苔白膩」的順序比對。
- 段落標題的字詞算 3 次。
- 證型加分：問句裡有一個詞「完全等於」段落標的證型才加分（「腎陰虛」不再幫「陰虛」加分）；
  段落標的證型越多，加分越少（標 2 個以內加滿 0.3，標 6 個只加 0.1）。
- 比對前拿掉 Planner 問句的固定說法（「對應證型與臟腑」「中獸醫」等），只比寵物本身的狀況。
- 合併前，每句問句的分數各自除以該句的第 1 名（最少除以 0.3），讓每句問句的好結果都有機會留下來。
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

from petrag.contracts import Chunk, RetrievalQuery, RetrievedChunk
from petrag.embedding.hashing import tokens
from petrag.retrieval.merge import merge_results

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PATH = ROOT / "fixtures" / "chunks.jsonl"
SYNONYMS_PATH = ROOT / "src" / "petrag" / "vocab" / "synonyms.txt"
PATTERN_BONUS = 0.3
BONUS_FULL_UNTIL = 2      # 標的證型在這個數量以內，證型加分給滿
SECTION_WEIGHT = 3        # 段落標題的字詞算 3 次：標題寫「嘔吐的中醫類型」比內文順帶提到嘔吐更切題
# 「淡白舌」「白膩苔」在書裡多寫成「舌淡白」「苔白膩」，兩種順序都拿去比對
TONGUE = re.compile(r"([\u4e00-\u9fff]{1,2})([舌苔])")
K1, B = 1.2, 0.75         # BM25 常用參數
NORM_FLOOR = 0.3          # 問句的第 1 名低於這個分數時，用這個數字當分母，不把很弱的結果拉成滿分
# Planner 問句的固定說法（plan.md 的範例句型），不代表這隻寵物的狀況，比對前拿掉
QUERY_STOP = ("對應證型與臟腑", "對應證型", "對應", "中獸醫", "病機", "證型", "臟腑")


def load_synonyms(path: str | Path = SYNONYMS_PATH) -> list[list[str]]:
    p = Path(path)
    if not p.exists():
        return []
    groups = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            groups.append(line.split())
    return groups


def expand_query(q: str, groups: list[list[str]]) -> str:
    """問句裡出現同一組的任何一個詞，就把整組詞加到問句後面。"""
    extra = [w for g in groups if any(t in q for t in g) for w in g if w not in q]
    extra += [m.group(2) + m.group(1) for m in TONGUE.finditer(q)]
    return q + (" " + " ".join(extra) if extra else "")


def pattern_bonus(q: str, patterns: list[str]) -> float:
    terms = set(q.split())
    if not patterns or not terms & set(patterns):
        return 0.0
    return PATTERN_BONUS * min(1.0, BONUS_FULL_UNTIL / len(patterns))


def load_chunks(path: str | Path) -> list[Chunk]:
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return [json.loads(l) for l in lines if l.strip()]


class FakeRetriever:
    def __init__(self, path: str | Path = DEFAULT_PATH, per_query_k: int = 5,
                 chunks: list[Chunk] | None = None,
                 synonyms: list[list[str]] | None = None):
        self.chunks = chunks if chunks is not None else load_chunks(path)
        self.per_query_k = per_query_k
        self.synonyms = load_synonyms() if synonyms is None else synonyms
        self._index = []
        for c in self.chunks:
            tf = Counter(tokens(c["text"] + " " + " ".join(c.get("patterns", []))))
            for _ in range(SECTION_WEIGHT):
                tf.update(tokens(c["section"]))
            self._index.append((c, tf, sum(tf.values())))
        self._stats: dict[str, tuple[dict[str, float], float]] = {}
        for kb in {c["kb"] for c in self.chunks}:
            docs = [(tf, n) for c, tf, n in self._index if c["kb"] == kb]
            df: Counter[str] = Counter()
            for tf, _ in docs:
                df.update(tf.keys())
            idf = {t: math.log(1 + (len(docs) - d + 0.5) / (d + 0.5)) for t, d in df.items()}
            self._stats[kb] = (idf, sum(n for _, n in docs) / len(docs))

    @classmethod
    def from_config(cls, cfg: dict[str, Any]) -> "FakeRetriever":
        r = cfg.get("retrieval", {})
        path = Path(r.get("fixtures", DEFAULT_PATH))
        if not path.is_absolute() and not path.exists():
            path = ROOT / path
        return cls(path=path, per_query_k=int(r.get("per_query_k", 5)))

    def _score(self, q: str, chunk: Chunk, tf: Counter[str], length: int) -> float:
        idf, avg = self._stats[chunk["kb"]]
        plain = q
        for w in QUERY_STOP:
            plain = plain.replace(w, " ")
        qg = set(tokens(expand_query(plain, self.synonyms)))
        if not qg:
            return 0.0
        best = sum(idf.get(t, 0.0) for t in qg) * (K1 + 1)
        if best <= 0:
            return 0.0
        norm = K1 * (1 - B + B * length / avg)
        raw = sum(idf.get(t, 0.0) * tf[t] * (K1 + 1) / (tf[t] + norm) for t in qg if t in tf)
        score = raw / best + pattern_bonus(q, chunk.get("patterns", []))
        return round(min(score, 1.0), 4)

    def retrieve(self, queries: list[RetrievalQuery], top_n: int = 8) -> list[RetrievedChunk]:
        hits = []
        for q in queries:
            scored = [(c, self._score(q["q"], c, tf, n)) for c, tf, n in self._index if c["kb"] == q["kb"]]
            scored = [x for x in scored if x[1] > 0]
            scored.sort(key=lambda x: (-x[1], x[0]["chunk_id"]))
            top = max(scored[0][1], NORM_FLOOR) if scored else 1.0
            # 每句問句各自以自己的第 1 名為 1 分，避免帶證型名稱的問句分數高、把其他問句的結果全擠掉
            hits.extend((c, round(sc / top, 4)) for c, sc in scored[:self.per_query_k])
        return merge_results(queries, hits, top_n)
