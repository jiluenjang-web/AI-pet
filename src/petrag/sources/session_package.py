"""夥伴的 session_package → PetProfile。

資料格式以 contracts/schemas/session-package.schema.json 為準；
一般問卷有兩版：52 題的 general-intake-v1（對照在 intake_v1.py），和舊的 11 題 general-v0.1；
舊版和照片追問的對照在下面的 CHOICES，對應 src/questionnaire/templates.mjs。
照片特徵對應 src/vision/{eye,tongue}.mjs。
資料包只帶代碼、不帶題目文字，所以我們要放一份中文對照。
tests/test_session_package.py 會直接讀夥伴的檔案比對，對方改題目時測試會失敗。

原則（和 doc/spec/contracts.md 一致）：未問、跳過、不確定都不等於「沒有」，
一律當作沒有這項資料，不補猜測。
"""
from __future__ import annotations

import logging
from typing import Any

from petrag.allergy_text import allergies_in_text
from petrag.product_filter import ALLERGEN_GROUPS, allergen_groups
from petrag.profile import PetProfile
from petrag.red_flags import (KNOWN_CODES, LIMITS, PHOTO_RULES, SOON_PHOTO_RULES, TONGUE_COLORS,
                              UNSURE_NOTES)
from petrag.sources import intake_v1
from petrag.sources.adapter import ProfileError, normalize_species

log = logging.getLogger(__name__)

UNKNOWN = "unknown"
# within_7_days、over_7_days、new_change 和舌頭的 sudden 是 2027-01-02 以前的選項，只為了讀舊紀錄
_ONSET = {"today": "今天才注意到", "within_14_days": "14 天內（含第 14 天）", "over_14_days": "超過 14 天",
          "recurring": "反覆出現", "longstanding": "平常就有",
          "within_7_days": "最近 7 天內", "over_7_days": "超過 7 天", "new_change": "最近才出現"}
# 以 14 天粗略分成較短期和較長期，不是診斷。反覆出現、平常就有和舊選項分不出來，不歸類。
DURATIONS = {"14 天內的變化": {"today", "within_14_days", "changed_within_14_days"},
             "持續超過 14 天": {"over_14_days", "changed_over_14_days"}}
DURATION_NAMES = {"eye_redness_onset": "眼睛發紅", "eye_eyelid_swelling_onset": "眼皮腫脹",
                  "eye_tearing_onset": "流眼淚", "eye_third_eyelid_onset": "第三眼瞼露出",
                  "tongue_dark_area_onset": "舌頭深色區", "tongue_redness_onset": "舌頭發紅",
                  "tongue_color_change": "舌頭顏色改變"}

