from pathlib import Path

import pytest

from petrag.red_flags import (ADVICE, BLOODY_URINE, BLUE_TONGUE, BREATHING, CHEMICAL, FASTING, BELLY, FOREIGN_BODY, HEATSTROKE, RETCHING,
                              KNOWN_CODES, LAMENESS, REFUSING_UNKNOWN_HOURS, STOOL_BLOOD, TOXIC, TRAUMA, VOMITING,
                              red_flags, referral_result, visit_soon)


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
    r = referral_result(["呼吸困難"], p("呼吸困難"))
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


# ---------- 飼主文字提到的急症 ----------

def test_swallowed_things_have_their_own_advice():
    toxic, foreign = referral_result(red_flags(p("吃了巧克力，還吞了襪子")), p("吃了巧克力，還吞了襪子"))["warnings"]
    assert "包裝" in toxic and "線頭" in foreign and set(ADVICE) == {TOXIC, FOREIGN_BODY}


@pytest.mark.parametrize("text,reason", [
    ("散步回來狂喘", HEATSTROKE), ("疑似中暑", HEATSTROKE), ("體溫量到 40.5 度", HEATSTROKE),
    ("舌頭突然發紫", BLUE_TONGUE), ("突然舌頭變成藍色", BLUE_TONGUE), ("舌頭變紫了", BLUE_TONGUE),
    ("昨天吃了巧克力", TOXIC), ("吃到洋蔥", TOXIC), ("舔到清潔劑", TOXIC), ("偷吃葡萄乾", TOXIC),
    ("吞了襪子", FOREIGN_BODY), ("誤食塑膠袋", FOREIGN_BODY), ("吃下一段毛線", FOREIGN_BODY),
    ("早上被車撞到", TRAUMA), ("從陽台摔下來", TRAUMA),
    ("清潔劑噴到眼睛", CHEMICAL), ("皮膚沾到漂白水", CHEMICAL),
    ("後腳不敢著地", LAMENESS), ("走路痛到叫", LAMENESS), ("拖著後腿走", LAMENESS),
    ("大熱天散步回來走不穩", HEATSTROKE), ("悶在車上之後一直喘", HEATSTROKE), ("在太陽下玩，現在搖搖晃晃", HEATSTROKE),
    ("昨天吃巧克力", TOXIC), ("洋蔥被牠吃掉了", TOXIC), ("把老鼠藥吃下去", TOXIC), ("好像中毒了", TOXIC),
    ("把襪子吞下去了", FOREIGN_BODY), ("玩具被牠吞掉一塊", FOREIGN_BODY),
    ("被門撞到", TRAUMA), ("撞到頭", TRAUMA), ("從沙發上摔下來", TRAUMA), ("昨天發生碰撞", TRAUMA),
    ("接觸到農藥", CHEMICAL), ("後腳一直懸空", LAMENESS), ("前腳不著地", LAMENESS),
    ("半年前被車撞，後腳現在不敢著地", LAMENESS),
    ("天氣熱，散步後喘得很厲害", HEATSTROKE), ("踩到漂白水", CHEMICAL), ("吃了不知名的菇，會不會中毒", TOXIC), ("好像誤食了什麼", "可能誤食不該吃的東西")])
def test_urgent_text(text, reason):
    assert red_flags(p(text)) == [reason]


@pytest.mark.parametrize("text,reason", [
    ("一直乾嘔", RETCHING), ("沒有精神、乾嘔", RETCHING), ("有點乾嘔，吐不出東西", RETCHING), ("三個月前開始乾嘔", RETCHING),
    ("沒有睡好、乾嘔", RETCHING), ("想吐又吐不出來", RETCHING),
    ("肚子突然鼓起來", BELLY), ("肚子脹得很大", BELLY), ("肚子有點變硬", BELLY)])
def test_one_bloat_symptom_is_a_visit_soon(text, reason):
    assert red_flags(p(text)) == [] and visit_soon(p(text)) == [reason]


