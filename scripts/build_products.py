"""把官網整理的 data/products/royalcanin_tw.tsv 轉成 data/products/products.json。

TSV 來源：法國皇家台灣官網零售商品頁（2026-12-12 抓取），排除奶粉、品種專用糧、
官網沒有列成分的商品。needs、needs_minor、life_stage、max_age_years 是 2026-12-25 對照
官網完整說明、產品特色和需求分類核對的，由 Alan 確認：
- needs（主打）：官網的需求分類就是這一項，或商品名稱和說明都以它為目的
- needs_minor（附帶）：官網的特色或說明有提到，但不是商品的主要目的
- max_age_years：官網標示的年齡上限，只有同時適用成年和熟齡的商品才填
brand 是廠牌，display_name 是給飼主看的名稱（廠牌＋商品名）；name 保留官網原文。
allergens 是依官網完整成分對應到過敏原分類，2026-12-23 由 Alan 確認；
新增或修改商品時，TSV 的 allergens_verified 請先填 0，核對過再改成 1。

用法：python scripts/build_products.py
"""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "products" / "royalcanin_tw.tsv"
OUT = ROOT / "data" / "products" / "products.json"
BASE = "https://www.royalcanin.com/tw/{}/products/retail-products/{}"


def split(s: str) -> list[str]:
    return [x.strip() for x in s.split(",") if x.strip()]


def display_name(brand: str, name: str) -> str:
    """廠牌放最前面；官網名稱裡已經有廠牌的（例如「FHN 皇家老貓…」）不重複寫。"""
    return f"{brand} {name.replace(brand, '', 1).strip()}"


def build() -> list[dict]:
    products = []
    with SRC.open(encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            species = {"c": "cat", "d": "dog"}[row["species"]]
            products.append({
                "product_id": row["product_id"],
                "brand": row["brand"],
                "name": row["name"],
                "display_name": display_name(row["brand"], row["name"]),
                "species": species,
                "life_stage": split(row["life_stage"]),
                "max_age_years": int(row["max_age_years"]) if row["max_age_years"] else None,
                "size": row["size"] or None,
                "form": {"w": "濕糧", "d": "乾糧"}[row["form"]],
                "needs": split(row["needs"]),
                "needs_minor": split(row["needs_minor"]),
                "main_ingredients": split(row["main_ingredients"]),
                "allergens": split(row["allergens"]),
                "allergens_uncertain": row["allergens_uncertain"] == "1",
                "allergens_verified": row["allergens_verified"] == "1",
                "summary": row["summary"].strip(),
                "url": BASE.format("cats" if species == "cat" else "dogs", row["slug"]),
            })
    return products


if __name__ == "__main__":
    data = build()
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"寫入 {OUT.relative_to(ROOT)}：{len(data)} 個商品")
