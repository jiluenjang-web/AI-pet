"""就醫提示的規則，在呼叫 LLM 之前先檢查。分兩級（獸醫系建議，Alan 2026-12-27 同意）：

- red_flags()：立刻就醫。有任何一項就只提示就醫，不給飲食建議和商品。
- visit_soon()：近期看診。照常給建議和商品，報告最上面提醒安排看診。
- reminders()：飼主對關鍵題目選了「不確定」，不攔，報告最上面請飼主再確認。

red_flags() 有六種規則，任一種命中就算：
1. CODE_RULES：看 profile["intake"] 的問卷代碼（夥伴的 general-intake-v1 問卷，questions.mjs）。
2. LIMITS：看 profile["intake"] 的嘔吐天數、24 小時嘔吐次數，以及拒食時多久沒進食，依年齡層套不同標準。
3. RULES、CAT_LITTER_BOX、URGENT_TEXT：關鍵字比對 owner_report 和 observations 的文字。
   owner_report.history 除外：那是過去的病史，例如「三年前誤食巧克力」不代表現在要就醫。
4. PHOTO_RULES：看 profile["photo_signs"] 的眼睛照片特徵代碼。
5. _tongue_level：舌頭照片偏紫或蒼白時，配合飼主的追問回答判斷；也可能只到近期看診。
6. _watery_stool：水樣便平常是近期看診，未滿 1 歲、同時嘔吐或精神變差時才是立刻就醫。
"""
from __future__ import annotations

import logging
import re
from typing import Any

from petrag.product_filter import group_stage, life_stage
from petrag.profile import PetInfo, PetProfile

log = logging.getLogger(__name__)

STOOL_BLOOD = "糞便帶血或呈黑色"
VOMITING = "持續嘔吐"
STRAINING = "排尿費力或每次只有幾滴，可能是尿道阻塞"
BLOODY_URINE = "尿液呈粉紅或紅色，可能是血尿"
CAT_LITTER = "貓反覆進出貓砂盆但尿量少，可能是尿道阻塞"
GDV = "乾嘔吐不出東西，或肚子鼓脹變硬，可能是胃扭轉"
HEATSTROKE = "高溫環境後狂喘、流濃稠口水、走路不穩或體溫過高，可能是中暑"
BLUE_TONGUE = "舌頭突然變藍紫色，可能是缺氧"
TOXIC = "可能吃到或舔到有毒的東西"
FOREIGN_BODY = "可能吞下不能吃的東西"
ATE_SOMETHING = "可能誤食不該吃的東西"
TRAUMA = "被撞、從高處摔下或受到重擊，內傷不一定看得出來"
CHEMICAL = "化學品沾到眼睛或皮膚"
LAMENESS = "腳不敢著地、拖行，或走路痛到叫"
BLOODY_EYE = "眼睛分泌物帶血"

# 理由 → 就醫時另外要提醒飼主的事。內容是一般常識，獸醫系還沒看過。
_BRING = "請帶著包裝，並告訴獸醫吃了什麼、吃多少、何時吃的。"
_DESCRIBE = "請告訴獸醫吞了什麼、多大、何時吞的。看到線頭露出來，不要自己拉。"
ADVICE = {TOXIC: _BRING, FOREIGN_BODY: _DESCRIBE}

# (question_id, 選項代碼, 適用物種或 None 表示都適用, 理由)
# frequent_small 是我們提議的新選項，代碼還沒和夥伴確認；定案後若不同，改這裡即可。
CODE_RULES: list[tuple[str, str, str | None, str]] = [
    ("emergency", "gdv", None, GDV),
    ("emergency", "heatstroke", None, HEATSTROKE),
    ("emergency", "blue_tongue", None, BLUE_TONGUE),
    ("emergency", "toxic", None, TOXIC),
    ("emergency", "foreign_body", None, FOREIGN_BODY),
    ("emergency", "trauma", None, TRAUMA),
    ("emergency", "chemical", None, CHEMICAL),
    ("emergency", "lameness", None, LAMENESS),
    ("eye_discharge_type", "bloody", None, BLOODY_EYE),
    ("stool", "blood", None, STOOL_BLOOD),
    ("stool", "black", None, STOOL_BLOOD),
    ("urination", "effort", None, STRAINING),
    ("urination", "drops", None, STRAINING),
    ("urination", "pink", None, BLOODY_URINE),
    ("urination", "frequent_small", "cat", CAT_LITTER),
]

