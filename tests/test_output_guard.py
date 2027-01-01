import pytest

from petrag import output_guard as og

CHUNKS = [{"chunk_id": "A-1", "kb": "A", "source": "s", "section": "x", "lang": "zh-TW", "text": "t", "score": 0.9},
          {"chunk_id": "B-1", "kb": "B", "source": "s", "section": "y", "lang": "zh-TW", "text": "t", "score": 0.8}]
PRODUCTS = [{"product_id": "P1", "name": "一號", "species": "cat", "life_stage": ["adult"], "needs": [], "allergens": ["魚"]},
            {"product_id": "P2", "name": "二號", "species": "cat", "life_stage": ["adult"], "needs": [], "allergens": ["雞"]}]
PROFILE = {"pet": {"species": "cat"}, "owner_report": {"allergies": ["雞肉"]}, "observations": {}}


def good():
    return {"health_status": {"summary": "偏脾虛", "patterns": [
                {"name": "脾虛濕盛", "confidence": "中", "evidence": ["便軟"], "sources": ["A-1"]}]},
            "diet_advice": [{"advice": "少生冷", "reason": "r", "sources": ["B-1"]}],
            "products": [{"product_id": "P1", "reason": "r", "caution": ""}],
            "warnings": []}


def test_good_result_passes():
    assert og.validate(good(), CHUNKS, PRODUCTS, PROFILE) == []


def test_catches_bad_products_and_sources():
    r = good()
    r["products"] += [{"product_id": "P2"}, {"product_id": "X9"}, {"product_id": "P1"}]
    r["diet_advice"].append({"advice": "a", "reason": "r", "sources": ["Z-9"]})
    r["diet_advice"].append({"advice": "b", "reason": "r", "sources": []})
    r["health_status"]["patterns"][0]["confidence"] = "很高"
    errs = "\n".join(og.validate(r, CHUNKS, PRODUCTS, PROFILE))
    assert "最多 3 個" in errs
    assert "P2 不適合有過敏原的寵物：含有雞" in errs
    assert "X9 不在候選商品內" in errs
    assert "P1 重複推薦" in errs
    assert "Z-9" in errs
    assert "第 3 條飲食建議 沒有引用" in errs
    assert "confidence" in errs


def test_missing_fields():
    assert og.validate("x", CHUNKS, PRODUCTS, PROFILE) == ["輸出必須是 JSON 物件"]
    errs = og.validate({}, CHUNKS, PRODUCTS, PROFILE)
    assert len(errs) == 4


def test_sanitize_removes_only_bad_parts():
    r = good()
    r["products"] += [{"product_id": "P2"}, {"product_id": "X9"}, {"product_id": "P1"}]
    r["diet_advice"].append({"advice": "a", "reason": "r", "sources": ["Z-9", "B-1"]})
    r["diet_advice"].append({"advice": "b", "reason": "r", "sources": ["Z-9"]})
    clean = og.sanitize(r, CHUNKS, PRODUCTS, PROFILE)
    assert [p["product_id"] for p in clean["products"]] == ["P1"]
    assert [a["sources"] for a in clean["diet_advice"]] == [["B-1"], ["B-1"]]
    assert og.validate(clean, CHUNKS, PRODUCTS, PROFILE) == []
    assert len(r["products"]) == 4  # 原本的不被改動


def test_sanitize_garbage():
    clean = og.sanitize(None, CHUNKS, PRODUCTS, PROFILE)
    assert og.validate(clean, CHUNKS, PRODUCTS, PROFILE) == []


def test_finalize_adds_disclaimer_and_names():
    out = og.finalize(good(), PRODUCTS)
    assert out["disclaimer"] == og.DISCLAIMER
    assert out["products"][0]["name"] == "一號"


def test_finalize_adds_uncertain_note_once():
    from petrag.product_filter import UNCERTAIN_ALLERGEN_NOTE
    products = PRODUCTS + [{"product_id": "P3", "name": "三號", "species": "cat", "life_stage": ["adult"],
                            "needs": [], "allergens": [], "allergens_uncertain": True}]
    r = good()
    r["products"] = [{"product_id": "P3", "reason": "r", "caution": "少量開始"}]
    adult = {**PROFILE, "pet": {"species": "cat", "age_years": 3}}
    out = og.finalize(r, products, adult)
    assert out["products"][0]["caution"] == f"少量開始 {UNCERTAIN_ALLERGEN_NOTE}"
    assert og.finalize(out, products, adult)["products"][0]["caution"].count(UNCERTAIN_ALLERGEN_NOTE) == 1
    no_allergy = {**adult, "owner_report": {"allergies": []}}
    assert og.finalize(r, products, no_allergy)["products"][0]["caution"] == "少量開始"


def test_pattern_names_must_be_in_list():
    r = good()
    r["health_status"]["patterns"].append(
        {"name": "熱證與脾虛濕盛", "confidence": "低", "evidence": [], "sources": ["A-1"]})
    assert og.validate(r, CHUNKS, PRODUCTS, PROFILE) == []  # 沒給清單就不檢查
    errs = og.validate(r, CHUNKS, PRODUCTS, PROFILE, ["脾虛濕盛"])
    assert len(errs) == 1 and "熱證與脾虛濕盛" in errs[0]
    clean = og.sanitize(r, CHUNKS, PRODUCTS, PROFILE, ["脾虛濕盛"])
    assert [p["name"] for p in clean["health_status"]["patterns"]] == ["脾虛濕盛"]


@pytest.mark.parametrize("item", [
    {"advice": "可以吃雞胸肉", "reason": "溫補"},
    {"advice": "選溫性的肉", "reason": "鴨肉也適合"},
    {"advice": "選（過敏原，已隱藏）", "reason": "溫補"},
])
def test_diet_advice_with_allergen_is_rejected_then_dropped(item):
    kept = {"advice": "羊肉和地瓜", "reason": "溫補", "sources": [CHUNKS[0]["chunk_id"]]}
    r = good()
    r["diet_advice"] = [kept, {**item, "sources": kept["sources"]}]
    errs = og.validate(r, CHUNKS, PRODUCTS, PROFILE)
    assert len(errs) == 1 and "第 2 條飲食建議提到過敏食材" in errs[0]
    assert og.sanitize(r, CHUNKS, PRODUCTS, PROFILE)["diet_advice"] == [kept]


def test_finalize_always_reminds_allergy():
    r = {"products": [], "warnings": ["a"], "diet_advice": []}
    assert og.finalize(r, PRODUCTS, PROFILE)["warnings"] == ["a", "飼主填寫對雞肉過敏，請不要餵食這些或同類的食材。"]
    assert og.finalize(r, PRODUCTS, {**PROFILE, "owner_report": {"allergies": []}})["warnings"] == ["a"]


def test_foods_are_fine_without_allergy():
    r = good()
    r["diet_advice"][0]["advice"] = "可以吃雞胸肉"
    assert og.validate(r, CHUNKS, PRODUCTS, {**PROFILE, "owner_report": {"allergies": []}}) == []
