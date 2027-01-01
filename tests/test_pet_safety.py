"""2027-01-02 修正的寵物安全問題：漏報、誤報、過敏寫在別欄、慢性病與懷孕、年齡不確定。

漏報和誤報的例子要一起看：改規則時兩邊都要過。分級是我們的判斷，待獸醫系確認。
"""
import pytest

from petrag.allergy_text import allergies_in_text
from petrag.conditions import GENERIC, conditions
from petrag.output_guard import finalize, keeps_current_diet
from petrag.product_filter import NO_AGE_CAUTION, ProductFilter, general_picks, load_products
from petrag.red_flags import EMERGENCY_CODES, KNOWN_CODES, UNSURE_NOTES, red_flags, reminders
from petrag.sources import intake_v1
from petrag.sources.session_package import data_notes, from_session_package

URGENT = [
    "牠今天早上抽筋了", "全身抽動、口吐白沫", "突然倒地不起", "站不起來", "呼吸很喘", "呼吸很快很用力", "喘得很厲害",
    "休息時也在喘", "一直在喘氣", "嘴巴開開的在呼吸", "牙齦發白", "舌頭發紫", "尿不出來", "一整天沒尿尿",
    "一直蹲但尿不出來", "一直跑廁所都沒尿", "尿液是紅色的", "尿裡面有血", "大便有血", "拉出來是黑色的", "吐了五次",
    "今天吐了好多次", "吐血", "咳血", "流鼻血不停", "吃了巧克力", "偷吃巧克力", "吃到葡萄乾", "誤食老鼠藥",
    "吞了一顆球", "吃掉襪子", "喝到防凍劑", "舔到百合花粉", "啃了百合", "被車撞", "從五樓掉下去", "從陽台摔下去",
    "被狗咬傷", "傷口一直流血", "眼睛突出來", "眼睛突然看不見", "走路歪歪倒倒", "後腳突然癱瘓", "後腿無力站不起來",
    "肚子很脹一直乾嘔", "不吃不喝兩天了", "三天沒吃東西", "兩天沒吃飯", "難產，生了兩小時生不出來", "體溫41度",
    "發燒到 41 度", "叫不醒", "昏昏沉沉叫牠沒反應", "臉腫起來，打完疫苗後", "被蜜蜂叮臉很腫",
    "牠剛剛突然全身僵硬一直抖口吐白沫", "半夜抽筋了兩次", "昨晚開始一直抽搐", "牠抽搐了大概一分鐘",
    "之前有抽搐過，今天又抽搐了", "以前抽搐過，吃藥後好了，昨天又發作抽搐", "沒看過牠抽搐這麼嚴重", "呼吸非常急促",
    "張嘴呼吸", "舌頭發紫而且喘不過氣", "睡覺的時候一直在喘", "牙齦白白的", "牙肉沒有血色", "後腳突然沒力站不起來",
    "後腿癱瘓了", "走路東倒西歪", "走路一直歪一邊，站不穩", "今天吐了六次", "昨天晚上到現在吐了好幾次",
    "已經連續三天都在吐", "貓一整天都沒尿尿", "一直跑廁所但都沒有尿", "小便有血", "大便有血絲", "大便黑黑的像柏油",
    "吃了兩顆葡萄", "剛剛偷吃巧克力，怕牠中毒", "舔到防凍劑", "吃了老鼠藥", "誤食普拿疼", "把橡皮筋吞下去了",
    "被別的狗咬傷了", "被鄰居的狗咬了", "被蜜蜂叮到，臉腫起來", "臉突然腫起來", "流鼻血停不下來", "傷口流血不止",
    "觸電了", "咬到電線", "眼球突出來", "突然看不見會撞到東西", "從四樓掉下去", "被機車撞到", "發燒到40.5度",
    "兩天沒吃東西了", "從昨天就不吃東西", "小狗生不出來已經兩小時", "叫牠都沒反應", "突然昏倒", "暈倒了一下又站起來",
    "肚子鼓鼓的一直乾嘔", "休息也喘得很厲害", "散步完休息半小時還是一直喘", "玩到一半突然倒下", "牠會怕，因為牠抽搐了",
    "沒有精神也一直吐", "不知道是不是中毒，一直流口水發抖", "全身起疹子臉腫腫的", "皮膚變黃", "瞳孔一大一小",
    "嘴角流白沫還一直抖", "眼睛翻白倒在地上抽", "喘氣很急舌頭發黑", "鼻子張很大用力在呼吸", "牙床變成白色",
    "整天沒看到牠尿尿", "尿盆裡是紅色的", "屁股流血", "昨晚吐到現在沒停過", "站起來就倒", "眼睛周圍突然腫一大包",
    "生到一半卡住了", "高燒四十一度", "偷喝咖啡", "從樓梯滾下來後一直叫", "被汽車碾到腳", "早上發現牠側躺不停抽動",
    "牠呼吸時肚子起伏很大而且很急", "牙齦沒有顏色了", "血一直從嘴巴流出來", "尿了好幾次都只有一點點血水",
    "今天吐了又吐完全停不了", "牠誤食了清潔錠", "牠吃到一整包巧克力餅乾", "把毛線吞下去", "被電動車撞飛",
    "後腳突然沒辦法站", "整隻軟趴趴沒反應", "突然看不到路一直撞牆", "臉腫得像豬頭", "貓咪蹲砂盆很久卻沒有尿出來",
    "便便像柏油一樣黑", "已經兩天一口都沒吃", "中午曬太陽後倒地狂喘", "被毒蛇咬到", "身體冰冷沒力氣", "身體一直抽",
    "呼吸聲很大很費力", "牠喘到站不住", "三十個小時沒尿了", "尿尿滴血", "大便都是血", "吐出來的東西有血",
    "後半身不能動", "突然走不動，腳軟倒在地上", "羊水破了很久還沒生", "昏過去了", "牠突然癱在地上", "快不能呼吸了",
    "腸子從屁股跑出來", "被車子擦撞", "兩隻後腳拖著走", "吃了我的止痛藥",
]
NOT_URGENT = [
    "沒有抽搐", "沒有吐也沒有拉肚子", "沒有血尿，也沒有血便", "尿尿正常，沒有血", "大便沒有血", "從來沒有抽搐過",
    "沒看過牠抽搐", "不喘", "散步後會喘，休息就好", "玩球玩到一直喘", "不吃巧克力", "家裡有放巧克力，但牠沒有吃到",
    "吃了葡萄糖胺", "三年前吃過巧克力", "吃飯很快", "喜歡玩玩具", "吃了潔牙骨頭", "啃玩具", "尿的顏色正常",
    "毛是黑色的", "朋友的狗癲癇過世了，我很擔心", "想預防中暑", "怕牠中暑", "擔心牠會中毒", "沒抽搐、沒吐血",
    "早上會瞇眼曬太陽", "很愛喘", "沒有發現血便", "並無血尿", "尿尿有血嗎？沒有", "食慾好，吃完飯會舔嘴",
    "兩天沒吃罐頭了，改吃乾糧", "沒看過牠抽搐，怕牠中暑", "沒有嘔吐也沒有拉肚子", "怕牠夏天中暑所以有開冷氣",
    "擔心會中毒所以不給牠吃巧克力", "不會喘，走路正常", "散步回來會喘一下", "跑完步會喘，休息一下就好",
    "以前吐血過，現在已經好了", "去年抽搐過一次，現在很好", "鄰居的狗上個月中毒", "家裡另一隻貓有血尿",
    "想知道狗可以吃葡萄嗎", "請問狗可以吃洋蔥嗎", "牠很喜歡玩球", "喜歡咬襪子玩", "睡覺時腳會抽動", "站得很穩",
    "食慾很好，每天都吃光光", "每天吃兩次，偶爾吐毛球", "一個月吐一次毛球", "喝水正常，尿尿正常", "尿尿顏色偏黃",
    "牠很怕打雷，會發抖", "被剪指甲的時候會叫", "剛打完疫苗，精神不錯", "舌頭粉紅色", "牙齦是粉紅色的", "鼻頭黑色",
    "大便咖啡色成形", "去年從沙發掉下來過，現在走路正常", "貓砂盆清乾淨了", "會用力咬玩具", "晚上睡覺會打呼",
    "最近換了新的碗", "常吃雞肉和牛肉", "眼睛很亮", "狗狗剛滿三歲很活潑", "吃完飯會舔嘴巴", "很黏人，喜歡人抱",
    "睡覺會做夢腳抽搐一下", "平常吃雞蛋、南瓜、紅肉", "兩天洗一次澡", "頭歪一邊看我很可愛",
    "牠呼吸聲音很輕", "最近常常打哈欠", "吃飽就睡", "沒有吐血也沒有拉血", "吃到喜歡的罐頭很開心", "朋友家的貓腎衰竭",
    "尿尿很順暢", "牠不愛喝水，所以加水在罐頭裡", "聞到大蒜味道會走開", "白色的毛很多", "玩到累了就趴著休息",
    "開車出門會緊張流口水", "洗澡水太燙牠會跑走", "晚上不抱牠會一直叫", "大便偏硬但沒有血", "眼睛是藍色的",
    "學會坐下跟握手", "換了飼料以後不吐了", "被門夾到過一次，沒事", "五公斤，很結實", "牠怕被車撞所以都牽繩",
    "吃了獸醫開的止痛藥", "牠看到狗會很興奮一直喘", "擔心牠熱到所以開電風扇", "以前被車撞過，腳已經好了",
    "朋友說狗不能吃洋蔥", "晚上會踢腿像在跑步", "會吃草然後吐一點點黃水", "洗完澡會全身抖一抖", "沒有受傷沒有流血",
    "把巧克力都收起來了", "跑太快會喘，坐一下就恢復",
]
# 分不出來時寧可多提示：鐵劑也會讓大便變黑；問「抽搐要怎麼辦」的人多半正遇到
STILL_FLAGGED = ["大便顏色偏黑因為吃鐵劑", "請問抽搐要怎麼辦"]


