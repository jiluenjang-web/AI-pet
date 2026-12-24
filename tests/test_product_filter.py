from pathlib import Path

import pytest

from petrag.product_filter import (ProductFilter, allergen_groups, allergen_hits, min_age_years,
                                   dog_size, life_stage, load_products,
                                   product_allergy_problems)

SAMPLE = Path(__file__).parent / "data" / "products_sample.json"


def profile(species="cat", age=7, allergies=(), weight=None):
    pet = {"species": species, "age_years": age}
    if weight is not None:
        pet["weight_kg"] = weight
    return {"pet": pet, "owner_report": {"allergies": list(allergies)}, "observations": {}}


@pytest.fixture(scope="module")
def sample_pf():
    return ProductFilter(load_products(SAMPLE))


@pytest.fixture(scope="module")
def real():
    return load_products()


# ---------- 年齡層、體型 ----------

@pytest.mark.parametrize("species,age,weight,stage", [
    ("cat", 0.5, None, "kitten"), ("cat", 1, None, "adult"), ("cat", 6.9, None, "adult"),
    ("cat", 7, None, "senior"),
    ("dog", 0.5, 3, "puppy"), ("dog", 0.9, 3, "adult"),      # 小型犬 10 個月就算成犬
    ("dog", 1.1, 30, "puppy"),                               # 大型犬幼犬期到 15 個月
    ("dog", 6, 30, "senior"), ("dog", 6, 15, "adult"), ("dog", 7, 15, "senior"),
    ("dog", 7, 8, "adult"), ("dog", 8, 8, "senior"),
    ("dog", 3, None, "adult"), ("dog", None, 10, None)])
def test_life_stage(species, age, weight, stage):
    assert life_stage(species, age, weight) == stage


def test_dog_size():
    assert [dog_size(w) for w in (3, 4, 9, 10, 20, 30, None)] == \
        ["迷你", "迷你", "小型", "小型", "中型", "大型", None]


# ---------- 過敏原 ----------

def test_allergen_groups():
    assert allergen_groups("雞肉") == {"家禽"}
    assert allergen_groups("鮭魚") == {"魚"}
    assert allergen_groups("海鮮") == {"魚", "甲殼類"}
    assert allergen_groups("玉米") == {"玉米"}          # 不會誤判成「米」
    assert allergen_groups("糙米") == {"米"}
    assert allergen_groups("芒果") == set()


def test_allergen_hits():
    assert allergen_hits(["家禽", "魚"], ["雞肉"]) == ["家禽"]
    assert allergen_hits(["米", "玉米"], ["玉米"]) == ["玉米"]
    assert allergen_hits(["芒果乾"], ["芒果"]) == ["芒果乾"]   # 對不到分類就用互相包含
    assert allergen_hits(["魚"], ["牛肉"]) == []
    assert allergen_hits(["魚"], [""]) == []


def test_unspecified_grain():
    """濕糧成分只寫「穀物」：飼主填穀物就是命中，填小麥則無法確認（靠 caution 提醒）。"""
    for term in ("穀物", "穀類"):
        assert allergen_hits(["穀物"], [term]) == ["穀物"]
        assert allergen_hits(["小麥"], [term]) == ["小麥"]
    assert allergen_hits(["穀物"], ["小麥"]) == []
    assert allergen_hits(["雞"], ["雞肉"]) == ["雞"]   # 標食材的商品照樣比得到


def test_uncertain_products_allowed_by_default_with_note():
    from petrag.product_filter import uncertain_allergen_note
    p = {"allergens": [], "allergens_uncertain": True}
    assert product_allergy_problems(p, ["雞肉"]) == []                     # 預設不排除
    assert product_allergy_problems(p, ["雞肉"], strict_uncertain=True) != []
    assert uncertain_allergen_note(p, ["雞肉"])
    assert uncertain_allergen_note(p, []) is None
    assert uncertain_allergen_note({"allergens_uncertain": False}, ["雞肉"]) is None


# ---------- 範例商品表 ----------

def test_sample_filter_species_stage_allergen(sample_pf):
    got = sample_pf.filter(profile("cat", 7, ["雞肉"]), needs=["腸胃敏感"])
    ids = [p["product_id"] for p in got]
    assert all(p["species"] == "cat" and "senior" in p["life_stage"] for p in got)
    assert all("雞" not in p["allergens"] for p in got)
    assert "SAMPLE-C-02" not in ids


