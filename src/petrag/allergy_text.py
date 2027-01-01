"""從飼主寫的任何一段文字找出過敏的食材，不限「不良反應」那一欄。

一句一句看：同一句裡要同時有「過敏、吃了會癢」這類說法和食材，才算。寧可多排除。
"""
from __future__ import annotations

import re
from typing import Iterable

from petrag.product_filter import ALLERGEN_GROUPS, allergen_groups

_SAYS = re.compile(r"過敏|不耐|不能[吃喝碰]|[吃喝]了?[^，。；]{0,6}?(?:就|會|都)[^，。；]{0,4}(?:癢|吐|拉|軟便|起疹|紅腫|不舒服|脹氣)")
_DENIES = re.compile(r"(?:[沒没]有?|無|不會|不是|並非|未曾?)[^，。；]{0,8}(?:過敏|不耐)|過敏(?:原)?(?:檢測|檢驗)?[^，。；]{0,4}(?:陰性|正常)|(?:抗|治)過敏|過敏[藥針]")
# 不是食材，或只是名字：豆豆、奶奶、米克斯、鬥牛犬、牧羊犬
_NOT_FOOD = re.compile(r"豆豆|奶奶|米克斯|鬥牛|乳牛|牧羊|小米(?!粥|飯)|麥克|咖啡豆|貓砂|豆腐砂")
# 「對南瓜過敏」：不在分類裡的食材照原字保留。花粉、塵蟎這類不是食物
_RAW = re.compile(r"對([^，。；、\s對]{1,8}(?:[、和跟與及][^，。；、\s對]{1,8})*?)(?:會|有|也|都|很|嚴重|輕微)*(?:過敏|不耐)")
_NOT_EATEN = re.compile(r"花粉|塵|蟎|黴|霉|跳蚤|蚤|藥|疫苗|草地|青草|環境|洗毛|香|清潔|貓砂|蚊|季節|什麼|某|東西|食物|[藥針]")


def allergies_in_text(texts: Iterable[str]) -> list[str]:
    """過敏原分類在前（依 ALLERGEN_GROUPS 的順序），其他食材照原字在後。"""
    groups: set[str] = set()
    others: list[str] = []
    for text in texts:
        for clause in re.split(r"[，。；！？,;!?\n]|但是?|可是", text):
            if not _SAYS.search(clause) or _DENIES.search(clause):
                continue
            clause = _NOT_FOOD.sub("", clause)
            groups |= allergen_groups(clause)
            for m in _RAW.finditer(clause):
                for word in re.split(r"[、和跟與及]", m[1]):
                    if word and not allergen_groups(word) and not _NOT_EATEN.search(word) and word not in others:
                        others.append(word)
    return [g for g in ALLERGEN_GROUPS if g in groups] + others
