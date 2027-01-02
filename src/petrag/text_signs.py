"""飼主寫的文字裡提到哪些狀況：LLM 只挑代碼，等級和理由由這張表決定。

規劃查詢的那次 LLM 呼叫（plan.md）順便讀飼主的文字，從 SIGNS 挑出符合的代碼，不多呼叫一次。
- URGENT：立刻就醫。理由沿用 red_flags.py 的文字，才找得到「可能的問題」和出處。
- SOON：近期看診，寫進報告。
- HELPER：這裡不定等級，由 red_flags.py 和年齡、體重等資料一起判斷（水樣便、乾嘔、肚子鼓脹）。

飼主有提到、但沒寫清楚次數或時間這類資訊時，LLM 改放在 unclear_signs（資訊不足），由 UNCLEAR 決定怎麼處理：
拒食直接算立刻就醫，其他照常給報告，在最上面提醒什麼情況要立刻就醫（Alan 2027-01-02 同意由 LLM 回報資訊不足）。

問卷選項、數字和照片不經過 LLM，仍由 red_flags.py 的規則判斷。LLM 沒有讀到時，改用那裡的關鍵字規則。
"""
from __future__ import annotations

from typing import Any, Iterable, NamedTuple

from petrag import red_flags as rf
from petrag.profile import PetProfile

URGENT, SOON, HELPER = "urgent", "soon", "helper"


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
    "fasting": Sign(URGENT, rf.FASTING, "給食物也不吃，已經大約一天以上沒有進食"),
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
    # 乾嘔和肚子鼓脹要兩項都有、又是高風險的狗，才是胃扭轉，由 red_flags.py 判斷
    rf.RETCHING_SIGN: Sign(HELPER, "", "一直乾嘔、想吐卻吐不出東西"),
    rf.BELLY_SIGN: Sign(HELPER, "", "肚子突然鼓脹、變大或變硬"),
    # 水樣便的等級要看年齡、嘔吐和精神，由 red_flags.py 一起判斷，所以這裡不直接給理由
    rf.WATERY_SIGN: Sign(HELPER, "", "水樣便、拉水"),
    rf.VOMITED_SIGN: Sign(HELPER, "", "這幾天有吐過，只有一次也算（只是吐毛球不算）"),
    rf.WEAK_SIGN: Sign(HELPER, "", "精神或活力變差、虛弱、不理人"),
}


class Unclear(NamedTuple):
    """飼主提到這件事，但沒寫清楚，還不能判斷是不是急症。"""
    hint: str          # 給 LLM 看：什麼情況算沒寫清楚
    about: str         # 以下給飼主看：提到什麼
    missing: str       # 少寫了什麼
    when: str          # 什麼情況要立刻就醫
    stop: str = ""     # 沒寫清楚也要立刻就醫的理由；空的就只在報告最上面提醒


# 只有要看次數、時間、體溫、嚴重程度或是不是突然發生的項目才會「資訊不足」。其他急症提到就算，不開放這個選項。
UNCLEAR: dict[str, Unclear] = {
    # 和問卷選「完全不吃、不確定多久」同一件事，等級也相同
    "fasting": Unclear("提到拒食、完全不吃或什麼都不吃，但沒寫多久", "拒食", "多久沒吃", "已經很久沒有進食",
                       stop=rf.REFUSING_UNKNOWN_HOURS),
    "vomiting_repeated": Unclear("提到最近會吐，但沒寫吐了幾次或幾天（已經選了 vomited 也要填）", "嘔吐", "吐了幾次、幾天",
                                 "一天內吐 2 次以上，或 7 天內有 2 天以上在吐"),
    "fever": Unclear("提到發燒或身體燙，但沒寫體溫", "發燒或身體燙", "體溫幾度", "量到 40°C 以上"),
    "cold": Unclear("提到體溫低或身體涼，但沒寫體溫或有多冷", "體溫低或身體涼", "體溫幾度", "全身冰冷，或體溫低於 37°C"),
    "cannot_urinate": Unclear("提到沒看到牠尿尿，但沒寫多久，也沒寫是不是想尿卻尿不出來", "沒看到牠尿尿",
                              "多久沒有尿", "想尿卻尿不出來，或大約一天沒有尿"),
    "straining": Unclear("提到一直跑砂盆或一直想尿，但沒寫尿量", "一直想尿尿", "每次的尿量",
                         "尿尿很用力、每次只有幾滴，或尿量很少"),
    "breathing": Unclear("提到會喘或呼吸快，但沒寫是休息時還是活動後", "會喘或呼吸快", "是休息時還是活動後",
                         "休息或睡覺時也喘，或呼吸很費力"),
    "bleeding": Unclear("提到流鼻血或傷口流血，但沒寫有沒有止住", "流血", "有沒有止住", "血流不停"),
    "blue_tongue": Unclear("提到舌頭偏紫或偏藍，但沒寫是不是最近才變的", "舌頭偏紫或偏藍", "是不是最近才變的",
                           "顏色是最近才變的，或牠在喘、沒精神"),
    "allergic": Unclear("提到臉腫，但沒寫是不是突然腫起來", "臉腫", "是不是突然發生的", "臉是突然腫起來的，或全身突然起疹"),
    "eye_sudden": Unclear("提到看不清楚，但沒寫什麼時候開始（寫了今天、昨天才開始就選 signs）", "看不清楚", "是不是突然發生的", "是突然看不見，或眼球突出"),
}


