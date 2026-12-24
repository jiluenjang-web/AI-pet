"""夥伴的 session_package → PetProfile。"""
import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from petrag import output_guard
from petrag.product_filter import ProductFilter, load_products, min_age_years
from petrag.red_flags import KNOWN_CODES, PHOTO_RULES, red_flags
from petrag.sources import ProfileError, data_notes, from_session_package
from petrag.sources import session_package as sp

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = json.loads((ROOT / "contracts/examples/session-package.json").read_text("utf-8"))


def answer(question_id, value, state="answered"):
    return {"question_id": question_id, "question_instance_id": f"i-{question_id}",
            "answer_state": state, "value": value}


def package(general=(), followup=(), species="cat", images=None):
    """以夥伴的契約範例為底，換掉問卷答案。"""
    p = copy.deepcopy(EXAMPLE)
    ids = {"pet_id": p["pet_id"], "session_id": p["session_id"]}
    first = [answer("species", species)] if species else []
    p["questionnaire_responses"] = [
        {**ids, "questionnaire_id": "general", "questionnaire_version": "general-v0.1",
         "answers": first + list(general)},
        {**ids, "questionnaire_id": "followup", "questionnaire_version": "followup-v0.1",
         "answers": list(followup)}]
    if images is not None:
        p["image_results"] = images
    return p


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
        answer("eye_redness_onset", "today"), answer("eye_redness_onset", "over_7_days")]))
    assert p["owner_report"]["notes"] == "眼睛發紅何時開始：今天才注意到、超過 7 天"


def test_red_flag_questions_go_to_intake():
    """46 題版的代碼一進來，紅旗就要能用。"""
    p = from_session_package(package([answer("stool", ["soft", "blood"])]))
    assert p["intake"] == {"stool": ["soft", "blood"]}
    assert red_flags(p)


def eye_images(**findings):
    """範例裡左眼可判讀、右眼要重拍；只改左眼的觀察。"""
    images = copy.deepcopy(EXAMPLE["image_results"])
    images[0]["images"][0]["observations"].update(findings)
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
    pages = [answer(q, list(labels)) for q, (_, labels) in sp.CHOICES.items()]
    every = {k: {"finding": "observed", "regions": []} for k in sp.TONGUE_FEATURES}
    images = copy.deepcopy(EXAMPLE["image_results"])
    images[1]["images"][0]["observations"] = every
    images[0]["images"][0]["observations"] = {
        k: "not_observed" if k in PHOTO_RULES else "observed" for k in sp.EYE_FEATURES}
    assert red_flags(from_session_package(package(pages, images=images))) == []


def test_data_notes_tell_what_is_missing():
    notes = "\n".join(data_notes(package()))
    for part in ("示範模式", "右眼照片無法判讀", "年齡", "體重", "過敏"):
        assert part in notes
    notes = "\n".join(data_notes(package([answer("age_group", "adult"), answer("weight_kg", 4)])))
    assert "年齡" not in notes and "體重" not in notes


# ---------- 對下游的影響 ----------

def filtered(general, species="cat"):
    profile = from_session_package(package(general, species=species))
    return ProductFilter(load_products()).filter(profile, [], limit=99)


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
import { generalQuestions, questionsForFinding } from './src/questionnaire/templates.mjs';
import { eyeFields, tongueFields } from './src/vision/features.mjs';
const s = { session_id: 's' };
const all = (fields, wrap) => Object.fromEntries(Object.keys(fields).map(k => [k, wrap('observed')]));
const questions = [...generalQuestions(s),
  ...questionsForFinding(s, 'eye', { image_id: 'e', view: 'left', observations: all(eyeFields, x => x) }),
  ...questionsForFinding(s, 'tongue', { image_id: 't', observations: { ...all(tongueFields, x => ({ finding: x })),
    // 夥伴的舌頭追問規則用 redness、pallor，但特徵叫 red_tongue、pale_tongue，實際上不會觸發。
    // 這裡直接給規則的名字，才讀得到這兩題。
    redness: 'observed', pallor: 'observed' } })];
console.log(JSON.stringify({ questions, eyeFields, tongueFields }));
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
        assert qid in sp.CHOICES or qid in sp.HANDLED | sp.IGNORED | set(KNOWN_CODES), f"沒有處理 {qid}"
        codes = {o["value"]: o["label"] for o in q.get("options") or [] if o["value"] != sp.UNKNOWN}
        if qid in sp.CHOICES:
            assert sp.CHOICES[qid][1] == codes, qid
        if qid == "age_group":
            assert set(codes) == set(sp.AGE_GROUPS)
    assert set(sp.CHOICES) <= seen, "我們有、但夥伴已經拿掉的題目"
