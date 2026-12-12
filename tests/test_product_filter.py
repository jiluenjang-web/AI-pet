import pytest

from petrag.product_filter import (ProductFilter, allergen_hits, life_stage,
                                   load_products)


def profile(species="cat", age=7, allergies=()):
    return {"pet": {"species": species, "age_years": age},
            "owner_report": {"allergies": list(allergies)}, "observations": {}}


@pytest.fixture(scope="module")
def pf():
    return ProductFilter(load_products())


@pytest.mark.parametrize("species,age,stage", [
    ("cat", 0.5, "kitten"), ("cat", 1, "adult"), ("cat", 6.9, "adult"), ("cat", 7, "senior"),
    ("dog", 0.3, "puppy"), ("dog", 3, "adult"), ("dog", 12, "senior"), ("dog", None, None)])
def test_life_stage(species, age, stage):
    assert life_stage(species, age) == stage


def test_allergen_hits_matches_both_ways():
    assert allergen_hits(["雞"], ["雞肉"]) == ["雞"]
    assert allergen_hits(["雞肉粉"], ["雞"]) == ["雞肉粉"]
    assert allergen_hits(["魚"], ["牛肉"]) == []
    assert allergen_hits(["魚"], [""]) == []


def test_sample_products_file_is_valid():
    products = load_products()
    assert len(products) >= 5
    for p in products:
        assert p["species"] in ("cat", "dog")
        assert p["product_id"].startswith("SAMPLE-")  # 現在是假資料


def test_filter_species_stage_allergen(pf):
    got = pf.filter(profile("cat", 7, ["雞肉"]), needs=["腸胃敏感"])
    ids = [p["product_id"] for p in got]
    assert all(p["species"] == "cat" and "senior" in p["life_stage"] for p in got)
    assert all("雞" not in p["allergens"] for p in got)
    assert ids[0] == "SAMPLE-C-01" or ids[0] == "SAMPLE-C-04"
    assert "SAMPLE-C-02" not in ids   # adult only + 雞


def test_filter_sorts_by_needs_overlap(pf):
    got = pf.filter(profile("cat", 9), needs=["高齡", "關節"])
    assert got[0]["product_id"] == "SAMPLE-C-04"


def test_filter_limit_and_unknown_age(pf):
    p = profile("dog", None)
    assert len(pf.filter(p, needs=[], limit=2)) == 2
    assert {x["species"] for x in pf.filter(p, needs=[])} == {"dog"}


def test_duplicate_ids_rejected(tmp_path):
    f = tmp_path / "p.json"
    f.write_text('[{"product_id": "x"}, {"product_id": "x"}]', encoding="utf-8")
    with pytest.raises(ValueError, match="重複"):
        load_products(f)