@pytest.mark.parametrize("text", [
    "平常吃的零食裡沒有巧克力", "沒有吃到巧克力", "吃了葡萄糖胺", "吃了線蟲藥", "吃了布丁口味的零食",
    "沒有乾嘔", "肚子沒有脹", "肚子有點脹氣", "舌頭沒有發紫", "舌體偏藍紫", "舌色偏紫暗", "體溫 38.5",
    "家裡用漂白水拖地", "吃了潔牙骨", "喜歡玩具，吃了飯就玩", "眼睛有血絲", "眼睛沒有流血",
    "沒有誤食", "沒有誤食、碰撞或接觸化學品", "沒有被車撞、摔下來、中暑", "差點被車撞", "不讓牠吃巧克力", "牠不能吃洋蔥",
    "避免接觸清潔劑", "兩年前誤食巧克力", "小時候被車撞過", "偶爾乾嘔", "乾嘔後吐出毛球", "肚子有點脹", "玩到狂喘",
    "喜歡曬太陽", "怕熱，運動後會喘", "吃飽後肚子脹脹的", "聽說狗吃洋蔥會中毒", "坐車會流口水", "體重從5公斤跌到4公斤"])
def test_ordinary_text_is_not_urgent(text):
    assert red_flags(p(text)) == []


@pytest.mark.parametrize("text", [
    "沒有抽搐，也沒有呼吸困難，一切正常", "沒有抽搐", "沒有血便", "沒有吐血、血便或抽搐", "不會一直吐", "未見血尿",
    "尿尿沒有血", "大便沒有帶血", "小時候抽搐過", "驗尿有血糖", "尿布疹紅紅的", "有在吃癲癇藥", "運動後一直喘", "玩到一直喘",
    "尿液顏色正常，鼻子粉紅色", "大便正常，毛是黑色"])
def test_denied_or_ordinary_text_is_not_an_emergency(text):
    assert red_flags(p(text)) == []


@pytest.mark.parametrize("text,reasons", [
    ("尿尿有血，一直喘", [BLOODY_URINE, BREATHING]), ("尿尿有血", [BLOODY_URINE]), ("小便帶血", [BLOODY_URINE]),
    ("尿液變成粉紅色", [BLOODY_URINE]), ("尿是紅色的", [BLOODY_URINE]), ("血尿", [BLOODY_URINE]),
    ("大便有血絲", [STOOL_BLOOD]), ("便便黑黑的", [STOOL_BLOOD]), ("嘔吐物帶血", ["嘔吐物帶血"]),
    ("躺著也一直在喘", [BREATHING]), ("張嘴呼吸", [BREATHING]), ("吐了一整天", [VOMITING]), ("吐個不停", [VOMITING]),
    # 否定只管它後面那件事，其他急症仍要抓到
    ("沒有抽搐，但是呼吸困難", [BREATHING]), ("沒有精神、抽搐", ["抽搐或痙攣"]), ("沒有食慾，一直吐", [VOMITING]),
    ("全身無力癱軟", ["意識不清或無力癱軟"]), ("三年前有癲癇，昨天又抽搐", ["抽搐或痙攣"]), ("去年抽搐昨天又抽搐", ["抽搐或痙攣"]),
    ("半年前開始抽搐", ["抽搐或痙攣"]), ("不確定有沒有血便", [STOOL_BLOOD])])
def test_owner_words_for_known_emergencies(text, reasons):
    assert red_flags(p(text)) == reasons


# ---------- 眼睛 ----------

@pytest.mark.parametrize("text", ["左眼一直瞇著", "瞇著一隻眼", "眼睛睜不開", "眼睛有點混濁", "右眼霧霧的", "有分泌物，一直瞇眼",
                                  "眼睛流血"])
def test_urgent_eye_text(text):
    assert len(red_flags(p(text))) == 1 and "眼睛" in red_flags(p(text))[0]


@pytest.mark.parametrize("text", [
    "眼睛沒有混濁", "沒有瞇眼", "摸頭時會瞇眼", "瞇眼很享受", "曬太陽時瞇著眼", "尿液混濁", "眼睛分泌物混濁", "眼藥水有點混濁"])
def test_ordinary_eye_text_is_not_urgent(text):
    assert red_flags(p(text)) == []


