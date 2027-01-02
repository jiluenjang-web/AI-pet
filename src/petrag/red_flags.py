"""就醫提示的規則。分兩級（獸醫系建議，Alan 2026-12-27 同意）：

- red_flags()：立刻就醫。有任何一項就只提示就醫，不給飲食建議和商品。
- visit_soon()：近期看診。照常給建議和商品，報告最後提醒安排看診。
問卷只問療養建議需要的資訊，不為了篩急症另外開題（Alan 2026-12-27）；
答案、飼主文字或照片剛好看得出來時才攔。飼主沒提到的就抓不到。

選項、數字和照片在呼叫 LLM 之前就判斷。飼主寫的文字由規劃查詢那次 LLM 呼叫順便讀（text_signs.py），
結果放在 profile["text_read"]；沒有這一欄時（LLM 失敗，或直接呼叫這裡的函式）才用下面 3、7 的關鍵字。

- reminders()：飼主對關鍵題目選了「不確定」，不攔，報告最上面請飼主再確認。

red_flags() 有七種規則，任一種命中就算：
1. CODE_RULES：看 profile["intake"] 的問卷代碼（夥伴的 general-intake-v1 問卷，questions.mjs）。
2. LIMITS：看 profile["intake"] 的嘔吐天數、24 小時嘔吐次數，以及拒食時多久沒進食，依年齡層套不同標準。
3. RULES、CAT_LITTER_BOX、URGENT_TEXT：關鍵字比對 owner_report 和 observations 的文字。
   owner_report.history 除外：那是過去的病史，例如「三年前誤食巧克力」不代表現在要就醫。
4. PHOTO_RULES：看 profile["photo_signs"] 的眼睛照片特徵代碼。
5. _tongue_level：舌頭照片偏紫或蒼白時，配合飼主的追問回答判斷；也可能只到近期看診。
6. _watery_stool：水樣便平常是近期看診，未滿 1 歲、同時嘔吐或精神變差時才是立刻就醫。
   _gdv：乾嘔和肚子鼓脹平常是近期看診，狗兩項都有、又有風險條件時才是立刻就醫（胃扭轉）。
7. EYE_TEXT：飼主文字寫到眼睛瞇眼、混濁或流血，和照片看到一樣處理。
"""
from __future__ import annotations

import logging
import re
from typing import Any, Callable, Iterable

from petrag.product_filter import dog_size, group_stage, life_stage
from petrag.profile import PetInfo, PetProfile
from petrag.soon_causes import SOON_CAUSES
from petrag.symptom_details import SOON_NOTES, URGENT_NOTES, Notes, find_notes
from petrag.urgent_causes import CAUSES, SOURCES, Cause, find_cause

log = logging.getLogger(__name__)

STOOL_BLOOD = "糞便帶血或呈黑色"
VOMITING = "持續嘔吐"
BREATHING = "呼吸困難"
STRAINING = "排尿費力或每次只有幾滴，可能是尿道阻塞"
BLOODY_URINE = "尿液呈粉紅或紅色，可能是血尿"
CAT_LITTER = "貓反覆進出貓砂盆但尿量少，可能是尿道阻塞"
GDV = "一直乾嘔吐不出東西，而且肚子突然鼓脹或變硬，可能是胃扭轉"
RETCHING = "一直乾嘔，吐不出東西"
BELLY = "肚子突然鼓脹或變硬"
HEATSTROKE = "高溫環境後狂喘、流濃稠口水、走路不穩或體溫過高，可能是中暑"
BLUE_TONGUE = "舌頭突然變藍紫色，可能是缺氧"
TOXIC = "可能吃到或舔到有毒的東西"
FOREIGN_BODY = "可能吞下不能吃的東西"
ATE_SOMETHING = "可能誤食不該吃的東西"
TRAUMA = "被撞、從高處摔下或受到重擊，內傷不一定看得出來"
CHEMICAL = "化學品沾到眼睛或皮膚"
LAMENESS = "腳不敢著地、拖行，或走路痛到叫"
BLOODY_EYE = "眼睛分泌物帶血"
EYE_BLEEDING = "眼睛流血"
# 以下 2027-01-02 新增，分級是我們的判斷，待獸醫系確認
CANT_STAND = "站不起來或後腳癱瘓"
UNSTEADY = "走路歪斜、站不穩"
PALE_GUMS = "牙齦蒼白"
JAUNDICE = "牙齦、眼白或皮膚發黃"
EYE_SUDDEN = "眼球突出或突然看不見"
PUPILS = "兩邊瞳孔不一樣大"
ALLERGIC = "臉部突然腫脹或全身起疹"
LABOR = "生產不順"
VULVA_PUS = "陰部流膿"
COLD = "體溫過低"
FEVER = "發燒到 40 度以上"
BLEEDING = "吐血、咳血或流血不止"
BITTEN = "被動物咬傷"
STUNG = "被蛇咬或蜂類叮螫"
BURNED = "觸電、溺水或燒燙傷"
PROLAPSE = "直腸脫出"
MANY_VOMITS = "短時間內反覆嘔吐"
NO_URINE = "無法排尿（公貓尤其危險，可能是尿道阻塞）"
SEIZURE = "抽搐或痙攣"
COLLAPSE = "意識不清或無力癱軟"
VOMIT_BLOOD = "嘔吐物帶血"
EYE_PAIN = "眼睛瞇眼或睜不開，可能是眼睛疼痛或角膜受傷"
EYE_CLOUDY = "眼睛混濁，需要先排除角膜或眼內急症"

# 理由 → 就醫時另外要提醒飼主的事。內容是一般常識，獸醫系還沒看過。
_BRING = "請帶著包裝，並告訴獸醫吃了什麼、吃多少、何時吃的。"
_DESCRIBE = "請告訴獸醫吞了什麼、多大、何時吞的。看到線頭露出來，不要自己拉。"
ADVICE = {TOXIC: _BRING, FOREIGN_BODY: _DESCRIBE}

# (question_id, 選項代碼, 適用物種或 None 表示都適用, 理由)
# frequent_small 是我們提議的新選項，代碼還沒和夥伴確認；定案後若不同，改這裡即可。
CODE_RULES: list[tuple[str, str, str | None, str]] = [
    ("stool", "blood", None, STOOL_BLOOD),
    ("stool", "black", None, STOOL_BLOOD),
    ("urination", "effort", None, STRAINING),
    ("urination", "drops", None, STRAINING),
    ("urination", "pink", None, BLOODY_URINE),
    ("urination", "frequent_small", "cat", CAT_LITTER),
]

# 達到這個數字（含）就提示就醫。要調整標準只改這裡，不用改問卷。
# 依獸醫系 2026-12-27 的年齡表；表上寫範圍的（例如幼年 8～12 小時、7 天內 2～3 天）取較嚴的一端。
# 進食時數從「上次有吃東西」算起，獸醫系 2026-12-27 確認。
LIMITS: dict[str, dict[str, int]] = {
    "vomiting_days": {"young": 2, "adult": 2, "senior": 2},        # 過去 7 天有幾天嘔吐
    "vomiting_24h": {"young": 2, "adult": 2, "senior": 2},         # 最近 24 小時吐幾次
    "hours_since_meal": {"young": 8, "adult": 24, "senior": 12},   # 給食物也不吃時，上次進食是幾小時前
}

