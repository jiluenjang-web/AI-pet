"""夥伴 52 題問卷（general-intake-v1）→ PetProfile 的中文對照。

題目與選項代碼對應 integration/intake/questions.mjs。
tests/test_session_package.py 會直接讀那個檔案比對，對方改題目時測試會失敗。
"""
from __future__ import annotations

import re

VERSION = "general-intake-v1"

_CHANGE = {"same": "和平常一樣", "more": "增加", "less": "減少", "variable": "忽多忽少"}
_YES_NO = {"yes": "有", "no": "沒有"}
TEXT = None      # 自由填寫的題目，沒有選項代碼
NUMBER = None    # 填數字的題目，單位在 UNITS

# 填數字的題目 → 單位
UNITS = {"vomiting_days": "天", "vomiting_24h": "次", "hours_since_meal": "小時前"}
# 夥伴已經拿掉、但舊紀錄裡還有的題目 → 取代它的題目（沒有就是 None）。兩個都有答案時只看新的
RETIRED: dict[str, str | None] = {"vomiting": "vomiting_days", "emergency_signs": None}

# question_id → (owner_report 的欄位, 標題, {選項代碼: 中文}、TEXT 或 NUMBER)
# 同一欄位的題目依這裡的順序排列；標題是空字串的是該欄位的主要答案。
FIELDS: dict[str, tuple[str, str, dict[str, str] | None]] = {
    "appetite": ("appetite", "", _CHANGE | {"refuse": "給牠食物也完全不吃"}),
    "hours_since_meal": ("appetite", "上次看到牠吃東西", NUMBER),
    "food_intake": ("appetite", "實際吃下的食量", _CHANGE),
    "stool": ("stool", "", {"formed": "成形", "hard": "乾硬", "soft": "偏軟", "liquid": "水樣", "mucus": "有黏液",
                            "blood": "可見血色", "black": "黑色", "none": "未看到糞便"}),
    "stool_frequency": ("stool", "每天排便次數", _CHANGE),
    "water_intake": ("water_intake", "", _CHANGE),
    "water_source": ("water_intake", "觀察方式", {"measured": "單獨量過", "estimated": "單獨飲水，目測估計",
                                             "shared": "多隻共用或有其他水源", "unseen": "未觀察"}),
    "water_notes": ("water_intake", "飲水紀錄", TEXT),
    "activity": ("activity", "", _CHANGE),
    "activity_baseline": ("activity", "平常每天主動活動", {"short": "少於 15 分鐘", "medium": "15～29 分鐘",
                                                   "long": "30～59 分鐘", "extended": "至少 60 分鐘"}),
    "energy": ("activity", "精神與互動意願", _CHANGE),
    "diet": ("current_food", "", {"dry": "乾糧", "wet": "罐頭或濕糧", "cooked": "熟鮮食", "raw": "生食",
                                  "milk": "母乳或代乳", "other": "其他"}),
    "ration": ("current_food", "主食內容與份量", TEXT),
    "extras": ("current_food", "零食與其他食物", TEXT),
    "feeding": ("current_food", "餵食方式", {"meals": "定時分餐", "free": "自由取食", "mixed": "兩者都有",
                                         "other": "其他"}),
    # 過去的事放 history，不讓舊病史觸發就醫紅旗的關鍵字
    "history": ("history", "確診疾病、重大外傷或手術", _YES_NO),
    "history_notes": ("history", "病史說明", TEXT),
    "medications": ("history", "目前或過去 30 天用過", {"oral": "口服藥", "topical": "外用藥或滴劑", "injection": "注射藥",
                                               "herbs": "中藥或草本", "supplement": "營養補充品",
                                               "preventive": "驅蟲或預防用藥", "other": "其他", "none": "沒有使用"}),
    "medication_notes": ("history", "用藥說明", TEXT),
    "reactions": ("history", "對藥物、食物或疫苗的疑似不良反應", _YES_NO),
    "reaction_notes": ("history", "不良反應說明", TEXT),
    "vaccination": ("history", "接種過疫苗", _YES_NO),
    "vaccine_date": ("history", "最近一次接種日期", TEXT),
    # 2027-01-02 以前的答案把日期和名稱寫在同一欄，原文照樣帶入
    "vaccine_notes": ("history", "疫苗名稱", TEXT),
    # 其餘放 notes
    "concern": ("notes", "這次最想記錄", TEXT),
    "purpose": ("notes", "拍照原因", {"routine": "日常紀錄", "change": "注意到變化", "review": "持續追蹤",
                                  "other": "其他"}),
    "sex": ("notes", "性別", {"male": "公", "female": "母"}),
    "weight_trend": ("notes", "過去一個月的體重趨勢", {"stable": "大致穩定", "up": "增加", "down": "減少",
                                             "variable": "有增有減", "unmeasured": "沒有量過"}),
    "weight_recency": ("notes", "體重量測時間", {"recent": "30 天內", "months": "31～90 天", "older": "超過 90 天",
                                           "estimate": "僅估計，未實測"}),
    "urine_volume": ("notes", "每日總尿量", _CHANGE),
    "urine_frequency": ("notes", "每天排尿次數", _CHANGE),
    "urination": ("notes", "排尿情況", {"effort": "反覆擺姿勢或用力", "drops": "每次只有幾滴", "leak": "漏尿",
                                    "outside": "在平常地點以外排尿", "pink": "尿液呈粉紅或紅色",
                                    "none": "以上皆未見"}),
    "vomiting": ("notes", "過去 7 天嘔吐", {"zero": "沒有", "one": "1 天", "few": "2～3 天", "many": "4～7 天"}),
    "vomiting_days": ("notes", "過去 7 天嘔吐", NUMBER),
    "vomiting_24h": ("notes", "最近 24 小時嘔吐", NUMBER),
    "sleep": ("notes", "睡眠總時間", _CHANGE),
    "behavior": ("notes", "行為變化", {"night": "夜間醒來或叫喚", "hide": "較常躲藏", "restless": "較難安定",
                                   "groom": "理毛習慣改變", "stiff": "起身較慢或僵硬", "jump": "較少跳上跳下",
                                   "tire": "容易停下休息", "irritable": "易怒或有攻擊性", "fearful": "變得膽小、怕聲音",
                                   "limp": "走路一跛一跛", "none": "沒有以上變化"}),
    "skin_coat": ("notes", "皮膚與毛髮", {"itchy": "很癢", "red": "發紅或流膿", "greasy": "毛油膩或有異味",
                                     "flaky": "毛乾、有細屑", "shedding": "掉毛變多", "none": "都沒有"}),
    "ear_airway": ("notes", "耳朵、口鼻與呼吸", {
        "ear_discharge": "耳朵分泌物多或有臭味", "ear_dry": "耳朵乾、發紅或脫屑", "bad_breath": "口臭",
        "sneeze": "流鼻涕或常打噴嚏", "dry_cough": "乾咳", "wet_cough": "有痰的濕咳", "none": "都沒有"}),
    "patterns": ("notes", "變化出現的時機", TEXT),
    "temperature_preference": ("notes", "常休息的地方", {"cool": "陰涼處或涼地板", "warm": "陽光下或溫暖處",
                                                   "neutral": "無明顯偏好", "season": "依季節而變",
                                                   "unseen": "沒有機會觀察"}),
    "living_environment": ("notes", "生活環境", {"indoor": "室內", "outdoor": "戶外", "both": "室內與戶外都有"}),
    "environment_changes": ("notes", "近一個月的生活變動", {"home": "搬家或寄宿", "family": "家庭成員或寵物改變",
                                                   "schedule": "作息改變", "travel": "旅行", "diet": "換食",
                                                   "other": "其他", "none": "沒有變動"}),
    "strangers": ("notes", "遇到陌生人", {"approach": "主動接近", "watch": "先觀察再靠近", "ignore": "少有反應",
                                     "hide": "躲避", "warn": "吠叫或發出警告", "varies": "依情境而異"}),
    "observer": ("notes", "過去 7 天親自照顧", {"all": "每天", "some": "4～6 天", "few": "1～3 天",
                                         "none": "沒有，依他人轉述"}),
    "notes": ("notes", "其他補充", TEXT),
}
# 直接放進 pet 的題目
PET = {"species", "age", "weight_kg", "breed", "neutered"}
# 不帶進推理：名字和建議無關
IGNORED = {"pet_name", "emergency_signs", "food_allergies"}   # 後兩題不寫進描述，由 red_flags（只有舊紀錄有）和過敏原篩選直接讀代碼

# food_allergies 的選項 → 過敏原分類（ALLERGEN_GROUPS）；other 要看飼主寫了什麼，none 是沒有
FOOD_ALLERGIES = {"poultry": "家禽", "beef": "牛", "pork": "豬", "lamb": "羊", "fish": "魚", "shellfish": "甲殼類", "egg": "蛋",
                  "dairy": "乳製品", "wheat": "小麥", "corn": "玉米", "rice": "米", "soy": "大豆", "other": None, "none": None}

_AGE = re.compile(r"(\d{1,2})y(\d{1,2})m:(exact|estimated)")


def parse_age(value: object) -> tuple[float, bool] | None:
    """「3y5m:estimated」→ (3.42, True)；第二個值代表是不是估計的。格式不對回 None。"""
    m = _AGE.fullmatch(value) if isinstance(value, str) else None
    if m is None or int(m[2]) > 11:
        return None
    return round(int(m[1]) + int(m[2]) / 12, 2), m[3] == "estimated"
