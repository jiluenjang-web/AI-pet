"""夥伴的 session_package → PetProfile。"""
import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from petrag import output_guard
from petrag.product_filter import ProductFilter, life_stage, load_products, min_age_years
from petrag.red_flags import KNOWN_CODES, LIMITS, PHOTO_RULES, TONGUE_COLORS, red_flags, reminders, visit_soon
from petrag.sources import ProfileError, data_notes, from_session_package
from petrag.sources import intake_v1
from petrag.sources import session_package as sp

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = json.loads((ROOT / "contracts/examples/session-package.json").read_text("utf-8"))


def answer(question_id, value, state="answered"):
    return {"question_id": question_id, "question_instance_id": f"i-{question_id}",
            "answer_state": state, "value": value}


def package(general=(), followup=(), species="cat", images=None, version="general-v0.1"):
    """以夥伴的契約範例為底，換掉問卷答案。"""
    p = copy.deepcopy(EXAMPLE)
    ids = {"pet_id": p["pet_id"], "session_id": p["session_id"]}
    first = [answer("species", species)] if species else []
    p["questionnaire_responses"] = [
        {**ids, "questionnaire_id": "general", "questionnaire_version": version,
         "answers": first + list(general)},
        {**ids, "questionnaire_id": "followup", "questionnaire_version": "followup-v0.1",
         "answers": list(followup)}]
    if images is not None:
        p["image_results"] = images
    return p


def intake(species="cat", followup=(), images=None, **values):
    """general-intake-v1 問卷的資料包；沒寫到的題目就是沒回答。"""
    return package([answer(q, v) for q, v in values.items()], followup, species, images, intake_v1.VERSION)


def notes_of(p):
    return data_notes(p, from_session_package(p))


# ---------- 欄位轉換 ----------

def test_general_answers_map_to_profile():
    p = from_session_package(package([
        answer("weight_kg", 4.2), answer("age_group", "senior"),
        answer("appetite_energy", "reduced"), answer("elimination", "changed"),
        answer("medications", ["eye_drops", "supplement_or_herbal"]),
        answer("pet_name", "咪咪"), answer("last_weight_date", "2026-12-01")]))
    assert p["pet"] == {"species": "cat", "weight_kg": 4.2, "age_group": "senior"}
    assert p["owner_report"] == {"notes": "食慾與精神：食慾或精神變差\n排便與排尿：有改變\n"
                                          "目前用藥或保健品：眼藥、保健品／草本產品"}
    assert "intake" not in p


def test_unknown_and_skipped_are_not_treated_as_no():
    p = from_session_package(package([
        answer("weight_kg", None, "unknown"), answer("age_group", "unknown"),
        answer("medications", None, "skipped"), answer("recent_exposure", ["unknown"]),
        answer("elimination", None, "not_asked")]))
    assert p["pet"] == {"species": "cat"}
    assert p["owner_report"] == {}


def test_photo_observations_become_text():
    obs = from_session_package(package())["observations"]
    # 範例的右眼要重拍，所以只有左眼
    assert obs["eyes"] == "左眼：發紅；無法判讀：混濁"
    assert "舌體偏紅（舌尖）" in obs["tongue"] and "深色色素樣區（舌中段）" in obs["tongue"]
    assert "舌體偏淡白" not in obs["tongue"]          # not_observed 不寫成有看到


def test_no_usable_photo_leaves_observation_out():
    images = copy.deepcopy(EXAMPLE["image_results"])
    for block in images:
        for image in block["images"]:
            image.update(status="processing_failed", observations=None)
    assert from_session_package(package(images=images))["observations"] == {}


def test_same_followup_for_both_eyes_is_merged():
    p = from_session_package(package(followup=[
        answer("eye_redness_onset", "today"), answer("eye_redness_onset", "over_14_days")]))
    assert p["owner_report"]["notes"] == ("眼睛發紅何時開始：今天才注意到、超過 14 天\n"
                                          "14 天內的變化：眼睛發紅\n持續超過 14 天：眼睛發紅")


def test_red_flag_questions_go_to_intake():
    """新版的糞便、嘔吐、排尿代碼要直接能觸發紅旗。"""
    p = from_session_package(intake(stool=["soft", "blood"]))
    assert p["intake"] == {"stool": ["soft", "blood"]}
    assert red_flags(p)