# 舊版一般問卷和照片追問：question_id → (寫進 notes 的標題, {選項代碼: 中文})
CHOICES: dict[str, tuple[str, dict[str, str]]] = {
    # general
    "living_environment": ("生活環境", {"indoor": "室內", "outdoor": "戶外", "both": "室內與戶外都有"}),
    "daily_activities": ("平常活動", {"walk": "散步", "play": "玩耍", "rest": "休息", "none": "以上皆無"}),
    "symptom_onset": ("這次狀況何時注意到", {"today": "今天", "within_7_days": "最近 7 天內",
                                     "over_7_days": "超過 7 天", "recurring": "反覆出現"}),
    "appetite_energy": ("食慾與精神", {"normal": "和平常差不多", "reduced": "食慾或精神變差",
                                  "increased": "食慾明顯增加"}),
    "elimination": ("排便與排尿", {"normal": "和平常差不多", "changed": "有改變", "not_observed": "沒有觀察到"}),
    "medications": ("目前用藥或保健品", {"eye_drops": "眼藥", "oral_medicine": "口服藥",
                                  "supplement_or_herbal": "保健品／草本產品", "none": "沒有"}),
    "recent_exposure": ("近期外傷或刺激接觸", {"trauma": "碰撞／抓傷", "dust_or_foreign_body": "灰塵／異物",
                                     "chemical": "清潔劑或其他化學品", "none": "沒有"}),
    # followup：眼睛（資料包沒有直接標明是哪一眼）
    "eye_redness_onset": ("眼睛發紅何時開始", _ONSET),
    "eye_discharge_type": ("眼睛分泌物", {"watery": "透明水樣", "mucus": "黏液／白色",
                                     "yellow_green": "黃／綠色", "bloody": "帶血"}),
    "eye_discomfort": ("眼睛不適表現", {"squinting": "瞇眼", "photophobia": "怕光", "rubbing": "揉眼睛",
                                  "none": "都沒有"}),
    "eye_vision_change": ("視力或行走狀況", {"yes": "有改變", "no": "沒有改變"}),
    "eye_eyelid_swelling_onset": ("眼皮腫脹何時開始", _ONSET),
    "eye_tearing_onset": ("流眼淚何時開始", _ONSET),
    "eye_third_eyelid_onset": ("第三眼瞼露出何時開始", _ONSET),
    "eye_incident": ("拍照前眼部外傷或刺激物", {"trauma": "碰撞／抓傷", "chemical": "化學品",
                                      "foreign_body": "異物", "none": "沒有"}),
    # followup：舌頭
    "tongue_dark_area_onset": ("舌頭深色區何時注意到", _ONSET),
    "tongue_redness_onset": ("舌頭發紅何時開始", {"pink": "再看一次其實是粉紅色"} | _ONSET),
    "tongue_color_change": ("照片看起來偏紫或偏白，飼主在自然光下再看舌頭的顏色", {
        "usual": "平常就這樣（含天生黑斑）", "changed_within_14_days": "14 天內才變的（含第 14 天）",
        "changed_over_14_days": "超過 14 天前變的", "sudden": "最近突然變的", "pink": "再看一次其實是粉紅色"}),
    "tongue_color_signs": ("舌頭顏色改變時的其他狀況", {"breathing": "很喘或張口呼吸", "weak": "沒精神或虛弱",
                                            "none": "都沒有"}),
    "tongue_oral_discomfort": ("口腔不適表現", {"bad_breath": "口臭", "drooling": "流口水",
                                         "slow_eating": "吃東西變慢／不願吃", "none": "都沒有"}),
    "tongue_bleeding": ("舌頭或口腔出血", {"yes": "有", "no": "沒有"}),
}
AGE_GROUPS = ("young", "adult", "senior")
# 舊版問卷裡有自己的 PetProfile 欄位，或跟飲食建議無關、刻意不用的題目
HANDLED = {"species", "weight_kg", "age_group"}
IGNORED = {"pet_name", "last_weight_date"}

EYE_FEATURES = {
    "redness": "發紅", "discharge": "分泌物", "tearing": "流淚或淚痕", "cloudiness": "混濁",
    "eyelid_swelling": "眼皮腫脹", "squinting": "瞇眼", "third_eyelid_protrusion": "第三眼瞼突出",
    "injury_or_bleeding": "外傷或出血",
}
TONGUE_FEATURES = {
    "pale_tongue": "舌體偏淡白", "red_tongue": "舌體偏紅", "blue_purple_tongue": "舌體偏藍紫",
    "dark_pigmentation": "深色色素樣區", "swollen_appearance": "腫大樣外觀", "thin_appearance": "瘦薄樣外觀",
    "scalloped_edge": "齒痕樣舌緣", "notched_tip": "舌尖缺刻", "fissures": "舌面裂溝",
    "dry_appearance": "偏乾樣外觀", "saliva_pooling": "唾液聚集", "white_coating": "白色覆蓋層",
    "yellow_coating": "黃色覆蓋層", "thick_coating": "厚覆蓋層樣外觀", "ulcer_like_defect": "潰瘍樣缺損",
    "focal_mass": "局部腫塊樣隆起", "petechiae_like_spots": "點狀出血樣斑", "visible_blood": "可見血液樣物",
    "visible_foreign_material": "可見異物樣材料",
}
REGIONS = {"tip": "舌尖", "body": "舌中段", "root": "舌根"}
VIEWS = {"left": "左眼", "right": "右眼"}


