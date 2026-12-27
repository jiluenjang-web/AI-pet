"""飲食建議的過敏食材：找出文字裡的過敏食材，並在段落給 LLM 前先遮住。

- mask_chunks()：把段落裡的過敏食材換成 MASK，保留食療原則和其他食材
- find_foods()：OutputGuard 用來檢查 LLM 寫的飲食建議

只認得 FOOD_PATTERNS 裡的寫法（繁體中文），以及飼主填的、對應不到分類的原字。
寧可多遮：分類比照 ALLERGEN_GROUPS，飼主填「紅豆」會歸在大豆，所以豆類都算。
"""
from __future__ import annotations

import re
from typing import Iterable

from petrag.contracts import RetrievedChunk
from petrag.product_filter import allergen_groups

MASK = "（過敏原，已隱藏）"

_PART = r"(?:[肉絞胸腿翅肝心腎胗骨髓皮油脂湯肚腱排粉鞭腦耳腰]|乾(?!糧)|類(?!似))*"
_WHEAT = (r"(?:小|大|黑|燕|珍珠|全)?(?<![蕎藜])麥(?![町冬門盧蘆])(?:胚芽|胚|麩質|麩皮|麩|片|草|芽)?"
          r"|(?<!無)麩質|麩皮|麵(?:粉|包|條|筋)|義大利麵")
_RICE = r"(?<![玉爆釐厘毫公分奈])[糙白糯紫黑小]?米(?![豆格])(?:飯|糠|粥|餅|粉|油)?"
_CORN = r"玉米(?:粉|粒|麩質|油|糖漿|梗|筍)?"

# 過敏原分類（ALLERGEN_GROUPS 的 key）→ 段落和建議裡的寫法。
# 要避開的誤判：蛋白質不是蛋、牛磺酸和鬥牛犬不是牛、牧羊犬不是羊、斷奶和哺乳不是乳製品、大麥町不是麥。
FOOD_PATTERNS: dict[str, str] = {
    "家禽": rf"(?:(?:火|土|母|公|烏骨)?雞(?!蛋)|鴨(?!蛋)|鵝(?![蛋叫口膏])|鴿|鵪鶉(?!蛋)|家?禽(?!流感)){_PART}",
    "魚": rf"(?:沙丁|秋刀|白肉|冷水|吻仔|比目|虱目|石斑|[鮭鮪鯖鱒鱈鯷鯡鰻鯉鱸鯛鰹鯰旗])?魚(?!腥草){_PART}"
          r"|[鮭鮪鯖鱒鱈鯷鯡鰻鰹]|沙丁|海鮮",
    "牛": rf"(?<![鬥乳蝸])(?:小|野|水)?牛(?![磺奶乳蒡至膝犬隻]|頭㹴){_PART}",
    "豬": rf"豬{_PART}",
    "羊": rf"(?<!牧)(?:小|山|綿|羔)?(?<!牧)羊(?![奶乳膜水藿]){_PART}",
    "小麥": _WHEAT,
    "大豆": r"[大黃黑毛紅綠扁豌四季鷹嘴眼米帝腰皇白]*豆(?!蔻)(?:腐|漿|干|乾|製品|渣|類|芽|油|纖維|蛋白質?)?|納豆|味噌",
    "乳製品": r"乳製品?|[牛羊鮮][奶乳](?![房腺牛])|代[奶乳]|優格|優酪乳|酸奶|起[司士]|乳酪|乾酪|奶[油粉酪]|乳清|酪蛋白|煉乳",
    "蛋": r"(?:雞|鴨|鵪鶉|皮|鹹)?蛋(?!白)[黃殼類液]?|(?:水煮|熟的?|生)蛋白(?!質)",
    "玉米": _CORN,
    "甲殼類": r"[龍磷明草]?蝦|螃?蟹|甲殼類?|海鮮|蛤蜊?|牡蠣|蚵|[貽干扇]貝|貝類",
    "米": _RICE,
    "穀物": rf"(?<!無)全?穀(?:物|類|粒|殼)|全穀|{_WHEAT}|{_RICE}|{_CORN}",
}

_REPEATED = re.compile(rf"{re.escape(MASK)}(?:\s*[、，和與及或]\s*{re.escape(MASK)})+")


def _pattern(allergies: Iterable[str]) -> re.Pattern[str] | None:
    parts: list[str] = []
    for term in allergies:
        groups = allergen_groups(term)
        parts += [FOOD_PATTERNS[g] for g in sorted(groups)]
        word = re.sub(r"^對|過敏$", "", term.strip())
        if not groups and word:
            parts.append(re.escape(word))
    return re.compile("|".join(parts)) if parts else None


def find_foods(text: str, allergies: Iterable[str]) -> list[str]:
    """文字裡出現的過敏食材（不重複，依出現順序）。"""
    pattern = _pattern(allergies)
    return list(dict.fromkeys(m.group() for m in pattern.finditer(text))) if pattern else []


def mask_foods(text: str, allergies: Iterable[str]) -> str:
    pattern = _pattern(allergies)
    return _REPEATED.sub(MASK, pattern.sub(MASK, text)) if pattern else text


def mask_chunks(chunks: list[RetrievedChunk], allergies: list[str]) -> list[RetrievedChunk]:
    """回傳遮過的副本；chunk_id 不變，原本的段落不會被改到。"""
    if not _pattern(allergies):
        return chunks
    return [{**c, "section": mask_foods(c["section"], allergies),
             "text": mask_foods(c["text"], allergies)} for c in chunks]