# 達到這個數字（含）就提示就醫。要調整標準只改這裡，不用改問卷。
# 依獸醫系 2026-12-27 的年齡表；表上寫範圍的（例如幼年 8～12 小時、7 天內 2～3 天）取較嚴的一端。
# 進食時數從「上次有吃東西」算起；算法和時數還在請獸醫系確認（2026-12-27）。
LIMITS: dict[str, dict[str, int]] = {
    "vomiting_days": {"young": 2, "adult": 2, "senior": 2},        # 過去 7 天有幾天嘔吐
    "vomiting_24h": {"young": 2, "adult": 2, "senior": 2},         # 最近 24 小時吐幾次
    "hours_since_meal": {"young": 8, "adult": 24, "senior": 12},   # 給食物也不吃時，上次進食是幾小時前
}

# 飼主選了「給牠食物也完全不吃」才看進食時數。只是還沒到用餐時間，隔再久也不算拒食。
REFUSING = ("appetite", "refuse")
REFUSING_UNKNOWN_HOURS = "給食物也完全不吃，而且不確定多久沒吃"

# 舊問卷的嘔吐題只有區間。分不出幾天時從嚴，用區間裡最多的天數去比 LIMITS。
OLD_VOMITING_DAYS = {"zero": 0, "one": 1, "few": 3, "many": 7}

# 眼睛照片的特徵代碼 → 理由。標準取自夥伴舊版眼睛模組的急症分流
# （commit 3b02d21 的 eye-tcvm-knowledge.json，triage.urgent_photo_signs），Alan 2026-12-24 同意採用。
# 他清單裡的 anisocoria（瞳孔大小不一）現在的照片分析沒有這一項，所以沒放。
PHOTO_RULES: dict[str, str] = {
    "squinting": "照片看到瞇眼，可能是眼睛疼痛或角膜受傷",
    "cloudiness": "照片看到眼睛混濁，需要先排除角膜或眼內急症",
    "injury_or_bleeding": "照片看到眼睛有外傷或出血的樣子",
}

# 舌頭照片的顏色，依嚴格程度排列；兩種都看到時照前面的判斷。
TONGUE_COLORS = ("blue_purple_tongue", "pale_tongue")

# 近期看診：眼睛照片的特徵。瞇眼、混濁、外傷出血已經是立刻就醫，不會走到這裡。
EYE_DISCHARGE = "眼睛有分泌物"
SOON_PHOTO_RULES: dict[str, str] = {"discharge": EYE_DISCHARGE}
SOFT_STOOL = "軟便"
WATERY_STOOL = "水樣便"

VISIT_SOON = "以下狀況不算緊急，但請近期帶牠給獸醫檢查。下面的飲食建議不能取代看診。"

# 飼主選「不確定」時的提醒
UNSURE_NOTES: dict[str, str] = {
    "emergency": "緊急狀況那題選了「不確定」。請再看一次：有沒有乾嘔吐不出東西、肚子鼓脹變硬、高溫後狂喘、"
                 "舌頭突然變藍紫色、腳不敢著地，或可能吃到有毒的東西、吞下異物、受到撞擊、沾到化學品。"
                 "有任何一項，請立刻就醫。",
    "appetite": "不確定牠有沒有吃東西。請先隔開單獨餵食並觀察，如果給了食物也不吃，請盡快就醫。",
}

