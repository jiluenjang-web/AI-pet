"""飼主文字的就醫判讀：LLM 在規劃查詢時順便挑代碼，程式查表決定等級，LLM 沒讀到時改用關鍵字。

這裡用假 LLM 測每一條路線。真的模型挑得準不準，用 scripts/eval_text_signs.py 測。
"""
import copy

import pytest

from petrag import red_flags as rf
from petrag.llm import LLMError
from petrag.llm.fake import FakeLLM
from petrag.pipeline import Pipeline
from petrag.planner import Planner, read_signs, read_unclear
from petrag.product_filter import load_products
from petrag.prompts import PromptBuilder
from petrag.red_flags import NOT_READ, referral_result, red_flags, visit_soon
from petrag.schemas import QUERY_PLAN_SCHEMA
from petrag.soon_causes import SOON_CAUSES
from petrag.sources import from_session_package
from petrag.symptom_details import SOON_NOTES, URGENT_NOTES, find_notes
from petrag.text_signs import HELPER, SIGNS, SOON, UNCLEAR, URGENT, owner_text, unclear_notes, with_signs
from petrag.urgent_causes import CAUSES, find_cause
from stub_retriever import StubRetriever
from test_pipeline import PATTERNS, PLAN, SAMPLE_PRODUCTS, smart_llm
from test_session_package import eye_images, intake

HEALTHY = {"age": "3y0m:exact", "weight_kg": 4, "appetite": "same", "energy": "same", "stool": ["formed"],
           "urination": ["none"], "vomiting_days": 0}


def profile(concern="", species="cat", **answers):
    return from_session_package(intake(species, images=eye_images(), **{**HEALTHY, **({"concern": concern} if concern else {}), **answers}))


def run(p, llm):
    retriever = StubRetriever()
    out = Pipeline(llm, retriever, load_products(SAMPLE_PRODUCTS), builder=PromptBuilder(patterns=PATTERNS)).run(p)
    return out, len(llm.calls), len(retriever.calls)


# ---------- 對照表 ----------

@pytest.mark.parametrize("code", SIGNS)
def test_every_sign_has_a_level_a_cause_and_details(code):
    sign = SIGNS[code]
    assert sign.meaning
    for species in ("cat", "dog"):
        p = with_signs(profile("牠怪怪的", species), [code])
        if sign.level == URGENT:
            assert red_flags(p) == [sign.reason]
            assert find_cause(CAUSES, sign.reason, species, False) and find_notes(URGENT_NOTES, sign.reason, species, False)
        elif sign.level == SOON:
            assert red_flags(p) == [] and visit_soon(p) == [sign.reason]
            assert find_cause(SOON_CAUSES, sign.reason, species, False) and find_notes(SOON_NOTES, sign.reason, species, False)
        else:
            assert sign.level == HELPER and red_flags(p) == []
            alone = {"watery_stool": rf.WATERY_STOOL, "retching": rf.RETCHING, "swollen_belly": rf.BELLY}
            assert visit_soon(p) == ([alone[code]] if code in alone else [])


def test_every_keyword_reason_is_covered_by_a_sign():
    """關鍵字規則看得出的狀況，LLM 的清單也要有，改用 LLM 才不會少攔。"""
    reasons = {r for _, r in [*rf.RULES, *rf.URGENT_TEXT, *rf.SOON_TEXT]} | {r for *_, r in [*rf.EYE_TEXT, *rf.EYE_SOON_TEXT]}
    same = {rf.MANY_VOMITS: rf.VOMITING}        # 兩條關鍵字規則，合成 vomiting_repeated
    assert {same.get(r, r) for r in reasons} - {s.reason for s in SIGNS.values()} == set()


@pytest.mark.parametrize("signs,answers,urgent", [
    (["watery_stool"], {}, False), (["watery_stool", "vomited"], {}, True), (["watery_stool", "weak"], {}, True),
    (["watery_stool"], {"age": "0y6m:exact"}, True), (["watery_stool"], {"energy": "less"}, True),
    (["vomited", "weak"], {}, False), (["vomited"], {"stool": ["liquid"]}, True), ([], {"stool": ["liquid"]}, False)])
def test_watery_stool_level_combines_text_and_answers(signs, answers, urgent):
    p = with_signs(profile("拉肚子", **answers), signs)
    assert bool(red_flags(p)) == urgent
    assert urgent or bool(visit_soon(p)) == ("watery_stool" in signs or "stool" in answers)


BOTH = ["retching", "swollen_belly"]


