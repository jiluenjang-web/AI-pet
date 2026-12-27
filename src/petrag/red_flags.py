"""就醫紅旗：在呼叫 LLM 之前先用規則檢查，符合就直接提示就醫、不做推薦。

四種規則，任一種命中就算：
1. CODE_RULES：看 profile["intake"] 的問卷代碼（夥伴的 general-intake-v1 問卷，questions.mjs）。
2. LIMITS：看 profile["intake"] 的嘔吐天數、24 小時嘔吐次數，以及拒食時多久沒進食，依年齡層套不同標準。
3. RULES、CAT_LITTER_BOX、FASTING_TEXT：關鍵字比對 owner_report 和 observations 的文字。
   owner_report.history 除外：那是過去的病史，例如「三年前誤食巧克力」不代表現在要就醫。
4. PHOTO_RULES：看 profile["photo_signs"] 的眼睛照片特徵代碼。
"""
from __future__ import annotations

import logging
import re
from typing import Any

from petrag.product_filter import group_stage, life_stage
from petrag.profile import PetInfo, PetProfile

log = logging.getLogger(__name__)

STOOL_BLOOD = "糞便帶血或呈黑色"
VOMITING = "持續嘔吐"
STRAINING = "排尿費力或每次只有幾滴，可能是尿道阻塞"
BLOODY_URINE = "尿液呈粉紅或紅色，可能是血尿"
CAT_LITTER = "貓反覆進出貓砂盆但尿量少，可能是尿道阻塞"

# (question_id, 選項代碼, 適用物種或 None 表示都適用, 理由)
# frequent_small 是我們提議的新選項，代碼還沒和夥伴確認；定案後若不同，改這裡即可。
CODE_RULES: list[tuple[str, str, str | None, str]] = [
    ("stool", "blood", None, STOOL_BLOOD),
    ("stool", "black", None, STOOL_BLOOD),
    ("urination", "effort", None, STRAINING),
    ("urination", "drops", None, STRAINING),
    ("urination", "pink", None, BLOODY_URINE),
    ("urination", "frequent_small", "cat", CAT_LITTER),
]

# 達到這個數字（含）就提示就醫。要調整標準只改這裡，不用改問卷。
# 依獸醫系 2026-12-27 的年齡表；表上寫範圍的（例如幼年 8～12 小時、7 天內 2～3 天）取較嚴的一端。
# 進食時數從「上次有吃東西」算起；算法和時數還在請獸醫系確認（2026-12-27）。
LIMITS: dict[str, dict[str, int]] = {
    "vomiting_days": {"young": 2, "adult": 2, "senior": 2},        # 過去 7 天有幾天嘔吐
    "vomiting_24h": {"young": 2, "adult": 2, "senior": 2},         # 最近 24 小時吐幾次
    "hours_since_meal": {"young": 8, "adult": 24, "senior": 12},   # 給食物也不吃時，上次進食是幾小時前
}

# 飼主選了「給牠食物也完全不吃」才看進食時數。只是還沒到用餐時間，隔再久也不算拒食。
REFUSING = ("appetite", "refuse")
REFUSING_UNKNOWN_HOURS = "給食物也完全不吃，而且不確定多久沒吃"

# 舊問卷的嘔吐題只有區間。分不出幾天時從嚴，用區間裡最多的天數去比 LIMITS。
OLD_VOMITING_DAYS = {"zero": 0, "one": 1, "few": 3, "many": 7}

# 眼睛照片的特徵代碼 → 理由。標準取自夥伴舊版眼睛模組的急症分流
# （commit 3b02d21 的 eye-tcvm-knowledge.json，triage.urgent_photo_signs），Alan 2026-12-24 同意採用。
# 他清單裡的 anisocoria（瞳孔大小不一）現在的照片分析沒有這一項，所以沒放。
PHOTO_RULES: dict[str, str] = {
    "squinting": "照片看到瞇眼，可能是眼睛疼痛或角膜受傷",
    "cloudiness": "照片看到眼睛混濁，需要先排除角膜或眼內急症",
    "injury_or_bleeding": "照片看到眼睛有外傷或出血的樣子",
}

# 問卷選項題所有已知的代碼（vomiting 是舊問卷的題目）。收到清單外的代碼會記 warning，避免對方改名後紅旗悄悄失效。
KNOWN_CODES: dict[str, set[str]] = {
    "appetite": {"same", "more", "less", "variable", "refuse"},
    "stool": {"formed", "hard", "soft", "liquid", "mucus", "blood", "black", "none"},
    "vomiting": {"zero", "one", "few", "many"},
    "urination": {"effort", "drops", "leak", "outside", "pink", "frequent_small", "none"},
}

# 飼主用文字描述同一件事：兩組各命中一個才算（單純常跑砂盆也可能是便祕或拉肚子）
CAT_LITTER_BOX: tuple[tuple[str, ...], tuple[str, ...]] = (
    ("進出貓砂盆", "進出砂盆", "跑貓砂盆", "跑砂盆", "蹲貓砂盆", "蹲砂盆"),
    ("尿量少", "尿量很少", "尿很少", "尿不多", "沒什麼尿", "沒有尿", "沒尿"),
)