# 胃扭轉的好發犬種，飼主自己填品種，所以列常見的中文叫法。合併三份資料：Merck 獸醫手冊、Cornell，
# 和英國急診研究（2017，風險明顯高於混種犬的犬種）。拉布拉多在研究裡只略高，靠體重判斷就好，不列。
GDV_BREEDS = re.compile(
    r"大丹|great\s*dane|秋田|akita|波爾多|bordeaux|雪達|塞特|setter|威瑪|weimaraner|聖伯納|bernard"
    r"|(?:標準|巨型|大型)\s*貴[賓婦]|standard\s*poodle|巴吉度|巴色特|basset|羅德西亞|脊背犬|ridgeback"
    r"|德國?牧|德國?狼犬|狼狗|german\s*shepherd|杜賓|dobermann?|拳師|boxer", re.I)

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
# 紅腫列近期看診是我們自己的判斷，不是獸醫系寫的。
EYE_DISCHARGE = "眼睛有分泌物"
EYE_SWOLLEN = "眼睛發紅或腫脹"
SOON_PHOTO_RULES: dict[str, str] = {"discharge": EYE_DISCHARGE, "redness": EYE_SWOLLEN,
                                    "eyelid_swelling": EYE_SWOLLEN}
SKIN = "皮膚紅腫、搔癢或有皮屑"
HAIR_LOSS = "脫毛"
EAR = "耳朵不適，可能是外耳炎"
MOUTH = "口臭、牙結石或口腔發炎"
NOSE = "打噴嚏或鼻子有分泌物"
LIMP = "走路跛行"
SOFT_STOOL = "軟便"
WATERY_STOOL = "水樣便"
WEAK_LEGS = "後腳無力"
PALE_TONGUE = "舌頭看起來蒼白"

# 近期看診的問卷代碼。這些題目是為了療養分析問的，剛好在獸醫系的清單上才順便提醒。
# 毛油膩和咳嗽不在清單上，只給療養分析用。
SOON_CODES: list[tuple[str, str, str]] = [
    ("stool", "soft", SOFT_STOOL),
    ("eye_discharge_type", "bloody", BLOODY_EYE),
    ("skin_coat", "itchy", SKIN), ("skin_coat", "red", SKIN), ("skin_coat", "flaky", SKIN),
    ("skin_coat", "shedding", HAIR_LOSS),
    ("ear_airway", "ear_discharge", EAR), ("ear_airway", "ear_dry", EAR),
    ("ear_airway", "bad_breath", MOUTH), ("ear_airway", "sneeze", NOSE),
    ("behavior", "limp", LIMP),
]

VISIT_SOON = "以下狀況不算緊急，但請近期帶牠給獸醫檢查。上面的飲食建議不能取代看診。"

# 飼主選「不確定」時的提醒
UNSURE_NOTES: dict[str, str] = {
    "appetite": "不確定牠有沒有吃東西。請先隔開單獨餵食並觀察，如果給了食物也不吃，請盡快就醫。",
    "emergency_signs": "你不確定牠有沒有緊急狀況。如果牠抽搐、呼吸困難、站不起來、尿不出來，或牙齦發白、發紫，請立刻就醫。",
}

# 問卷選項題所有已知的代碼（vomiting 是舊問卷的題目）。收到清單外的代碼會記 warning，避免對方改名後紅旗悄悄失效。
KNOWN_CODES: dict[str, set[str]] = {
    "emergency_signs": {"seizure", "unresponsive", "breathing", "stand", "gums", "no_urine", "bleeding", "bloat", "ate", "injury",
                        "swelling", "eye", "none"},
    "energy": {"same", "more", "less", "variable"},
    "appetite": {"same", "more", "less", "variable", "refuse"},
    "stool": {"formed", "hard", "soft", "liquid", "mucus", "blood", "black", "none"},
    "vomiting": {"zero", "one", "few", "many"},
    "urination": {"effort", "drops", "leak", "outside", "pink", "frequent_small", "none"},
    "behavior": {"night", "hide", "restless", "groom", "stiff", "jump", "tire", "irritable", "fearful", "limp",
                 "none"},
    "skin_coat": {"itchy", "red", "greasy", "flaky", "shedding", "none"},
    "ear_airway": {"ear_discharge", "ear_dry", "bad_breath", "sneeze", "dry_cough", "wet_cough", "none"},
    # 照片追問
    "eye_discharge_type": {"watery", "mucus", "yellow_green", "bloody"},
    "tongue_color_change": {"usual", "changed_within_14_days", "changed_over_14_days", "sudden", "pink"},   # sudden 是舊選項
    "tongue_color_signs": {"breathing", "weak", "none"},
}

# 飼主用文字描述同一件事：兩組各命中一個才算（單純常跑砂盆也可能是便祕或拉肚子）
CAT_LITTER_BOX: tuple[tuple[str, ...], tuple[str, ...]] = (
    ("進出貓砂盆", "進出砂盆", "跑貓砂盆", "跑砂盆", "蹲貓砂盆", "蹲砂盆"),
    ("尿量少", "尿量很少", "尿很少", "尿不多", "沒什麼尿", "沒有尿", "沒尿"),
)

# 飼主自己寫「一天以上沒吃」。問卷沒選拒食時的備援，不分年齡，寧可多提示。
# 「整天沒吃零食」「兩天沒吃藥」「沒吃完」不是拒食，要排除。
_NOT_EATING = (r"(?:不吃|[沒没]有?吃|[沒没]有?進食|不進食|未進食|拒食|不肯吃|吃不下|不願意?吃)"
               r"(?!完|超過|零食|點心|肉泥|肉條|潔牙|罐頭|人食|藥|保健|營養)")
_DAY_OR_MORE = (r"(?:(?<!第)[一兩二三四五六七八九十幾\d]+\s*天|整天|整日"
                r"|(?<!\d)(?:2[4-9]|[3-9]\d|\d{3,})\s*個?小時|(?:昨|前)[天晚].{0,4}到現在|從?(?:昨|前)[天晚]{1,2}(?:早上|晚上)?(?:就|開始|起)+)")
_GAP = r"[^，。；、！？,.;!?\n]{0,8}?"
FASTING_TEXT = re.compile(f"拒食超過|{_DAY_OR_MORE}{_GAP}{_NOT_EATING}|{_NOT_EATING}{_GAP}{_DAY_OR_MORE}")
FASTING = "可能已經一天左右或更久沒有進食"
# 只寫拒食、沒寫多久。「不吃飼料但吃罐頭」是挑食，不算；食慾題填了時數時照時數判斷（answered_hours）。
REFUSING_TEXT = re.compile(r"拒食(?!超過|過(?!度)|飼料|乾糧|罐頭|零食|點心|藥|保健)"
                           r"|(?:什麼|甚麼|東西)都不(?:肯|想|願意)?吃|完全不(?:肯|想|願意)?吃(?:東西|了|(?=[，。；！,.;!\s]|$))")


def _near(n: int) -> str:
    """同一句話裡最多隔 n 個字；中間有否定就不算。"""
    return rf"[^，。；：、！？,.;:!?\n沒没無未不]{{0,{n}}}"