# 問卷選項題所有已知的代碼（vomiting 是舊問卷的題目）。收到清單外的代碼會記 warning，避免對方改名後紅旗悄悄失效。
KNOWN_CODES: dict[str, set[str]] = {
    "emergency": {"gdv", "heatstroke", "blue_tongue", "toxic", "foreign_body", "trauma", "chemical", "lameness",
                  "none"},
    "energy": {"same", "more", "less", "variable"},
    "appetite": {"same", "more", "less", "variable", "refuse"},
    "stool": {"formed", "hard", "soft", "liquid", "mucus", "blood", "black", "none"},
    "vomiting": {"zero", "one", "few", "many"},
    "urination": {"effort", "drops", "leak", "outside", "pink", "frequent_small", "none"},
    # 照片追問
    "eye_discharge_type": {"watery", "mucus", "yellow_green", "bloody"},
    "tongue_color_change": {"usual", "sudden", "pink"},
    "tongue_color_signs": {"breathing", "weak", "none"},
}

# 飼主用文字描述同一件事：兩組各命中一個才算（單純常跑砂盆也可能是便祕或拉肚子）
CAT_LITTER_BOX: tuple[tuple[str, ...], tuple[str, ...]] = (
    ("進出貓砂盆", "進出砂盆", "跑貓砂盆", "跑砂盆", "蹲貓砂盆", "蹲砂盆"),
    ("尿量少", "尿量很少", "尿很少", "尿不多", "沒什麼尿", "沒有尿", "沒尿"),
)

# (關鍵字, 給飼主看的理由)
RULES: list[tuple[tuple[str, ...], str]] = [
    (("血便", "便血", "黑便", "柏油便"), STOOL_BLOOD),
    (("吐血", "嘔血"), "嘔吐物帶血"),
    (("呼吸困難", "張口呼吸", "喘不過氣", "呼吸急促"), "呼吸困難"),
    (("抽搐", "痙攣", "癲癇"), "抽搐或痙攣"),
    (("昏迷", "昏倒", "叫不醒", "癱軟"), "意識不清或無力癱軟"),
    (("無法排尿", "尿不出", "排不出尿", "完全沒尿"), "無法排尿（公貓尤其危險，可能是尿道阻塞）"),
    (("中毒",), TOXIC),
    (("持續嘔吐", "一直吐", "嘔吐不止"), VOMITING),
]


# 飼主自己寫「一天以上沒吃」。問卷沒選拒食時的備援，不分年齡，寧可多提示。
# 「整天沒吃零食」「兩天沒吃藥」「沒吃完」不是拒食，要排除。
_NOT_EATING = (r"(?:不吃|[沒没]有?吃|[沒没]有?進食|不進食|未進食|拒食)"
               r"(?!完|零食|點心|肉泥|肉條|潔牙|罐頭|人食|藥|保健|營養)")
_DAY_OR_MORE = (r"(?:(?<!第)[一兩二三四五六七八九十幾\d]+\s*天|整天|整日"
                r"|(?<!\d)(?:2[4-9]|[3-9]\d|\d{3,})\s*個?小時|(?:昨|前)[天晚].{0,4}到現在)")
_GAP = r"[^，。；、！？,.;!?\n]{0,8}?"
FASTING_TEXT = re.compile(f"拒食超過|{_DAY_OR_MORE}{_GAP}{_NOT_EATING}|{_NOT_EATING}{_GAP}{_DAY_OR_MORE}")
FASTING = "可能已經一天左右或更久沒有進食"


def _near(n: int) -> str:
    """同一句話裡最多隔 n 個字；中間有否定就不算。"""
    return rf"[^，。；：、！？,.;:!?\n沒没無未不]{{0,{n}}}"


# 東西的名稱要和「吃了、舔到、吞了」一起出現才算，「零食裡沒有巧克力」「吃了葡萄糖胺」不算。
_ATE = r"(?:吃了|吃到|吃下|吃掉|偷吃|誤食|誤吞|吞了|吞下|吞到|吞掉)"
_LICKED = r"(?:舔到|舔了|喝到|喝了|咬到)"
_POISON = (r"(?:巧克力|葡萄(?!糖|籽)|洋蔥|百合|木糖醇|老鼠藥|人用藥|人的藥|人吃的藥|普拿疼"
           r"|清潔劑|漂白水|消毒水|農藥|殺蟲劑)")
