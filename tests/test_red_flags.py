from pathlib import Path

import pytest

from petrag.red_flags import FASTING, REFUSING_UNKNOWN_HOURS, red_flags, referral_result


def p(notes="", **extra):
    return {"pet": {"species": "cat"}, "owner_report": {"notes": notes, **extra},
            "observations": {}}


def test_no_flags_for_normal_case(cat_profile):
    assert red_flags(cat_profile) == []


def test_flags_found_in_any_field():
    assert "糞便帶血或呈黑色" in red_flags(p(stool="有血便"))
    assert any("無法排尿" in r for r in red_flags(p("公貓一直蹲砂盆但尿不出來")))
    assert FASTING in red_flags(p("已經兩天沒吃東西"))
    assert len(red_flags(p("呼吸困難而且抽搐"))) == 2


def test_referral_result_has_no_products():
    r = referral_result(["呼吸困難"])
    assert r["status"] == "referral" and r["products"] == []
    assert "呼吸困難" in r["warnings"][0] and r["disclaimer"]


# ---------- 問卷代碼 ----------

def coded(species="cat", **intake):
    return {"pet": {"species": species}, "owner_report": {}, "observations": {}, "intake": intake}


@pytest.mark.parametrize("intake,word", [
    ({"stool": ["soft", "blood"]}, "糞便"), ({"stool": ["black"]}, "糞便"),
    ({"vomiting": "many"}, "嘔吐"), ({"vomiting": "few"}, "嘔吐"), ({"urination": ["effort"]}, "排尿"),
    ({"urination": ["drops"]}, "排尿"), ({"urination": ["pink"]}, "血尿"),
])
@pytest.mark.parametrize("species", ["cat", "dog"])
def test_code_flags(species, intake, word):
    reasons = red_flags(coded(species, **intake))
    assert len(reasons) == 1 and word in reasons[0]


def test_litter_box_code_only_for_cats():
    assert "貓砂盆" in red_flags(coded("cat", urination=["frequent_small"]))[0]
    assert red_flags(coded("dog", urination=["frequent_small"])) == []


@pytest.mark.parametrize("intake", [
    {}, {"stool": ["formed"], "urination": ["none"], "vomiting": "zero"},
    {"stool": ["soft", "mucus"], "urination": ["leak", "outside"], "vomiting": "one"},
    {"stool": None, "urination": []},
])
def test_codes_without_flags(intake):
    assert red_flags(coded(**intake)) == []


# ---------- 天數、次數 ----------

@pytest.mark.parametrize("question,age,limit", [
    ("vomiting_days", 0.5, 2), ("vomiting_days", 3, 2), ("vomiting_days", 12, 2),
    ("vomiting_24h", 0.5, 2), ("vomiting_24h", 3, 2), ("vomiting_24h", 12, 2),
    ("hours_since_meal", 0.5, 8), ("hours_since_meal", 3, 24), ("hours_since_meal", 12, 12),
    ("hours_since_meal", None, 24),      # 不知道年齡：用成年的標準
])
def test_limits_by_age(question, age, limit):
    def flags(value):
        profile = coded(appetite="refuse", **{"hours_since_meal": 0, question: value})
        if age is not None:
            profile["pet"]["age_years"] = age
        return red_flags(profile)
    assert flags(0) == flags(limit - 1) == []
    assert len(flags(limit)) == 1 and str(limit) in flags(limit)[0]


def test_long_gap_without_refusing_food_is_not_a_flag():
    for appetite in ("same", "less"):
        assert red_flags(coded(appetite=appetite, hours_since_meal=30)) == []


def test_refusing_food_for_unknown_hours_is_a_flag():
    assert red_flags(coded(appetite="refuse")) == [REFUSING_UNKNOWN_HOURS]


@pytest.mark.parametrize("text", [
    "已經兩天不吃了", "昨天晚上到現在都沒吃東西", "超過24小時沒進食", "整天沒吃", "三天前開始不吃飼料",
    "不吃東西已經兩天了", "從昨晚到現在什麼都沒吃", "48 小時沒有進食", "拒食超過一天", "好幾天不吃不喝"])
def test_fasting_text(text):
    assert red_flags(p(text)) == [FASTING]


@pytest.mark.parametrize("text", [
    "整天沒吃零食，正餐都有吃完", "兩天沒吃藥", "這兩天飯都沒吃完", "一天吃兩餐，不挑食", "5 小時沒吃",
    "124 公克，沒吃點心", "第一天不吃新飼料，現在正常", "換飼料兩天，不吃罐頭", "吃了三天，沒有不舒服"])
def test_eating_text_is_not_fasting(text):
    assert red_flags(p(text)) == []


def test_age_group_and_dog_size_pick_the_limit(monkeypatch):
    from petrag import red_flags as module
    monkeypatch.setitem(module.LIMITS, "vomiting_24h", {"young": 1, "adult": 9, "senior": 5})
    profile = coded("dog", vomiting_24h=5)
    profile["pet"].update(age_years=6, weight_kg=30)      # 大型犬 5 歲起算熟齡
    assert red_flags(profile) == ["24 小時內嘔吐 5 次以上"]
    profile["pet"]["weight_kg"] = 5
    assert red_flags(profile) == []
    profile["pet"] = {"species": "dog", "age_group": "young"}      # 舊問卷只有年齡層
    assert red_flags(profile) == ["24 小時內嘔吐 1 次以上"]


def test_changing_a_limit_also_applies_to_old_answers(monkeypatch):
    from petrag import red_flags as module
    monkeypatch.setitem(module.LIMITS, "vomiting_days", {"young": 4, "adult": 4, "senior": 4})
    assert red_flags(coded(vomiting_days=3)) == red_flags(coded(vomiting="few")) == []
    assert red_flags(coded(vomiting="many")) == ["過去 7 天有 4 天以上嘔吐"]


def test_unknown_code_is_logged_not_silent(caplog):
    assert red_flags(coded(stool=["bloody"])) == []
    assert "bloody" in caplog.text


def test_code_and_text_same_reason_listed_once():
    profile = coded(stool=["blood"])
    profile["owner_report"]["stool"] = "有血便"
    assert red_flags(profile) == ["糞便帶血或呈黑色"]


def test_litter_box_text():
    assert "貓砂盆" in red_flags(p("今天反覆進出貓砂盆但尿量少"))[0]
    assert red_flags(p("一直跑砂盆，有拉肚子")) == []       # 沒提到尿少，不算


def test_referral_sample_reads_intake_through_adapter():
    from petrag.sources import FileSource, load_profile
    pets = Path(__file__).resolve().parents[1] / "data" / "pets"
    reasons = red_flags(load_profile(FileSource(pets), "sample-cat-referral"))
    assert any("貓砂盆" in r for r in reasons)
