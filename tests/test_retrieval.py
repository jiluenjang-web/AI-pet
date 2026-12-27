"""甲的模組：切塊、FakeRetriever、合併規則、Chroma 索引、Gemini embedding。"""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from petrag import vocab
from petrag.contracts import RetrievalError
from petrag.embedding import EmbeddingError, make_embedder
from petrag.embedding.gemini import GeminiEmbedder
from petrag.indexing.build_index import build, dump_jsonl, load_chunks
from petrag.indexing.chunker import ChunkError, chunk_doc, validate_chunks
from petrag.indexing.loader import SourceDoc
from petrag.retrieval import FakeRetriever, make_retriever
from petrag.retrieval.merge import merge_results

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "chunks.jsonl"


# ---- 知識庫與 fixtures ----

def test_kb_chunks_valid():
    chunks, _ = load_chunks()
    assert len(chunks) >= 15
    assert {c["kb"] for c in chunks} == {"A", "B"}
    assert sum(bool(c.get("patterns")) for c in chunks) >= 3


def test_fixture_in_sync_with_kb(tmp_path):
    """fixtures/chunks.jsonl 要和 data/kb 切出來的一樣；不一樣就重跑 --dump。"""
    chunks, _ = load_chunks()
    out = tmp_path / "chunks.jsonl"
    dump_jsonl(chunks, out)
    assert FIXTURE.read_text("utf-8") == out.read_text("utf-8"), \
        "請執行 python -m petrag.indexing.build_index --dry-run --dump fixtures/chunks.jsonl"


def test_patterns_vocab_and_english_table():
    pats = vocab.load_list("patterns")
    assert 20 <= len(pats) <= 40 and len(pats) == len(set(pats))
    assert all(" " not in p for p in pats)
    rows = (ROOT / "src/petrag/vocab/patterns_en.tsv").read_text("utf-8").splitlines()[1:]
    assert {r.split("\t")[0] for r in rows if r} == set(pats)


def _doc(body, code="t", kb="A"):
    return SourceDoc(path=Path("t.md"), kb=kb, meta={"code": code, "source": "s"}, body=body)


def test_chunker_keeps_ids_and_metadata():
    body = "## 甲 > 乙\n<!-- id: 007 | topics: 舌診 | patterns: 脾氣虛 | species: cat -->\n內容\n"
    [c] = chunk_doc(_doc(body))
    assert c["chunk_id"] == "A-t-007" and c["section"] == "甲 > 乙"
    assert c["topics"] == ["舌診"] and c["patterns"] == ["脾氣虛"] and c["species"] == ["cat"]


@pytest.mark.parametrize("body, msg", [
    ("## x\n內容\n", "metadata"),
    ("## x\n<!-- id: 7 -->\n內容\n", "三位數字"),
])
def test_chunker_rejects_bad_metadata(body, msg):
    with pytest.raises(ChunkError, match=msg):
        chunk_doc(_doc(body))


def test_validate_rejects_unknown_pattern_topic_and_length():
    base = {"chunk_id": "A-t-001", "kb": "A", "source": "s", "section": "x", "lang": "zh-TW"}
    with pytest.raises(ChunkError, match="證型"):
        validate_chunks([{**base, "text": "a", "patterns": ["不存在"]}], patterns=["脾氣虛"])
    with pytest.raises(ChunkError, match="topic"):
        validate_chunks([{**base, "text": "a", "topics": ["玄學"]}], patterns=[])
    with pytest.raises(ChunkError, match="硬上限"):
        validate_chunks([{**base, "text": "字" * 801}], patterns=[])
    assert validate_chunks([{**base, "text": "字" * 600}], patterns=[])  # 只警告


# ---- 合併規則 ----

def _c(cid, kb):
    return {"chunk_id": cid, "kb": kb, "source": "s", "section": "x", "lang": "zh-TW", "text": "t"}


def test_merge_dedups_sorts_and_limits():
    qs = [{"kb": "A", "q": "x"}]
    hits = [(_c("A-x-001", "A"), 0.4), (_c("A-x-001", "A"), 0.9), (_c("A-x-002", "A"), 0.5)]
    out = merge_results(qs, hits, top_n=1)
    assert [(c["chunk_id"], c["score"]) for c in out] == [("A-x-001", 0.9)]


def test_merge_keeps_two_from_each_kb():
    qs = [{"kb": "A", "q": "x"}, {"kb": "B", "q": "y"}]
    hits = [(_c(f"A-x-00{i}", "A"), 0.9 - i / 100) for i in range(1, 9)]
    hits += [(_c("B-x-001", "B"), 0.1), (_c("B-x-002", "B"), 0.05), (_c("B-x-003", "B"), 0.01)]
    out = merge_results(qs, hits, top_n=8)
    assert len(out) == 8 and sum(c["kb"] == "B" for c in out) == 2
    assert [c["score"] for c in out] == sorted((c["score"] for c in out), reverse=True)


# ---- FakeRetriever ----