# 獸醫系清單上的急症，飼主用文字描述同一件事：(規則, 理由)。和 URGENT_TEXT 一樣會排除「沒有抽搐」這類否定。
# 玩完、運動完喘很正常，不攔；熱天或悶車後喘由 URGENT_TEXT 的中暑處理。
_BLOOD = r"(?:[有帶見出](?:一?點點?|一?些|少量|很多|大量|鮮|小)?血|血絲)(?![糖壓便尿])"
_RED = r"(?:液|尿)?的?(?:顏色)?(?:有點|偏|是|很|呈現?|變得?|變成)*(?:粉紅|紅)(?![疹腫])"
_BLACK = r"的?(?:顏色)?(?:有點|偏|是|很|呈現?|變得?|變成|像柏油|一樣)*(?:黑(?!名|眼)|像?柏油)"
_POOP = r"(?:大便|便便|糞便|排便)"
_PEE = r"(?:尿尿|尿液|尿|小便|小號|上廁所)"
_ALL_DAY = r"(?:一?整天|一天|[兩二三四五\d]+\s*天|(?:昨|前)[天晚].{0,4}到現在|(?:1[2-9]|[2-9]\d)\s*個?小時|[十百二三四五六七八九]{2,}\s*個?小時)"
_TIMES = r"(?:[3-9]|\d\d|[三四五六七八九十]|好幾|好多|很多|多|無數)\s*次"
_TWICE = r"(?:[2-9]|\d\d|[兩二三四五六七八九十]|好幾|好多|很多|多)\s*次"
_RECENT = r"(?:今[天早晚]|昨[天晚夜]|早上|晚上|半夜|凌晨|剛剛?|一天|一?整天|24\s*個?小時)"
_PUKE = r"(?:嘔吐|吐)(?!舌|口水|泡泡|毛球?)"
_VERY = r"(?:很|好|非常|超級?|特別|變得?|越來越|真的)"
RULES: list[tuple[re.Pattern[str], str]] = [(re.compile(p), reason) for p, reason in [
    (rf"血便|便血|(?:屁股|肛門){_near(3)}(?:流血|出血|滴血|有血)|黑便|柏油便|拉血|(?:{_POOP}|拉肚子|拉稀){_near(4)}{_BLOOD}|{_POOP}{_near(2)}(?:都是|全是|滿是|很多)血|{_POOP}{_BLACK}|{_POOP}{_near(2)}(?:暗紅|鮮紅|紅紅|血紅)"
     rf"|拉(?:出來|的|出)+{_near(4)}(?:黑色|黑黑|紅色|血)", STOOL_BLOOD),
    (rf"血尿|尿血|(?:尿|小便)[^，。；\\n]{{0,10}}血水|(?:尿盆|尿墊|貓砂){_near(3)}(?:紅色|粉紅|血)|(?:尿|小便){_near(4)}{_BLOOD}|(?:尿|小便){_near(2)}滴血|(?:尿|小便){_RED}", BLOODY_URINE),
    (rf"吐血|嘔血|吐出{_near(6)}{_BLOOD}|吐{_near(4)}{_BLOOD}", VOMIT_BLOOD),
    (rf"呼吸困難|[張開]著?開?(?:口|嘴巴?){_near(2)}呼吸|嘴巴?{_near(3)}[張開]{_near(4)}(?:呼吸|喘)|喘不過[氣來]|吸不到氣|呼吸急促"
     rf"|腹式呼吸|喘到{_near(3)}(?:站|走|不|舌)|(?:不能|無法|沒辦法)呼吸|(?P<pant>呼吸(?:聲|起來|得)*{_VERY}*(?:大聲?)?{_VERY}*(?:喘|費力|吃力|用力|辛苦|不順)|(?:呼吸|喘氣){_VERY}+[快急]|用力{_near(2)}呼吸|呼吸[^，。；\\n]{{0,10}}{_VERY}[急喘]"
     rf"|喘[得的]{_VERY}*(?:厲害|嚴重|兇|大力|辛苦)|(?<!玩到)(?<!跑到)(?:一直|不停地?|持續)在?{_near(2)}喘)"
     rf"|(?:休息|睡覺|睡著|躺著|趴著){_near(5)}喘(?!息|[一]?下)", BREATHING),
    (r"抽搐|(?:身體|全身|四肢|手腳|一直){0}(?:抽動|抽(?!血|筋|搐|蓄|菸|獎|屜))|(?:不停|不斷|持續)地?抽動|抽蓄|抽筋|痙攣|(?:口吐|嘴角|嘴巴|流|吐)[^，。；\\n]{{0,2}}白沫|翻白眼|眼睛?{0}(?:翻白|上吊)|全身{0}(?:抽動|僵直)|癲癇(?!藥)".format(_near(2)), SEIZURE),
    (rf"昏迷|昏過去|軟趴趴|昏倒|突然{_near(3)}癱|癱在地|昏厥|暈倒|叫不醒|癱軟|失去意識|意識(?:不清|模糊)|[沒没]有?意識|突然{_near(3)}(?:倒下|倒地)|倒地不起"
     rf"|[叫喊]{_near(3)}(?:[沒没]有?|無)(?:反應|回應)|昏昏沉沉{_near(4)}(?:[沒没]|不)", COLLAPSE),
    (rf"無法排尿|尿不(?:太)?出|排不出尿|完全沒尿|{_ALL_DAY}{_near(4)}(?:都|也|還)?[沒没]有?(?:看到|看見)?(?:牠|去|在)*(?:尿(?!床|濕|在|失禁|布|墊)|小便|排尿)"
     rf"|(?:跑廁所|想尿|蹲){_near(5)}(?:都|卻|但)?[沒没]有?尿", NO_URINE),
    (rf"(?:尿尿|尿|小便){_near(4)}(?:用力|費力|吃力)|(?:只|才){_near(2)}[尿滴]{_near(3)}[幾兩一]滴", STRAINING),
    (rf"持續嘔吐|一直在?{_near(2)}(?:想|狂)?{_PUKE}|嘔吐不止|吐個?不停|狂吐|吐了一?整[天晚]|吐了又吐|吐到(?:現在|剛剛|天亮|半夜)|吐[^，。；\\n]{{0,6}}[沒没]有?停", VOMITING),
    (rf"{_RECENT}[^。；;\n沒没不]{{0,10}}?{_PUKE}{_near(4)}{_TWICE}(?!{_near(3)}毛球)|(?<!共)(?<!總共){_PUKE}了?{_near(1)}{_TIMES}(?!{_near(3)}毛球)"
     rf"|(?:連續|連)(?:[兩二三四五六七\d]+\s*天)?{_near(4)}{_PUKE}{_near(2)}[兩二三四五六七\d天]"
     rf"|(?:連續|連|這){_near(1)}[兩二三四五六七\d]+\s*天(?:來)?(?:都|一直|每天)?(?:有|在|會)?{_PUKE}(?!過)|每天都?(?:會|有|在)*{_PUKE}", MANY_VOMITS),
]]