def eye_images(**findings):
    """範例裡左眼可判讀、右眼要重拍；只改左眼的觀察。範例的左眼有發紅，先拿掉。"""
    images = copy.deepcopy(EXAMPLE["image_results"])
    images[0]["images"][0]["observations"].update({"redness": "not_observed"} | findings)
    return images


@pytest.mark.parametrize("sign", ["squinting", "cloudiness", "injury_or_bleeding"])
def test_urgent_eye_signs_are_red_flags(sign):
    profile = from_session_package(package(images=eye_images(**{sign: "observed"})))
    assert red_flags(profile) == [PHOTO_RULES[sign]]
    for value in ("not_observed", "unknown"):          # 看不清楚不等於看到
        profile = from_session_package(package(images=eye_images(**{sign: value})))
        assert red_flags(profile) == [] and "photo_signs" not in profile


def test_either_eye_counts_but_unreadable_photo_does_not():
    images = eye_images()
    left, right = images[0]["images"]
    right.update(status="ok", observations={**left["observations"], "squinting": "observed"})
    assert red_flags(from_session_package(package(images=images)))
    right["status"] = "retake_required"
    assert red_flags(from_session_package(package(images=images))) == []


def test_other_eye_signs_are_not_red_flags():
    signs = {k: "observed" for k in sp.EYE_FEATURES if k not in PHOTO_RULES}
    assert red_flags(from_session_package(package(images=eye_images(**signs)))) == []


def test_unknown_question_or_code_is_logged_not_guessed(caplog):
    p = from_session_package(package([answer("brand_new", "x"), answer("elimination", "exploded")]))
    assert p["owner_report"] == {}
    assert "brand_new" in caplog.text and "exploded" in caplog.text


@pytest.mark.parametrize("change,message", [
    (lambda p: p.pop("image_results"), "image_results"),
    (lambda p: p["image_results"][0].update(session_id="other"), "別次檢查"),
    (lambda p: p["questionnaire_responses"][0]["answers"].pop(0), "物種"),
])
def test_bad_package_is_rejected(change, message):
    p = package()
    change(p)
    with pytest.raises(ProfileError, match=message):
        from_session_package(p)


def test_labels_do_not_trigger_keyword_red_flags():
    """問卷選項的中文不能剛好撞到紅旗關鍵字，否則一般回答也會變成叫飼主就醫。"""
    pages = [answer(q, list(labels)) for q, (_, labels) in sp.CHOICES.items()
             if q not in KNOWN_CODES and q != "eye_discomfort"]      # 照片看到瞇眼才會問，回答瞇眼本來就要就醫
    every = {k: {"finding": "observed", "regions": []} for k in sp.TONGUE_FEATURES if k not in TONGUE_COLORS}
    images = copy.deepcopy(EXAMPLE["image_results"])
    images[1]["images"][0]["observations"] = every
    images[0]["images"][0]["observations"] = {
        k: "not_observed" if k in PHOTO_RULES else "observed" for k in sp.EYE_FEATURES}
    assert red_flags(from_session_package(package(pages, images=images))) == []
    every_answer = {q: list(labels) if labels else "測試" for q, (_, _, labels) in intake_v1.FIELDS.items()
                    if q not in KNOWN_CODES}
    every_answer |= {q: 0 for q in intake_v1.UNITS}
    assert red_flags(from_session_package(intake(**every_answer))) == []


def test_data_notes_tell_what_is_missing():
    notes = "\n".join(notes_of(package()))
    for part in ("示範模式", "右眼照片無法判讀", "年齡", "體重", "過敏"):
        assert part in notes
    notes = "\n".join(notes_of(package([answer("age_group", "adult"), answer("weight_kg", 4)])))
    assert "年齡" not in notes and "體重" not in notes


# ---------- 52 題問卷 ----------

