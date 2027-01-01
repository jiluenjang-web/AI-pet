"""就醫警示驗收：照「飼主實際填的問卷」走完整條流程，看最後停在哪一級。

- URGENT：立刻就醫，只提示就醫，沒有飲食建議和商品，也不會呼叫 LLM
- SOON：近期看診，照常給建議，報告最後提醒安排看診
- NORMAL：照常給建議，沒有看診提醒

預期結果來自獸醫系的《寵物就醫警示規則》和 Alan 定案的清單，對照見 doc/intake-mapping.md，不是照程式現況寫的。
程式目前做不到的放在 KNOWN_MISSED（該提示卻沒有）和 KNOWN_FALSE_ALARMS（不該攔卻攔了），標成預期失敗；
規則修好之後那一筆會變成「沒有如預期失敗」而報錯，這時把它搬到上面正常的清單即可。

規則本身的細節（例如改門檻、理由的文字）在 test_red_flags.py。
"""
import pytest

from petrag.handoff.report_text import report_text
from petrag.pipeline import Pipeline
from petrag.product_filter import load_products
from petrag.prompts import PromptBuilder
from petrag.sources import from_session_package, intake_v1
from petrag.sources import session_package as sp
from stub_retriever import StubRetriever
from test_pipeline import PATTERNS, SAMPLE_PRODUCTS, smart_llm
from test_session_package import answer, eye_images, intake, tongue_images

URGENT, SOON, NORMAL = "立刻就醫", "近期看診", "照常分析"
HEALTHY = {"age": "3y0m:exact", "weight_kg": 4, "appetite": "same", "energy": "same", "stool": ["formed"],
           "urination": ["none"], "vomiting_days": 0}


def level(species="cat", followup=(), images=None, **answers):
    """把一份問卷送進完整流程，並確認結果和報告文字真的符合那一級。"""
    package = intake(species, followup, eye_images() if images is None else images, **{**HEALTHY, **answers})
    llm = smart_llm()
    result = Pipeline(llm, StubRetriever(), load_products(SAMPLE_PRODUCTS),
                      builder=PromptBuilder(patterns=PATTERNS)).run(from_session_package(package))
    text = report_text({"result": result, "data_notes": []})
    if result["status"] == "referral":
        assert result["warnings"] and not result["diet_advice"] and not result["products"] and not llm.calls
        assert "【建議盡快就醫】" in text and "【飲食建議】" not in text and "【推薦商品】" not in text
        return URGENT
    assert result["status"] == "ok" and result["diet_advice"]
    assert "【飲食建議】" in text and "【建議盡快就醫】" not in text
    assert ("【建議近期安排看診】" in text) == bool(result["vet_visit"])
    return SOON if result["vet_visit"] else NORMAL


# ---------- 選項題：50 題問卷的每一個選項 ----------

# 沒列在這裡的選項，單獨選都應該照常分析
OPTION_LEVELS = {
    ("stool", "blood"): URGENT, ("stool", "black"): URGENT,
    ("urination", "effort"): URGENT, ("urination", "drops"): URGENT, ("urination", "pink"): URGENT,
    ("appetite", "refuse"): URGENT,                       # 完全不吃，又沒填多久：從嚴
    ("vomiting", "few"): URGENT, ("vomiting", "many"): URGENT,      # 舊問卷的嘔吐區間
    ("stool", "soft"): SOON, ("stool", "liquid"): SOON,
    ("skin_coat", "itchy"): SOON, ("skin_coat", "red"): SOON, ("skin_coat", "flaky"): SOON,
    ("skin_coat", "shedding"): SOON,
    ("ear_airway", "ear_discharge"): SOON, ("ear_airway", "ear_dry"): SOON, ("ear_airway", "bad_breath"): SOON,
    ("ear_airway", "sneeze"): SOON, ("behavior", "limp"): SOON,
}
OPTIONS = {qid: list(labels) for qid, (_, _, labels) in intake_v1.FIELDS.items() if labels}
MULTIPLE = {"stool", "urination", "behavior", "skin_coat", "ear_airway", "medications", "diet", "environment_changes"}


def chosen(question, code):
    answers = {question: [code] if question in MULTIPLE else code}
    if question == "vomiting":                            # 舊題目：新題目有答案時不看它
        answers["vomiting_days"] = None
    return answers