# 東西的名稱要和「吃了、舔到、吞了」一起出現才算，「零食裡沒有巧克力」「吃了葡萄糖胺」不算。
_ATE = r"(?:啃了|啃到|咬了|吃了|吃到|吃下|吃掉|吃進|偷吃|偷喝|偷舔|誤食|誤吞|吞了|吞下|吞到|吞掉|吞進|吞食)"
_LICKED = r"(?:舔到|舔了|喝到|喝了|咬到|舔)"
_VET_DRUG = r"(?:獸醫|醫生|醫院|醫師|處方)"
_POISON = (r"(?:巧克力|葡萄(?!糖|籽)|洋蔥|大蒜|蒜頭|韭菜|青蔥|百合|木糖醇|夏威夷豆|咖啡|酒精|啤酒|老鼠藥|螞蟻藥|蟑螂藥|人用藥|人的藥|人吃的藥"
           r"|普拿疼|感冒藥|止痛藥|安眠藥|降血?壓藥|防凍劑|防凍液|除草劑|精油|香菸|菸蒂"
           r"|清潔劑|漂白水|消毒水|農藥|殺蟲劑)")
_OBJECT = (r"(?:異物|(?<!潔牙)骨頭|(?<!毛)球(?!蛋白)|髮圈|牙籤|竹籤|口罩|果核|玉米梗|(?:毛|縫|棉|塑膠|電)?線(?!蟲|上)|襪子|玩具|塑膠|橡皮筋|石頭|硬幣|電池|針(?!對)|鈕扣"
           r"|繩|布(?!丁)|魚鉤)(?!(?:製)?(?:碗|盤|盆)|(?:碗|盤|盆|袋|罐|盒|桶)?(?:裡|里|內|上))")
_CHEMICAL = r"(?:清潔劑|漂白水|消毒水|農藥|殺蟲劑|化學品|鹽酸)"
_SPLASHED = r"(?:[沾噴濺潑碰淋踩]到|沾了|接觸)"
# 胃扭轉（_gdv）和中暑飼主不一定看得出來，所以從症狀推。「有點脹」「吃飽脹脹的」「偶爾乾嘔」留給療養分析，不提醒。
_BLOATED = (rf"(?:肚子|腹部)(?:{_near(4)}(?:變硬|很硬|硬硬)"
            rf"|(?!{_near(2)}(?:有點|有一點|有些|微|稍|偶爾)){_near(4)}(?:(?<!鼓)鼓(?!鼓)|(?<!脹)脹(?![脹氣])|突然{_near(4)}[鼓脹]))")
_RETCHING = r"(?<!偶爾)(?<!偶爾會)(?<!有時)(?<!有時會)乾嘔(?![^。！？!?\n]{0,8}吐出毛球)|吐不出東西|想吐[又但卻]?(?:都|一直)?吐不出"
RETCHING_TEXT, BELLY_TEXT = re.compile(_RETCHING), re.compile(_BLOATED)
_HOT = r"(?:高溫|天氣很?熱|大熱天|悶熱|大太陽|太陽下|曬太陽|[悶關]在車)"
_OVERHEATED = r"(?:狂喘|一直喘|喘不停|喘個不停|大口喘|喘得很?(?:厲害|兇|嚴重)|[走站][路得]{0,2}不穩|搖搖晃晃|癱)"


def _taken(thing: str, verbs: str) -> str:
    """「吃了 X」「把 X 吞下去」「X 被牠吃掉」。"""
    return (rf"{verbs}{_near(6)}{thing}|把{_near(4)}{thing}{_near(4)}(?:吞|{verbs})"
            rf"|{thing}{_near(2)}被{_near(4)}(?:吞|{verbs})")


# 立刻就醫的文字描述：(規則, 理由)
URGENT_TEXT: list[tuple[re.Pattern[str], str]] = [(re.compile(p), reason) for p, reason in [
    (FASTING_TEXT.pattern, FASTING),
    (rf"中暑|熱衰竭|(?<!玩到)(?<!玩完)(?<!跑到)(?<!跑完)狂喘|瘋狂喘|喘{_near(1)}不停|濃稠{_near(1)}口水"
     rf"|體溫{_near(6)}4[0-3](?!\d)|{_HOT}[^。；！？;!?\n沒没無未]{{0,15}}?{_OVERHEATED}", HEATSTROKE),
    (rf"發紺|舌{_near(4)}突然{_near(4)}[紫藍]|突然{_near(4)}舌{_near(4)}[紫藍]|舌{_near(4)}[變發]{_near(2)}[紫藍]", BLUE_TONGUE),
    (rf"中毒(?!會)|{_taken(_POISON, f'(?:{_ATE}|{_LICKED})')}|(?<![不沒没能可要以給會讓敢])吃{_near(4)}{_POISON}", TOXIC),
    (rf"{_taken(_OBJECT, _ATE)}|吞{_near(2)}異物", FOREIGN_BODY),
    (rf"被{_near(4)}撞|撞到(?:車|頭)|車禍|(?:車|輪胎|機車){_near(2)}[碾輾壓]|墜樓|滾下|摔[下落傷]|從{_near(6)}(?:摔|跌[下落])|高處{_near(3)}[摔掉跌]|從{_near(4)}(?:樓|陽台|窗|屋頂|樹上|高處){_near(4)}掉"
     r"|重擊|(?:受到|發生|遭到|嚴重)碰撞|碰撞[到後了]", TRAUMA),
    (rf"{_CHEMICAL}{_near(4)}{_SPLASHED}|{_SPLASHED}{_near(6)}{_CHEMICAL}", CHEMICAL),
    (rf"不敢[著着碰踩踏落]地(?![墊毯])|[腳腿]{_near(4)}(?:懸空|不[著着]地)|拖行|拖[著着]{_near(2)}[腳腿]|[腳腿]{_near(3)}拖[著着在]"
     rf"|痛[到得]{_near(2)}叫", LAMENESS),
    # 2027-01-02 新增
    (rf"站不起來|爬不起來|[腳腿]{_near(4)}(?:[沒没]辦法|無法|不能)站|(?:突然|完全){_near(2)}(?:[沒没]辦法|無法|不能)站|走不動|(?:後半身|下半身|後腳|後腿){_near(2)}(?:不能動|動不了|[沒没]有?知覺)|[腳腿]軟{_near(2)}倒|癱瘓|半身不遂|突然{_near(4)}[腳腿肢]{_near(3)}(?:無力|[沒没]力|不能動|動不了)|[腳腿肢]{_near(2)}突然{_near(3)}(?:無力|[沒没]力|不能動|動不了)", CANT_STAND),
    (rf"(?:走路?|站){_near(4)}(?:歪歪倒倒|東倒西歪|歪斜|搖搖晃晃|不穩)|站不穩|站起來{_near(2)}倒|失去平衡|(?:一直|突然)歪著?頭|頭(?:一直|突然){_near(2)}歪", UNSTEADY),
    (rf"(?:牙齦|牙肉|牙床|口腔黏膜){_near(4)}(?:蒼白|發白|變白|變成白|[沒没]有?(?:顏色|血色)|是白|白色|白白|泛白|[沒没]有?血色)", PALE_GUMS),
    (rf"黃疸|(?:牙齦|牙肉|眼白|皮膚|耳朵內側){_near(4)}(?:發黃|變黃|黃黃)", JAUNDICE),
    (rf"眼(?:睛|球){_near(3)}(?:突出|凸出|掉出|爆出)|突然{_near(6)}(?:看不見|看不到(?!我|人|牠)|失明|瞎)", EYE_SUDDEN),
    (rf"瞳孔{_near(4)}(?:不一樣大|大小不一|一大一小)", PUPILS),
    (rf"(?:臉|嘴巴?|嘴唇|喉嚨|頭部?){_near(3)}(?:腫)|(?:眼睛|眼皮){_near(4)}(?:突然|瞬間){_near(3)}腫|突然{_near(4)}(?:眼睛|眼皮){_near(3)}腫|全身{_near(4)}(?:起疹|疹子|風疹|蕁麻疹)|過敏性?休克", ALLERGIC),
    (rf"難產|羊水破{_near(8)}(?:[沒没]|不)|(?:寶寶|胎兒|小狗|小貓|小孩)?{_near(2)}生不(?:太)?出來|生到一半|(?:胎兒|寶寶|小狗|小貓){_near(3)}卡住|陣痛{_near(8)}(?:[沒没]生|生不)", LABOR),
    (rf"(?:陰部|陰道|外陰|下體){_near(4)}(?:流膿|有膿|膿|惡臭)|子宮蓄膿", VULVA_PUS),
    (rf"失溫|(?:身體|全身|四肢){_near(2)}(?:冰冷|冰冰|發冷)|體溫{_near(4)}(?:過低|太低|3[0-6](?!\d))", COLD),
    (rf"(?:發燒|燒到|高燒|肛溫|耳溫){_near(6)}(?:4[0-3](?!\d)|四十)", FEVER),
    (rf"咳{_near(3)}血(?![糖壓])|流?鼻血{_near(3)}(?:不停|不止|停不)|流?鼻血{_near(3)}停不下來|(?:流血|出血|血){_near(3)}(?:不停|不止|止不住|停不下來)"
     rf"|血{_near(2)}(?:一直|不停|不斷)|(?:嘴巴?|鼻子){_near(4)}流{_near(2)}血|(?:一直|大量|不停){_near(2)}(?:流血|出血|流鼻血|冒血)", BLEEDING),
    (rf"被{_near(8)}(?:狗|貓|犬|動物|老鼠|猴子){_near(3)}(?:咬|抓傷)(?![爛壞破]|[到著]?玩)", BITTEN),
    (rf"被{_near(4)}蛇{_near(3)}咬|蛇咬|被{_near(4)}(?:蜂|蠍子?|蜈蚣){_near(3)}[叮螫咬]", STUNG),
    (rf"觸電|被電到|咬{_near(3)}電線|溺水|燒傷|燙傷|燙到|灼傷", BURNED),
    (rf"脫肛|(?:腸子?|一截|一坨肉){_near(4)}(?:屁股|肛門){_near(3)}(?:跑|掉|露|脫)出?|直腸{_near(2)}脫|肛門{_near(4)}(?:掉出|跑出|脫出)", PROLAPSE),
]]