def pet(notes="", species="dog", age=4, **report):
    who = {"species": species, "weight_kg": 5} | ({"age_years": age} if age is not None else {})
    return {"pet": who, "owner_report": {"notes": notes, **report}, "observations": {}, "intake": {}}


def package(species="dog", unsure=(), **values):
    ids = {"schema_version": "0.1", "pet_id": "p", "session_id": "s", "session_version": 1}
    answers = [{"question_id": q, "answer_state": "answered", "value": v} for q, v in {"species": species, **values}.items()]
    answers += [{"question_id": q, "answer_state": "unknown", "value": None} for q in unsure]
    return {**ids, "image_results": [], "questionnaire_responses": [
        {**ids, "questionnaire_id": "general", "questionnaire_version": intake_v1.VERSION, "answers": answers}]}


# ---------- 就醫判斷 ----------

@pytest.mark.parametrize("text", URGENT + STILL_FLAGGED)
def test_urgent_text(text):
    assert red_flags(pet(text))


@pytest.mark.parametrize("text", NOT_URGENT)
def test_ordinary_worried_or_denied_text(text):
    assert red_flags(pet(text)) == []


@pytest.mark.parametrize("field", ["concern", "notes", "patterns", "ration", "water_notes"])
def test_same_result_in_every_text_field_of_the_questionnaire(field):
    def flags(text):
        return red_flags(from_session_package(package(age="4y0m:exact", weight_kg=5, **{field: text})))
    assert [t for t in URGENT if not flags(t)] == []
    assert [t for t in NOT_URGENT if flags(t)] == []