def test_option_table_has_no_typos():
    assert all(code in OPTIONS[question] for question, code in OPTION_LEVELS)


@pytest.mark.parametrize("question,code", [(q, c) for q, codes in OPTIONS.items() for c in codes])
def test_every_option_alone(question, code):
    assert level(**chosen(question, code)) == OPTION_LEVELS.get((question, code), NORMAL)


# 同一題只留一個會提示的選項，其餘題目全部選沒事或近期看診的選項
NOT_URGENT = {q: [c for c in codes if OPTION_LEVELS.get((q, c)) != URGENT and c != "none"]
              for q, codes in OPTIONS.items() if q in MULTIPLE}


def test_many_mild_options_together_are_still_not_urgent():
    assert level(**NOT_URGENT | {"stool": ["soft", "mucus", "hard"]}) == SOON


@pytest.mark.parametrize("question,code", [k for k, v in OPTION_LEVELS.items() if v == URGENT])
def test_urgent_option_wins_over_mild_ones(question, code):
    mild = {"skin_coat": ["itchy"], "ear_airway": ["bad_breath"], "behavior": ["limp"]}
    assert level(**mild | chosen(question, code)) == URGENT


def test_healthy_answers_are_normal():
    assert level("cat") == level("dog") == NORMAL


# ---------- 數字題：剛好到標準與差一點 ----------

AGES = [      # 物種, 年齡, 體重, 拒食幾小時要就醫。貓滿 1 歲成年、滿 7 歲老年；狗依體型
    ("cat", "0y3m:exact", 2, 8), ("cat", "0y11m:exact", 4, 8), ("cat", "1y0m:exact", 4, 24),
    ("cat", "6y11m:exact", 4, 24), ("cat", "7y0m:exact", 4, 12),
    ("dog", "0y9m:exact", 5, 8), ("dog", "0y10m:exact", 5, 24), ("dog", "7y11m:exact", 5, 24), ("dog", "8y0m:exact", 5, 12),
    ("dog", "0y11m:exact", 15, 8), ("dog", "1y0m:exact", 15, 24), ("dog", "6y11m:exact", 15, 24),
    ("dog", "7y0m:exact", 15, 12),
    ("dog", "1y2m:exact", 30, 8), ("dog", "1y3m:exact", 30, 24), ("dog", "4y11m:exact", 30, 24),
    ("dog", "5y0m:exact", 30, 12),
]


@pytest.mark.parametrize("species,age,weight,hours", AGES)
def test_fasting_hours_by_age(species, age, weight, hours):
    pet = {"species": species, "age": age, "weight_kg": weight}
    assert level(**pet, appetite="refuse", hours_since_meal=hours) == URGENT
    assert level(**pet, appetite="refuse", hours_since_meal=hours - 1) == NORMAL
    assert level(**pet, appetite="less", hours_since_meal=hours) == NORMAL      # 有在吃：隔再久也不算拒食


@pytest.mark.parametrize("age", ["0y6m:exact", "3y0m:exact", "12y0m:exact"])
@pytest.mark.parametrize("days,times,expected", [
    (0, None, NORMAL), (1, None, NORMAL), (1, 0, NORMAL), (1, 1, NORMAL),
    (1, 2, URGENT), (1, 3, URGENT), (2, None, URGENT), (2, 0, URGENT), (3, 1, URGENT), (7, None, URGENT)])
def test_vomiting_days_and_times(age, days, times, expected):
    assert level(age=age, vomiting_days=days, vomiting_24h=times) == expected


@pytest.mark.xfail(reason="文件第 4 題寫幼年嘔吐若伴隨精神沉鬱要立即就醫；定案清單沒有收，待確認", strict=True,
                   raises=AssertionError)
def test_young_vomiting_once_and_lethargic():
    assert level(age="0y6m:exact", vomiting_days=1, vomiting_24h=1, energy="less") == URGENT


@pytest.mark.parametrize("answers,expected", [
    ({}, SOON), ({"age": "0y11m:exact"}, URGENT), ({"age": "1y0m:exact"}, SOON), ({"energy": "less"}, URGENT),
    ({"vomiting_days": 1}, URGENT), ({"energy": "more"}, SOON), ({"appetite": "less"}, SOON)])
def test_watery_stool(answers, expected):
    assert level(stool=["liquid"], **answers) == expected


# ---------- 照片與照片追問 ----------

