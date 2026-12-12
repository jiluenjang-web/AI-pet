"""就醫紅旗：在呼叫 LLM 之前先用規則檢查，符合就直接提示就醫、不做推薦。

規則是關鍵字比對 owner_report 和 observations 的所有文字。
之後組員的資料格式定了，如果有結構化欄位（例如「拒食天數」），再改成精準判斷。
"""
from __future__ import annotations

from typing import Any

from petrag.profile import PetProfile

# (關鍵字, 給飼主看的理由)
RULES: list[tuple[tuple[str, ...], str]] = [
    (("血便", "便血", "黑便", "柏油便"), "糞便帶血或呈黑色"),
    (("吐血", "嘔血"), "嘔吐物帶血"),
    (("呼吸困難", "張口呼吸", "喘不過氣", "呼吸急促"), "呼吸困難"),
    (("抽搐", "痙攣", "癲癇"), "抽搐或痙攣"),
    (("昏迷", "昏倒", "叫不醒", "癱軟"), "意識不清或無力癱軟"),
    (("無法排尿", "尿不出", "排不出尿", "完全沒尿"), "無法排尿（公貓尤其危險，可能是尿道阻塞）"),
    (("拒食超過", "整天沒吃", "一天沒吃", "兩天沒吃", "24 小時沒吃", "24小時沒吃"), "拒食超過 24 小時"),
    (("誤食", "吃到巧克力", "吃到葡萄", "吃到百合", "中毒"), "可能誤食有毒物質"),
    (("持續嘔吐", "一直吐", "嘔吐不止"), "持續嘔吐"),
]


def _texts(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [t for v in value.values() for t in _texts(v)]
    if isinstance(value, list):
        return [t for v in value for t in _texts(v)]
    return []


def red_flags(profile: PetProfile) -> list[str]:
    text = "\n".join(_texts(profile.get("owner_report", {})) + _texts(profile.get("observations", {})))
    return [reason for keywords, reason in RULES if any(k in text for k in keywords)]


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
