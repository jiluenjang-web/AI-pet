"""整條查詢流程的串接測試：假 LLM + retriever 替身 + 範例商品表。"""
import copy
import json
import re

import pytest

from petrag.llm import LLMError
from petrag.llm.fake import FakeLLM
from petrag.pipeline import Pipeline
from petrag.product_filter import load_products
from petrag.prompts import PromptBuilder
from stub_retriever import StubRetriever

from pathlib import Path as _P
SAMPLE_PRODUCTS = _P(__file__).parent / "data" / "products_sample.json"

PATTERNS = ["脾虛濕盛", "氣血兩虛", "血熱生風"]
PLAN = {"candidate_patterns": ["脾虛濕盛"],
        "queries": [{"kb": "A", "q": "淡白舌 白膩苔 脾虛"},
                    {"kb": "B", "q": "脾虛濕盛 食療"}],
        "needs": ["腸胃敏感", "高齡"], "signs": []}


def ids_in_prompt(messages):
    text = messages[0]["content"]
    chunk_ids = re.findall(r"^\[([A-Z]-[\w-]+)\]", text, flags=re.M)
    product_ids = re.findall(r'"product_id": "([^"]+)"', text)
    return chunk_ids, product_ids


def smart_llm(bad_first_result=False, signs=(), unclear=()):
    """signs 是假 LLM 從飼主文字挑出的狀況代碼，None 是沒有給；unclear 是資訊不足的代碼。依 system prompt 判斷是規劃還是生成，生成時只引用 prompt 裡真的有的 id。"""
    state = {"gen_calls": 0}

    def respond(system, messages):
        if "查詢規劃" in system:
            plan = copy.deepcopy(PLAN)
            del plan["signs"]
            return plan if signs is None else {**plan, "signs": list(signs), "unclear_signs": list(unclear)}
        state["gen_calls"] += 1
        chunk_ids, product_ids = ids_in_prompt(messages)
        result = {
            "health_status": {"summary": "整體偏向脾虛濕盛。", "patterns": [
                {"name": "脾虛濕盛", "confidence": "中", "evidence": ["舌色淡白"],
                 "sources": chunk_ids[:1]}]},
            "diet_advice": [{"advice": "少生冷", "reason": "顧脾胃", "sources": chunk_ids[-1:]}],
            "products": [{"product_id": pid, "reason": "腸胃敏感", "caution": ""}
                         for pid in product_ids[:1]],
            "warnings": [],
        }
        if bad_first_result and state["gen_calls"] == 1:
            result["products"].append({"product_id": "SAMPLE-C-02", "reason": "x", "caution": ""})
            result["diet_advice"][0]["sources"] = ["NOT-REAL-1"]
        return result

    return FakeLLM(respond)


@pytest.fixture
def builder():
    return PromptBuilder(patterns=PATTERNS)


def run(cat_profile, builder, llm, retriever=None):
    pipe = Pipeline(llm, retriever or StubRetriever(), load_products(SAMPLE_PRODUCTS), builder=builder)
    return pipe.run(cat_profile)


def test_full_flow_ok(cat_profile, builder):
    llm = smart_llm()
    retriever = StubRetriever()
    out = run(cat_profile, builder, llm, retriever)
    assert out["status"] == "ok"
    assert len(llm.calls) == 2                       # 每次查詢 LLM 呼叫 2 次
    assert retriever.calls == [PLAN["queries"]]      # retriever 收到 plan 的 queries
    assert out["disclaimer"]
    assert out["products"][0]["name"].startswith("範例－")
    # 推薦商品都在候選內、不含飼主的過敏原（雞肉）
    assert {p["product_id"] for p in out["products"]} <= set(out["debug"]["candidate_ids"])
    assert "SAMPLE-C-02" not in out["debug"]["candidate_ids"]
    # 引用的段落都在這次檢索結果裡
    got = {s["chunk_id"] for s in out["sources"]}
    for item in out["health_status"]["patterns"] + out["diet_advice"]:
        assert set(item["sources"]) <= got
    assert out["debug"]["guard_retried"] is False
    json.dumps(out, ensure_ascii=False)              # 可以直接丟給前端


def test_guard_retry_fixes_result(cat_profile, builder):
    llm = smart_llm(bad_first_result=True)
    out = run(cat_profile, builder, llm)
    assert out["status"] == "ok"
    assert len(llm.calls) == 3
    retry_msgs = llm.calls[2]["messages"]
    assert [m["role"] for m in retry_msgs] == ["user", "assistant", "user"]
    assert "SAMPLE-C-02" in retry_msgs[2]["content"]
    assert out["debug"]["guard_retried"] is True and out["debug"]["guard_errors"] == []


def test_guard_sanitizes_when_retry_also_fails(cat_profile, builder):
    def respond(system, messages):
        if "查詢規劃" in system:
            return copy.deepcopy(PLAN)
        chunk_ids, product_ids = ids_in_prompt(messages)
        return {"health_status": {"summary": "s", "patterns": []},
                "diet_advice": [{"advice": "a", "reason": "r", "sources": ["FAKE-9"]}],
                "products": [{"product_id": "SAMPLE-C-02", "reason": "", "caution": ""},
                             {"product_id": product_ids[0], "reason": "", "caution": ""}],
                "warnings": []}
    out = run(cat_profile, builder, FakeLLM(respond))
    assert out["status"] == "ok"
    assert [p["product_id"] for p in out["products"]] != [] and \
        "SAMPLE-C-02" not in [p["product_id"] for p in out["products"]]
    assert out["diet_advice"] == []
    assert out["debug"]["guard_errors"]