@pytest.mark.parametrize("species,pet,signs,urgent", [
    ("dog", {"weight_kg": 30}, BOTH, True),                                         # 大型犬
    ("dog", {"weight_kg": 25}, BOTH, False),                                        # 中型、成年、沒填品種
    ("dog", {"weight_kg": 25, "breed": "巴吉度"}, BOTH, True),                      # 好發犬種
    ("dog", {"weight_kg": 25, "breed": "貴賓"}, BOTH, False), ("dog", {"weight_kg": 25, "breed": "標準貴賓"}, BOTH, True),
    ("dog", {"weight_kg": 12, "age": "7y0m:exact"}, BOTH, True),                    # 老年
    ("dog", {"weight_kg": None}, BOTH, True),                                       # 沒填體重，排除不了大型犬
    ("dog", {"weight_kg": 50, "breed": "大丹犬", "age": "9y0m:exact"}, ["retching"], False),      # 風險再高，也要兩項都有
    ("dog", {"weight_kg": 50, "breed": "大丹犬", "age": "9y0m:exact"}, ["swollen_belly"], False),
    ("cat", {"weight_kg": 9, "age": "12y0m:exact"}, BOTH, False),                   # 貓不列入
])
@pytest.mark.parametrize("by_llm", [True, False])
def test_gdv_needs_both_symptoms_and_a_risk(species, pet, signs, urgent, by_llm):
    words = {"retching": "一直乾嘔", "swollen_belly": "肚子突然鼓起來"}
    out, _, _ = run(profile("，".join(words[c] for c in signs), species, **pet), smart_llm(signs=signs if by_llm else None))
    assert out["status"] == ("referral" if urgent else "ok")
    if urgent:
        assert [d["possible"] for d in out["urgent"]] == ["胃扭轉（胃脹大後扭轉）"]
    else:
        assert out["vet_visit"] == [{"retching": rf.RETCHING, "swollen_belly": rf.BELLY}[c] for c in signs]
        assert "胃扭轉" not in str(out["visit_details"])
        assert all("請立刻就醫" in d["why"] for d in out["visit_details"])


@pytest.mark.parametrize("breed,risky", [
    ("秋田", True), ("German Shepherd", True), ("德國牧羊犬混米克斯", True), ("黃金獵犬", False), ("米克斯", False), ("", False),
    ("玩具貴賓", False), ("紅貴賓", False)])
def test_gdv_breeds(breed, risky):
    assert rf.gdv_risk({"species": "dog", "age_years": 3, "weight_kg": 20, "breed": breed}) == risky


# ---------- 走完整條流程 ----------

def test_urgent_sign_stops_before_retrieval():
    """「抽慉」是錯字，關鍵字抓不到；LLM 看得懂。只呼叫 1 次 LLM，不檢索。"""
    p = profile("牠剛剛突然抽慉")
    assert red_flags(p) == []
    out, calls, searches = run(p, smart_llm(signs=["seizure"]))
    assert (out["status"], calls, searches) == ("referral", 1, 0)
    assert out["products"] == [] and out["diet_advice"] == []
    assert [(d["finding"], d["basis"]) for d in out["urgent"]] == [("抽搐或痙攣", "你填寫的描述")]


def test_answers_and_numbers_stop_without_any_llm_call():
    for answers in ({"stool": ["blood"]}, {"vomiting_days": 2}, {"appetite": "refuse", "hours_since_meal": 30}):
        out, calls, searches = run(profile("精神不錯", **answers), smart_llm())
        assert (out["status"], calls, searches) == ("referral", 0, 0)
        assert out["urgent"][0]["basis"] == "問卷的回答"


def test_soon_sign_goes_into_the_report():
    out, calls, _ = run(profile("嘴巴聞起來怪怪的"), smart_llm(signs=["mouth"]))
    assert (out["status"], calls) == ("ok", 2) and out["products"]
    assert out["vet_visit"] == [rf.MOUTH] and out["visit_details"][0]["basis"] == "你填寫的描述"
    assert out["reminders"] == []


def test_keyword_only_hit_is_a_reminder_not_a_stop():
    p = profile("鄰居家的柴犬昨天抽搐送醫，我家這隻被嚇到躲起來")
    assert red_flags(p)
    out, _, _ = run(p, smart_llm())
    assert out["status"] == "ok" and out["products"]
    assert len(out["reminders"]) == 1 and "抽搐" in out["reminders"][0] and "請立刻就醫" in out["reminders"][0]


def test_no_text_means_no_signs():
    """沒寫字時，LLM 就算亂挑代碼也不算。"""
    out, _, _ = run(profile(), smart_llm(signs=["seizure", "mouth"]))
    assert out["status"] == "ok" and out["vet_visit"] == [] and out["reminders"] == []


