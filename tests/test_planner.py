import copy

import pytest

from petrag.llm.fake import FakeLLM
from petrag.planner import PlanError, Planner, sanitize_plan, validate_plan
from petrag.prompts import PromptBuilder

PATTERNS = ["脾虛濕盛", "氣血兩虛"]
NEEDS = ["腸胃敏感", "體重控制", "高齡"]

GOOD = {
    "candidate_patterns": ["脾虛濕盛"],
    "queries": [{"kb": "A", "q": "淡白舌 白膩苔 對應證型"},
                {"kb": "B", "q": "貓 脾虛濕盛 食療原則"}],
    "needs": ["腸胃敏感"],
}


@pytest.fixture
def planner_builder():
    return PromptBuilder(patterns=PATTERNS, needs=NEEDS)


def test_validate_good_plan():
    assert validate_plan(GOOD, PATTERNS, NEEDS) == []


def test_validate_catches_each_rule():
    bad = {
        "candidate_patterns": ["亂編證型"],
        "queries": [{"kb": "A", "q": "x" * 51}] + [{"kb": "A", "q": "a"}] * 3
                   + [{"kb": "C", "q": "c"}, {"kb": "A", "q": ""}],
        "needs": ["不存在", "腸胃敏感", "體重控制", "高齡"],
    }
    errors = "\n".join(validate_plan(bad, PATTERNS, NEEDS))
    assert "不在證型清單中：亂編證型" in errors
    assert "超過 50 字" in errors
    assert "kb 必須是 A 或 B" in errors
    assert "q 是空的" in errors
    assert "至少要有 1 句查 B" in errors
    assert "查 A 的 queries 最多 3 句" in errors
    assert "needs 最多 3 個" in errors
    assert "needs 不在需求標籤清單中：不存在" in errors


def test_validate_missing_fields():
    assert validate_plan([], PATTERNS, NEEDS) == ["輸出必須是 JSON 物件"]
    assert len(validate_plan({}, PATTERNS, NEEDS)) == 3


def test_sanitize_keeps_only_valid_parts():
    raw = {"candidate_patterns": ["亂編", "氣血兩虛"],
           "queries": [{"kb": "A", "q": f"a{i}"} for i in range(5)]
                      + [{"kb": "B", "q": "  b  "}, {"kb": "Z", "q": "z"}, "junk"],
           "needs": ["高齡", "不存在"]}
    plan = sanitize_plan(raw, PATTERNS, NEEDS)
    assert plan["candidate_patterns"] == ["氣血兩虛"]
    assert [q["kb"] for q in plan["queries"]] == ["A", "A", "A", "B"]
    assert plan["queries"][-1]["q"] == "b"
    assert plan["needs"] == ["高齡"]


def test_plan_happy_path(cat_profile, planner_builder):
    llm = FakeLLM([copy.deepcopy(GOOD)])
    plan = Planner(llm, planner_builder).plan(cat_profile)
    assert plan == GOOD
    assert len(llm.calls) == 1
    call = llm.calls[0]
    assert "查詢規劃" in call["system"]
    assert "舌色淡白、苔白膩" in call["messages"][0]["content"]


def test_plan_retries_with_errors(cat_profile, planner_builder):
    bad = {**GOOD, "candidate_patterns": ["亂編證型"]}
    llm = FakeLLM([bad, copy.deepcopy(GOOD)])
    plan = Planner(llm, planner_builder).plan(cat_profile)
    assert plan == GOOD
    retry_msgs = llm.calls[1]["messages"]
    assert [m["role"] for m in retry_msgs] == ["user", "assistant", "user"]
    assert "亂編證型" in retry_msgs[2]["content"]


def test_plan_sanitizes_after_retries(cat_profile, planner_builder):
    bad = {**GOOD, "needs": ["腸胃敏感", "不存在"]}
    llm = FakeLLM([bad, bad])
    plan = Planner(llm, planner_builder).plan(cat_profile)
    assert plan["needs"] == ["腸胃敏感"]
    assert len(llm.calls) == 2


def test_plan_error_when_nothing_usable(cat_profile, planner_builder):
    empty = {"candidate_patterns": [], "queries": [], "needs": []}
    with pytest.raises(PlanError):
        Planner(FakeLLM([empty, empty]), planner_builder).plan(cat_profile)


def test_query_plans_fixture_passes_validation():
    """fixtures/query_plans.json 也要過 Planner 自己的檢查（證型用 fixture 內的值）。"""
    import json
    from pathlib import Path
    from petrag import vocab
    plans = json.loads((Path(__file__).resolve().parents[1] / "fixtures" / "query_plans.json")
                       .read_text(encoding="utf-8"))
    pats = sorted({p for plan in plans for p in plan["candidate_patterns"]})
    for plan in plans:
        assert validate_plan(plan, pats, vocab.load_list("needs")) == [], plan["case_id"]
