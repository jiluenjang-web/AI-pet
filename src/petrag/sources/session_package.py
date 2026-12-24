"""夥伴的 session_package → PetProfile。

資料格式以 contracts/schemas/session-package.schema.json 為準；
題目與選項代碼對應 src/questionnaire/templates.mjs，照片特徵對應 src/vision/{eye,tongue}.mjs。
資料包只帶代碼、不帶題目文字，所以這裡要放一份中文對照。
tests/test_session_package.py 會直接讀夥伴的檔案比對，對方改題目時測試會失敗。

原則（和 contracts/README.md 一致）：未問、跳過、不確定都不等於「沒有」，
一律當作沒有這項資料，不補猜測。
"""
from __future__ import annotations

import logging
from typing import Any

from petrag.profile import PetProfile
from petrag.red_flags import KNOWN_CODES, PHOTO_RULES
from petrag.sources.adapter import ProfileError, normalize_species

log = logging.getLogger(__name__)

UNKNOWN = "unknown"
_ONSET = {"today": "今天才注意到", "within_7_days": "最近 7 天內", "over_7_days": "超過 7 天",
          "recurring": "反覆出現", "longstanding": "平常就有", "new_change": "最近才出現"}

# question_id → (寫進 notes 的標題, {選項代碼: 中文})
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
    "tongue_redness_onset": ("舌頭發紅何時開始", _ONSET),
    "tongue_pallor_onset": ("舌頭顏色變淡何時注意到", _ONSET),
    "tongue_oral_discomfort": ("口腔不適表現", {"bad_breath": "口臭", "drooling": "流口水",
                                         "slow_eating": "吃東西變慢／不願吃", "none": "都沒有"}),
    "tongue_bleeding": ("舌頭或口腔出血", {"yes": "有", "no": "沒有"}),
}
AGE_GROUPS = ("young", "adult", "senior")
# 有自己的 PetProfile 欄位，或跟飲食建議無關、刻意不用的題目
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


def _answers(package: dict[str, Any]) -> list[tuple[str, Any]]:
    """只留下真的有回答的題目。"""
    return [(a["question_id"], a["value"])
            for r in package["questionnaire_responses"] for a in r.get("answers", [])
            if a.get("answer_state") == "answered" and a.get("value") not in (None, UNKNOWN)]


def _codes(value: Any) -> list[str]:
    return [str(v) for v in (value if isinstance(value, list) else [value]) if v != UNKNOWN]


def _feature_text(image: dict[str, Any], labels: dict[str, str]) -> str | None:
    """一張照片的觀察 → 文字；照片不能判讀時回 None。"""
    obs = image.get("observations")
    if image.get("status") != "ok" or not isinstance(obs, dict):
        return None
    seen, unclear = [], []
    for key, value in obs.items():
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


def from_session_package(package: dict[str, Any]) -> PetProfile:
    _check_package(package)
    pet: dict[str, Any] = {}
    notes: dict[str, list[str]] = {}
    intake: dict[str, Any] = {}

    for qid, value in _answers(package):
        if qid == "species":
            pet["species"] = normalize_species(value)
        elif qid == "weight_kg":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ProfileError(f"weight_kg 必須是數字：{value!r}")
            pet["weight_kg"] = float(value)
        elif qid == "age_group":
            if value in AGE_GROUPS:
                pet["age_group"] = value
            else:
                log.warning("age_group 有不認得的代碼：%s", value)
        elif qid in KNOWN_CODES:      # 目前的 11 題沒有；換成 46 題版後紅旗就會有資料
            intake[qid] = value
        elif qid in CHOICES:
            title, labels = CHOICES[qid]
            for code in _codes(value):
                if code not in labels:
                    log.warning("問卷 %s 有不認得的代碼：%s", qid, code)
                elif labels[code] not in notes.setdefault(title, []):
                    notes[title].append(labels[code])
        elif qid not in IGNORED:
            log.warning("不認得的問卷題目：%s", qid)

    if "species" not in pet:
        raise ProfileError("缺少物種（general 問卷的 species）")

    observations: dict[str, str] = {}
    tongue = [t for i in _images(package, "tongue") if (t := _feature_text(i, TONGUE_FEATURES))]
    if tongue:
        observations["tongue"] = "；".join(tongue)
    eyes = [f"{VIEWS.get(i.get('view'), '眼睛')}：{t}" for i in _images(package, "eye")
            if (t := _feature_text(i, EYE_FEATURES))]
    if eyes:
        observations["eyes"] = "。".join(eyes)

    report = {"notes": "\n".join(f"{t}：{'、'.join(v)}" for t, v in notes.items() if v)}
    out: dict[str, Any] = {"pet": pet, "owner_report": {k: v for k, v in report.items() if v},
                           "observations": observations}
    if intake:
        out["intake"] = intake
    # 任一眼看到就算
    signs = [s for s in PHOTO_RULES if any(
        i.get("status") == "ok" and (i.get("observations") or {}).get(s) == "observed"
        for i in _images(package, "eye"))]
    if signs:
        out["photo_signs"] = signs
    return out  # type: ignore[return-value]


def data_notes(package: dict[str, Any]) -> list[str]:
    """這份資料的限制，跟著報告一起存，讓看報告的人知道結論建立在什麼上面。"""
    _check_package(package)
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
    answered = {q for q, _ in _answers(package)}
    if "age_group" not in answered:
        notes.append("沒有年齡資料，商品沒有依年齡篩選。")
    if "weight_kg" not in answered:
        notes.append("沒有體重資料。")
    if "allergies" not in answered:
        notes.append("問卷沒有過敏資料，商品沒有依過敏原篩選。")
    return notes