# 勾選題「現在或最近 24 小時內有沒有緊急狀況」的代碼 → 理由。選項文字在 questions.mjs 的 emergency_signs。
EMERGENCY_QUESTION = "emergency_signs"
EMERGENCY_CODES: dict[str, str] = {
    "seizure": SEIZURE, "unresponsive": COLLAPSE, "breathing": BREATHING, "stand": CANT_STAND, "gums": "牙齦或舌頭發白、發紫",
    "no_urine": NO_URINE, "bleeding": BLEEDING, "bloat": GDV, "ate": ATE_SOMETHING,
    "injury": "被撞、摔下、被咬、觸電或燒燙傷", "swelling": ALLERGIC, "eye": EYE_SUDDEN,
}

# 飼主文字寫到的眼睛狀況：(對應的照片特徵, 規則, 理由)。照片已經看到同一件事時不重複列。
# 只看飼主的文字，不看照片轉成的文字，那裡會列出「看不清楚：混濁」。
_EYE = rf"眼(?!藥|屎|{_near(4)}[毛淚]|{_near(3)}分泌)"
_COZY = r"(?:舒服|享受|開心|撒嬌|想睡|快睡|愛睏|睡覺|曬太陽|摸摸|被摸|摸頭)"      # 放鬆時瞇眼很正常
EYE_TEXT: list[tuple[set[str], re.Pattern[str], str]] = [(signs, re.compile(p), reason) for signs, p, reason in [
    ({"squinting"}, rf"(?:瞇{_near(3)}眼|{_EYE}{_near(4)}瞇)(?!{_near(8)}{_COZY})|{_EYE}{_near(6)}睜不開", EYE_PAIN),
    ({"cloudiness"}, rf"{_EYE}{_near(6)}(?:混濁|霧)|混濁{_near(3)}眼", EYE_CLOUDY),
    ({"injury_or_bleeding"}, rf"{_EYE}{_near(6)}(?:流血|出血)", EYE_BLEEDING),
]]
EYE_SOON_TEXT: list[tuple[set[str], re.Pattern[str], str]] = [
    ({"redness", "eyelid_swelling"}, re.compile(rf"{_EYE}{_near(4)}[紅腫]|[紅腫]{_near(1)}眼(?!屎)"), EYE_SWOLLEN)]

# 近期看診的文字描述，和 SOON_CODES 講同一件事時理由相同，只列一次。
SOON_TEXT: list[tuple[re.Pattern[str], str]] = [(re.compile(p), reason) for p, reason in [
    (rf"皮膚{_near(4)}[紅腫癢]|搔癢|抓癢|發癢|很癢|皮屑|丘疹|疹子|紅疹", SKIN),
    (rf"脫毛|禿|局部掉毛|掉毛掉", HAIR_LOSS),
    (rf"耳垢|耳炎|耳朵{_near(4)}[臭癢髒]|抓耳|甩頭", EAR),
    (rf"口臭|嘴巴{_near(3)}臭|牙結石|口炎|牙齦{_near(3)}[紅腫]", MOUTH),
    (rf"打噴嚏|鼻涕|鼻水|鼻{_near(3)}分泌物", NOSE),
    (rf"眼{_near(6)}(?:帶血|有血(?!絲))", BLOODY_EYE),
    (rf"眼屎|眼{_near(8)}分泌物", EYE_DISCHARGE),
    (r"跛|一拐一拐|瘸", LIMP),
    (rf"軟便|{_POOP}{_near(3)}(?:軟軟|偏軟|很軟|變軟|有點軟|不成形)", SOFT_STOOL),
    (rf"[腳腿肢]{_near(4)}(?:無力|[沒没]力)", WEAK_LEGS),
    (rf"舌{_near(4)}(?:蒼白|發白|變白)", PALE_TONGUE),
]]
_ATE_BY_MISTAKE = re.compile("誤食")
WATERY_TEXT = re.compile(r"水樣便|水便|拉水")
WORSE_TEXT = re.compile(rf"精神{_near(3)}(?:差|不好|不佳|萎靡)|(?:[沒没]有?|無)(?:什麼)?(?:精神|活力|力氣)|無精打采|虛弱")
PUKE_TEXT = re.compile(_PUKE)

