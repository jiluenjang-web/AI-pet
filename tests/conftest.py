import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cat_profile():
    from petrag.sources import FileSource, load_profile
    return load_profile(FileSource(ROOT / "data" / "pets"), "sample-cat-001")


@pytest.fixture
def chunks():
    return [
        {"chunk_id": "A-tongue-003", "kb": "A", "source": "TCVM Ch.5", "section": "舌診 > 舌色",
         "lang": "zh-TW", "text": "淡白舌多見於氣血兩虛……", "score": 0.82},
        {"chunk_id": "B-diet-021", "kb": "B", "source": "Diet Book Ch.2", "section": "食療 > 脾虛",
         "lang": "en", "text": "Spleen Qi deficiency: avoid raw and cold food.", "score": 0.71},
    ]


@pytest.fixture
def products():
    return [
        {"product_id": "C-0012", "name": "腸胃保健配方", "species": "cat",
         "life_stage": ["adult"], "needs": ["腸胃敏感"], "kcal_per_100g": 380,
         "main_ingredients": ["米", "魚"], "allergens": ["魚"],
         "restrictions": "未滿 12 個月不建議", "summary": "幫助消化"},
    ]


@pytest.fixture
def builder():
    from petrag.prompts import PromptBuilder
    return PromptBuilder(patterns=["脾虛濕盛", "氣血兩虛"], needs=["腸胃敏感", "體重控制"])