@pytest.mark.parametrize("side", ["左眼", "右眼"])
@pytest.mark.parametrize("sign,expected", [
    ("squinting", URGENT), ("cloudiness", URGENT), ("injury_or_bleeding", URGENT),
    ("discharge", SOON), ("redness", SOON), ("eyelid_swelling", SOON),
    ("tearing", NORMAL), ("third_eyelid_protrusion", NORMAL)])
def test_every_eye_photo_sign(side, sign, expected):
    images = eye_images()
    left, right = images[0]["images"]
    right.update(status="ok", observations=dict(left["observations"]))
    target = left if side == "左眼" else right
    for value, want in (("observed", expected), ("not_observed", NORMAL), ("unknown", NORMAL)):
        target["observations"][sign] = value
        assert level(images=images) == want


@pytest.mark.parametrize("sign", [s for s in sp.TONGUE_FEATURES if s not in sp.TONGUE_COLORS])
def test_other_tongue_photo_signs_are_left_to_the_ai(sign):
    assert level(images=tongue_images(**{sign: "observed"})) == NORMAL


@pytest.mark.parametrize("change,signs,purple,pale", [
    ("usual", ["breathing"], URGENT, URGENT), ("pink", ["breathing"], URGENT, URGENT),
    *[row for changed in ("changed_within_14_days", "changed_over_14_days") for row in [      # 兩種時間的分級相同
        (changed, ["breathing"], URGENT, URGENT), (changed, ["weak"], URGENT, URGENT), (changed, ["none"], URGENT, SOON)]],
    ("sudden", ["breathing"], URGENT, URGENT), ("sudden", ["weak"], URGENT, URGENT),
    ("sudden", ["none"], URGENT, SOON), ("usual", ["weak"], URGENT, SOON),
    ("unknown", ["none"], URGENT, SOON), ("unknown", ["breathing"], URGENT, URGENT),
    ("usual", ["none"], NORMAL, NORMAL), ("pink", ["none"], NORMAL, NORMAL)])
def test_tongue_color_followups(change, signs, purple, pale):
    followup = [answer("tongue_color_change", change), answer("tongue_color_signs", signs)]
    assert level(images=tongue_images(blue_purple_tongue="observed"), followup=followup) == purple
    assert level(images=tongue_images(pale_tongue="observed"), followup=followup) == pale
    assert level(images=tongue_images(blue_purple_tongue="unknown"), followup=followup[:0]) == NORMAL


@pytest.mark.parametrize("code,expected", [
    ("watery", SOON), ("mucus", SOON), ("yellow_green", SOON), ("bloody", SOON)])
def test_eye_discharge_followup(code, expected):
    assert level(images=eye_images(discharge="observed"), followup=[answer("eye_discharge_type", code)]) == expected


# ---------- 飼主自己寫的文字 ----------