def test_drops_chunks_for_other_species(cat_profile, builder):
    """只適用狗的段落不能拿來回答貓；沒標 species 的當作都適用。"""
    def chunk(cid, score, **extra):
        return {"chunk_id": cid, "kb": cid[0], "source": "s", "section": "x", "lang": "zh-TW",
                "text": "t", "score": score, **extra}

    class Mixed:
        def retrieve(self, queries, top_n=8):
            return [chunk("A-dog-001", 0.9, species=["dog"]), chunk("A-cat-001", 0.8, species=["cat"]),
                    chunk("B-any-001", 0.7), chunk("B-both-001", 0.6, species=["dog", "cat"])][:top_n]

    pipe = Pipeline(smart_llm(), Mixed(), load_products(SAMPLE_PRODUCTS), builder=builder, top_n=2)
    assert [s["chunk_id"] for s in pipe.run(cat_profile)["sources"]] == ["A-cat-001", "B-any-001"]


def test_allergen_foods_hidden_from_llm_and_dropped_from_advice(cat_profile, builder):
    """對雞肉過敏：LLM 看不到段落裡的雞肉；自己寫出來的話重試一次，還有就刪掉。"""
    class Diet:
        def retrieve(self, queries, top_n=8):
            return [{"chunk_id": "B-x-001", "kb": "B", "source": "s", "section": "x", "lang": "zh-TW",
                     "text": "溫性食物能幫助脾：雞肉、羊肉。", "score": 0.9}]
    seen = []

    def respond(system, messages):
        if "查詢規劃" in system:
            return copy.deepcopy(PLAN)
        seen.append(messages)
        return {"health_status": {"summary": "s", "patterns": []}, "products": [], "warnings": [],
                "diet_advice": [{"advice": a, "reason": "r", "sources": ["B-x-001"]} for a in ("羊肉", "雞肉")]}

    assert cat_profile["owner_report"]["allergies"] == ["雞肉"]
    out = Pipeline(FakeLLM(respond), Diet(), load_products(SAMPLE_PRODUCTS), builder=builder).run(cat_profile)
    assert "溫性食物能幫助脾：（過敏原，已隱藏）、羊肉。" in seen[0][0]["content"]
    assert len(seen) == 2 and "提到過敏食材（雞肉）" in seen[1][-1]["content"]
    assert [a["advice"] for a in out["diet_advice"]] == ["羊肉"]
    assert "請不要餵食" in out["warnings"][-1]


def test_red_flag_skips_llm(cat_profile, builder):
    cat_profile["intake"] = {"stool": ["blood"]}
    llm = smart_llm()
    out = run(cat_profile, builder, llm)
    assert out["status"] == "referral" and out["products"] == []
    assert llm.calls == []


def test_retrieval_error_is_friendly(cat_profile, builder):
    out = run(cat_profile, builder, smart_llm(), StubRetriever(fail=True))
    assert out["status"] == "error" and "知識庫" in out["message"]


def test_llm_error_is_friendly(cat_profile, builder):
    out = run(cat_profile, builder, FakeLLM([LLMError("429 quota")]))
    assert out["status"] == "error" and "AI 分析" in out["message"]


def test_dog_sample_flows_too(builder):
    from pathlib import Path
    from petrag.sources import FileSource, load_profile
    dog = load_profile(FileSource(Path(__file__).resolve().parents[1] / "data" / "pets"),
                       "sample-dog-001")
    out = Pipeline(smart_llm(), StubRetriever(), load_products(SAMPLE_PRODUCTS), builder=builder).run(dog)
    assert out["status"] == "ok"
    assert all(pid.startswith("SAMPLE-D") for pid in out["debug"]["candidate_ids"])


def test_real_products_chicken_allergic_cat_gets_caution(cat_profile, builder):
    """雞肉過敏的熟齡貓：只剩成分不明確的濕糧，推薦時 caution 一定要有確認提醒。"""
    from petrag.product_filter import UNCERTAIN_ALLERGEN_NOTE
    llm = smart_llm()
    out = Pipeline(llm, StubRetriever(), load_products(), builder=builder).run(cat_profile)
    assert out["status"] == "ok" and out["products"]
    prompt = llm.calls[1]["messages"][0]["content"]
    assert "allergen_note" in prompt
    for p in out["products"]:
        assert UNCERTAIN_ALLERGEN_NOTE in p["caution"]
        assert p["url"].startswith("https://www.royalcanin.com/tw/")


def test_real_products_dog(builder):
    from pathlib import Path
    from petrag.sources import FileSource, load_profile
    dog = load_profile(FileSource(Path(__file__).resolve().parents[1] / "data" / "pets"),
                       "sample-dog-001")
    out = Pipeline(smart_llm(), StubRetriever(), load_products(), builder=builder).run(dog)
    assert out["status"] == "ok" and out["products"]
    assert out["products"][0]["product_id"].startswith("RC-D-")
    assert all(p["name"].startswith("皇家 ") for p in out["products"])


def test_visit_soon_keeps_the_advice_and_is_reported(cat_profile, builder):
    profile = copy.deepcopy(cat_profile)
    profile["owner_report"]["notes"] = "有口臭"
    profile["unsure"] = ["appetite"]
    pipe = Pipeline(smart_llm(signs=["mouth"]), StubRetriever(), load_products(SAMPLE_PRODUCTS), builder=builder)
    out = pipe.run(profile)
    assert out["status"] == "ok" and out["products"] and out["diet_advice"]
    assert [d["finding"] for d in out["visit_details"]] == out["vet_visit"]
    assert any("口臭" in r for r in out["vet_visit"]) and "單獨餵食" in out["reminders"][0]