def test_eye_text_ignores_photo_wording_and_does_not_repeat_the_photo():
    profile = p()
    profile["observations"] = {"eyes": "左眼：發紅；看不清楚：混濁、瞇眼"}
    assert red_flags(profile) == visit_soon(profile) == []
    profile = p("眼睛一直瞇著，紅紅的")
    profile["photo_signs"] = ["squinting", "redness"]
    assert len(red_flags(profile)) == len(visit_soon(profile)) == 1


# ---------- 近期看診 ----------

@pytest.mark.parametrize("text,word", [
    ("皮膚紅紅的一直抓癢", "皮膚"), ("背上局部脫毛", "脫毛"), ("一直甩頭，耳朵很臭", "耳朵"), ("有口臭", "口臭"),
    ("偶爾打噴嚏", "噴嚏"), ("後腳有點跛", "跛行"), ("偶爾軟便", "軟便"), ("眼屎變多", "眼睛"),
    ("眼睛紅紅的", "發紅"), ("眼皮腫起來", "腫脹"), ("眼屎帶血", "帶血"), ("眼睛分泌物有血", "帶血")])
def test_visit_soon_text(text, word):
    assert red_flags(p(text)) == []
    assert len(visit_soon(p(text))) == 1 and word in visit_soon(p(text))[0]


def test_wellness_questions_only_suggest_a_visit():
    for question, soon in [("skin_coat", {"itchy", "red", "flaky", "shedding"}), ("behavior", {"limp"}),
                           ("ear_airway", {"ear_discharge", "ear_dry", "bad_breath", "sneeze"})]:
        for code in KNOWN_CODES[question]:
            profile = coded(**{question: [code]})
            assert red_flags(profile) == [] and len(visit_soon(profile)) == (code in soon), code


@pytest.mark.parametrize("text", ["沒有口臭", "沒有脫毛、口臭或打噴嚏", "換毛期掉毛", "皮膚沒有紅腫", "眼睛沒有紅腫", "眼下的毛紅紅的"])
def test_nothing_to_visit_for(text):
    assert visit_soon(p(text)) == []


def test_visit_soon_ignores_past_history(cat_profile):
    assert visit_soon(p(history="去年有皮膚紅腫、口臭")) == []


@pytest.mark.parametrize("extra,urgent", [
    ({}, False), ({"energy": "less"}, True), ({"vomiting_days": 1}, True), ({"vomiting": "one"}, True),
    ({"energy": "same", "vomiting_days": 0}, False)])
def test_watery_stool_level(extra, urgent):
    profile = coded(stool=["liquid"], **extra)
    assert bool(red_flags(profile)) is urgent and bool(visit_soon(profile)) is not urgent
    profile["pet"]["age_years"] = 0.9
    assert "未滿 1 歲" in red_flags(profile)[0]


U, S, N = "urgent", "soon", None      # 討論定案的表格：(顏色是, 其他狀況) → (偏紫, 蒼白)
@pytest.mark.parametrize("change,signs,purple,pale", [
    ("usual", ["breathing"], U, U), ("pink", ["breathing", "weak"], U, U), (None, ["breathing"], U, U),
    ("sudden", ["weak"], U, U),
    *[(c, *row) for c in ("changed_within_14_days", "changed_over_14_days")          # 14 天不影響分級
      for row in ((["breathing"], U, U), (["weak"], U, U), (["none"], U, S), (None, U, S))],
    ("sudden", ["none"], U, S), ("usual", ["weak"], U, S), ("sudden", None, U, S),
    (None, ["none"], U, S), (None, ["weak"], U, S), (None, None, U, S),
    ("usual", ["none"], N, N), ("pink", ["none"], N, N),
    ("usual", None, S, S), ("pink", None, S, S),          # 表格沒有這一格：我們先放近期看診
])
def test_tongue_table(change, signs, purple, pale):
    for color, expected in (("blue_purple_tongue", purple), ("pale_tongue", pale)):
        answers = {"tongue_color_change": change, "tongue_color_signs": signs}
        profile = coded(**{k: v for k, v in answers.items() if v})
        profile["photo_signs"] = [color]
        assert (bool(red_flags(profile)), bool(visit_soon(profile))) == (expected == U, expected == S)