def test_intake_answers_map_to_profile(caplog):
    p = from_session_package(intake(
        # 故意不照題目順序：資料包裡的順序是飼主儲存的先後
        food_intake="less", appetite="less", breed=" 米克斯 ", neutered="yes", weight_kg=4.2, age="3y5m:estimated",
        stool=["soft", "mucus"], stool_frequency="more", water_intake="more", water_source="shared",
        activity="same", energy="less", diet=["dry", "wet"], ration="雞肉乾糧\n每餐 30 公克", sex="male",
        vomiting_days=1, vomiting_24h=1, history="yes", history_notes="慢性腎病", medications=["supplement"], pet_name="咪咪"))
    assert p["pet"] == {"species": "cat", "breed": "米克斯", "neutered": True, "weight_kg": 4.2, "age_years": 3.42}
    assert p["owner_report"] == {
        "appetite": "減少；實際吃下的食量：減少",
        "stool": "偏軟、有黏液；每天排便次數：增加",
        "water_intake": "增加；觀察方式：多隻共用或有其他水源",
        "activity": "和平常一樣；精神與互動意願：減少",
        "current_food": "乾糧、罐頭或濕糧；主食內容與份量：雞肉乾糧 每餐 30 公克",
        "history": "確診疾病、重大外傷或手術：有\n病史說明：慢性腎病\n目前或過去 30 天用過：營養補充品",
        "notes": "性別：公\n過去 7 天嘔吐：1 天\n最近 24 小時嘔吐：1 次"}
    assert p["intake"] == {"appetite": "less", "energy": "less", "stool": ["soft", "mucus"], "vomiting_days": 1, "vomiting_24h": 1}
    assert red_flags(p) == [] and "咪咪" not in json.dumps(p, ensure_ascii=False)
    assert caplog.text == ""


def test_vaccine_date_and_name_reach_history():
    p = from_session_package(intake(vaccine_notes="八合一", vaccine_date="2026-10-01", vaccination="yes"))
    assert p["owner_report"]["history"] == "接種過疫苗：有\n最近一次接種日期：2026-10-01\n疫苗名稱：八合一"
    old = from_session_package(intake(vaccination="yes", vaccine_notes="2025/10 八合一"))   # 舊紀錄寫在同一欄
    assert old["owner_report"]["history"] == "接種過疫苗：有\n疫苗名稱：2025/10 八合一"


def test_intake_unknown_is_missing():
    p = package([answer(q, None, "unknown") for q in ("age", "neutered", "appetite", "stool", "reactions")],
                version=intake_v1.VERSION)
    profile = from_session_package(p)
    assert profile["pet"] == {"species": "cat"} and profile["owner_report"] == {} and "intake" not in profile
    assert any("年齡" in n for n in notes_of(p)) and any("過敏" in n for n in notes_of(p))


def test_old_vomiting_range_is_still_read():
    p = from_session_package(intake(vomiting="few"))
    assert p["owner_report"]["notes"] == "過去 7 天嘔吐：2～3 天"
    assert red_flags(p) == ["過去 7 天有 2 天以上嘔吐"]
    p = from_session_package(intake(vomiting="many", vomiting_days=1))      # 補答新題後只看新的
    assert p["owner_report"]["notes"] == "過去 7 天嘔吐：1 天" and red_flags(p) == []


def test_refusing_food_and_hours_reach_the_red_flags():
    p = from_session_package(intake(age="0y6m:exact", hours_since_meal=9, appetite="refuse", food_intake="less"))
    assert p["owner_report"]["appetite"] == "給牠食物也完全不吃；上次看到牠吃東西：9 小時前；實際吃下的食量：減少"
    assert red_flags(p) == ["給食物也完全不吃，距離上次進食已經 8 小時以上"]
    assert red_flags(from_session_package(intake(age="3y0m:exact", hours_since_meal=9, appetite="refuse"))) == []


def test_wellness_answers_reach_the_ai_and_the_reminder(builder):
    chosen = {q: [c for c in intake_v1.FIELDS[q][2] if c != "none"] for q in ("skin_coat", "ear_airway", "behavior")}
    p = from_session_package(intake(images=eye_images(), **chosen))
    assert red_flags(p) == []
    assert visit_soon(p) == ["皮膚紅腫、搔癢或有皮屑", "脫毛", "耳朵不適，可能是外耳炎", "口臭、牙結石或口腔發炎",
                             "打噴嚏或鼻子有分泌物", "走路跛行"]
    prompt = json.dumps(builder.build("plan", profile=p).messages, ensure_ascii=False)
    for word in ("毛油膩或有異味", "有痰的濕咳", "變得膽小、怕聲音"):
        assert word in prompt


