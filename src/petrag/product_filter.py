"""ProductFilter：用程式規則篩商品表 C（流程圖 ④）。

1. 物種不符、life_stage 不符、allergens 和飼主的過敏原有交集 → 排除
2. 剩下的依 QueryPlan.needs 重疊數排序，取前 limit 個

商品表只有幾十個，整張讀進記憶體即可，不用資料庫。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import NotRequired, TypedDict

from petrag.contracts import Species
from petrag.profile import PetProfile

DEFAULT_PRODUCTS = Path(__file__).resolve().parents[2] / "data" / "products" / "products.json"


class Product(TypedDict):
    product_id: str
    name: str
    species: Species
    life_stage: list[str]          # kitten | puppy | adult | senior
    needs: list[str]
    allergens: list[str]
    kcal_per_100g: NotRequired[float]
    main_ingredients: NotRequired[list[str]]
    restrictions: NotRequired[str]
    summary: NotRequired[str]


# 年齡 → life_stage。先用簡化版，之後要對照官方商品分類調整
# （例如大型犬幼犬期較長、貓 12 歲以上另有分類）。
LIFE_STAGE_RULES: dict[str, list[tuple[float, str]]] = {
    # (年齡上限（不含）, life_stage)，依序比對
    "cat": [(1, "kitten"), (7, "adult"), (float("inf"), "senior")],
    "dog": [(1, "puppy"), (7, "adult"), (float("inf"), "senior")],
}


def life_stage(species: str, age_years: float | None) -> str | None:
    if age_years is None:
        return None
    for upper, stage in LIFE_STAGE_RULES[species]:
        if age_years < upper:
            return stage
    return None


def allergen_hits(product_allergens: list[str], pet_allergies: list[str]) -> list[str]:
    """回傳商品裡命中飼主過敏原的項目。

    用「互相包含」比對，寧可多排除：飼主填「雞肉」會擋掉標「雞」的商品，反之亦然。
    """
    hits = []
    for a in product_allergens:
        for b in pet_allergies:
            a_, b_ = a.strip(), b.strip()
            if a_ and b_ and (a_ in b_ or b_ in a_):
                hits.append(a)
                break
    return hits


def load_products(path: str | Path = DEFAULT_PRODUCTS) -> list[Product]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path} 必須是 JSON 陣列")
    ids = [p["product_id"] for p in data]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path} 有重複的 product_id")
    return data


class ProductFilter:
    def __init__(self, products: list[Product]):
        self.products = products
        self.by_id = {p["product_id"]: p for p in products}

    def filter(self, profile: PetProfile, needs: list[str], limit: int = 8) -> list[Product]:
        species = profile["pet"]["species"]
        stage = life_stage(species, profile["pet"].get("age_years"))
        allergies = profile.get("owner_report", {}).get("allergies", [])
        want = set(needs)

        kept = []
        for p in self.products:
            if p["species"] != species:
                continue
            if stage is not None and stage not in p["life_stage"]:
                continue
            if allergen_hits(p.get("allergens", []), allergies):
                continue
            kept.append(p)
        # 重疊數多的在前；同分維持商品表原本順序（sorted 是穩定排序）
        kept = sorted(kept, key=lambda p: -len(want & set(p["needs"])))
        return kept[:limit]
