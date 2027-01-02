"""甲乙共用的資料格式與介面（doc/spec/retrieval.md 第 4 節）。

改這個檔案要照 doc/spec/retrieval.md〈變更規則〉處理。
"""
from typing import Literal, NotRequired, Protocol, TypedDict

KB = Literal["A", "B"]
Species = Literal["dog", "cat"]
Lang = Literal["zh-TW", "en"]


class Chunk(TypedDict):
    chunk_id: str
    kb: KB
    source: str
    section: str
    lang: Lang
    text: str
    topics: NotRequired[list[str]]
    patterns: NotRequired[list[str]]
    species: NotRequired[list[Species]]


class RetrievedChunk(Chunk):
    score: float


class RetrievalQuery(TypedDict):
    kb: KB
    q: str


class RetrievalError(Exception):
    """檢索失敗，例如 embedding API 錯誤或索引不存在。查不到結果不算錯誤。"""


class Retriever(Protocol):
    def retrieve(self, queries: list[RetrievalQuery],
                 top_n: int = 8) -> list[RetrievedChunk]:
        """
        對每句 query 到對應的 kb 搜尋，合併、依 chunk_id 去重，
        依 score 由高到低回傳最多 top_n 段。
        - 查不到任何結果：回傳 []
        - API 失敗、索引不存在、索引與 embedding 模型不符：raise RetrievalError
        """
        ...