def test_fake_retriever_contract():
    r = FakeRetriever()
    qs = [{"kb": "A", "q": "淡舌 胖大 腎陽虛 怕冷"}, {"kb": "B", "q": "腎陽虛 溫補 食材"}]
    out = r.retrieve(qs, top_n=8)
    assert 0 < len(out) <= 8
    assert len({c["chunk_id"] for c in out}) == len(out)
    assert all(0 <= c["score"] <= 1 for c in out)
    assert [c["score"] for c in out] == sorted((c["score"] for c in out), reverse=True)
    ids = {c["chunk_id"] for c in out}
    assert {"A-ccd-006", "B-ccd-008"} <= ids
    assert r.retrieve([{"kb": "A", "q": "zzzz"}]) == []


def test_make_retriever_fake_from_config():
    r = make_retriever({"retrieval": {"impl": "fake", "fixtures": "fixtures/chunks.jsonl"}})
    assert isinstance(r, FakeRetriever) and r.chunks


# ---- Chroma（用離線的 hash embedding）----

@pytest.fixture
def hash_cfg(tmp_path):
    return {"embedding": {"provider": "hash", "dim": 256},
            "chroma": {"path": str(tmp_path / "chroma"), "collection": "test_kb"},
            "retrieval": {"impl": "chroma", "per_query_k": 5, "top_n": 8}}


def test_chroma_build_and_retrieve(hash_cfg):
    pytest.importorskip("chromadb")
    chunks, _ = load_chunks()
    meta = build(hash_cfg, chunks, log=lambda *_: None)
    assert meta["chunk_count"] == len(chunks)
    meta_file = Path(hash_cfg["chroma"]["path"]) / "index_meta.json"
    assert json.loads(meta_file.read_text("utf-8"))["embedding_model"] == "hash-ngram-v1"
    r = make_retriever(hash_cfg)
    out = r.retrieve([{"kb": "B", "q": "腎陽虛 溫性 食材"}, {"kb": "A", "q": "濕熱 舌苔黃膩"}])
    assert 0 < len(out) <= 8 and {c["kb"] for c in out} == {"A", "B"}
    assert all(0 <= c["score"] <= 1 for c in out)
    # 重建時刪掉不存在的段落
    build(hash_cfg, chunks[:-1], log=lambda *_: None)
    assert json.loads(meta_file.read_text("utf-8"))["chunk_count"] == len(chunks) - 1


def test_chroma_missing_or_mismatched_index(hash_cfg):
    pytest.importorskip("chromadb")
    with pytest.raises(RetrievalError, match="找不到索引"):
        make_retriever(hash_cfg)
    chunks, _ = load_chunks()
    build(hash_cfg, chunks[:3], log=lambda *_: None)
    hash_cfg["embedding"]["dim"] = 128
    with pytest.raises(RetrievalError, match="不一致"):
        make_retriever(hash_cfg)


# ---- Gemini embedding（假 client，不呼叫 API）----

class FakeAPIError(Exception):
    def __init__(self, code):
        super().__init__(f"HTTP {code}")
        self.code = code


class FakeClient:
    def __init__(self, fail_codes=()):
        self.calls = []
        self.fail_codes = list(fail_codes)
        self.models = SimpleNamespace(embed_content=self._embed)

    def _embed(self, model, contents, config):
        self.calls.append((model, list(contents), config))
        if self.fail_codes:
            raise FakeAPIError(self.fail_codes.pop(0))
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[3.0, 4.0]) for _ in contents])


def test_gemini_001_batches_task_type_and_normalizes():
    client = FakeClient()
    e = GeminiEmbedder("gemini-embedding-001", dim=2, batch_size=2, client=client)
    vecs = e.embed(["a", "b", "c"], task="query")
    assert vecs == [[0.6, 0.8]] * 3
    assert [len(c[1]) for c in client.calls] == [2, 1]
    assert client.calls[0][2].task_type == "RETRIEVAL_QUERY"
    assert client.calls[0][2].output_dimensionality == 2


def test_gemini_2_sends_one_by_one_with_prefix():
    client = FakeClient()
    e = GeminiEmbedder("gemini-embedding-2", dim=2, client=client)
    e.embed(["a", "b"], task="query")
    assert [c[1] for c in client.calls] == [["task: search result | query: a"],
                                            ["task: search result | query: b"]]
    assert client.calls[0][2].task_type is None


def test_gemini_retries_busy_then_gives_up():
    waits = []
    client = FakeClient(fail_codes=[503, 429])
    e = GeminiEmbedder("gemini-embedding-001", dim=2, client=client, sleep=waits.append)
    assert e.embed(["a"], task="document") == [[0.6, 0.8]]
    assert waits == [2.0, 4.0]
    bad = GeminiEmbedder("gemini-embedding-001", dim=2, client=FakeClient(fail_codes=[400]),
                         sleep=waits.append)
    with pytest.raises(EmbeddingError, match="400"):
        bad.embed(["a"], task="document")


def test_make_embedder_requires_model_and_key(monkeypatch):
    with pytest.raises(EmbeddingError, match="model"):
        make_embedder({"embedding": {"provider": "gemini", "model": "TBD"}})
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(EmbeddingError, match="GEMINI_API_KEY"):
        make_embedder({"embedding": {"provider": "gemini", "model": "gemini-embedding-001"}})