def test_zero_vomiting_answer_is_not_vomiting():
    assert red_flags(from_session_package(package(stool=["liquid"], vomiting_days=0, age="4y0m:exact"))) == []


@pytest.mark.parametrize("code", EMERGENCY_CODES)
def test_every_emergency_choice_is_urgent(code):
    assert red_flags(from_session_package(package(emergency_signs=[code]))) == [EMERGENCY_CODES[code]]


def test_emergency_none_still_reads_the_text_and_unsure_gives_a_reminder():
    assert KNOWN_CODES["emergency_signs"] == {*EMERGENCY_CODES, "none"}
    assert red_flags(from_session_package(package(emergency_signs=["none"]))) == []
    assert red_flags(from_session_package(package(emergency_signs=["none"], concern="早上抽筋")))
    assert UNSURE_NOTES["emergency_signs"] in reminders(from_session_package(package(unsure=["emergency_signs"])))


# ---------- 過敏 ----------

@pytest.mark.parametrize("text,found", [
    ("對雞肉過敏", ["家禽"]), ("牠對雞肉、牛肉過敏", ["家禽", "牛"]), ("吃雞肉會癢", ["家禽"]), ("對南瓜過敏", ["南瓜"]),
    ("雞肉不會過敏，但對魚過敏", ["魚"]), ("豆豆對雞肉過敏", ["家禽"]), ("海鮮過敏", ["魚", "甲殼類"]),
    ("沒有過敏", []), ("對花粉過敏", []), ("對雞肉沒有過敏", []), ("常吃雞肉", []), ("不能吃硬的", []), ("有吃過敏藥", [])])