# (關鍵字, 給飼主看的理由)
RULES: list[tuple[tuple[str, ...], str]] = [
    (("血便", "便血", "黑便", "柏油便"), STOOL_BLOOD),
    (("吐血", "嘔血"), "嘔吐物帶血"),
    (("呼吸困難", "張口呼吸", "喘不過氣", "呼吸急促"), "呼吸困難"),
    (("抽搐", "痙攣", "癲癇"), "抽搐或痙攣"),
    (("昏迷", "昏倒", "叫不醒", "癱軟"), "意識不清或無力癱軟"),
    (("無法排尿", "尿不出", "排不出尿", "完全沒尿"), "無法排尿（公貓尤其危險，可能是尿道阻塞）"),
    (("誤食", "吃到巧克力", "吃到葡萄", "吃到百合", "中毒"), "可能誤食有毒物質"),
    (("持續嘔吐", "一直吐", "嘔吐不止"), VOMITING),
]


# 飼主自己寫「一天以上沒吃」。問卷沒選拒食時的備援，不分年齡，寧可多提示。
# 「整天沒吃零食」「兩天沒吃藥」「沒吃完」不是拒食，要排除。
_NOT_EATING = (r"(?:不吃|[沒没]有?吃|[沒没]有?進食|不進食|未進食|拒食)"
               r"(?!完|零食|點心|肉泥|肉條|潔牙|罐頭|人食|藥|保健|營養)")
_DAY_OR_MORE = (r"(?:(?<!第)[一兩二三四五六七八九十幾\d]+\s*天|整天|整日"
                r"|(?<!\d)(?:2[4-9]|[3-9]\d|\d{3,})\s*個?小時|(?:昨|前)[天晚].{0,4}到現在)")
_GAP = r"[^，。；、！？,.;!?\n]{0,8}?"
FASTING_TEXT = re.compile(f"拒食超過|{_DAY_OR_MORE}{_GAP}{_NOT_EATING}|{_NOT_EATING}{_GAP}{_DAY_OR_MORE}")
FASTING = "可能已經一天左右或更久沒有進食"


def _texts(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [t for v in value.values() for t in _texts(v)]
    if isinstance(value, list):
        return [t for v in value for t in _texts(v)]
    return []


def _code_flags(species: str, intake: dict[str, Any]) -> list[str]:
    chosen = {}
    for question, known in KNOWN_CODES.items():
        value = intake.get(question)
        codes = set(value) if isinstance(value, list) else {value} if value else set()
        if codes - known:
            log.warning("問卷 %s 有不認得的代碼：%s", question, sorted(map(str, codes - known)))
        chosen[question] = codes
    return [reason for question, code, only, reason in CODE_RULES
            if code in chosen[question] and only in (None, species)]


def _age_group(pet: PetInfo) -> str:
    """年齡層的分法和商品篩選相同；不知道年齡時用成年的標準。"""
    stage = (life_stage(pet["species"], pet.get("age_years"), pet.get("weight_kg"))
             or group_stage(pet["species"], pet.get("age_group")) or "adult")
    return "young" if stage in ("kitten", "puppy") else stage


def _limit_flags(pet: PetInfo, intake: dict[str, Any]) -> list[str]:
    group = _age_group(pet)
    values = {q: intake[q] for q in LIMITS if q in intake}
    refusing = intake.get(REFUSING[0]) == REFUSING[1]
    hours = values.pop("hours_since_meal", None)
    if refusing and hours is not None:
        values["hours_since_meal"] = hours
    if "vomiting_days" not in values and intake.get("vomiting") in OLD_VOMITING_DAYS:
        values["vomiting_days"] = OLD_VOMITING_DAYS[intake["vomiting"]]
    reasons = [REFUSING_UNKNOWN_HOURS] if refusing and hours is None else []
    for question, value in values.items():
        limit = LIMITS[question][group]
        if value >= limit:
            reasons.append({
                "vomiting_days": f"過去 7 天有 {limit} 天以上嘔吐",
                "vomiting_24h": f"24 小時內嘔吐 {limit} 次以上",
                "hours_since_meal": f"給食物也完全不吃，距離上次進食已經 {limit} 小時以上",
            }[question])
    return reasons


def red_flags(profile: PetProfile) -> list[str]:
    species = profile["pet"]["species"]
    current = {k: v for k, v in profile.get("owner_report", {}).items() if k != "history"}
    text = "\n".join(_texts(current) + _texts(profile.get("observations", {})))
    reasons = _code_flags(species, profile.get("intake", {}))
    reasons += _limit_flags(profile["pet"], profile.get("intake", {}))
    reasons += [reason for keywords, reason in RULES if any(k in text for k in keywords)]
    if FASTING_TEXT.search(text):
        reasons.append(FASTING)
    reasons += [reason for sign, reason in PHOTO_RULES.items() if sign in profile.get("photo_signs", [])]
    if species == "cat" and all(any(k in text for k in group) for group in CAT_LITTER_BOX):
        reasons.append(CAT_LITTER)
    return list(dict.fromkeys(reasons))  # 代碼和文字講同一件事時只列一次


def referral_result(reasons: list[str]) -> dict[str, Any]:
    from petrag.output_guard import DISCLAIMER
    return {
        "status": "referral",
        "health_status": {"summary": "資料中出現需要盡快就醫的狀況，這次不提供飲食建議與商品推薦。",
                          "patterns": []},
        "diet_advice": [],
        "products": [],
        "warnings": [f"{r}：請盡快帶寵物就醫。" for r in reasons],
        "disclaimer": DISCLAIMER,
    }