def sign_list() -> list[str]:
    """放進 prompt 的代碼清單。"""
    return [f"{code}：{s.meaning}" for code, s in SIGNS.items()]


def unclear_list() -> list[str]:
    return [f"{code}：{u.hint}" for code, u in UNCLEAR.items()]


def owner_text(profile: PetProfile) -> str:
    """要給 LLM 讀的文字。問卷來的只有飼主打的字；沒有問卷的資料（data/pets）整份都是文字。過去病史不算。"""
    texts = profile.get("owner_texts")
    return "\n".join(texts) if texts is not None else rf.current_text(profile).strip()


def _answered(profile: PetProfile, code: str) -> bool:
    """文字沒寫清楚，但問卷已經答了：照問卷的答案判斷，不用再從嚴或提醒。"""
    intake = profile.get("intake", {})
    if code == "fasting":
        return rf.answered_hours(profile)
    if code == "vomiting_repeated":
        return bool(intake.get("vomiting_days")) and intake.get("vomiting_24h") is not None
    return code == "blue_tongue" and "tongue_color_change" in intake


def _still_unclear(profile: PetProfile, codes: Iterable[str], unclear: Iterable[str]) -> list[str]:
    clear = set(codes)
    return [c for c in dict.fromkeys(unclear) if c not in clear and not _answered(profile, c)]


def has_urgent(profile: PetProfile, codes: Iterable[str], unclear: Iterable[str] = ()) -> bool:
    codes = list(codes)
    return (any(SIGNS[c].level == URGENT for c in codes)
            or any(UNCLEAR[c].stop for c in _still_unclear(profile, codes, unclear)))


def with_signs(profile: PetProfile, codes: Iterable[str], unclear: Iterable[str] = ()) -> PetProfile:
    """就醫判斷用的資料：文字改看 LLM 挑的代碼，不再用關鍵字。空清單表示文字裡沒有提到任何狀況。

    unclear 是 LLM 認為「有提到、但資訊不足」的代碼；拒食直接算立刻就醫，其他由 unclear_notes() 提醒。
    """
    codes, unclear = list(dict.fromkeys(codes)), list(unclear)
    if "vomiting_repeated" in unclear and rf.VOMITED_SIGN not in codes:
        codes.append(rf.VOMITED_SIGN)       # 不知道吐幾次，但確定有吐：水樣便的等級要看這個
    left = _still_unclear(profile, codes, unclear)
    read: dict[str, Any] = {"codes": codes, "unclear": [c for c in left if not UNCLEAR[c].stop], **{
        level: [SIGNS[c].reason for c in codes if SIGNS[c].level == level] for level in (URGENT, SOON)}}
    read[URGENT] += [UNCLEAR[c].stop for c in left if UNCLEAR[c].stop]
    return {**profile, "text_read": read}      # type: ignore[typeddict-item]


def unclear_notes(profile: PetProfile) -> list[str]:
    """沒寫清楚的狀況，放在報告最上面，寫明什麼情況要立刻就醫。"""
    found = [UNCLEAR[c] for c in profile.get("text_read", {}).get("unclear", [])]
    return [f"你寫的文字提到「{u.about}」，但沒有寫{u.missing}。如果{u.when}，請立刻就醫；沒有的話，可以繼續參考下面的建議。" for u in found]


def unexplained(profile: PetProfile, reasons: list[str]) -> list[str]:
    """關鍵字命中的理由裡，扣掉 LLM 已經回報資訊不足的同一件事，避免提醒兩次。"""
    same = {SIGNS[c].reason for c in profile.get("text_read", {}).get("unclear", [])}
    if rf.VOMITING in same:
        same.add(rf.MANY_VOMITS)
    return [r for r in reasons if r not in same]