def test_unsure_answers_become_reminders_not_flags():
    p = from_session_package(package([answer(q, None, "unknown") for q in ("appetite", "sleep")],
                                     images=eye_images(), version=intake_v1.VERSION))
    assert red_flags(p) == visit_soon(p) == []
    assert len(reminders(p)) == 1 and "單獨餵食" in reminders(p)[0]
    assert reminders(from_session_package(intake(appetite="less"))) == []


def tongue_images(**findings):
    images = eye_images()
    for feature, finding in findings.items():
        images[1]["images"][0]["observations"][feature] = {"finding": finding, "regions": []}
    return images


def test_tongue_color_uses_photo_and_followup_together():
    pale, purple = tongue_images(pale_tongue="observed"), tongue_images(blue_purple_tongue="observed")
    usual = [answer("tongue_color_change", "usual"), answer("tongue_color_signs", ["none"])]
    assert red_flags(from_session_package(intake(images=purple)))                  # 沒回答追問：從嚴
    p = from_session_package(intake(images=pale))
    assert red_flags(p) == [] and "蒼白" in visit_soon(p)[0]
    for images in (pale, purple):
        p = from_session_package(intake(images=images, followup=usual))
        assert red_flags(p) == visit_soon(p) == []
    both = tongue_images(pale_tongue="observed", blue_purple_tongue="observed")
    assert "偏紫" in red_flags(from_session_package(intake(images=both)))[0]
    unclear = tongue_images(blue_purple_tongue="unknown")
    assert red_flags(from_session_package(intake(images=unclear))) == []


def test_red_tongue_is_dropped_when_the_owner_sees_pink(builder):
    red = tongue_images(red_tongue="observed", fissures="observed")
    for body, used in (("pink", False), ("longstanding", True), ("today", True)):
        package_ = intake(images=red, followup=[answer("tongue_redness_onset", body)])
        p = from_session_package(package_)
        text = json.dumps([builder.build("plan", profile=p).messages,
                           builder.build("generate", profile=p, chunks=[], products=[]).messages], ensure_ascii=False)
        assert ("舌體偏紅" in text) == ("發紅" in text) == used
        assert "舌面裂溝" in p["observations"]["tongue"] and "粉紅" not in text      # 其他特徵照常
        assert any("粉紅色" in n for n in sp.data_notes(package_, p)) != used
    p = from_session_package(intake(images=red))                                    # 沒回答不能當成粉紅色
    assert "舌體偏紅" in p["observations"]["tongue"]


def test_usual_red_tongue_alone_cannot_decide_the_pattern(builder):
    p = from_session_package(intake(images=tongue_images(red_tongue="observed"),
                                    followup=[answer("tongue_redness_onset", "longstanding")]))
    assert "舌頭發紅何時開始：平常就有" in p["owner_report"]["notes"]     # 和提示詞裡寫的字一樣，LLM 才對得上
    for prompt in (builder.build("plan", profile=p), builder.build("generate", profile=p, chunks=[], products=[])):
        assert "「舌頭發紅何時開始：平常就有」" in prompt.system and "不能只" in prompt.system


def test_eye_discharge_and_redness_are_visit_soon():
    answers = [answer("eye_discharge_type", "watery"), answer("eye_discharge_type", "bloody")]
    images = eye_images(discharge="observed")
    p = from_session_package(intake(images=images, followup=answers))
    assert red_flags(p) == [] and visit_soon(p) == ["眼睛分泌物帶血"]
    p = from_session_package(intake(images=images, followup=answers[:1]))
    assert red_flags(p) == [] and visit_soon(p) == ["眼睛有分泌物"]
    for sign in ("redness", "eyelid_swelling"):
        p = from_session_package(intake(images=eye_images(**{sign: "observed"})))
        assert red_flags(p) == [] and visit_soon(p) == ["眼睛發紅或腫脹"]


def test_fourteen_days_reach_the_ai_without_changing_the_alerts(builder):
    answers = [answer("eye_tearing_onset", "over_14_days"), answer("eye_redness_onset", "within_14_days"),
               answer("tongue_redness_onset", "today"), answer("tongue_dark_area_onset", "recurring")]
    p = from_session_package(intake(images=eye_images(), followup=answers))
    lines = p["owner_report"]["notes"].split("\n")
    assert lines[-2:] == ["14 天內的變化：眼睛發紅、舌頭發紅", "持續超過 14 天：流眼淚"]
    assert "持續超過 14 天：流眼淚" in json.dumps(builder.build("plan", profile=p).messages, ensure_ascii=False)
    for images in (tongue_images(pale_tongue="observed"), tongue_images(blue_purple_tongue="observed")):
        for signs in (["none"], ["weak"]):
            old, *new = [from_session_package(intake(images=images, followup=[
                answer("tongue_color_change", c), answer("tongue_color_signs", signs)]))
                for c in ("sudden", "changed_within_14_days", "changed_over_14_days")]
            for p in new:
                assert (len(red_flags(p)), len(visit_soon(p))) == (len(red_flags(old)), len(visit_soon(old)))
                assert "14 天" in (red_flags(p) + visit_soon(p))[0] or signs == ["weak"]