def test_sample_filter_sorts_by_needs_overlap(sample_pf):
    assert sample_pf.filter(profile("cat", 9), needs=["高齡", "關節"])[0]["product_id"] == "SAMPLE-C-04"


def test_duplicate_ids_rejected(tmp_path):
    f = tmp_path / "p.json"
    f.write_text('[{"product_id": "x"}, {"product_id": "x"}]', encoding="utf-8")
    with pytest.raises(ValueError, match="重複"):
        load_products(f)


# ---------- 真實商品表（法國皇家台灣官網） ----------

def test_real_products_shape(real):
    from petrag import vocab
    needs = set(vocab.load_list("needs"))
    assert 30 <= len(real) <= 120
    assert {p["species"] for p in real} == {"cat", "dog"}
    for p in real:
        assert p["product_id"].startswith(("RC-C-", "RC-D-"))
        assert p["life_stage"] and set(p["life_stage"]) <= {"kitten", "puppy", "adult", "senior"}
        assert set(p["needs"]) <= needs, p["name"]
        assert p["url"].startswith("https://www.royalcanin.com/tw/")
        assert p["allergens_verified"] is True  # 2026-12-23 Alan 確認


def test_real_products_match_build_script(real):
    """products.json 要和 TSV 一致（改了 TSV 記得重跑 scripts/build_products.py）。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "build_products", Path(__file__).resolve().parents[1] / "scripts" / "build_products.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.build() == real


def test_real_products_allergen_review(real):
    """2026-12-23 用官網完整成分重新核對後的結果。"""
    by_id = {p["product_id"]: p for p in real}
    # 成分是玉米粉，不是米
    for pid in ("RC-C-2561", "RC-C-2565", "RC-C-8075", "RC-C-2543", "RC-C-2548", "RC-D-3001"):
        assert "米" not in by_id[pid]["allergens"] and "玉米" in by_id[pid]["allergens"]
    # 水解動物蛋白沒標來源，Alan 決定從嚴標成家禽（2026-12-23）
    for pid in ("RC-D-2442", "RC-D-2441"):
        assert "家禽" in by_id[pid]["allergens"]
    # 每個商品都含某種穀物，穀物過敏時不該推薦任何一個
    assert all(allergen_hits(p["allergens"], ["穀物"]) for p in real)
    # 動物脂肪和水解蛋白都有標明來源的只有這 5 個，其他都要加註
    assert {p["product_id"] for p in real if not p["allergens_uncertain"]} == {
        "RC-D-3001", "RC-D-1005", "RC-D-1003", "RC-D-1004", "RC-D-3002"}


def test_real_filter_senior_cat_with_chicken_allergy(real):
    got = ProductFilter(real).filter(profile("cat", 9, ["雞肉"]), needs=["腸胃敏感"])
    assert got  # 成分不明確的濕糧可以進候選
    for p in got:
        assert "家禽" not in p["allergens"]
        assert "senior" in p["life_stage"]
    strict = ProductFilter(real, strict_uncertain=True).filter(
        profile("cat", 9, ["雞肉"]), needs=["腸胃敏感"])
    assert strict == []


def test_real_filter_small_adult_dog(real):
    got = ProductFilter(real).filter(profile("dog", 3, weight=6), needs=["腸胃敏感"])
    assert got
    assert all(p.get("size") in (None, "小型") for p in got)
    assert all("adult" in p["life_stage"] for p in got)
    assert "腸胃敏感" in got[0]["needs"]


def test_real_filter_large_dog_senior_at_6(real):
    got = ProductFilter(real).filter(profile("dog", 6, weight=30), needs=[])
    assert got and all("senior" in p["life_stage"] for p in got)


def test_min_age_years():
    def age(name):
        return min_age_years({"name": name})
    assert age("AIRLIFT 老貓11+歲主食罐") == 11
    assert age("FHNW 15歲老貓主食濕糧A30+15W") == 15
    assert age("MXA+8 大型老犬8+ 歲以上專用乾糧") == 8
    assert age("DMW 皮膚保健犬主食濕糧") is None


def test_real_filter_respects_age_on_label(real):
    ages = {a: {min_age_years(p) for p in ProductFilter(real).filter(
        profile("cat", a), needs=["高齡"], limit=99)} for a in (7, 11, 15)}
    assert ages[7] and ages[7] <= {None, 7}
    assert 11 in ages[11] and 15 not in ages[11]
    assert 15 in ages[15]