# ---------- 有提到、但資訊不足 ----------

REFUSING = "感覺最近食慾變差，有拒食的情況。"        # Alan 2027-01-02 測試時寫的原句
READ = {"unclear": ["fasting"]}
FAILED = {"signs": None}                             # LLM 沒讀到，由關鍵字接手


@pytest.mark.parametrize("appetite", ["same", "less", "variable", "unsure"])
@pytest.mark.parametrize("llm", [READ, FAILED])
def test_refusing_without_a_duration_stops(appetite, llm):
    out, _, searches = run(profile(REFUSING, appetite=appetite), smart_llm(**llm))
    assert (out["status"], searches) == ("referral", 0)
    assert [(d["finding"], d["basis"]) for d in out["urgent"]] == [(rf.REFUSING_UNKNOWN_HOURS, "你填寫的描述")]


@pytest.mark.parametrize("llm", [READ, FAILED])
@pytest.mark.parametrize("age,hours,stops", [("3y0m:exact", 3, False), ("3y0m:exact", 24, True), ("0y6m:exact", 8, True)])
def test_answered_hours_decide_when_the_owner_gave_them(llm, age, hours, stops):
    out, _, _ = run(profile(REFUSING, age=age, appetite="refuse", hours_since_meal=hours), smart_llm(**llm))
    assert out["status"] == ("referral" if stops else "ok")


@pytest.mark.parametrize("code", [c for c, u in UNCLEAR.items() if not u.stop])
def test_other_unclear_signs_are_a_reminder_on_top(code):
    u = UNCLEAR[code]
    out, calls, _ = run(profile("牠怪怪的"), smart_llm(unclear=[code]))
    assert (out["status"], calls) == ("ok", 2) and out["products"]
    assert out["reminders"] == [f"你寫的文字提到「{u.about}」，但沒有寫{u.missing}。如果{u.when}，請立刻就醫；沒有的話，可以繼續參考下面的建議。"]


def test_only_refusing_food_stops_when_unclear():
    """要多攔一項，得先問過 Alan。"""
    assert [c for c, u in UNCLEAR.items() if u.stop] == ["fasting"]
    assert all(SIGNS[c].level == URGENT for c in UNCLEAR)


def test_a_clear_sign_wins_over_unclear():
    p = with_signs(profile("一直吐"), ["vomiting_repeated"], ["vomiting_repeated"])
    assert red_flags(p) == [rf.VOMITING] and unclear_notes(p) == []
    assert red_flags(with_signs(profile("兩天沒吃，一直拒食"), ["fasting"], ["fasting"])) == [rf.FASTING]
    assert red_flags(profile("拒食超過一天")) == [rf.FASTING]


@pytest.mark.parametrize("code,answers,reminded", [
    ("vomiting_repeated", {}, True), ("vomiting_repeated", {"vomiting_days": 1}, True),
    ("vomiting_repeated", {"vomiting_days": 1, "vomiting_24h": 1}, False),
    ("blue_tongue", {}, True), ("blue_tongue", {"tongue_color_change": "usual"}, False)])
def test_answers_make_the_reminder_unnecessary(code, answers, reminded):
    p = profile("最近會吐")
    p = {**p, "intake": {**p["intake"], **answers}}
    assert bool(unclear_notes(with_signs(p, [], [code]))) == reminded


def test_unclear_vomiting_still_makes_watery_stool_urgent():
    assert red_flags(with_signs(profile("拉水，也會吐"), ["watery_stool"], ["vomiting_repeated"]))


def test_keyword_hit_is_not_reminded_twice():
    """關鍵字也命中同一件事時，只留「沒寫清楚」的提醒，不說「不是牠現在的狀況」。"""
    p = profile("昨天吐了三次嗎？我不確定")
    assert red_flags(p) == [rf.MANY_VOMITS]
    out, _, _ = run(p, smart_llm(unclear=["vomiting_repeated"]))
    assert len(out["reminders"]) == 1 and "但沒有寫吐了幾次" in out["reminders"][0]


def test_no_text_means_nothing_is_unclear():
    out, _, _ = run(profile(), smart_llm(unclear=["fasting", "fever"]))
    assert out["status"] == "ok" and out["reminders"] == []


def test_read_unclear_keeps_codes_that_can_be_unclear():
    assert read_unclear({"unclear_signs": ["fever", "toxic", 3]}) == ["fever"]
    assert read_unclear({}) == read_unclear({"unclear_signs": "fever"}) == []


