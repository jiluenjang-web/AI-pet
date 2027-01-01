"""每次都要有推薦商品，以及「可以維持原本的飲食」什麼時候出現。"""
import copy

import pytest

from petrag.llm.base import LLMError
from petrag.llm.fake import FakeLLM
from petrag.output_guard import KEEP_DIET_NOTE, NO_PRODUCT
from petrag.pipeline import Pipeline
from petrag.product_filter import ProductFilter, general_picks, load_products, product_allergy_problems
from petrag.prompts import PromptBuilder
from stub_retriever import StubRetriever

PLAN = {"candidate_patterns": ["脾虛濕盛"], "needs": [],
        "queries": [{"kb": "A", "q": "脾虛濕盛 舌淡"}, {"kb": "B", "q": "脾虛濕盛 食療"}]}
EMPTY = {"health_status": {"summary": "目前狀況穩定。", "patterns": []}, "diet_advice": [],
         "keep_current_diet": False, "products": [], "warnings": []}
KEEP = {**EMPTY, "keep_current_diet": True}


def cat(**report):
    return {"pet": {"species": "cat", "age_years": 3, "weight_kg": 4.2},
            "owner_report": {"current_food": "乾糧", "allergies": [], **report}, "observations": {}}


def run(profile, *results):
    """results 依序是每次生成的回答；給例外就丟出來，用完後重複最後一個。"""
    left = list(results)

    def respond(system, messages):
        if "查詢規劃" in system:
            return copy.deepcopy(PLAN)
        answer = left.pop(0) if len(left) > 1 else left[0]
        if isinstance(answer, Exception):
            raise answer
        return copy.deepcopy(answer)
    llm = FakeLLM(respond)
    builder = PromptBuilder(patterns=["脾虛濕盛"])
    return Pipeline(llm, StubRetriever(), load_products(), builder=builder).run(profile), llm


def test_empty_products_are_asked_again_then_used():
    picked = {**EMPTY, "products": [{"product_id": "RC-C-2529", "reason": "一般選擇", "caution": ""}]}
    out, llm = run(cat(), EMPTY, picked)
    assert NO_PRODUCT in llm.calls[2]["messages"][-1]["content"]
    assert [p["name"] for p in out["products"]] == ["皇家 IN27 室內成貓專用乾糧"]
    assert out["debug"]["products_filled"] is False


@pytest.mark.parametrize("second", [
    EMPTY, LLMError("逾時"), {**EMPTY, "diet_advice": [{"advice": "x", "reason": "", "sources": ["FAKE"]}]}])
def test_program_fills_in_when_the_model_still_picks_nothing(second):
    out, llm = run(cat(), EMPTY, second)
    assert out["status"] == "ok" and len(llm.calls) == 3
    assert out["health_status"]["summary"] == "目前狀況穩定。"
    assert 1 <= len(out["products"]) <= 2 and out["debug"]["products_filled"]
    for p in out["products"]:
        assert p["name"].startswith("皇家 ") and p["reason"].startswith("一般選擇") and p["url"]
        assert "先問獸醫" in p["caution"]


def test_other_llm_failures_still_fail():
    bad = {**EMPTY, "diet_advice": [{"advice": "x", "reason": "", "sources": ["FAKE"]}]}
    assert run(cat(), bad, LLMError("逾時"))[0]["status"] == "error"


def test_referral_has_no_products_or_diet_note():
    out, _ = run(cat(notes="一直抽搐"), KEEP)
    assert out["status"] == "referral" and out["products"] == [] and not out.get("diet_note")


def test_keep_diet_line_comes_with_products():
    out, _ = run(cat(), KEEP)
    assert out["diet_note"].startswith(KEEP_DIET_NOTE) and out["products"]


@pytest.mark.parametrize("profile, result", [
    (cat(), EMPTY),                                                       # 資料不足
    (cat(current_food=""), KEEP),                                         # 不知道目前吃什麼
    (cat(current_food="雞肉罐頭", allergies=["雞肉"]), KEEP),             # 正在吃過敏的食材
    (cat(), {**KEEP, "diet_advice": [{"advice": "x", "reason": "", "sources": ["FAKE"]}]}),   # 內容被清掉
])
def test_keep_diet_line_is_not_guessed(profile, result):
    assert run(profile, result)[0]["diet_note"] == ""


PETS = [({"species": s, "age_years": a, "weight_kg": w}) for s, ages, weights in (
    ("cat", (0.4, 3, 8, 11, 13, 16), (4,)), ("dog", (0.5, 3, 6, 9, 13), (3, 8, 20, 35))) for a in ages for w in weights]


@pytest.mark.parametrize("pet", PETS + [{"species": "cat"}, {"species": "dog"}], ids=str)
@pytest.mark.parametrize("needs", [[], ["泌尿道"]], ids=str)
def test_every_age_and_size_gets_a_suitable_pick(pet, needs):
    profile = {"pet": pet, "owner_report": {}, "observations": {}}
    eligible = ProductFilter(load_products()).filter(profile, needs, limit=None)
    picks = general_picks(eligible, profile, needs)
    by_id = {p["product_id"]: p for p in eligible}
    assert 1 <= len(picks) <= 2
    for p in picks:
        item = by_id[p["product_id"]]
        assert "母貓" not in item["name"] and "母犬" not in item["name"]
        assert "購買前請先核對成分" in p["caution"]       # 沒有過敏資料
        if "age_years" not in pet:
            assert "adult" in item["life_stage"] and "適用年齡" in p["caution"]
    if not needs and pet.get("age_years", 9) < 1 and pet["species"] == "dog":
        sizes = ["迷你", "小型", "中型", "大型"]
        now = {3: 0, 8: 1, 20: 2, 35: 3}[pet["weight_kg"]]
        assert sizes.index(by_id[picks[0]["product_id"]]["size"]) >= now


def test_fill_respects_allergies_and_stays_empty_when_nothing_is_safe():
    out, _ = run(cat(allergies=["玉米"]), EMPTY)
    by_id = {p["product_id"]: p for p in load_products()}
    assert out["products"]
    assert not any(product_allergy_problems(by_id[p["product_id"]], ["玉米"]) for p in out["products"])
    out, llm = run(cat(allergies=["穀物", "玉米", "米", "魚", "雞", "大豆", "牛奶", "肉"]), KEEP)
    assert out["products"] == [] and len(llm.calls) == 2 and out["diet_note"] == KEEP_DIET_NOTE