# 緊接在前面的否定（「沒有乾嘔」），以及「沒有脫毛、口臭或打噴嚏」這種列舉。
# 立刻就醫的列舉要小心：「沒有精神、乾嘔」不是沒有乾嘔，所以沒有後面接 _LOSS 這類詞時不算。
# 立刻就醫另外排除差點發生、不讓牠吃，和幾個月以前就結束的事（「去年開始」還在持續，不排除）。
# 「有沒有血便」是在問，不是否定
_NO = r"(?:(?<!有)[沒没]有?|無|未見?|(?<!會)不會|不曾|避免|不要)(?:再|任何|明顯|出現|看到)?"
_LOSS = r"(?:精神|食慾|胃口|體力|活力|力氣|元氣|反應|吃(?!到|過)|喝|尿|排|便|大便|睡|辦法|動|站|走|什麼|怎麼)"
_LONG_AGO = r"(?:小時候|去年|前年|[\d一二兩三四五六七八九十幾半]+\s*(?:年|個月)[以之]?前)"
_NOT_URGENT = re.compile(
    rf"(?:{_NO}|差一?點|以免|聽說[^，。；！？,.;!?\n]{{0,8}}|不(?:讓|給|要|能|可以|准)(?:牠|他|她|它|狗狗?|貓咪?)?"
    rf"|(?<!有)[沒没]有(?!{_LOSS})(?:[^，。；：！？,.;:!?\n]{{1,8}}[、或和])+"
    rf"|{_LONG_AGO}(?:(?!開始|起|就|到現在|昨|今|現在|最近|又|還)[^，。；！？,.;!?\n]){{0,10}})$")
_NOT_EYE = re.compile(rf"{_NOT_URGENT.pattern}|{_COZY}[^。；！？;!?\n]{{0,8}}$")
_NOT_SOON = re.compile(rf"{_NO}(?:[^，。；：！？,.;:!?\n]{{1,8}}[、或和])*$")


# 前面否定、後面還隔著幾個字：「沒看過牠抽搐」「沒有發生過中暑」「不吐血」。「沒看過牠抽搐這麼嚴重」不算否定
_NEVER = re.compile(
    r"(?:(?<!有)[沒没]有?|從[來未]|不曾|未曾|並無|不再|[沒没]再)(?:再|任何|明顯|特別|出現|看到|看過|見過|發現|發生|有|過)*"
    r"(?:牠|他|她|它|狗狗|貓咪)?(?:在|會|有|出現|發生|過)*$")
_NOT_DOING = re.compile(r"(?<![是會要動得不])不$")
_DOING = re.compile(r"吐|便血|抽|一直|持續|喘|嘔|尿血|拉血")
_THIS_BAD = re.compile(r"[得成過]?(?:這|那)(?:麼|樣)")

# 說的是別的動物。接著寫「玩、咬、也」等字時，事情可能發生在牠身上，不排除
_OTHERS = re.compile(
    r"^(?:因為|聽說|看到|上次|之前|最近|昨天|今天|我們?|家裡|有|的)*"
    r"(?:(?:鄰居|朋友|同事|同學|親戚|別人|人家|網友)家?的?(?:另)?[一兩幾]?隻?(?:狗狗?|貓咪?|寵物|毛孩)"
    r"|(?:另外?[一兩]?隻|別隻)(?:狗狗?|貓咪?)?|(?:別的|其他)(?:狗狗?|貓咪?|寵物)|(?:以前|之前)養的(?:那隻)?(?:狗狗?|貓咪?)?|上一隻(?:狗狗?|貓咪?)?)"
    r"(?:(?!玩|後|咬|牠|給|餵|也|都|跟|和|打|撞|追|抓|傳染|一起).){0,8}$")
# 擔心或詢問，還沒發生。句子裡寫了「吃了、舔到」就是已經發生，不排除
_HAPPENED = re.compile(r"[吃舔喝吞咬啃碰沾聞接觸][了到掉下進過]|誤食|偷吃")
_WORRY = re.compile(r"(?:怕|擔心|預防|避免|防止|以免|萬一|如果|會不會)(?:牠|他|她|它|狗狗?|貓咪?|會|夏天|天氣太?熱)*$")
_WORRY_SURE = re.compile(r"(?:預防|避免|防止|萬一|如果|(?:怕|擔心)(?:牠|他|她|它|狗狗?|貓咪?)?(?:以後|將來)?會)$")
_ASKING = re.compile(r"(?:想知道|請問|想問|好奇)(?:牠|狗狗?|貓咪?|如果)*$")
_ANSWERED_NO = re.compile(r"[^，。；！？,;!?\n]{0,3}[嗎吗][?？]\s*(?:都)?(?:[沒没]|無|否|不)")
# 已經結束的事。後面又寫「又、還是、最近」就不排除
_BEFORE = re.compile(r"以前|之前|曾|過去|小時候|上次|上個月|當時|那時")
_LONG_BEFORE = re.compile(r"以前|曾|小時候|去年|前年")
_RECOVERED = re.compile(r"(?<![沒没不])(?<![沒没]有)(?<!還沒)(?:好了|痊癒|康復|恢復正常|恢復健康)|現在[^，。；]{0,4}(?:很好|正常|[沒没]事|健康|都好)|[沒没]再|不再")
_STILL = re.compile(r"又|還是|還在|復發|仍|再次|最近|今天|昨天|前天|偶爾|有時")
_WAS_LONG_AGO = re.compile(r"過?的?(?:時候)?[是在](?:大約|差不多)?(?:半|[\d一二兩三四五六七八九十幾]+)\s*(?:年|個月)[多以之]*前")
# 玩、跑之後喘，或緊張時喘，很正常。休息後還在喘、走幾步就喘不算
_EXERTED = re.compile(r"玩|跑|散步|運動|爬|追|丟球|撿球|緊張|興奮|激動|開心|[坐搭]車|打雷")
_NOT_JUST_EXERTED = re.compile(r"休息|還是|還在|停不|就|才|[幾兩一]步|輕輕|稍微|小時|很久|[沒没]")
_ASLEEP = re.compile(r"睡覺|睡著|熟睡|[做作]夢")
_NOT_A_DREAM = re.compile(r"叫不醒|口吐|失禁|僵|倒|停不|很久|醒來")
_BORN = re.compile(r"天生|從小就|本來就|一直都是")
_STOPS = re.compile(r"[，。；：！？,.;:!?\n]")
_SENTENCE_END = re.compile(r"[。；：！？;:!?\n]")


def _excused(text: str, m: re.Match[str]) -> bool:
    """比對到的字不是在說牠現在的狀況：別的動物、擔心、詢問、已經好了、運動後的喘、做夢。

    只排除寫得很清楚的情況；看不出來時照樣提醒，寧可多提示。
    """
    found, start, end = m.group(), m.start(), m.end()
    stops = [x.end() for x in _STOPS.finditer(text, 0, start)]
    before = text[stops[-1] if stops else 0:start]
    ends = [x.end() for x in _SENTENCE_END.finditer(text, 0, start)]
    sentence = text[ends[-1] if ends else 0:start]
    stop = _SENTENCE_END.search(text, end)
    after = text[end:stop.start() if stop else len(text)]
    if (_NEVER.search(before) or _NOT_DOING.search(before) and _DOING.match(found)) and not _THIS_BAD.match(after):
        return True
    if _OTHERS.search(before) and not re.search(r"(?:牠|這隻)也", after):
        return True
    if not _HAPPENED.search(sentence + found):
        if re.match(r"中暑|熱衰竭|中毒", found) and _WORRY.search(before):
            return True
        if re.match(r"吃", found) and _ASKING.search(before):
            return True
    if re.search(r"藥", found) and re.search(_VET_DRUG, before + found) and not re.search(r"老鼠|蟑螂|螞蟻|人[用的吃]", found):
        return True     # 獸醫開的止痛藥
    if re.match(r"被[^，]*撞", found) and re.search(r"(?:怕|擔心)(?:牠|會)*$", before):
        return True
    if re.match(r"抽搐|痙攣|癲癇|中暑", found) and _WORRY_SURE.search(before):
        return True
    if _ANSWERED_NO.match(text, end) or _WAS_LONG_AGO.match(after):
        return True
    past = _LONG_BEFORE if _HAPPENED.search(found) else _BEFORE
    if past.search(before) and _RECOVERED.search(after) and not _STILL.search(after):
        return True
    if "喘" in found + after[:1] or "呼吸" in found:
        panting = m.groupdict().get("pant") or re.match(r"喘", found)
        if panting and _EXERTED.search(before) and not _NOT_JUST_EXERTED.search(before + after):
            return True
    if "抽" in found and "筋" not in found and _ASLEEP.search(before) and not _NOT_A_DREAM.search(sentence + after):
        return True
    return bool(re.search(r"舌|突出|凸出", found + before) and _BORN.search(before + found))


