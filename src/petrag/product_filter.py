"""ProductFilter：用程式規則篩商品表 C（流程圖 ④）。

1. 物種不符、life_stage 不符、未達商品名稱標示的歲數、超過官網的年齡上限、
   allergens 和飼主的過敏原有交集 → 排除
2. 剩下的依 QueryPlan.needs 計分排序，取前 limit 個：主打（needs）2 分、附帶（needs_minor）1 分

商品表只有幾十個，整張讀進記憶體即可，不用資料庫。
商品表由 scripts/build_products.py 從 data/products/royalcanin_tw.tsv 產生。
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import NotRequired, TypedDict

from petrag.contracts import Species
from petrag.conditions import PREGNANT, conditions
from petrag.profile import PetProfile

DEFAULT_PRODUCTS = Path(__file__).resolve().parents[2] / "data" / "products" / "products.json"


class Product(TypedDict):
    product_id: str
    name: str
    brand: NotRequired[str]
    display_name: NotRequired[str]  # 廠牌＋商品名，給飼主看的；沒有時用 name
    species: Species
    life_stage: list[str]          # kitten | puppy | adult | senior
    needs: list[str]               # 主打需求
    needs_minor: NotRequired[list[str]]      # 附帶需求：官網有提到，但不是主要目的
    max_age_years: NotRequired[int | None]   # 官網標示的年齡上限
    allergens: list[str]           # 過敏原分類，見 ALLERGEN_GROUPS
    allergens_uncertain: NotRequired[bool]   # 成分有「肉及相關產品」「動物脂肪」等未標明來源的項目
    allergens_verified: NotRequired[bool]    # 是否已人工核對
    size: NotRequired[str | None]  # 犬用：迷你 | 小型 | 中型 | 大型
    form: NotRequired[str]
    kcal_per_100g: NotRequired[float]
    main_ingredients: NotRequired[list[str]]
    restrictions: NotRequired[str]
    summary: NotRequired[str]
    url: NotRequired[str]


# 過敏原分類 → 飼主可能填的寫法。商品的 allergens 一律存分類名稱。
ALLERGEN_GROUPS: dict[str, tuple[str, ...]] = {
    "家禽": ("家禽", "禽", "雞", "鴨", "火雞", "鵝"),
    "魚": ("魚", "鮭", "鮪", "鯖", "海鮮"),
    "牛": ("牛肉", "牛"),
    "豬": ("豬",),
    "羊": ("羊",),
    "小麥": ("小麥", "麥", "麩質", "穀物", "穀類"),
    "大豆": ("大豆", "黃豆", "豆"),
    "乳製品": ("乳製品", "牛奶", "奶", "乳", "起司", "起士", "優格"),
    "蛋": ("蛋",),
    "玉米": ("玉米",),
    "甲殼類": ("甲殼", "蝦", "蟹", "海鮮"),
    "米": ("米",),
    "穀物": ("穀物", "穀類"),  # 濕糧成分只寫「穀物」，沒寫是哪一種
}


def allergen_groups(term: str) -> set[str]:
    """飼主填的過敏原 → 對應的分類（可能多個，例如「海鮮」→ 魚、甲殼類）。"""
    t = term.strip()
    groups = {g for g, aliases in ALLERGEN_GROUPS.items() if any(a in t for a in aliases)}
    if "米" in groups and "米" not in t.replace("玉米", ""):
        groups.discard("米")  # 「玉米」不是「米」
    return groups


# 年齡 → life_stage。依法國皇家台灣官網的商品分類：
# 貓：幼貓 1 歲以下、熟齡 7 歲以上。
# 犬：依體型不同，幼犬期與熟齡起點不同（官網：大型熟齡犬 5+、中型 7+、小型與迷你 8+）。
DOG_SIZE_LIMITS = [(4, "迷你"), (10, "小型"), (25, "中型"), (float("inf"), "大型")]
DOG_STAGE_BY_SIZE = {  # (幼犬期上限歲數, 熟齡起點歲數)
    # 10 個月 = 0.83：和問卷換算的歲數一樣取兩位小數，滿 10 個月才不會仍算幼犬
    "迷你": (0.83, 8), "小型": (0.83, 8), "中型": (1, 7), "大型": (1.25, 5),
}


def dog_size(weight_kg: float | None) -> str | None:
    if weight_kg is None:
        return None
    for limit, size in DOG_SIZE_LIMITS:
        if weight_kg <= limit:
            return size
    return None


def life_stage(species: str, age_years: float | None,
               weight_kg: float | None = None) -> str | None:
    if age_years is None:
        return None
    if species == "cat":
        return "kitten" if age_years < 1 else "adult" if age_years < 7 else "senior"
    puppy_until, senior_from = DOG_STAGE_BY_SIZE.get(dog_size(weight_kg) or "中型")
    return "puppy" if age_years < puppy_until else "adult" if age_years < senior_from else "senior"


def group_stage(species: str, age_group: str | None) -> str | None:
    """只知道年齡階段（young | adult | senior）時的 life_stage。"""
    if age_group == "young":
        return "kitten" if species == "cat" else "puppy"
    return age_group if age_group in ("adult", "senior") else None


def senior_from(species: str, weight_kg: float | None = None) -> int:
    """熟齡從幾歲起算。"""
    return 7 if species == "cat" else DOG_STAGE_BY_SIZE[dog_size(weight_kg) or "中型"][1]


_NAME_AGE = re.compile(r"(\d+)\s*\+?\s*歲|\+(\d+)")


def min_age_years(product: "Product") -> int | None:
    """商品名稱標示的最低歲數，例如「老貓11+歲主食罐」→ 11、「MN+12W」→ 12；沒標就 None。

    life_stage 的 senior 從 7 歲（貓）起算，但 11+、15+ 的老貓糧不適合剛滿 7 歲的貓。
    """
    m = _NAME_AGE.search(product["name"])
    return int(m.group(1) or m.group(2)) if m else None


def allergen_hits(product_allergens: list[str], pet_allergies: list[str]) -> list[str]:
    """回傳商品裡命中飼主過敏原的項目。

    先把飼主填的字對應到過敏原分類（「雞肉」→ 家禽）；
    對應不到的，再用「互相包含」比對，寧可多排除。
    """
    groups: set[str] = set()
    unknown: list[str] = []
    for a in pet_allergies:
        g = allergen_groups(a)
        if g:
            groups |= g
        elif a.strip():
            unknown.append(a.strip())
    hits = []
    for pa in product_allergens:
        pa_ = pa.strip()
        # 商品標的可能是分類名稱（家禽），也可能是食材（雞）。食材要先對應到分類再比；
        # 分類名稱直接比，否則只標「穀物」的濕糧會被當成確定含小麥
        pa_groups = {pa_} if pa_ in ALLERGEN_GROUPS else allergen_groups(pa_)
        if pa_ and (pa_groups & groups
                    or any(pa_ in b or b in pa_ for b in unknown)):
            hits.append(pa)
    return hits


def product_allergy_problems(product: "Product", pet_allergies: list[str],
                             strict_uncertain: bool = False) -> list[str]:
    """商品對這隻寵物的過敏原問題；空清單代表可以推薦。"""
    if not [a for a in pet_allergies if a.strip()]:
        return []
    problems = [f"含有{h}" for h in allergen_hits(product.get("allergens", []), pet_allergies)]
    if strict_uncertain and product.get("allergens_uncertain"):
        problems.append("成分標示不夠明確，無法確認是否含過敏原")
    return problems


UNCERTAIN_ALLERGEN_NOTE = "成分有未標明來源的項目（例如「肉及相關產品」「動物脂肪」「穀物」），無法確認是否含有飼主填的過敏原，購買前請先向廠商或獸醫確認成分。"


def uncertain_allergen_note(product: "Product", pet_allergies: list[str]) -> str | None:
    """寵物有過敏原、商品成分又不明確時，回傳要放進 caution 的提醒。"""
    if product.get("allergens_uncertain") and any(a.strip() for a in pet_allergies):
        return UNCERTAIN_ALLERGEN_NOTE
    return None


def load_products(path: str | Path = DEFAULT_PRODUCTS) -> list[Product]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"{path} 必須是 JSON 陣列")
    ids = [p["product_id"] for p in data]
    if len(ids) != len(set(ids)):
        raise ValueError(f"{path} 有重複的 product_id")
    return data


def needs_score(product: "Product", want: set[str]) -> int:
    """主打需求 2 分、附帶需求 1 分。

    很多商品都會順帶提到泌尿道等保健，不分主次的話專用糧會被擠出候選名單。
    """
    return (2 * len(want & set(product["needs"]))
            + len(want & set(product.get("needs_minor", []))))


def special_purposes(product: "Product", want: set[str]) -> int:
    """這隻寵物沒有、商品卻主打的需求有幾項；0 代表可以當一般主食。"""
    return len(set(product["needs"]) - want - {"高齡"})


class ProductFilter:
    def __init__(self, products: list[Product], strict_uncertain: bool = False):
        """strict_uncertain：飼主有填過敏原時，成分不明確的商品也排除。

        預設不排除（Alan 2026-12-12 決定），改由 prompt 與 OutputGuard.finalize
        在 caution 加上「請先確認成分」的提醒。
        """
        self.products = products
        self.strict_uncertain = strict_uncertain
        self.by_id = {p["product_id"]: p for p in products}

    def filter(self, profile: PetProfile, needs: list[str], limit: int | None = 8) -> list[Product]:
        pet = profile["pet"]
        species = pet["species"]
        stage = life_stage(species, pet.get("age_years"), pet.get("weight_kg"))
        # 不知道歲數時，熟齡只能確定到了熟齡起點，標 11+、15+ 歲的商品不推薦
        age_floor = pet.get("age_years")
        if stage is None:
            stage = group_stage(species, pet.get("age_group"))
            if stage == "senior":
                age_floor = senior_from(species, pet.get("weight_kg"))
        size = dog_size(pet.get("weight_kg")) if species == "dog" and stage != "puppy" else None
        allergies = profile.get("owner_report", {}).get("allergies", [])
        want = set(needs)

        pregnant = PREGNANT in conditions(profile)
        kept: list[Product] = []
        not_for_adults: list[Product] = []
        for p in self.products:
            if p["species"] != species:
                continue
            if stage is not None and stage not in p["life_stage"]:
                continue
            min_age = min_age_years(p)
            if min_age is not None and age_floor is not None and age_floor < min_age:
                continue
            max_age = p.get("max_age_years")
            if max_age is not None and age_floor is not None and age_floor > max_age:
                continue
            # 幼犬看不出成犬體型，不篩體型；沒標體型的商品（例如通用濕糧）都可以
            if size is not None and p.get("size") and p["size"] != size:
                continue
            if product_allergy_problems(p, allergies, self.strict_uncertain):
                continue
            if stage is None and ("adult" not in p["life_stage"] or min_age is not None or _FOR_MOTHERS.search(p["name"])):
                not_for_adults.append(p)     # 不知道年齡：幼年、離乳和高齡專用的都不先推薦
                continue
            if pregnant and ("體重控制" in p["needs"] or "絕育" in p["name"]):
                continue                     # 懷孕、哺乳時不能限制熱量
            kept.append(p)
        kept = kept or not_for_adults
        # 分數高的在前；同分維持商品表原本順序（sorted 是穩定排序）
        # 沒有特別需求時一般主食在前，否則候選會全是各種專用糧
        kept = sorted(kept, key=lambda p: -needs_score(p, want) if want else special_purposes(p, want))
        return kept[:limit]


_FOR_MOTHERS = re.compile("母貓|母犬|離乳")
_SIZES = [size for _, size in DOG_SIZE_LIMITS]
NO_AGE_CAUTION = "這次沒有年齡資料，請確認包裝上的適用年齡。"
ASK_VET_FIRST = "有慢性病、懷孕、正在用藥或吃處方飼料時，請先問獸醫再更換。"
GENERAL_CAUTION = f"這不是針對牠的狀況挑的。{ASK_VET_FIRST}"


def general_picks(eligible: list[Product], profile: PetProfile, needs: list[str],
                  limit: int = 2) -> list[dict[str, str]]:
    """模型沒有選商品時由程式補上的一般選擇，格式和 Result 的 products 相同。

    eligible 是 ProductFilter.filter() 的完整結果，已排除物種、年齡、體型和過敏原不合的。
    先挑符合需求的；沒有需求時挑一般主食，不把泌尿道、體重控制等專用糧當成一般選擇。
    """
    pet = profile["pet"]
    report = profile.get("owner_report", {})
    want = set(needs)
    size = dog_size(pet.get("weight_kg")) if pet["species"] == "dog" else None
    stage = (life_stage(pet["species"], pet.get("age_years"), pet.get("weight_kg"))
             or group_stage(pet["species"], pet.get("age_group")))

    def size_gap(p: Product) -> int:
        """幼犬糧依成犬後的體型分款，filter() 不篩；現在的體重只能確定不會比這個體型小。"""
        if stage != "puppy" or size is None:
            return 0
        if not p.get("size"):
            return len(_SIZES)
        gap = _SIZES.index(p["size"]) - _SIZES.index(size)
        return gap if gap >= 0 else len(_SIZES) + 1

    def rank(p: Product) -> tuple:
        return ("母貓" in p["name"] or "母犬" in p["name"],     # 離乳與懷孕哺乳用
                stage is None and ("adult" not in p["life_stage"] or min_age_years(p) is not None),
                size_gap(p), -needs_score(p, want), special_purposes(p, want))

    ranked = sorted(eligible, key=rank)
    # 第二款只在同樣合適時才放，不拿專用糧或體型不合的湊數
    picks = ranked[:1] + [p for p in ranked[1:limit] if size_gap(p) < len(_SIZES)
                          and special_purposes(p, want) <= special_purposes(ranked[0], want)]

    fits = ["年齡"] if stage else []
    fits += ["體型"] if size and stage != "puppy" else []
    fits += ["飼主填的過敏原"] if any(a.strip() for a in report.get("allergies", [])) else []
    reason = f"一般選擇：由系統依{'、'.join(fits) or '貓狗'}篩選的日常主食。"
    cautions = [GENERAL_CAUTION]
    if stage is None:
        cautions.append(NO_AGE_CAUTION)
    if pet["species"] == "dog" and size is None:
        cautions.append("這次沒有體重資料，請確認適用體型。")
    elif stage == "puppy":
        cautions.append("幼犬糧依成犬後的體型分款，請選牠長大後的體型。")
    if "allergies" not in report:
        cautions.append("購買前請先核對成分。")
    return [{"product_id": p["product_id"], "reason": reason, "caution": "".join(cautions)}
            for p in picks]