_OBJECT = (r"(?:異物|骨頭|(?:毛|縫|棉|塑膠|電)?線(?!蟲|上)|襪子|玩具|塑膠|橡皮筋|石頭|硬幣|電池|針(?!對)|鈕扣"
           r"|繩|布(?!丁)|魚鉤)")
_CHEMICAL = r"(?:清潔劑|漂白水|消毒水|農藥|殺蟲劑|化學品|鹽酸)"
_SPLASHED = r"(?:沾|噴|濺|潑|碰)到"

# 立刻就醫的文字描述：(規則, 理由)
URGENT_TEXT: list[tuple[re.Pattern[str], str]] = [(re.compile(p), reason) for p, reason in [
    (FASTING_TEXT.pattern, FASTING),
    (rf"乾嘔|吐不出東西|(?:肚子|腹部){_near(4)}(?:鼓|脹(?!氣)|變硬|很硬|硬硬)", GDV),
    (rf"中暑|熱衰竭|狂喘|瘋狂喘|喘{_near(1)}不停|濃稠{_near(1)}口水|體溫{_near(6)}4[0-3](?!\d)", HEATSTROKE),
    (rf"發紺|舌{_near(4)}突然{_near(4)}[紫藍]|突然{_near(4)}舌{_near(4)}[紫藍]|舌{_near(4)}[變發]{_near(2)}[紫藍]", BLUE_TONGUE),
    (rf"(?:{_ATE}|{_LICKED}){_near(6)}{_POISON}", TOXIC),
    (rf"{_ATE}{_near(6)}{_OBJECT}|吞{_near(2)}異物", FOREIGN_BODY),
    (rf"被{_near(3)}車{_near(2)}撞|車禍|墜樓|摔[下落]|高處{_near(3)}[摔掉跌]|重擊", TRAUMA),
    (rf"{_CHEMICAL}{_near(4)}{_SPLASHED}|{_SPLASHED}{_near(6)}{_CHEMICAL}", CHEMICAL),
    (rf"不敢[著着碰踩]地|拖行|拖[著着]{_near(2)}[腳腿]|[腳腿]{_near(3)}拖[著着]|痛[到得]{_near(2)}叫", LAMENESS),
    (rf"眼{_near(6)}(?:帶血|流血|出血|有血(?!絲))", BLOODY_EYE),
]]

# 近期看診的文字描述。問卷沒有問皮膚、耳朵、口腔、打噴嚏、跛行，只能靠飼主自己寫到。
SOON_TEXT: list[tuple[re.Pattern[str], str]] = [(re.compile(p), reason) for p, reason in [
    (rf"皮膚{_near(4)}[紅腫癢]|搔癢|抓癢|發癢|很癢|皮屑|丘疹|疹子|紅疹", "皮膚紅腫、搔癢或有皮屑"),
    (rf"脫毛|禿|局部掉毛|掉毛掉", "脫毛"),
    (rf"耳垢|耳炎|耳朵{_near(4)}[臭癢髒]|抓耳|甩頭", "耳朵不適，可能是外耳炎"),
    (rf"口臭|嘴巴{_near(3)}臭|牙結石|口炎|牙齦{_near(3)}[紅腫]", "口臭、牙結石或口腔發炎"),
    (rf"打噴嚏|鼻涕|鼻水|鼻{_near(3)}分泌物", "打噴嚏或鼻子有分泌物"),
    (rf"眼屎|眼{_near(3)}分泌物", EYE_DISCHARGE),
    (r"跛|一拐一拐|瘸", "走路跛行"),
    (r"軟便", SOFT_STOOL),
]]
WATERY_TEXT = re.compile(r"水樣便|水便|拉水")