def test_old_onset_answers_are_not_put_on_either_side():
    for old, label in (("new_change", "最近才出現"), ("within_7_days", "最近 7 天內"), ("over_7_days", "超過 7 天")):
        p = from_session_package(package(followup=[answer("eye_tearing_onset", old)]))
        assert p["owner_report"]["notes"] == f"流眼淚何時開始：{label}"


def test_count_must_be_a_number():
    for value in ("few", True, ["2"]):
        with pytest.raises(ProfileError, match="vomiting_days"):
            from_session_package(intake(vomiting_days=value))


def test_followup_is_added_after_intake_notes():
    p = from_session_package(intake(vomiting_days=0, followup=[answer("eye_redness_onset", "today")]))
    assert p["owner_report"]["notes"] == "過去 7 天嘔吐：0 天\n眼睛發紅何時開始：今天才注意到\n14 天內的變化：眼睛發紅"


@pytest.mark.parametrize("value,expected", [
    ("3y5m:estimated", (3.42, True)), ("0y10m:exact", (0.83, False)), ("12y0m:exact", (12, False)),
    ("3y12m:exact", None), ("3", None), (3, None), ("3y5m", None)])
def test_parse_age(value, expected):
    assert intake_v1.parse_age(value) == expected


def test_ten_month_small_dog_is_adult():
    assert [life_stage("dog", intake_v1.parse_age(f"0y{m}m:exact")[0], 5) for m in (9, 10)] == ["puppy", "adult"]


def test_estimated_age_is_noted():
    assert "年齡是飼主估計的。" in notes_of(intake(age="3y5m:estimated"))
    assert not any("年齡" in n for n in notes_of(intake(age="3y5m:exact")))


@pytest.mark.parametrize("values,allergies,note", [
    ({"reactions": "yes", "reaction_notes": "吃雞肉和蝦子會抓癢"}, ["家禽", "甲殼類"], "家禽、甲殼類"),
    ({"reactions": "yes", "reaction_notes": "打疫苗後臉腫"}, None, "看不出是哪種食材"),
    ({"reactions": "yes"}, None, "看不出是哪種食材"),
    ({"reactions": "no"}, [], None),
    ({}, None, "沒有過敏資料")])
def test_reactions_become_allergies(values, allergies, note):
    p = intake(**values)
    assert from_session_package(p)["owner_report"].get("allergies") == allergies
    found = [n for n in notes_of(p) if "過敏" in n or "不良反應" in n]
    assert (note in found[0]) if note else found == []


def test_past_history_does_not_trigger_keyword_red_flags():
    assert red_flags(from_session_package(intake(history="yes", history_notes="三年前誤食巧克力，已痊癒"))) == []
    assert red_flags(from_session_package(intake(concern="今天誤食巧克力")))


# ---------- 對下游的影響 ----------

def filtered(general, species="cat"):
    profile = from_session_package(package(general, species=species))
    return ProductFilter(load_products()).filter(profile, [], limit=99)


def test_intake_age_and_reaction_filter_products():
    profile = from_session_package(intake(age="3y5m:exact", reactions="yes", reaction_notes="吃雞肉會抓癢"))
    kept = ProductFilter(load_products()).filter(profile, [], limit=99)
    assert kept and all("adult" in p["life_stage"] and "家禽" not in p["allergens"] for p in kept)


def test_age_group_filters_products():
    assert all("kitten" in p["life_stage"] for p in filtered([answer("age_group", "young")]))
    seniors = filtered([answer("age_group", "senior")])
    assert seniors and all("senior" in p["life_stage"] for p in seniors)
    # 只知道熟齡，不能推薦標 11+、15+ 歲的
    assert max(min_age_years(p) or 0 for p in seniors) <= 7
    dogs = filtered([answer("age_group", "senior"), answer("weight_kg", 30)], species="dog")
    assert {min_age_years(p) for p in dogs} <= {None, 5}