def _check_package(package: Any) -> None:
    if not isinstance(package, dict):
        raise ProfileError("session_package 必須是 JSON 物件")
    for key in ("image_results", "questionnaire_responses"):
        if not isinstance(package.get(key), list):
            raise ProfileError(f"session_package 缺少 {key}")
    ids = (package.get("pet_id"), package.get("session_id"))
    for part in package["image_results"] + package["questionnaire_responses"]:
        if not isinstance(part, dict) or (part.get("pet_id"), part.get("session_id")) != ids:
            raise ProfileError("session_package 裡混入了別次檢查的資料")


def _answers(package: dict[str, Any], intake: bool) -> list[tuple[str, Any]]:
    """只留下真的有回答的題目。intake：要 general-intake-v1 的，還是其他（舊版問卷和照片追問）的。"""
    return [(a["question_id"], a["value"])
            for r in package["questionnaire_responses"]
            if (r.get("questionnaire_version") == intake_v1.VERSION) == intake
            for a in r.get("answers", [])
            if a.get("answer_state") == "answered" and a.get("value") not in (None, UNKNOWN)]


def _unsure(package: dict[str, Any], question: str) -> bool:
    """飼主在 general-intake-v1 這一題明確選了「不確定」。"""
    return any(a.get("question_id") == question and a.get("answer_state") == "unknown"
               for r in package["questionnaire_responses"]
               if r.get("questionnaire_version") == intake_v1.VERSION for a in r.get("answers", []))


def _codes(value: Any) -> list[str]:
    return [str(v) for v in (value if isinstance(value, list) else [value]) if v != UNKNOWN]


def _feature_text(image: dict[str, Any], labels: dict[str, str], skip: str | None = None) -> str | None:
    """一張照片的觀察 → 文字；照片不能判讀時回 None。skip：飼主更正過、不採用的特徵。"""
    obs = image.get("observations")
    if image.get("status") != "ok" or not isinstance(obs, dict):
        return None
    seen, unclear = [], []
    for key, value in obs.items():
        if key == skip:
            continue
        label = labels.get(key)
        if label is None:
            log.warning("照片有不認得的特徵：%s", key)
            continue
        finding = value.get("finding") if isinstance(value, dict) else value
        if finding == "observed":
            where = [REGIONS[r] for r in value.get("regions", []) if r in REGIONS] \
                if isinstance(value, dict) else []
            seen.append(f"{label}（{'、'.join(where)}）" if where else label)
        elif finding != "not_observed":
            unclear.append(label)
    text = "、".join(seen) if seen else "可判讀的項目都沒有看到異常外觀"
    return f"{text}；無法判讀：{'、'.join(unclear)}" if unclear else text


def _images(package: dict[str, Any], body: str) -> list[dict[str, Any]]:
    return [i for r in package["image_results"] if r.get("body_part") == body
            for i in r.get("images", [])]


def _observed(package: dict[str, Any], body: str, feature: str) -> bool:
    for image in _images(package, body):
        value = (image.get("observations") or {}).get(feature)
        if image.get("status") == "ok" and (value.get("finding") if isinstance(value, dict) else value) == "observed":
            return True
    return False


def _tongue_is_pink(package: dict[str, Any]) -> bool:
    """照片判成偏紅，但飼主在自然光下再看是粉紅色：不採用偏紅，LLM 也看不到這件事。"""
    return ("tongue_redness_onset", "pink") in _answers(package, intake=False)


