"""OutputGuard：驗證 Generator 的 Result（流程圖 ⑦）。

validate() 回傳錯誤清單（直接放進重試 prompt）；
sanitize() 是重試後仍失敗的最後手段：拿掉有問題的商品與引用。
重試迴圈在 pipeline，這裡只做檢查與清理。
"""
from __future__ import annotations

import copy
from typing import Any

from petrag.contracts import RetrievedChunk
from petrag.food_allergens import MASK, find_foods
from petrag.conditions import condition_caution, conditions, eats_or_weighs_less
from petrag.product_filter import (ASK_VET_FIRST, NO_AGE_CAUTION, Product, product_allergy_problems,
                                   uncertain_allergen_note)
from petrag.profile import PetProfile

DISCLAIMER = "本結果僅供參考，不取代獸醫診斷。如有疑慮或症狀持續，請帶寵物就醫。"
NO_ALLERGY_DATA_NOTE = "這次沒有過敏資料，推薦的商品沒有排除任何過敏原。如果寵物對食物過敏，購買前請先核對成分。"
ALLERGY_NOTE = "飼主填寫對{allergies}過敏，請不要餵食這些或同類的食材。"
KEEP_DIET_NOTE = "可以維持原本的飲食。"
KEEP_DIET_PRODUCTS = "下面的商品供想更換時參考。"
NO_PRODUCT = "products 是空的：候選商品都已篩選過，請從【候選商品】挑 1–3 個，沒有明確對應的需求就挑一般日常主食"
MAX_PRODUCTS = 3
CONFIDENCE = ("高", "中", "低")


def _allergies(profile: PetProfile) -> list[str]:
    return profile.get("owner_report", {}).get("allergies", [])


def _allergy_words(advice: dict[str, Any], allergies: list[str]) -> list[str]:
    """這條飲食建議寫到的過敏食材，包括沒刪掉的遮蔽記號。"""
    text = f"{advice.get('advice', '')}\n{advice.get('reason', '')}"
    return find_foods(text, allergies) + ([MASK] if MASK in text else [])


def validate(result: Any, chunks: list[RetrievedChunk], products: list[Product],
             profile: PetProfile, patterns: list[str] | None = None) -> list[str]:
    """patterns：證型清單；給了就檢查證型名稱是否在清單內。"""
    if not isinstance(result, dict):
        return ["輸出必須是 JSON 物件"]
    errors: list[str] = []

    # 1. 欄位齊全
    hs = result.get("health_status")
    if not isinstance(hs, dict) or not isinstance(hs.get("summary"), str) \
            or not isinstance(hs.get("patterns"), list):
        errors.append("health_status 必須有 summary（字串）和 patterns（陣列）")
        hs = {"patterns": []}
    for key in ("diet_advice", "products", "warnings"):
        if not isinstance(result.get(key), list):
            errors.append(f"缺少 {key} 或 {key} 不是陣列")
    if errors:
        return errors

    chunk_ids = {c["chunk_id"] for c in chunks}
    candidates = {p["product_id"]: p for p in products}

    # 2. 引用都要在這次的檢索結果裡，而且每個結論至少一個引用
    def check_sources(item: Any, label: str) -> None:
        srcs = item.get("sources") if isinstance(item, dict) else None
        if not isinstance(srcs, list) or not srcs:
            errors.append(f"{label} 沒有引用任何 chunk_id")
            return
        bad = [s for s in srcs if s not in chunk_ids]
        if bad:
            errors.append(f"{label} 引用了不在參考段落中的 chunk_id：{'、'.join(map(str, bad))}")

    for i, p in enumerate(hs["patterns"], 1):
        name = p.get("name", f"第 {i} 個") if isinstance(p, dict) else f"第 {i} 個"
        check_sources(p, f"證型「{name}」")
        if isinstance(p, dict) and p.get("confidence") not in CONFIDENCE:
            errors.append(f"證型「{name}」的 confidence 只能是 高、中、低")
        if patterns and name not in patterns:
            errors.append(f"證型「{name}」不在證型清單中，每一項只能照抄清單裡的一個證型")
    for i, a in enumerate(result["diet_advice"], 1):
        check_sources(a, f"第 {i} 條飲食建議")
        words = _allergy_words(a, _allergies(profile)) if isinstance(a, dict) else []
        if words:
            errors.append(f"第 {i} 條飲食建議提到過敏食材（{'、'.join(words)}）：改用同一段落的其他食材，"
                          "沒有就刪掉這一條。連「避開」也不要寫，系統會另外提醒飼主")

    # 3. 商品在候選內、不重複、最多 3 個、不含過敏原
    recs = result["products"]
    if len(recs) > MAX_PRODUCTS:
        errors.append(f"products 最多 {MAX_PRODUCTS} 個，現在 {len(recs)} 個")
    seen = set()
    for r in recs:
        pid = r.get("product_id") if isinstance(r, dict) else None
        if pid not in candidates:
            errors.append(f"product_id {pid} 不在候選商品內")
            continue
        if pid in seen:
            errors.append(f"product_id {pid} 重複推薦")
        seen.add(pid)
        problems = product_allergy_problems(candidates[pid], _allergies(profile))
        if problems:
            errors.append(f"product_id {pid} 不適合有過敏原的寵物：{'、'.join(problems)}")
    return errors


