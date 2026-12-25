"""就醫紅旗：在呼叫 LLM 之前先用規則檢查，符合就直接提示就醫、不做推薦。

三種規則，任一種命中就算：
1. CODE_RULES：看 profile["intake"] 的問卷代碼（夥伴的 46 題問卷，questions.mjs）。
2. RULES、CAT_LITTER_BOX：關鍵字比對 owner_report 和 observations 的文字。
   owner_report.history 除外：那是過去的病史，例如「三年前誤食巧克力」不代表現在要就醫。
3. PHOTO_RULES：看 profile["photo_signs"] 的眼睛照片特徵代碼。
"""
from __future__ import annotations

import logging
from typing import Any

from petrag.profile import PetProfile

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
    ("vomiting", "many", None, VOMITING),          # 過去 7 天有 4～7 天嘔吐
    ("urination", "effort", None, STRAINING),
    ("urination", "drops", None, STRAINING),
    ("urination", "pink", None, BLOODY_URINE),
    ("urination", "frequent_small", "cat", CAT_LITTER),
]

# 眼睛照片的特徵代碼 → 理由。標準取自夥伴舊版眼睛模組的急症分流
# （commit 3b02d21 的 eye-tcvm-knowledge.json，triage.urgent_photo_signs），Alan 2026-12-24 同意採用。
# 他清單裡的 anisocoria（瞳孔大小不一）現在的照片分析沒有這一項，所以沒放。
PHOTO_RULES: dict[str, str] = {
    "squinting": "照片看到瞇眼，可能是眼睛疼痛或角膜受傷",
    "cloudiness": "照片看到眼睛混濁，需要先排除角膜或眼內急症",
    "injury_or_bleeding": "照片看到眼睛有外傷或出血的樣子",
}

# 問卷三題所有已知的代碼。收到清單外的代碼會記 warning，避免對方改名後紅旗悄悄失效。
KNOWN_CODES: dict[str, set[str]] = {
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
    (("拒食超過", "整天沒吃", "一天沒吃", "兩天沒吃", "24 小時沒吃", "24小時沒吃"), "拒食超過 24 小時"),
    (("誤食", "吃到巧克力", "吃到葡萄", "吃到百合", "中毒"), "可能誤食有毒物質"),
    (("持續嘔吐", "一直吐", "嘔吐不止"), VOMITING),
]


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


def red_flags(profile: PetProfile) -> list[str]:
    species = profile["pet"]["species"]
    current = {k: v for k, v in profile.get("owner_report", {}).items() if k != "history"}
    text = "\n".join(_texts(current) + _texts(profile.get("observations", {})))
    reasons = _code_flags(species, profile.get("intake", {}))
    reasons += [reason for keywords, reason in RULES if any(k in text for k in keywords)]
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
