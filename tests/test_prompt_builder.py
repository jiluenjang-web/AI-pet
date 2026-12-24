import json

import pytest

from petrag.prompts import Prompt, PromptBuilder, PromptError
from petrag.prompts.builder import render
from petrag.schemas import QUERY_PLAN_SCHEMA, RESULT_SCHEMA


def test_plan_prompt_contains_profile_and_vocab(builder, cat_profile):
    p = builder.build("plan", profile=cat_profile)
    assert isinstance(p, Prompt)
    assert p.template == "plan"
    assert p.schema is QUERY_PLAN_SCHEMA
    assert "查詢規劃" in p.system
    assert len(p.messages) == 1 and p.messages[0]["role"] == "user"
    user = p.messages[0]["content"]
    assert "舌色淡白、苔白膩" in user           # observations
    assert "雞肉" in user                       # allergies
    assert "- 脾虛濕盛" in user and "- 氣血兩虛" in user
    assert "- 腸胃敏感" in user
    assert "{{" not in p.system + user


def test_plan_requires_profile(builder):
    with pytest.raises(PromptError, match="profile"):
        builder.build("plan")


def test_plan_requires_patterns(cat_profile, tmp_path):
    b = PromptBuilder(patterns=[], needs=["腸胃敏感"])
    # patterns=[] 會退回讀 vocab/patterns.txt；甲還沒交，所以應該報錯
    from petrag import vocab
    if vocab.load_list("patterns"):
        pytest.skip("patterns.txt 已存在")
    with pytest.raises(PromptError, match="證型清單"):
        b.build("plan", profile=cat_profile)


def test_needs_default_from_vocab_file(cat_profile):
    b = PromptBuilder(patterns=["脾虛濕盛"])
    user = b.build("plan", profile=cat_profile).messages[0]["content"]
    assert "- 泌尿道" in user  # 來自 src/petrag/vocab/needs.txt


def test_generate_prompt(builder, cat_profile, chunks, products):
    p = builder.build("generate", profile=cat_profile, chunks=chunks, products=products)
    assert p.schema is RESULT_SCHEMA
    user = p.messages[0]["content"]
    assert "[A-tongue-003] 來源：TCVM Ch.5｜章節：舌診 > 舌色" in user
    assert "[B-diet-021]" in user
    assert "C-0012" in user and "腸胃保健配方" in user
    # 只放規格允許的商品欄位
    assert "allergens" not in user and "restrictions" not in user and "life_stage" not in user
    # 有英文段落 → 提醒用繁中
    assert "部分參考段落是英文" in user
    assert "只能根據【參考段落】回答" in p.system
    assert "{{" not in p.system + user


def test_generate_without_english_has_no_lang_note(builder, cat_profile, chunks, products):
    zh_only = [c for c in chunks if c["lang"] == "zh-TW"]
    user = builder.build("generate", profile=cat_profile, chunks=zh_only,
                         products=products).messages[0]["content"]
    assert "部分參考段落是英文" not in user


def test_generate_handles_empty_lists(builder, cat_profile):
    user = builder.build("generate", profile=cat_profile, chunks=[],
                         products=[]).messages[0]["content"]
    assert "沒有找到相關段落" in user
    assert "沒有符合條件的候選商品" in user


def test_generate_requires_chunks_and_products(builder, cat_profile):
    with pytest.raises(PromptError, match="chunks"):
        builder.build("generate", profile=cat_profile, products=[])
    with pytest.raises(PromptError, match="products"):
        builder.build("generate", profile=cat_profile, chunks=[])


def test_retry_without_previous_output_appends_errors(builder, cat_profile, chunks, products):
    base = builder.build("generate", profile=cat_profile, chunks=chunks, products=products)
    p = builder.build("generate", profile=cat_profile, chunks=chunks, products=products,
                      errors=["product_id C-9999 不在候選商品內", "sources 引用了不存在的 X-1"])
    assert p.system == base.system
    assert len(p.messages) == 1
    content = p.messages[0]["content"]
    assert content.startswith(base.messages[0]["content"])
    assert "上一次輸出沒有通過檢查" in content
    assert "- product_id C-9999 不在候選商品內" in content
    assert "- sources 引用了不存在的 X-1" in content


def test_retry_with_previous_output_is_multi_turn(builder, cat_profile, chunks, products):
    prev = {"products": [{"product_id": "C-9999"}]}
    p = builder.build("generate", profile=cat_profile, chunks=chunks, products=products,
                      errors=["product_id C-9999 不在候選商品內"], previous_output=prev)
    assert [m["role"] for m in p.messages] == ["user", "assistant", "user"]
    assert json.loads(p.messages[1]["content"]) == prev
    assert "C-9999" in p.messages[2]["content"]


def test_retry_works_for_plan_too(builder, cat_profile):
    p = builder.build("plan", profile=cat_profile, errors=["queries 超過 6 句"])
    assert "queries 超過 6 句" in p.messages[0]["content"]


def test_user_data_with_braces_is_not_expanded(builder, cat_profile):
    cat_profile["owner_report"]["notes"] = "奇怪的字 {{patterns}}"
    user = builder.build("plan", profile=cat_profile).messages[0]["content"]
    assert "{{patterns}}" in user
    assert user.count("- 脾虛濕盛") == 1


def test_unknown_template(builder):
    with pytest.raises(PromptError, match="找不到模板"):
        builder.build("nope")


def test_render_reports_missing_variables():
    with pytest.raises(PromptError, match="a, b"):
        render("{{a}} {{ b }}", {})


def test_bad_template_markers(tmp_path, cat_profile):
    (tmp_path / "plan.md").write_text("沒有標記", encoding="utf-8")
    b = PromptBuilder(templates_dir=tmp_path, patterns=["x"], needs=["y"])
    with pytest.raises(PromptError, match="system"):
        b.build("plan", profile=cat_profile)


def test_module_level_build(cat_profile, chunks, products):
    from petrag import prompts
    p = prompts.build("generate", profile=cat_profile, chunks=chunks, products=products)
    assert p.template == "generate"


def test_real_templates_have_markers():
    from petrag.prompts.builder import TEMPLATES_DIR, _split_template
    for name in ("plan", "generate"):
        system, user = _split_template((TEMPLATES_DIR / f"{name}.md").read_text("utf-8"), name)
        assert system and user


def test_generate_prompt_lists_allowed_patterns(builder, cat_profile, chunks, products):
    user = builder.build("generate", profile=cat_profile, chunks=chunks,
                         products=products).messages[0]["content"]
    assert "【證型清單】\n- 脾虛濕盛\n- 氣血兩虛" in user
    b = PromptBuilder(patterns=[], needs=["腸胃敏感"])
    from petrag import vocab
    if not vocab.load_list("patterns"):
        assert "清單還沒提供" in b.build("generate", profile=cat_profile, chunks=chunks,
                                      products=products).messages[0]["content"]