def sanitize(result: Any, chunks: list[RetrievedChunk], products: list[Product],
             profile: PetProfile, patterns: list[str] | None = None) -> dict[str, Any]:
    """只留下通過檢查的部分，回傳新的 dict（不改原本的 result）。"""
    r = copy.deepcopy(result) if isinstance(result, dict) else {}
    chunk_ids = {c["chunk_id"] for c in chunks}
    candidates = {p["product_id"]: p for p in products}

    def clean_sources(items: Any) -> list[dict]:
        out = []
        for it in items if isinstance(items, list) else []:
            if not isinstance(it, dict):
                continue
            srcs = [s for s in it.get("sources") or [] if s in chunk_ids]
            if srcs:
                out.append({**it, "sources": srcs})
        return out

    hs = r.get("health_status") if isinstance(r.get("health_status"), dict) else {}
    patterns = [p for p in clean_sources(hs.get("patterns"))
                if p.get("confidence") in CONFIDENCE
                and (not patterns or p.get("name") in patterns)]
    summary = hs.get("summary") if isinstance(hs.get("summary"), str) else ""
    advice = [a for a in clean_sources(r.get("diet_advice"))
              if not _allergy_words(a, _allergies(profile))]

    recs, seen = [], set()
    for it in r.get("products") if isinstance(r.get("products"), list) else []:
        pid = it.get("product_id") if isinstance(it, dict) else None
        if pid not in candidates or pid in seen:
            continue
        if product_allergy_problems(candidates[pid], _allergies(profile)):
            continue
        seen.add(pid)
        recs.append(it)
    warnings = [w for w in r.get("warnings") or [] if isinstance(w, str)] \
        if isinstance(r.get("warnings"), list) else []
    return {"health_status": {"summary": summary, "patterns": patterns},
            "diet_advice": advice, "products": recs[:MAX_PRODUCTS], "warnings": warnings}


def keeps_current_diet(result: dict[str, Any], profile: PetProfile) -> bool:
    """模型明確判斷不用改飲食時才算。沒有飲食建議也可能是資料不足，不能拿來推論。

    給了飲食建議、沒寫目前吃什麼，或目前吃的就有飼主填的過敏食材時，都不能說可以維持。
    有慢性病或懷孕、吃得或體重變少，或模型提醒要留意時也不能說，那要由獸醫判斷。
    """
    food = profile.get("owner_report", {}).get("current_food", "")
    return (result.get("keep_current_diet") is True and not result["diet_advice"]
            and not result.get("warnings") and not conditions(profile) and not eats_or_weighs_less(profile)
            and bool(food.strip()) and not find_foods(food, _allergies(profile)))


def finalize(result: dict[str, Any], products: list[Product],
             profile: PetProfile | None = None) -> dict[str, Any]:
    """加上免責聲明、補上商品名稱（前面帶廠牌）；成分不明確的商品一律在 caution 加上確認提醒；
    有過敏原時在 warnings 提醒不要餵食；沒問到過敏原（不是「沒有過敏」）時也在 warnings 說明。

    提醒由程式加，不靠 LLM 記得寫。
    """
    by_id = {p["product_id"]: p for p in products}
    allergies = _allergies(profile) if profile else []
    found = conditions(profile) if profile else []
    pet = profile["pet"] if profile else {}
    no_age = profile is not None and "age_years" not in pet and "age_group" not in pet
    out = dict(result)
    recs = []
    for r in result["products"]:
        p = by_id.get(r["product_id"], {})
        rec = {**r, "name": p.get("display_name") or p.get("name", "")}
        note = uncertain_allergen_note(p, allergies) if p else None
        if note and note not in (rec.get("caution") or ""):
            rec["caution"] = f"{rec.get('caution', '').strip()} {note}".strip()
        if no_age and NO_AGE_CAUTION not in (rec.get("caution") or ""):
            rec["caution"] = f"{(rec.get('caution') or '').strip()} {NO_AGE_CAUTION}".strip()
        if found:
            rec["caution"] = f"{condition_caution(found)} {(rec.get('caution') or '').replace(ASK_VET_FIRST, '').strip()}".strip()
        if p.get("url"):
            rec["url"] = p["url"]
        recs.append(rec)
    out["products"] = recs
    warnings = list(result.get("warnings", []))
    if named := [a.strip() for a in allergies if a.strip()]:
        warnings.append(ALLERGY_NOTE.format(allergies="、".join(named)))
    if recs and profile and "allergies" not in profile.get("owner_report", {}):
        warnings.append(NO_ALLERGY_DATA_NOTE)
    out["warnings"] = warnings
    out["disclaimer"] = DISCLAIMER
    return out