def _mentions(pattern: re.Pattern[str], text: str, negated: re.Pattern[str]) -> bool:
    return any(not negated.search(text, max(0, m.start() - 60), m.start()) and not _excused(text, m)
               for m in pattern.finditer(text))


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
    return ([reason for code, reason in EMERGENCY_CODES.items() if code in chosen[EMERGENCY_QUESTION]]
            + [reason for question, code, only, reason in CODE_RULES
               if code in chosen[question] and only in (None, species)])


def answered_hours(profile: PetProfile) -> bool:
    """食慾題選了完全不吃，也填了幾小時：由 LIMITS 依年齡判斷，文字裡的「拒食」不再另外從嚴。"""
    intake = profile.get("intake", {})
    return intake.get(REFUSING[0]) == REFUSING[1] and intake.get("hours_since_meal") is not None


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


# 嘔吐次數是數字題，由 LIMITS 判斷；「過去 7 天嘔吐：0 天」不能被文字規則當成有吐
_COUNTED = re.compile(r"^(?:過去 7 天|最近 24 小時)嘔吐：.*$", re.M)


def _owner_text(profile: PetProfile) -> str:
    text = "\n".join(_texts({k: v for k, v in profile.get("owner_report", {}).items() if k != "history"}))
    return _COUNTED.sub("", text)


def current_text(profile: PetProfile) -> str:
    return "\n".join([_owner_text(profile), *_texts(profile.get("observations", {}))])


def _eye_text(profile: PetProfile, rules: list[tuple[set[str], re.Pattern[str], str]],
              negated: re.Pattern[str]) -> list[str]:
    text, seen = _owner_text(profile), set(profile.get("photo_signs", []))
    return [reason for signs, pattern, reason in rules if not signs & seen and _mentions(pattern, text, negated)]


# 14 天只用來描述時間長短，不影響就醫分級：兩邊都和舊選項「最近突然變的」一樣處理
TONGUE_CHANGED = {"changed_within_14_days": "是 14 天內才變的", "changed_over_14_days": "是超過 14 天前變的",
                  "sudden": "是最近突然變的"}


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
    if change in TONGUE_CHANGED and "weak" in signs:
        return "urgent", f"{name}，{TONGUE_CHANGED[change]}，而且沒精神"
    if change is None or change in TONGUE_CHANGED or "weak" in signs:
        why = "沒精神" if "weak" in signs else TONGUE_CHANGED[change] if change else "不確定是不是突然變的"
        return "urgent" if purple else "soon", f"{name}，{why}"
    if not signs:       # 平常就這樣或其實是粉紅色，但不確定有沒有喘或沒精神；討論的表格沒有這一格
        return "soon", f"{name}，不確定有沒有喘或沒精神"
    return None


# LLM 讀文字時用的代碼（text_signs.py），和水樣便的等級有關
WATERY_SIGN, VOMITED_SIGN, WEAK_SIGN = "watery_stool", "vomited", "weak"
RETCHING_SIGN, BELLY_SIGN = "retching", "swollen_belly"


def _says(profile: PetProfile, sign: str, pattern: re.Pattern[str], text: str,
          negated: re.Pattern[str] = _NOT_SOON) -> bool:
    """文字有沒有提到：LLM 讀過就看它挑的代碼，沒讀過才用關鍵字。"""
    read = profile.get("text_read")
    return sign in read["codes"] if read is not None else _mentions(pattern, text, negated)


def _watery_stool(profile: PetProfile, text: str) -> tuple[str, str] | None:
    intake, pet = profile.get("intake", {}), profile["pet"]
    if "liquid" not in (intake.get("stool") or []) and not _says(profile, WATERY_SIGN, WATERY_TEXT, text):
        return None
    vomited = (intake.get("vomiting_days") or intake.get("vomiting_24h")
               or OLD_VOMITING_DAYS.get(intake.get("vomiting"), 0))
    worse = [why for why, true in [
        ("未滿 1 歲", pet.get("age_years", 1) < 1 or pet.get("age_group") == "young"),
        ("同時有嘔吐", bool(vomited) or _says(profile, VOMITED_SIGN, PUKE_TEXT, _owner_text(profile))),
        ("精神變差", intake.get("energy") == "less" or _says(profile, WEAK_SIGN, WORSE_TEXT, _owner_text(profile))),
    ] if true]
    return ("urgent", f"{WATERY_STOOL}，而且{'、'.join(worse)}") if worse else ("soon", WATERY_STOOL)


def gdv_risk(pet: PetInfo) -> bool:
    """狗有沒有胃扭轉的風險條件：大型犬（超過 25 公斤）、好發犬種或老年，有一項就算。

    沒有填體重時排除不了大型犬，當作有風險；沒有填品種不算，因為體重和年齡已經看得出大部分。
    """
    size = dog_size(pet.get("weight_kg"))
    return size in (None, "大型") or bool(GDV_BREEDS.search(pet.get("breed", ""))) or _age_group(pet) == "senior"


def _gdv(profile: PetProfile, text: str) -> list[tuple[str, str]]:
    """乾嘔和肚子鼓脹。獸醫系 2027-01-02：只有其中一項就說胃扭轉，門檻太低，會嚇到飼主；貓不列入。

    狗兩項都有、又有風險條件，才是立刻就醫；其他是近期看診，不提胃扭轉。
    """
    found = [reason for sign, pattern, reason in [(RETCHING_SIGN, RETCHING_TEXT, RETCHING), (BELLY_SIGN, BELLY_TEXT, BELLY)]
             if _says(profile, sign, pattern, text, _NOT_URGENT)]
    if len(found) == 2 and profile["pet"]["species"] == "dog" and gdv_risk(profile["pet"]):
        return [("urgent", GDV)]
    return [("soon", reason) for reason in found]


def _graded(profile: PetProfile, text: str, level: str) -> list[str]:
    """兩級都有可能的規則裡，屬於這一級的理由。"""
    return [found[1] for found in (_tongue_level(profile), _watery_stool(profile, text), *_gdv(profile, text))
            if found and found[0] == level]


