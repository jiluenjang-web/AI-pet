"""飼主寫的文字裡提到哪些狀況：LLM 只挑代碼，等級和理由由這張表決定。

規劃查詢的那次 LLM 呼叫（plan.md）順便讀飼主的文字，從 SIGNS 挑出符合的代碼，不多呼叫一次。
- URGENT：立刻就醫。理由沿用 red_flags.py 的文字，才找得到「可能的問題」和出處。
- SOON：近期看診，寫進報告。
- HELPER：單獨出現不提醒，只用來判斷水樣便是不是變嚴重。

問卷選項、數字和照片不經過 LLM，仍由 red_flags.py 的規則判斷。LLM 沒有讀到時，改用那裡的關鍵字規則。
"""
from __future__ import annotations

from typing import Any, Iterable, NamedTuple

from petrag import red_flags as rf
from petrag.profile import PetProfile

URGENT, SOON, HELPER = "urgent", "soon", "helper"
REFUSING_SIGN = "refusing_food"


class Sign(NamedTuple):
    level: str
    reason: str
    meaning: str       # 給 LLM 看的說明


SIGNS: dict[str, Sign] = {
    "stool_blood": Sign(URGENT, rf.STOOL_BLOOD, "糞便帶血、呈黑色或像柏油"),
    "urine_blood": Sign(URGENT, rf.BLOODY_URINE, "尿液帶血或呈粉紅、紅色"),
    "vomit_blood": Sign(URGENT, rf.VOMIT_BLOOD, "吐血，或嘔吐物帶血"),
    "bleeding": Sign(URGENT, rf.BLEEDING, "咳血、流鼻血不停，或傷口流血停不下來"),
    "breathing": Sign(URGENT, rf.BREATHING, "休息時呼吸困難、急促、費力，或張口呼吸"),
    "seizure": Sign(URGENT, rf.SEIZURE, "抽搐、痙攣、癲癇發作"),
    "collapse": Sign(URGENT, rf.COLLAPSE, "昏倒、叫不醒、全身癱軟"),
    "cannot_stand": Sign(URGENT, rf.CANT_STAND, "站不起來、走不動或後腳癱瘓"),
    "unsteady": Sign(URGENT, rf.UNSTEADY, "走路歪斜、站不穩、失去平衡"),
    "cannot_urinate": Sign(URGENT, rf.NO_URINE, "想尿卻尿不出來，或大約一天沒有尿"),
    "straining": Sign(URGENT, rf.STRAINING, "尿尿很用力、每次只有幾滴；貓反覆進出砂盆但尿量很少"),
    "vomiting_repeated": Sign(URGENT, rf.VOMITING, "不停地吐，或 24 小時內吐 2 次以上，或 7 天內有 2 天以上在吐"),
    "fasting": Sign(URGENT, rf.FASTING, "給食物也不吃，已經大約一天以上沒有進食；文字要有寫到時間"),
    REFUSING_SIGN: Sign(URGENT, rf.REFUSING_UNKNOWN_HOURS, "寫到拒食、完全不吃或什麼都不吃，但沒有寫多久"),
    "gdv": Sign(URGENT, rf.GDV, "一直乾嘔但吐不出東西，或肚子突然鼓脹、變硬"),
    "heatstroke": Sign(URGENT, rf.HEATSTROKE, "在高溫環境後狂喘、流濃稠口水或走路不穩"),
    "fever": Sign(URGENT, rf.FEVER, "量到體溫 40°C 以上"),
    "cold": Sign(URGENT, rf.COLD, "身體冰冷，或量到體溫過低"),
    "blue_tongue": Sign(URGENT, rf.BLUE_TONGUE, "原本正常的舌頭變成藍紫色"),
    "pale_gums": Sign(URGENT, rf.PALE_GUMS, "牙齦或口腔黏膜變得蒼白"),
    "jaundice": Sign(URGENT, rf.JAUNDICE, "牙齦、眼白或皮膚發黃"),
    "toxic": Sign(URGENT, rf.TOXIC, "吃到、舔到或喝到有毒的東西（對該動物有毒的食物、植物、人用藥、清潔劑等）"),
    "foreign_body": Sign(URGENT, rf.FOREIGN_BODY, "吞下不能吃的東西（骨頭、線、布、塑膠等）"),
    "ate_unknown": Sign(URGENT, rf.ATE_SOMETHING, "誤食，但沒說是什麼東西"),
    "trauma": Sign(URGENT, rf.TRAUMA, "被車撞、從高處摔下或受到重擊，外表沒事也算"),
    "bitten": Sign(URGENT, rf.BITTEN, "被別的動物咬傷"),
    "stung": Sign(URGENT, rf.STUNG, "被蛇咬，或被蜂、蜈蚣等叮螫"),
    "burned": Sign(URGENT, rf.BURNED, "觸電、溺水或燒燙傷"),
    "chemical": Sign(URGENT, rf.CHEMICAL, "化學品沾到皮膚或眼睛"),
    "allergic": Sign(URGENT, rf.ALLERGIC, "臉部突然腫起來，或突然全身起疹"),
    "lame_severe": Sign(URGENT, rf.LAMENESS, "腳不敢著地、拖行，或走路會痛到叫"),
    "eye_pain": Sign(URGENT, rf.EYE_PAIN, "眼睛因不適而瞇著、畏光或睜不開"),
    "eye_cloudy": Sign(URGENT, rf.EYE_CLOUDY, "眼睛混濁"),
    "eye_bleeding": Sign(URGENT, rf.EYE_BLEEDING, "眼睛受傷或流血"),
    "eye_sudden": Sign(URGENT, rf.EYE_SUDDEN, "眼球突出，或突然看不見"),
    "pupils": Sign(URGENT, rf.PUPILS, "兩邊瞳孔不一樣大"),
    "labor": Sign(URGENT, rf.LABOR, "難產，或生產到一半卡住"),
    "vulva_pus": Sign(URGENT, rf.VULVA_PUS, "陰部流膿"),
    "prolapse": Sign(URGENT, rf.PROLAPSE, "腸子從肛門脫出"),
    "skin": Sign(SOON, rf.SKIN, "皮膚紅、癢、起疹或有皮屑"),
    "hair_loss": Sign(SOON, rf.HAIR_LOSS, "局部或不正常的掉毛"),
    "ear": Sign(SOON, rf.EAR, "耳垢、耳朵有味道、常抓耳或甩頭"),
    "mouth": Sign(SOON, rf.MOUTH, "口臭、牙結石、牙齦或口腔發炎"),
    "nose": Sign(SOON, rf.NOSE, "打噴嚏、流鼻水或鼻子有分泌物"),
    "eye_discharge": Sign(SOON, rf.EYE_DISCHARGE, "眼睛有分泌物或眼屎多"),
    "eye_discharge_blood": Sign(SOON, rf.BLOODY_EYE, "眼睛分泌物帶血"),
    "eye_red": Sign(SOON, rf.EYE_SWOLLEN, "眼睛或眼皮紅腫"),
    "soft_stool": Sign(SOON, rf.SOFT_STOOL, "軟便"),
    "limp": Sign(SOON, rf.LIMP, "輕微跛行，還願意走"),
    "weak_legs": Sign(SOON, rf.WEAK_LEGS, "腳比較無力，還站得起來、走得動"),
    "pale_tongue": Sign(SOON, rf.PALE_TONGUE, "舌頭蒼白"),
    # 水樣便的等級要看年齡、嘔吐和精神，由 red_flags.py 一起判斷，所以這裡不直接給理由
    rf.WATERY_SIGN: Sign(HELPER, "", "水樣便、拉水"),
    rf.VOMITED_SIGN: Sign(HELPER, "", "這幾天有吐過，只有一次也算（只是吐毛球不算）"),
    rf.WEAK_SIGN: Sign(HELPER, "", "精神或活力變差、虛弱、不理人"),
}


