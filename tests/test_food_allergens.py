"""飲食建議的過敏食材：遮住段落、找出建議裡的食材。"""
import json
from pathlib import Path

import pytest

from petrag.food_allergens import FOOD_PATTERNS, MASK, find_foods, mask_chunks, mask_foods
from petrag.product_filter import ALLERGEN_GROUPS

CHUNKS = Path(__file__).resolve().parents[1] / "fixtures" / "chunks.jsonl"


def test_every_allergen_group_has_food_words():
    assert FOOD_PATTERNS.keys() == ALLERGEN_GROUPS.keys()
    for group, aliases in ALLERGEN_GROUPS.items():      # 分類名稱本身要找得到
        assert find_foods(group, [group]), group


@pytest.mark.parametrize("allergy, text", [
    ("蛋", "高蛋白質飲食、白蛋白偏低、脂蛋白"),
    ("牛肉", "補充牛磺酸，鬥牛犬常見"),
    ("羊", "牧羊犬"),
    ("乳製品", "斷奶後、哺乳期、乳腺腫瘤"),
    ("小麥", "大麥町、無麩質、蕎麥"),
    ("米", "玉米、米格魯、3 公釐米"),
    ("雞肉", "雞蛋"),
])
def test_ignores_words_that_only_look_like_the_food(allergy, text):
    assert find_foods(text, [allergy]) == []


@pytest.mark.parametrize("allergy, text, found", [
    ("雞肉", "雞胸肉、火雞肉和鴨肉", ["雞胸肉", "火雞肉", "鴨肉"]),
    ("家禽", "少量雞肝", ["雞肝"]),
    ("蛋", "水煮蛋白與蛋黃", ["水煮蛋白", "蛋黃"]),
    ("海鮮", "鮭魚和蝦", ["鮭魚", "蝦"]),
    ("紅豆", "紅豆", ["紅豆"]),
    ("對地瓜過敏", "地瓜", ["地瓜"]),                 # 沒有分類的食材用飼主寫的原字
])
def test_finds_foods(allergy, text, found):
    assert find_foods(text, [allergy]) == found


def test_mask_keeps_principle_and_other_foods():
    text = "溫性的食物能幫助脾。建議的食物：牛肚、羊肉、雞肉、鴨肉、地瓜。"
    assert mask_foods(text, ["雞肉"]) == f"溫性的食物能幫助脾。建議的食物：牛肚、羊肉、{MASK}、地瓜。"
    assert mask_foods(text, []) == mask_foods(text, [" "]) == text


@pytest.mark.parametrize("allergy", list(ALLERGEN_GROUPS))
def test_real_knowledge_base_has_nothing_left_after_mask(allergy):
    chunks = [json.loads(line) for line in CHUNKS.read_text("utf-8").splitlines()]
    before = json.dumps(chunks, ensure_ascii=False)
    masked = mask_chunks(chunks, [allergy])
    assert [c["chunk_id"] for c in masked] == [c["chunk_id"] for c in chunks]
    assert not [c["chunk_id"] for c in masked if find_foods(c["section"] + "\n" + c["text"], [allergy])]
    assert json.dumps(chunks, ensure_ascii=False) == before        # 原本的段落不能被改到
