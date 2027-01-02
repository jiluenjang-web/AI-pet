"""檢查共用 fixtures 符合 contracts.py（doc/spec/retrieval.md）。"""
import json
from pathlib import Path
from typing import get_type_hints

import pytest

from petrag import vocab
from petrag.contracts import Chunk

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def _query_plans():
    return json.loads((FIXTURES / "query_plans.json").read_text(encoding="utf-8"))


def test_query_plans_count():
    plans = _query_plans()
    assert 5 <= len(plans) <= 10
    species = {"貓" in p["case"] or "cat" in p["case_id"] for p in plans}
    assert species == {True, False}, "要涵蓋貓和狗"


@pytest.mark.parametrize("plan", _query_plans(), ids=lambda p: p["case_id"])
def test_query_plan_queries_follow_contract(plan):
    qs = plan["queries"]
    assert 1 <= len(qs) <= 6
    for q in qs:
        assert set(q) == {"kb", "q"}
        assert q["kb"] in ("A", "B")
        assert isinstance(q["q"], str) and 0 < len(q["q"]) <= 50
    assert sum(q["kb"] == "A" for q in qs) <= 3
    assert sum(q["kb"] == "B" for q in qs) <= 3


@pytest.mark.parametrize("plan", _query_plans(), ids=lambda p: p["case_id"])
def test_query_plan_vocab(plan):
    needs = vocab.load_list("needs")
    assert all(n in needs for n in plan["needs"])
    patterns = vocab.load_list("patterns")
    if patterns:  # 甲交出 patterns.txt 後才檢查
        assert all(p in patterns for p in plan["candidate_patterns"])


def test_case_ids_unique():
    ids = [p["case_id"] for p in _query_plans()]
    assert len(ids) == len(set(ids))


CHUNKS = FIXTURES / "chunks.jsonl"


@pytest.mark.skipif(not CHUNKS.exists(), reason="甲還沒交 fixtures/chunks.jsonl")
def test_chunks_follow_contract():
    hints = get_type_hints(Chunk)
    required = Chunk.__required_keys__
    seen = set()
    for line in CHUNKS.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        c = json.loads(line)
        assert required <= c.keys(), f"缺必填欄位：{required - c.keys()}"
        assert set(c) <= set(hints), f"多了未定義欄位：{set(c) - set(hints)}"
        assert c["kb"] in ("A", "B") and c["lang"] in ("zh-TW", "en")
        assert c["chunk_id"] not in seen
        seen.add(c["chunk_id"])