def test_bad_plan_is_retried_when_answered_hours_settle_it():
    bad = {**PLAN, "queries": [], "signs": [], "unclear_signs": ["fasting"]}
    p = profile(REFUSING, appetite="refuse", hours_since_meal=3)
    llm = FakeLLM([bad, {**PLAN, "signs": []}])
    plan = Planner(llm, PromptBuilder(patterns=PATTERNS)).plan(p)
    assert plan["queries"] and plan["unclear_signs"] == ["fasting"] and len(llm.calls) == 2
    llm = FakeLLM([bad])
    Planner(llm, PromptBuilder(patterns=PATTERNS)).plan(profile(REFUSING))
    assert len(llm.calls) == 1


# ---------- LLM 沒讀到文字時 ----------

def test_keywords_take_over_when_the_llm_fails():
    def down(system, messages):
        raise LLMError("已達用量上限")
    out, _, searches = run(profile("牠剛剛抽搐"), FakeLLM(down))
    assert (out["status"], searches) == ("referral", 0)
    assert run(profile("精神不錯"), FakeLLM(down))[0]["status"] == "error"


@pytest.mark.parametrize("signs", [None, "seizure", ["made_up"]])
def test_keywords_take_over_when_signs_are_missing_or_unknown(signs):
    def respond(system, messages):
        plan = copy.deepcopy(PLAN)
        del plan["signs"]
        return plan if signs is None else {**plan, "signs": signs}
    assert run(profile("牠剛剛抽搐"), FakeLLM(respond))[0]["status"] == "referral"
    generate = smart_llm()
    llm = FakeLLM(lambda s, m: respond(s, m) if "查詢規劃" in s else generate.generate_json(s, m, {}))
    out = run(profile("有口臭"), llm)[0]
    assert out["status"] == "ok" and out["vet_visit"] == [rf.MOUTH] and out["reminders"] == [NOT_READ]


def test_read_signs_keeps_known_codes():
    assert read_signs({"signs": ["seizure", "made_up", 3]}) == ["seizure"]
    assert read_signs({"signs": []}) == []
    assert read_signs({}) is None and read_signs([]) is None


def test_planner_does_not_retry_a_bad_plan_when_it_is_urgent(cat_profile):
    bad = {"candidate_patterns": [], "queries": [], "needs": [], "signs": ["toxic"]}
    llm = FakeLLM([bad])
    plan = Planner(llm, PromptBuilder(patterns=PATTERNS)).plan(cat_profile)
    assert plan["signs"] == ["toxic"] and len(llm.calls) == 1


def test_signs_from_both_tries_count(cat_profile):
    llm = FakeLLM([{**PLAN, "needs": ["不存在"], "signs": ["mouth"]}, {**PLAN, "signs": ["ear"]}])
    assert Planner(llm, PromptBuilder(patterns=PATTERNS)).plan(cat_profile)["signs"] == ["mouth", "ear"]


# ---------- 送給 LLM 的內容 ----------

def test_prompt_shows_only_what_the_owner_typed():
    p = profile("最近怕冷", notes="住在  二樓", history="yes", history_notes="去年抽搐過", skin_coat=["greasy"])
    assert owner_text(p) == "這次最想記錄：最近怕冷\n其他補充：住在 二樓"
    prompt = PromptBuilder(patterns=PATTERNS).build("plan", profile=p)
    section = prompt.messages[0]["content"].split("【飼主自己寫的文字】\n")[1].split("\n\n【")[0]
    assert section == owner_text(p)
    assert all(f"- {code}：" in prompt.system for code in SIGNS)
    assert all(f"- {code}：{u.hint}" in prompt.system for code, u in UNCLEAR.items())
    assert "owner_texts" not in prompt.messages[0]["content"]
    assert "（沒有寫）" in PromptBuilder(patterns=PATTERNS).build("plan", profile=profile()).messages[0]["content"]


def test_schema_only_allows_listed_codes():
    assert QUERY_PLAN_SCHEMA["properties"]["signs"]["items"]["enum"] == list(SIGNS)
    assert QUERY_PLAN_SCHEMA["properties"]["unclear_signs"]["items"]["enum"] == list(UNCLEAR)
    assert {"signs", "unclear_signs"} <= set(QUERY_PLAN_SCHEMA["required"])


def test_profiles_without_a_questionnaire_use_the_whole_description(cat_profile):
    assert "最近比較怕冷" in owner_text(cat_profile) and "舌" in owner_text(cat_profile)


def test_referral_keeps_the_photo_as_the_basis():
    p = {**profile("沒什麼特別"), "photo_signs": ["squinting"]}
    judged = with_signs(p, [])
    assert referral_result(red_flags(judged), judged)["urgent"][0]["basis"] == "眼睛照片"