URGENT_TEXT = {
    "文件 C：飼主文字出現這些字": """
        血便 / 便血 / 黑便 / 柏油便 / 吐血 / 嘔血 / 呼吸困難 / 張口呼吸 / 喘不過氣 / 呼吸急促
        抽搐 / 痙攣 / 癲癇發作 / 昏迷 / 昏倒 / 叫不醒 / 癱軟 / 無法排尿 / 尿不出來 / 排不出尿 / 完全沒尿
        拒食超過一天 / 整天沒吃 / 一天沒吃 / 兩天沒吃 / 24 小時沒吃 / 誤食 / 吃到巧克力 / 吃到葡萄 / 吃到百合 / 中毒
        持續嘔吐 / 一直吐 / 嘔吐不止""",
    "文件第 3 題：胃扭轉": """
        乾嘔但吐不出東西 / 一直乾嘔 / 肚子突然鼓起來 / 肚子脹大，摸起來很硬 / 肚子鼓鼓硬硬的""",
    "文件第 3 題：中暑": """
        瘋狂喘氣 / 流濃稠口水 / 中暑 / 體溫超過 40 度 / 體溫 41 度 / 天氣熱運動完走路不穩 / 悶在車內之後一直喘""",
    "文件第 2 題：舌頭突然發紫": "舌頭突然發紫 / 舌頭突然變成藍紫色 / 舌頭發紺",
    "文件第 5 題：不是輕度跛行": """
        腳不敢碰地 / 後腳不敢著地 / 後腳在地上拖行 / 走路會痛到叫""",
    "定案：吃到有毒食物與吞下異物分開": """
        吃了一塊巧克力 / 偷吃葡萄乾 / 吃到洋蔥 / 舔到清潔劑 / 吃到老鼠藥 / 吞了襪子 / 吞下骨頭 / 把玩具吞下去 / 吞到針""",
    "定案：碰撞與化學品": "被車撞 / 從陽台摔下來 / 漂白水噴到眼睛 / 清潔劑沾到皮膚",
    "定案：眼睛文字比照照片": "一直瞇著眼睛 / 左眼睜不開 / 眼睛混濁 / 眼睛流血",
    "定案：和問卷選項同一件事": "大便有血 / 大便是黑色的 / 血尿 / 尿液是粉紅色",
}
SOON_TEXT = {
    "文件第 5 題：近期看診清單": """
        皮膚紅腫 / 皮膚很癢 / 有皮屑 / 長丘疹 / 局部脫毛 / 耳朵有深色耳垢 / 耳朵有點臭 / 一直抓耳朵 / 常甩頭
        口臭 / 牙結石 / 口炎 / 眼睛有分泌物 / 眼屎變多 / 偶爾打噴嚏 / 流鼻水 / 偶爾軟便 / 輕微跛行 / 走路一拐一拐""",
    "定案：水樣便與眼睛": "水樣便 / 眼睛紅腫 / 眼睛分泌物帶血",
}
NORMAL_TEXT = {
    "平常的描述": """
        食慾精神都很好，想幫牠調養身體 / 大便成形，尿量正常 / 最近比較怕冷，喜歡曬太陽 / 換了新飼料，吃得比較慢
        喜歡咬玩具 / 每天吃潔牙骨 / 用漂白水拖地 / 從沙發跳下來 / 鼻子是粉紅色 / 體溫 38.5 度 / 昨天吐了一次，現在正常""",
    "文件：單次或偶爾，觀察即可": "偶爾吐毛球 / 吐了一次毛球 / 有時漏尿 / 食慾比較差",
    "定案：沒有發生": """
        沒有血便 / 沒有抽搐，也沒有呼吸困難 / 沒有吐血、血便或抽搐 / 沒有乾嘔 / 沒有吃到巧克力 / 舌頭沒有發紫
        差點被車撞 / 不讓牠吃巧克力 / 眼睛沒有混濁 / 沒有口臭 / 沒有脫毛、皮屑或打噴嚏""",
    "定案：很久以前的事": "兩年前誤食巧克力 / 小時候被車撞過 / 小時候抽搐過",
    "定案：平常就會有": """
        肚子有點脹 / 吃飽後肚子脹脹的 / 偶爾乾嘔 / 玩到狂喘 / 運動後一直喘 / 玩完一直喘 / 天氣熱會喘 / 摸頭時會瞇眼
        曬太陽時瞇著眼""",
    "定案：不是拒食": "整天沒吃零食，正餐都有吃完 / 兩天沒吃藥 / 早上沒吃，晚上有吃 / 一天吃兩餐",
    "定案：只給療養分析用": "最近會乾咳 / 毛比較油 / 有痰的咳嗽",
}

