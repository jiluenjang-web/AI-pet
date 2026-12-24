"""離線用的 embedding（甲）：把中文單字、雙字和英文單字雜湊到固定維度。

不呼叫任何 API，結果固定，用在測試和沒有金鑰時的示範。
語意能力很弱，只能做字面比對，不要拿它評估檢索品質。
"""
from __future__ import annotations

import hashlib
import re

from petrag.embedding.base import Task, l2_normalize

TOKEN = re.compile(r"[\u4e00-\u9fff]|[A-Za-z]+|\d+")


def tokens(text: str) -> list[str]:
    units = TOKEN.findall(text.lower())
    grams = list(units)
    grams += [a + b for a, b in zip(units, units[1:])
              if len(a) == 1 and len(b) == 1]   # 只對中文單字做雙字
    return grams


class HashEmbedder:
    provider = "hash"
    model = "hash-ngram-v1"

    def __init__(self, dim: int = 768):
        self.dim = dim

    def embed(self, texts: list[str], task: Task) -> list[list[float]]:
        out = []
        for t in texts:
            vec = [0.0] * self.dim
            for g in tokens(t):
                h = int.from_bytes(hashlib.md5(g.encode("utf-8")).digest()[:8], "big")
                vec[h % self.dim] += 1.0 if (h >> 63) == 0 else -1.0
            out.append(l2_normalize(vec))
        return out