def sign_list() -> list[str]:
    """放進 prompt 的代碼清單。"""
    return [f"{code}：{s.meaning}" for code, s in SIGNS.items()]


def owner_text(profile: PetProfile) -> str:
    """要給 LLM 讀的文字。問卷來的只有飼主打的字；沒有問卷的資料（data/pets）整份都是文字。過去病史不算。"""
    texts = profile.get("owner_texts")
    return "\n".join(texts) if texts is not None else rf.current_text(profile).strip()


def _relevant(profile: PetProfile, codes: Iterable[str]) -> list[str]:
    """「拒食、沒寫多久」只在真的不知道多久時才算：問卷填了時數，或文字已經寫了一天以上，就看那一個。"""
    codes = list(dict.fromkeys(codes))
    known = "fasting" in codes or rf.answered_hours(profile)
    return [c for c in codes if not (known and c == REFUSING_SIGN)]


def has_urgent(profile: PetProfile, codes: Iterable[str]) -> bool:
    return any(SIGNS[c].level == URGENT for c in _relevant(profile, codes))


def with_signs(profile: PetProfile, codes: Iterable[str]) -> PetProfile:
    """就醫判斷用的資料：文字改看 LLM 挑的代碼，不再用關鍵字。空清單表示文字裡沒有提到任何狀況。"""
    codes = _relevant(profile, codes)
    read: dict[str, Any] = {"codes": codes, **{
        level: [SIGNS[c].reason for c in codes if SIGNS[c].level == level] for level in (URGENT, SOON)}}
    return {**profile, "text_read": read}      # type: ignore[typeddict-item]