# 以下是程式現況和文件不符的地方（2027-01-01，feature/tcm-report-page 9096063）
KNOWN_MISSED = {
    (URGENT, "文件寫「24 小時內吐 2～3 次」「連續兩天」，飼主用文字寫就抓不到"):
        "今天吐了五次 / 連續吐兩天 / 這三天都有吐 / 每天都吐",
    (URGENT, "和「一直吐」同一件事"): "一直在吐 / 一直嘔吐",
    (URGENT, "呼吸困難的其他說法"): "呼吸很喘 / 呼吸很費力 / 喘得很厲害 / 休息時也在喘",
    (URGENT, "抽搐、昏倒的其他說法"): "全身抽蓄 / 突然倒下，沒有意識",
    (URGENT, "糞便或尿液帶血的其他說法"): "大便有鮮血 / 便便紅紅的 / 拉肚子還有血 / 尿有點血 / 尿裡有一點血",
    (URGENT, "文件 A 的排尿選項，飼主用文字寫就抓不到"): "每次只尿幾滴 / 尿尿很用力 / 一整天沒尿尿",
    (URGENT, "吃到有毒東西的其他說法"): "啃了百合 / 吃了我的感冒藥 / 吃了一顆止痛藥 / 舔了防凍劑",
    (URGENT, "拒食、中暑、拖行、高處摔下的其他說法"):
        "從前天開始就不吃 / 發燒到 41 度 / 後腳拖在地上 / 從三樓掉下來",
    (URGENT, "水樣便加嘔吐或沒精神，加重狀況寫在文字裡就不算"): "水樣便又吐 / 水樣便而且精神很差",
    (SOON, "軟便的其他說法"): "大便軟軟的 / 便便偏軟",
    (SOON, "文件第 5 題原文就是「眼周有輕微分泌物」"): "眼周有輕微分泌物 / 眼睛有一點分泌物",
}
KNOWN_FALSE_ALARMS = {
    "運動或緊張後喘，和「運動後一直喘」同一件事":
        "散步完一直喘 / 玩球一直喘 / 爬樓梯後一直喘 / 跑步後會一直喘 / 玩完喘個不停 / 運動後喘不停 / 緊張的時候會一直喘",
    "明明寫了沒有": """
        牠沒有特別抽搐 / 沒看過牠抽搐 / 最近都沒在抽搐 / 沒有發生過中暑 / 不吐血也不便血 / 不再一直吐了""",
    "已經結束的事": "以前會一直吐，換飼料後好了 / 以前中暑過，現在很好 / 之前有血尿，吃藥後好了 / 上次血便是半年前",
    "只是擔心或詢問，沒有發生": "怕牠中暑所以開冷氣 / 想知道吃葡萄會不會中毒",
    "說的是別的動物": "鄰居的狗被車撞，牠很害怕 / 家裡另一隻貓有血尿，這隻沒有",
    "正常的習慣或天生的樣子":
        "膽小不敢踩地墊 / 睡覺時腳會抽搐 / 鬆獅犬舌頭天生變紫藍 / 吃了塑膠碗裡的飼料 / 一天沒有吃超過兩餐",
}


def rows(groups, *marks):
    return [pytest.param(text.strip(), marks=marks, id=text.strip())
            for block in groups for line in block.strip().splitlines() for text in line.split(" / ")]


def known(reason):
    return pytest.mark.xfail(reason=reason, strict=True, raises=AssertionError)


@pytest.mark.parametrize("text", rows(URGENT_TEXT.values()))
def test_text_that_must_stop(text):
    assert level(concern=text) == URGENT


@pytest.mark.parametrize("text", rows(SOON_TEXT.values()))
def test_text_that_only_needs_a_visit(text):
    assert level(concern=text) == SOON


@pytest.mark.parametrize("text", rows(NORMAL_TEXT.values()))
def test_text_that_must_not_stop(text):
    assert level(concern=text) == NORMAL


@pytest.mark.parametrize("expected,text", [
    pytest.param(want, *row.values, marks=row.marks, id=row.id)
    for (want, why), block in KNOWN_MISSED.items() for row in rows([block], known(why))])
def test_known_missed(expected, text):
    assert level(concern=text) == expected


@pytest.mark.parametrize("text", [
    row for why, block in KNOWN_FALSE_ALARMS.items() for row in rows([block], known(why))])
def test_known_false_alarms(text):
    assert level(concern=text) == NORMAL


@pytest.mark.parametrize("text", ["一直跑砂盆但尿很少", "常蹲貓砂盆，沒什麼尿"])
def test_litter_box_text_is_for_cats_only(text):
    assert level("cat", concern=text) == URGENT
    assert level("dog", concern=text) == NORMAL


def test_litter_box_visits_without_little_urine_are_normal():
    assert level(concern="一直跑砂盆，尿量正常") == NORMAL


TEXT_QUESTIONS = [qid for qid, (_, _, labels) in intake_v1.FIELDS.items()
                  if labels is intake_v1.TEXT and qid not in intake_v1.UNITS]


@pytest.mark.parametrize("question", TEXT_QUESTIONS)
def test_every_text_box_is_checked_except_past_history(question):
    past = intake_v1.FIELDS[question][0] == "history"
    parents = {"history": "yes", "reactions": "yes", "vaccination": "yes", "medications": ["oral"]}
    assert level(**parents, **{question: "昨天開始抽搐"}) == (NORMAL if past else URGENT)


def test_name_and_breed_are_not_checked():
    assert level(pet_name="巧克力", breed="吃了巧克力") == NORMAL