# 緊接在前面的否定（「沒有乾嘔」）。近期看診連「沒有脫毛、口臭或打噴嚏」這種列舉也算否定；
# 立刻就醫不看列舉，免得把「沒有精神、乾嘔」當成沒有乾嘔。
_NO = r"(?:[沒没]有?|無|未見?|不會|不曾|避免|不要)(?:再|任何|明顯|出現|看到)?"
_NOT_URGENT = re.compile(rf"{_NO}$")
_NOT_SOON = re.compile(rf"{_NO}(?:[^，。；：！？,.;:!?\n]{{1,8}}[、或和])*$")


def _mentions(pattern: re.Pattern[str], text: str, negated: re.Pattern[str]) -> bool:
    return any(not negated.search(text, max(0, m.start() - 60), m.start()) for m in pattern.finditer(text))


def _texts(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [t for v in value.values() for t in _texts(v)]
    if isinstance(value, list):
        return [t for v in value for t in _texts(v)]
    return []


def _code_flags(species: str, intake: dict[str, Any]) -> list[str]:
    chosen = {}
    for question, known in KNOWN_CODES.items():
        value = intake.get(question)
        codes = set(value) if isinstance(value, list) else {value} if value else set()
        if codes - known:
            log.warning("問卷 %s 有不認得的代碼：%s", question, sorted(map(str, codes - known)))
        chosen[question] = codes
    return [reason for question, code, only, reason in CODE_RULES
            if code in chosen[question] and only in (None, species)]


def _age_group(pet: PetInfo) -> str:
    """年齡層的分法和商品篩選相同；不知道年齡時用成年的標準。"""
    stage = (life_stage(pet["species"], pet.get("age_years"), pet.get("weight_kg"))
             or group_stage(pet["species"], pet.get("age_group")) or "adult")
    return "young" if stage in ("kitten", "puppy") else stage


def _limit_flags(pet: PetInfo, intake: dict[str, Any]) -> list[str]:
    group = _age_group(pet)
    values = {q: intake[q] for q in LIMITS if q in intake}
    refusing = intake.get(REFUSING[0]) == REFUSING[1]
    hours = values.pop("hours_since_meal", None)
    if refusing and hours is not None:
        values["hours_since_meal"] = hours
    if "vomiting_days" not in values and intake.get("vomiting") in OLD_VOMITING_DAYS:
        values["vomiting_days"] = OLD_VOMITING_DAYS[intake["vomiting"]]
    reasons = [REFUSING_UNKNOWN_HOURS] if refusing and hours is None else []
    for question, value in values.items():
        limit = LIMITS[question][group]
        if value >= limit:
            reasons.append({
                "vomiting_days": f"過去 7 天有 {limit} 天以上嘔吐",
                "vomiting_24h": f"24 小時內嘔吐 {limit} 次以上",
                "hours_since_meal": f"給食物也完全不吃，距離上次進食已經 {limit} 小時以上",
            }[question])
    return reasons


def _current_text(profile: PetProfile) -> str:
    current = {k: v for k, v in profile.get("owner_report", {}).items() if k != "history"}
    return "\n".join(_texts(current) + _texts(profile.get("observations", {})))


def _tongue_level(profile: PetProfile) -> tuple[str, str] | None:
    """舌頭照片偏紫或蒼白 → ("urgent" | "soon", 理由)；照常分析時回 None。

    飼主沒回答追問，和回答不確定一樣處理。
    """
    color = next((c for c in TONGUE_COLORS if c in profile.get("photo_signs", [])), None)
    if color is None:
        return None
    intake = profile.get("intake", {})
    change, signs = intake.get("tongue_color_change"), intake.get("tongue_color_signs") or []
    purple = color == "blue_purple_tongue"
    name = "舌頭顏色偏紫" if purple else "舌頭顏色蒼白"
    if "breathing" in signs:
        return "urgent", f"{name}，而且很喘或張口呼吸"
    if change == "sudden" and "weak" in signs:
        return "urgent", f"{name}，是最近突然變的，而且沒精神"
    if change in (None, "sudden") or "weak" in signs:
        why = "沒精神" if "weak" in signs else "是最近突然變的" if change else "不確定是不是突然變的"
        return "urgent" if purple else "soon", f"{name}，{why}"
    if not signs:       # 平常就這樣或其實是粉紅色，但不確定有沒有喘或沒精神；討論的表格沒有這一格
        return "soon", f"{name}，不確定有沒有喘或沒精神"
    return None


def _watery_stool(profile: PetProfile, text: str) -> tuple[str, str] | None:
    intake, pet = profile.get("intake", {}), profile["pet"]
    if "liquid" not in (intake.get("stool") or []) and not _mentions(WATERY_TEXT, text, _NOT_SOON):
        return None
    vomited = (intake.get("vomiting_days") or intake.get("vomiting_24h")
               or OLD_VOMITING_DAYS.get(intake.get("vomiting"), 0))
    worse = [why for why, true in [
        ("未滿 1 歲", pet.get("age_years", 1) < 1 or pet.get("age_group") == "young"),
        ("同時有嘔吐", bool(vomited)),
        ("精神變差", intake.get("energy") == "less"),
    ] if true]
    return ("urgent", f"{WATERY_STOOL}，而且{'、'.join(worse)}") if worse else ("soon", WATERY_STOOL)


def _graded(profile: PetProfile, text: str, level: str) -> list[str]:
    """兩級都有可能的規則裡，屬於這一級的理由。"""
    return [found[1] for found in (_tongue_level(profile), _watery_stool(profile, text))
            if found and found[0] == level]


def visit_soon(profile: PetProfile) -> list[str]:
    """近期看診的理由。只在 red_flags() 沒有命中時有意義。"""
    text = _current_text(profile)
    reasons = _graded(profile, text, "soon")
    if "soft" in (profile.get("intake", {}).get("stool") or []):
        reasons.append(SOFT_STOOL)
    reasons += [reason for sign, reason in SOON_PHOTO_RULES.items() if sign in profile.get("photo_signs", [])]
    reasons += [reason for pattern, reason in SOON_TEXT if _mentions(pattern, text, _NOT_SOON)]
    return list(dict.fromkeys(reasons))


def reminders(profile: PetProfile) -> list[str]:
    return [note for question, note in UNSURE_NOTES.items() if question in profile.get("unsure", [])]


def red_flags(profile: PetProfile) -> list[str]:
    species = profile["pet"]["species"]
    text = _current_text(profile)
    reasons = _code_flags(species, profile.get("intake", {}))
    reasons += _limit_flags(profile["pet"], profile.get("intake", {}))
    reasons += [reason for keywords, reason in RULES if any(k in text for k in keywords)]
    reasons += [reason for pattern, reason in URGENT_TEXT if _mentions(pattern, text, _NOT_URGENT)]
    if "誤食" in text and not {TOXIC, FOREIGN_BODY} & set(reasons):
        reasons.append(ATE_SOMETHING)
    reasons += _graded(profile, text, "urgent")
    reasons += [reason for sign, reason in PHOTO_RULES.items() if sign in profile.get("photo_signs", [])]
    if species == "cat" and all(any(k in text for k in group) for group in CAT_LITTER_BOX):
        reasons.append(CAT_LITTER)
    return list(dict.fromkeys(reasons))  # 代碼和文字講同一件事時只列一次


def referral_result(reasons: list[str]) -> dict[str, Any]:
    from petrag.output_guard import DISCLAIMER
    return {
        "status": "referral",
        "health_status": {"summary": "資料中出現需要盡快就醫的狀況，這次不提供飲食建議與商品推薦。",
                          "patterns": []},
        "diet_advice": [],
        "products": [],
        "warnings": [f"{r}：請盡快帶寵物就醫。{ADVICE.get(r, '')}" for r in reasons],
        "disclaimer": DISCLAIMER,
    }