def test_allergy_in_text(text, found):
    assert allergies_in_text([text]) == found


@pytest.mark.parametrize("field", ["notes", "concern", "history_notes", "extras", "ration", "medication_notes"])
def test_allergy_counts_in_any_field(field):
    p = from_session_package(package(reactions="no", **{field: "對雞肉過敏"}))
    assert p["owner_report"]["allergies"] == ["家禽"]
    assert all("家禽" not in x["allergens"] for x in ProductFilter(load_products()).filter(p, [], limit=None))


def test_food_allergy_question():
    def allergies(**kw):
        return from_session_package(package(**kw))["owner_report"].get("allergies")
    assert allergies(food_allergies=["beef", "shellfish"], notes="對雞肉過敏") == ["家禽", "牛", "甲殼類"]
    assert allergies(food_allergies=["none"]) == [] and allergies(reactions="no") == []
    assert allergies(unsure=["food_allergies"], reactions="no") is None
    assert allergies(food_allergies=["other"], notes="對南瓜過敏") == ["南瓜"]
    other = package(food_allergies=["other"])
    assert any("沒有寫是哪一種" in n for n in data_notes(other, from_session_package(other)))


# ---------- 慢性病、懷孕 ----------

@pytest.mark.parametrize("text,found", [
    ("慢性腎臟病第三期，吃處方飼料", ["腎臟病", "處方飼料"]), ("目前懷孕六週", ["懷孕或哺乳"]), ("去年確診糖尿病", ["糖尿病"]),
    ("沒有控制糖尿病", ["糖尿病"]), ("沒有精神、腎臟病", ["腎臟病"]),
    ("沒有懷孕", []), ("沒有糖尿病、心臟病或腎臟病", []), ("預防腎臟病", []), ("腎臟指數正常", []), ("假懷孕", [])])
def test_conditions(text, found):
    assert conditions(pet(text)) == found
    for field in ("notes", "concern", "history_notes"):
        assert conditions(from_session_package(package(history="no", **{field: text}))) == found


def test_history_without_a_known_name_still_warns_but_neutering_does_not():
    assert conditions(from_session_package(package(history="yes", history_notes="膝蓋開過刀"))) == [GENERIC]
    assert conditions(from_session_package(package(history="yes", history_notes="去年絕育手術"))) == []
    assert conditions(from_session_package(package(history="no"))) == []


def test_products_carry_the_caution_and_pregnancy_skips_weight_control():
    p = pet("目前懷孕六週", current_food="乾糧")
    kept = ProductFilter(load_products()).filter(p, [], limit=None)
    assert kept and all("體重控制" not in x["needs"] and "絕育" not in x["name"] for x in kept)
    out = finalize({"products": general_picks(kept, p, []), "warnings": []}, kept, p)
    assert out["products"] and all(x["caution"].startswith("你提到懷孕或哺乳") for x in out["products"])


@pytest.mark.parametrize("extra", [{"notes": "慢性腎臟病"}, {"notes": "懷孕中"}, {"appetite": "減少"},
                                   {"notes": "過去一個月的體重趨勢：減少"}])
def test_cannot_say_keep_the_current_diet(extra):
    keep = {"keep_current_diet": True, "diet_advice": [], "warnings": []}
    assert keeps_current_diet(keep, pet(current_food="乾糧"))
    assert not keeps_current_diet(keep, pet(**{"current_food": "乾糧", **extra}))
    assert not keeps_current_diet({**keep, "warnings": ["常抓癢"]}, pet(current_food="乾糧"))


# ---------- 年齡不確定 ----------

@pytest.mark.parametrize("species", ["dog", "cat"])
def test_unknown_age_gets_adult_food(species):
    p = pet(species=species, age=None)
    kept = ProductFilter(load_products()).filter(p, [], limit=None)
    assert kept and all("adult" in x["life_stage"] and "離乳" not in x["name"] for x in kept)
    out = finalize({"products": [{"product_id": kept[0]["product_id"], "reason": "r", "caution": ""}], "warnings": []}, kept, p)
    assert NO_AGE_CAUTION in out["products"][0]["caution"]