def _number(qid: str, value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProfileError(f"{qid} 必須是數字：{value!r}")
    return value


def _labels(qid: str, value: Any, labels: dict[str, str]) -> list[str]:
    codes = _codes(value)
    for code in codes:
        if code not in labels:
            log.warning("問卷 %s 有不認得的代碼：%s", qid, code)
    return [labels[c] for c in codes if c in labels]


def _allergies(answers: dict[str, Any], unsure: list[str]) -> list[str] | None:
    """食物過敏題勾的，加上飼主寫在任何一欄的（寧可多排除）。

    不良反應說明問的是藥物、食物、疫苗合在一起，提到食材就算；其他欄位要同一句寫到過敏才算。
    都沒有時：明確回答沒有 → 空清單；沒問到、不確定，或有反應但看不出是哪種食材 → None，不能當成沒有過敏。
    """
    chosen = _codes(answers.get("food_allergies") or [])
    groups = {g for c in chosen if (g := intake_v1.FOOD_ALLERGIES.get(c))}
    reacted = answers.get("reactions") == "yes"
    if reacted:
        groups |= allergen_groups(str(answers.get("reaction_notes", "")))
    found = allergies_in_text(str(answers[q]) for q, (*_, labels) in intake_v1.FIELDS.items()
                              if labels is intake_v1.TEXT and q in answers)
    named = [g for g in ALLERGEN_GROUPS if g in groups or g in found] + [w for w in found if w not in ALLERGEN_GROUPS]
    if named:
        return named
    if "none" in chosen:
        return []
    return [] if answers.get("reactions") == "no" and "food_allergies" not in unsure and not chosen else None


def _read_intake(package: dict[str, Any], pet: dict[str, Any], report: dict[str, Any],
                 intake: dict[str, Any], owner_texts: list[str]) -> None:
    """general-intake-v1 問卷。答案的順序是飼主儲存的先後，所以照 FIELDS 的順序排，不照答案的順序。"""
    answers = dict(_answers(package, intake=True))
    for old, new in intake_v1.RETIRED.items():
        if new in answers:
            answers.pop(old, None)
    for qid, value in answers.items():
        if qid == "species":
            pet["species"] = normalize_species(value)
        elif qid == "weight_kg":
            pet["weight_kg"] = float(_number("weight_kg", value))
        elif qid == "breed":
            pet["breed"] = str(value).strip()
        elif qid == "neutered" and value in ("yes", "no"):
            pet["neutered"] = value == "yes"
        elif qid == "age" and (age := intake_v1.parse_age(value)):
            pet["age_years"] = age[0]
        elif qid in intake_v1.PET:
            log.warning("問卷 %s 的格式不認得：%s", qid, value)
        elif qid not in intake_v1.FIELDS and qid not in intake_v1.IGNORED:
            log.warning("不認得的問卷題目：%s", qid)
        if qid in intake_v1.UNITS:
            _number(qid, value)
        if qid in KNOWN_CODES or qid in LIMITS:
            intake[qid] = value

    lines: dict[str, list[str]] = {}
    for qid, (target, title, labels) in intake_v1.FIELDS.items():
        if qid not in answers:
            continue
        text = (f"{answers[qid]:g} {intake_v1.UNITS[qid]}" if qid in intake_v1.UNITS
                else " ".join(str(answers[qid]).split()) if labels is intake_v1.TEXT
                else "、".join(_labels(qid, answers[qid], labels)))
        if text:
            lines.setdefault(target, []).append(f"{title}：{text}" if title else text)
            if labels is intake_v1.TEXT and qid not in intake_v1.UNITS and target != "history":
                owner_texts.append(f"{title}：{text}")
    for target, items in lines.items():
        report[target] = ("\n" if target in ("notes", "history") else "；").join(items)
    allergies = _allergies(answers, [q for q in ("food_allergies",) if _unsure(package, q)])
    if allergies is not None:
        report["allergies"] = allergies


def from_session_package(package: dict[str, Any]) -> PetProfile:
    _check_package(package)
    pet: dict[str, Any] = {}
    report: dict[str, Any] = {}
    notes: dict[str, list[str]] = {}
    intake: dict[str, Any] = {}
    lasting: dict[str, list[str]] = {group: [] for group in DURATIONS}

    owner_texts: list[str] = []
    _read_intake(package, pet, report, intake, owner_texts)
    for qid, value in _answers(package, intake=False):
        if qid == "species":
            pet["species"] = normalize_species(value)
        elif qid == "weight_kg":
            pet["weight_kg"] = float(_number("weight_kg", value))
        elif qid == "age_group":
            if value in AGE_GROUPS:
                pet["age_group"] = value
            else:
                log.warning("age_group 有不認得的代碼：%s", value)
        elif (qid, value) == ("tongue_redness_onset", "pink"):
            continue        # 見 _tongue_is_pink
        elif qid in CHOICES:
            if qid in KNOWN_CODES:
                # 眼睛的追問左右眼可能各答一次，所以合成清單
                intake[qid] = value if qid == "tongue_color_change" else intake.get(qid, []) + _codes(value)
            for group, codes in DURATIONS.items():
                if qid in DURATION_NAMES and codes & set(_codes(value)) and DURATION_NAMES[qid] not in lasting[group]:
                    lasting[group].append(DURATION_NAMES[qid])
            title, labels = CHOICES[qid]
            kept = notes.setdefault(title, [])
            kept += [t for t in _labels(qid, value, labels) if t not in kept]
        elif qid not in IGNORED:
            log.warning("不認得的問卷題目：%s", qid)

    if "species" not in pet:
        raise ProfileError("缺少物種（general 問卷的 species）")

    observations: dict[str, str] = {}
    skip = "red_tongue" if _tongue_is_pink(package) else None
    tongue = [t for i in _images(package, "tongue") if (t := _feature_text(i, TONGUE_FEATURES, skip))]
    if tongue:
        observations["tongue"] = "；".join(tongue)
    eyes = [f"{VIEWS.get(i.get('view'), '眼睛')}：{t}" for i in _images(package, "eye")
            if (t := _feature_text(i, EYE_FEATURES))]
    if eyes:
        observations["eyes"] = "。".join(eyes)

    more = [f"{t}：{'、'.join(v)}" for t, v in [*notes.items(), *lasting.items()] if v]
    if more:
        report["notes"] = "\n".join([report["notes"], *more] if "notes" in report else more)
    out: dict[str, Any] = {"pet": pet, "owner_report": report,
                           "observations": observations, "owner_texts": owner_texts}
    if intake:
        out["intake"] = intake
    # 任一眼看到就算
    signs = [s for s in (*PHOTO_RULES, *SOON_PHOTO_RULES) if _observed(package, "eye", s)]
    signs += [s for s in TONGUE_COLORS if _observed(package, "tongue", s)]
    if signs:
        out["photo_signs"] = signs
    unsure = [q for q in UNSURE_NOTES if _unsure(package, q)]
    if unsure:
        out["unsure"] = unsure
    return out  # type: ignore[return-value]


def data_notes(package: dict[str, Any], profile: PetProfile) -> list[str]:
    """這份資料的限制，跟著報告一起存，讓看報告的人知道結論建立在什麼上面。

    profile 是同一份 package 經 from_session_package 轉換的結果。
    """
    notes = []
    images = [(name, i) for body, name in (("eye", "眼睛"), ("tongue", "舌頭"))
              for i in _images(package, body)]
    sources = {i.get("meta", {}).get("source") for _, i in images if i.get("status") == "ok"}
    if "mock" in sources:
        notes.append("照片觀察來自示範模式的固定資料，不是照片的真實內容。")
    if "manual_test" in sources:
        notes.append("照片觀察有人工測試改過的結果。")
    for name, i in images:
        if i.get("status") != "ok":
            notes.append(f"{VIEWS.get(i.get('view'), name)}照片無法判讀，沒有納入分析。")
    if _tongue_is_pink(package) and _observed(package, "tongue", "red_tongue"):
        notes.append("照片辨識認為舌頭偏紅，但飼主在自然光下再看是粉紅色，所以分析沒有採用偏紅。")
    pet, answers = profile["pet"], dict(_answers(package, intake=True))
    if "age_years" not in pet and "age_group" not in pet:
        notes.append("沒有年齡資料，商品沒有依年齡篩選。")
    elif (age := intake_v1.parse_age(answers.get("age"))) and age[1]:
        notes.append("年齡是飼主估計的。")
    if "weight_kg" not in pet:
        notes.append("沒有體重資料。")
    allergies = profile["owner_report"].get("allergies")
    if allergies:
        notes.append(f"過敏原是從飼主的回答和文字找出來的：{'、'.join(allergies)}，推薦商品時會排除，請再自行核對。")
    elif allergies is None and "other" in _codes(answers.get("food_allergies") or []):
        notes.append("飼主勾了對其他食物過敏，但沒有寫是哪一種，商品沒有依過敏原篩選。")
    elif allergies is None and answers.get("reactions") == "yes":
        notes.append("飼主填了不良反應，但看不出是哪種食材，商品沒有依過敏原篩選。")
    elif allergies is None:
        notes.append("沒有過敏資料，商品沒有依過敏原篩選。")
    return notes