def visit_soon(profile: PetProfile) -> list[str]:
    """近期看診的理由。只在 red_flags() 沒有命中時有意義。"""
    text, read = current_text(profile), profile.get("text_read")
    intake = profile.get("intake", {})
    reasons = _graded(profile, text, "soon")
    reasons += [reason for question, code, reason in SOON_CODES if code in (intake.get(question) or [])]
    reasons += [reason for sign, reason in SOON_PHOTO_RULES.items() if sign in profile.get("photo_signs", [])]
    if read is not None:
        reasons += read["soon"]
    else:
        reasons += _eye_text(profile, EYE_SOON_TEXT, _NOT_SOON)
        reasons += [reason for pattern, reason in SOON_TEXT if _mentions(pattern, text, _NOT_SOON)]
    if BLOODY_EYE in reasons:
        reasons = [r for r in reasons if r != EYE_DISCHARGE]
    return list(dict.fromkeys(reasons))


NOT_READ = ("你寫的文字這次沒有經過 AI 判讀，只用關鍵字檢查有沒有緊急狀況，可能會漏掉。"
            "如果牠的狀況讓你擔心，請直接聯絡獸醫。")


def keyword_reminder(reasons: list[str]) -> str:
    """只有關鍵字命中、LLM 讀過認為不是時：不攔，請飼主自己確認。"""
    found = "、".join(_GUESS.sub("", r) for r in reasons)
    return f"你寫的文字裡有類似「{found}」的字眼，AI 判讀後認為不是牠現在的狀況。如果牠現在真的有，請立刻就醫。"


def reminders(profile: PetProfile) -> list[str]:
    return [note for question, note in UNSURE_NOTES.items() if question in profile.get("unsure", [])]


def red_flags(profile: PetProfile) -> list[str]:
    """立刻就醫的理由。profile 有 text_read（LLM 讀過文字）時看它挑的代碼，沒有時用關鍵字。"""
    species = profile["pet"]["species"]
    text, read = current_text(profile), profile.get("text_read")
    reasons = _code_flags(species, profile.get("intake", {}))
    reasons += _limit_flags(profile["pet"], profile.get("intake", {}))
    if read is not None:
        reasons += [*read["urgent"], *_graded(profile, text, "urgent")]
        reasons += [reason for sign, reason in PHOTO_RULES.items() if sign in profile.get("photo_signs", [])]
        return list(dict.fromkeys(reasons))
    reasons += [reason for pattern, reason in RULES if _mentions(pattern, text, _NOT_URGENT)]
    reasons += [reason for pattern, reason in URGENT_TEXT if _mentions(pattern, text, _NOT_URGENT)]
    if FASTING not in reasons and not answered_hours(profile) and _mentions(REFUSING_TEXT, text, _NOT_URGENT):
        reasons.append(REFUSING_UNKNOWN_HOURS)
    if HEATSTROKE in reasons and BREATHING in reasons:       # 熱天一直喘：講的是同一件事
        reasons.remove(BREATHING)
    if HEATSTROKE in reasons and UNSTEADY in reasons:
        reasons.remove(UNSTEADY)
    if _mentions(_ATE_BY_MISTAKE, text, _NOT_URGENT) and not {TOXIC, FOREIGN_BODY} & set(reasons):
        reasons.append(ATE_SOMETHING)
    reasons += _graded(profile, text, "urgent")
    reasons += [reason for sign, reason in PHOTO_RULES.items() if sign in profile.get("photo_signs", [])]
    reasons += _eye_text(profile, EYE_TEXT, _NOT_EYE)
    if species == "cat" and all(any(k in text for k in group) for group in CAT_LITTER_BOX):
        reasons.append(CAT_LITTER)
    return list(dict.fromkeys(reasons))  # 代碼和文字講同一件事時只列一次


Rule = Callable[[PetProfile], list[str]]


def _basis(reason: str, profile: PetProfile, rule: Rule) -> str:
    """這個理由是從哪裡看出來的：只留一種資料重跑一次規則，還在就是它。"""
    if reason.startswith("舌頭顏色"):
        return "舌頭照片和追問的回答" if {"tongue_color_change", "tongue_color_signs"} & set(profile.get("intake", {})) \
            else "舌頭照片"
    no_text: PetProfile = {**profile, "owner_report": {}, "observations": {}}
    if "text_read" in profile:
        no_text["text_read"] = {"codes": [], "urgent": [], "soon": []}
    if reason in rule({**no_text, "intake": {}}):
        return "眼睛照片"
    return "問卷的回答" if reason in rule(no_text) else "你填寫的描述"


# 理由裡附帶的猜測（「，可能是胃扭轉」）改放在「可能的問題」，同一件事不講兩次
_GUESS = re.compile(r"(?:（公貓|，(?:可能是|需要先排除)).*$")


def _cite(ids: Iterable[str]) -> list[dict[str, str]]:
    return [dict(SOURCES[s]) for s in dict.fromkeys(ids)]


def _details(reasons: list[str], profile: PetProfile, rule: Rule, causes: list[Cause],
             table: list[Notes]) -> list[dict[str, Any]]:
    species, young = profile["pet"]["species"], _age_group(profile["pet"]) == "young"
    details = []
    for reason in reasons:
        cause = find_cause(causes, reason, species, young)
        if cause is None:
            log.warning("就醫理由沒有對應的可能問題：%s", reason)
        notes = find_notes(table, reason, species, young)
        details.append({
            "finding": _GUESS.sub("", reason), "basis": _basis(reason, profile, rule),
            "possible": cause.possible if cause else "", "why": cause.why if cause else "",
            "advice": ADVICE.get(reason, ""),
            "care": notes.care if notes else "",
            "details": [{"name": d.name, "text": d.text, "sources": _cite(d.sources)} for d in notes.details] if notes else [],
            "sources": _cite([*(cause.sources if cause else ()), *(notes.care_sources if notes else ())]),
        })
    return details


def urgent_details(reasons: list[str], profile: PetProfile) -> list[dict[str, Any]]:
    """立刻就醫每個理由的發現、依據、可能的問題。對照表見 urgent_causes.py。"""
    return _details(reasons, profile, red_flags, CAUSES, URGENT_NOTES)


def soon_details(reasons: list[str], profile: PetProfile) -> list[dict[str, Any]]:
    """近期看診的同一份資料。對照表見 soon_causes.py。"""
    return _details(reasons, profile, visit_soon, SOON_CAUSES, SOON_NOTES)


def soon_line(d: dict[str, Any]) -> str:
    possible = f"。可能的問題：{d['possible']}。{d['why']}" if d["possible"] else ""
    return f"{d['finding']}（依據：{d['basis']}）{possible}{d['care']}"


def _warning(d: dict[str, Any]) -> str:
    possible = f"可能的問題：{d['possible']}。{d['why']}" if d["possible"] else ""
    return f"{d['finding']}（依據：{d['basis']}）：請盡快帶寵物就醫。{possible}{d['care']}{d['advice']}"


def referral_result(reasons: list[str], profile: PetProfile) -> dict[str, Any]:
    from petrag.output_guard import DISCLAIMER
    details = urgent_details(reasons, profile)
    return {
        "status": "referral",
        "health_status": {"summary": "資料中出現需要盡快就醫的狀況，這次不提供飲食建議與商品推薦。",
                          "patterns": []},
        "diet_advice": [],
        "products": [],
        "warnings": [_warning(d) for d in details],     # 純文字報告和 demo 頁用
        "urgent": details,                              # 報告頁用
        "disclaimer": DISCLAIMER,
    }