def test_missing_allergy_data_adds_a_warning():
    products = load_products()[:1]
    result = {"products": [{"product_id": products[0]["product_id"], "reason": "x", "caution": ""}],
              "warnings": ["a"]}
    profile = from_session_package(package())
    note = output_guard.NO_ALLERGY_DATA_NOTE
    assert output_guard.finalize(result, products, profile)["warnings"] == ["a", note]
    assert result["warnings"] == ["a"]
    profile["owner_report"]["allergies"] = []          # 飼主明確說沒有過敏
    assert output_guard.finalize(result, products, profile)["warnings"] == ["a"]


# ---------- 和夥伴的程式比對，對方改題目或特徵時要失敗 ----------

DUMP = """
import { generalQuestions, questionsForFinding, retiredOptions } from './src/questionnaire/templates.mjs';
import { eyeFields, tongueFields } from './src/vision/features.mjs';
import { intakeQuestions, intakeVersion, retiredQuestions } from './src/questionnaire/intake.mjs';
const s = { session_id: 's' };
const all = (fields, wrap) => Object.fromEntries(Object.keys(fields).map(k => [k, wrap('observed')]));
const questions = [...generalQuestions(s),
  ...questionsForFinding(s, 'eye', { image_id: 'e', view: 'left', observations: all(eyeFields, x => x) }),
  ...questionsForFinding(s, 'tongue', { image_id: 't', observations: all(tongueFields, x => ({ finding: x })) })];
console.log(JSON.stringify({ questions, eyeFields, tongueFields, intakeVersion, intake: intakeQuestions(s), retired: retiredQuestions, retiredOptions }));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="沒有安裝 Node")
def test_codes_match_partner_source():
    out = subprocess.run(["node", "--input-type=module", "-e", DUMP], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    theirs = json.loads(out)
    assert sp.EYE_FEATURES == theirs["eyeFields"]
    assert set(PHOTO_RULES) <= set(theirs["eyeFields"])
    assert sp.TONGUE_FEATURES == theirs["tongueFields"]
    seen = set()
    for q in theirs["questions"]:
        qid = q["question_id"]
        seen.add(qid)
        assert qid in sp.CHOICES or qid in sp.HANDLED | sp.IGNORED, f"沒有處理 {qid}"
        codes = {o["value"]: o["label"] for o in q.get("options") or [] if o["value"] != sp.UNKNOWN}
        codes |= {o["value"]: o["label"] for o in theirs["retiredOptions"].get(qid, [])}
        if qid in sp.CHOICES:
            assert sp.CHOICES[qid][1] == codes, qid
        if qid == "age_group":
            assert set(codes) == set(sp.AGE_GROUPS)
    assert set(sp.CHOICES) <= seen, "我們有、但夥伴已經拿掉的題目"

    # 52 題問卷
    assert intake_v1.VERSION == theirs["intakeVersion"]
    questions = {q["question_id"]: q for q in theirs["intake"]}
    retired = {q["question_id"]: q for q in theirs["retired"]}
    assert set(retired) == set(intake_v1.RETIRED) and not set(retired) & set(questions)
    assert set(questions) == (set(intake_v1.FIELDS) | intake_v1.PET | intake_v1.IGNORED) - set(retired)
    questions |= retired
    assert intake_v1.UNITS == {qid: q["unit"] for qid, q in questions.items()
                               if q.get("answer_type") == "number" and qid != "weight_kg"}
    assert set(LIMITS) <= set(questions)
    for qid, (_, _, labels) in intake_v1.FIELDS.items():
        options = questions[qid].get("options")
        assert labels == (options and {o["value"]: o["label"] for o in options}), qid
    followups = {q["question_id"]: q for q in theirs["questions"]}
    for qid, known in KNOWN_CODES.items():          # frequent_small 是我們提議、對方還沒加的選項
        assert known - {"frequent_small"} == {
            o["value"] for o in (questions.get(qid) or followups[qid])["options"] + theirs["retiredOptions"].get(qid, [])} - {sp.UNKNOWN}, qid
    assert {o["value"] for o in questions["neutered"]["options"]} == {"yes", "no"}
