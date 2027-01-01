"""就醫提示的規則，在呼叫 LLM 之前先檢查。分兩級（獸醫系建議，Alan 2026-12-27 同意）：

- red_flags()：立刻就醫。有任何一項就只提示就醫，不給飲食建議和商品。
- visit_soon()：近期看診。照常給建議和商品，報告最後提醒安排看診。
問卷只問療養建議需要的資訊，不為了篩急症另外開題（Alan 2026-12-27）；
答案、飼主文字或照片剛好看得出來時才攔。飼主沒提到的就抓不到。

- reminders()：飼主對關鍵題目選了「不確定」，不攔，報告最上面請飼主再確認。

red_flags() 有七種規則，任一種命中就算：
1. CODE_RULES：看 profile["intake"] 的問卷代碼（夥伴的 general-intake-v1 問卷，questions.mjs）。
2. LIMITS：看 profile["intake"] 的嘔吐天數、24 小時嘔吐次數，以及拒食時多久沒進食，依年齡層套不同標準。
3. RULES、CAT_LITTER_BOX、URGENT_TEXT：關鍵字比對 owner_report 和 observations 的文字。
   owner_report.history 除外：那是過去的病史，例如「三年前誤食巧克力」不代表現在要就醫。
4. PHOTO_RULES：看 profile["photo_signs"] 的眼睛照片特徵代碼。
5. _tongue_level：舌頭照片偏紫或蒼白時，配合飼主的追問回答判斷；也可能只到近期看診。
6. _watery_stool：水樣便平常是近期看診，未滿 1 歲、同時嘔吐或精神變差時才是立刻就醫。
7. EYE_TEXT：飼主文字寫到眼睛瞇眼、混濁或流血，和照片看到一樣處理。
"""
from __future__ import annotations

import logging
import re
from typing import Any, Callable, Iterable

from petrag.product_filter import group_stage, life_stage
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
EYE_BLEEDING = "眼睛流血"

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
}

# 問卷選項題所有已知的代碼（vomiting 是舊問卷的題目）。收到清單外的代碼會記 warning，避免對方改名後紅旗悄悄失效。
KNOWN_CODES: dict[str, set[str]] = {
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


# 獸醫系清單上的急症，飼主用文字描述同一件事：(規則, 理由)。和 URGENT_TEXT 一樣會排除「沒有抽搐」這類否定。
# 玩完、運動完喘很正常，不攔；熱天或悶車後喘由 URGENT_TEXT 的中暑處理。
_BLOOD = r"(?:有血|帶血|見血|出血|血絲)(?!糖|壓)"
_RED = r"(?:液|尿)?的?(?:顏色)?(?:有點|偏|是|很|呈現?|變得?|變成)*(?:粉紅|紅)(?![疹腫])"
_BLACK = r"的?(?:顏色)?(?:有點|偏|是|很|呈現?|變得?|變成)*黑(?!名|眼)"
_POOP = r"(?:大便|便便|糞便|排便)"
RULES: list[tuple[re.Pattern[str], str]] = [(re.compile(p), reason) for p, reason in [
    (rf"血便|便血|黑便|柏油便|拉血|{_POOP}{_near(4)}{_BLOOD}|{_POOP}{_BLACK}", STOOL_BLOOD),
    (rf"血尿|尿血|(?:尿|小便){_near(4)}{_BLOOD}|(?:尿|小便){_RED}", BLOODY_URINE),
    (rf"吐血|嘔血|吐{_near(4)}{_BLOOD}", "嘔吐物帶血"),
    (r"呼吸困難|[張開][口嘴]呼吸|喘不過氣|呼吸急促"
     r"|(?<!玩到)(?<!玩完)(?<!跑到)(?<!跑完)(?<!運動後)(?<!運動完)(?:一直|不停地?|持續)在?喘", BREATHING),
    (r"抽搐|痙攣|癲癇(?!藥)", "抽搐或痙攣"),
    (r"昏迷|昏倒|叫不醒|癱軟", "意識不清或無力癱軟"),
    (r"無法排尿|尿不出|排不出尿|完全沒尿", "無法排尿（公貓尤其危險，可能是尿道阻塞）"),
    (r"持續嘔吐|一直吐|嘔吐不止|吐個?不停|吐了一?整[天晚]", VOMITING),
]]

# 東西的名稱要和「吃了、舔到、吞了」一起出現才算，「零食裡沒有巧克力」「吃了葡萄糖胺」不算。
_ATE = r"(?:吃了|吃到|吃下|吃掉|吃進|偷吃|誤食|誤吞|吞了|吞下|吞到|吞掉|吞進|吞食)"
_LICKED = r"(?:舔到|舔了|喝到|喝了|咬到)"
_POISON = (r"(?:巧克力|葡萄(?!糖|籽)|洋蔥|百合|木糖醇|老鼠藥|人用藥|人的藥|人吃的藥|普拿疼"
           r"|清潔劑|漂白水|消毒水|農藥|殺蟲劑)")
_OBJECT = (r"(?:異物|骨頭|(?:毛|縫|棉|塑膠|電)?線(?!蟲|上)|襪子|玩具|塑膠|橡皮筋|石頭|硬幣|電池|針(?!對)|鈕扣"
           r"|繩|布(?!丁)|魚鉤)")
_CHEMICAL = r"(?:清潔劑|漂白水|消毒水|農藥|殺蟲劑|化學品|鹽酸)"
_SPLASHED = r"(?:[沾噴濺潑碰淋踩]到|沾了|接觸)"
# 胃扭轉和中暑飼主不一定看得出來，所以從症狀推。「有點脹」「吃飽脹脹的」「偶爾乾嘔」留給療養分析，不攔。
_BLOATED = (rf"(?:肚子|腹部)(?:{_near(4)}(?:變硬|很硬|硬硬)"
            rf"|(?!{_near(2)}(?:有點|有一點|有些|微|稍|偶爾)){_near(4)}(?:(?<!鼓)鼓(?!鼓)|(?<!脹)脹(?![脹氣])|突然{_near(4)}[鼓脹]))")
_RETCHING = r"(?<!偶爾)(?<!偶爾會)(?<!有時)(?<!有時會)乾嘔(?![^。！？!?\n]{0,8}吐出毛球)|吐不出東西|想吐[又但卻]?(?:都|一直)?吐不出"
_HOT = r"(?:高溫|天氣很?熱|大熱天|悶熱|大太陽|太陽下|曬太陽|[悶關]在車)"
_OVERHEATED = r"(?:狂喘|一直喘|喘不停|喘個不停|大口喘|喘得很?(?:厲害|兇|嚴重)|[走站][路得]{0,2}不穩|搖搖晃晃|癱)"


def _taken(thing: str, verbs: str) -> str:
    """「吃了 X」「把 X 吞下去」「X 被牠吃掉」。"""
    return (rf"{verbs}{_near(6)}{thing}|把{_near(4)}{thing}{_near(4)}(?:吞|{verbs})"
            rf"|{thing}{_near(2)}被{_near(4)}(?:吞|{verbs})")


# 立刻就醫的文字描述：(規則, 理由)
URGENT_TEXT: list[tuple[re.Pattern[str], str]] = [(re.compile(p), reason) for p, reason in [
    (FASTING_TEXT.pattern, FASTING),
    (rf"{_RETCHING}|{_BLOATED}", GDV),
    (rf"中暑|熱衰竭|(?<!玩到)(?<!玩完)(?<!跑到)(?<!跑完)狂喘|瘋狂喘|喘{_near(1)}不停|濃稠{_near(1)}口水"
     rf"|體溫{_near(6)}4[0-3](?!\d)|{_HOT}[^。；！？;!?\n沒没無未]{{0,15}}?{_OVERHEATED}", HEATSTROKE),
    (rf"發紺|舌{_near(4)}突然{_near(4)}[紫藍]|突然{_near(4)}舌{_near(4)}[紫藍]|舌{_near(4)}[變發]{_near(2)}[紫藍]", BLUE_TONGUE),
    (rf"中毒(?!會)|{_taken(_POISON, f'(?:{_ATE}|{_LICKED})')}|(?<![不沒没能可要以給會讓敢])吃{_near(4)}{_POISON}", TOXIC),
    (rf"{_taken(_OBJECT, _ATE)}|吞{_near(2)}異物", FOREIGN_BODY),
    (rf"被{_near(4)}撞|撞到(?:車|頭)|車禍|墜樓|摔[下落傷]|從{_near(6)}(?:摔|跌[下落])|高處{_near(3)}[摔掉跌]"
     r"|重擊|(?:受到|發生|遭到|嚴重)碰撞|碰撞[到後了]", TRAUMA),
    (rf"{_CHEMICAL}{_near(4)}{_SPLASHED}|{_SPLASHED}{_near(6)}{_CHEMICAL}", CHEMICAL),
    (rf"不敢[著着碰踩踏落]地|[腳腿]{_near(4)}(?:懸空|不[著着]地)|拖行|拖[著着]{_near(2)}[腳腿]|[腳腿]{_near(3)}拖[著着]"
     rf"|痛[到得]{_near(2)}叫", LAMENESS),
]]

# 飼主文字寫到的眼睛狀況：(對應的照片特徵, 規則, 理由)。照片已經看到同一件事時不重複列。
# 只看飼主的文字，不看照片轉成的文字，那裡會列出「看不清楚：混濁」。
_EYE = rf"眼(?!藥|屎|{_near(4)}[毛淚]|{_near(3)}分泌)"
_COZY = r"(?:舒服|享受|開心|撒嬌|想睡|快睡|愛睏|睡覺|曬太陽|摸摸|被摸|摸頭)"      # 放鬆時瞇眼很正常
EYE_TEXT: list[tuple[set[str], re.Pattern[str], str]] = [(signs, re.compile(p), reason) for signs, p, reason in [
    ({"squinting"}, rf"(?:瞇{_near(3)}眼|{_EYE}{_near(4)}瞇)(?!{_near(8)}{_COZY})|{_EYE}{_near(6)}睜不開",
     "眼睛瞇眼或睜不開，可能是眼睛疼痛或角膜受傷"),
    ({"cloudiness"}, rf"{_EYE}{_near(6)}(?:混濁|霧)|混濁{_near(3)}眼", "眼睛混濁，需要先排除角膜或眼內急症"),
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
    (rf"眼屎|眼{_near(3)}分泌物", EYE_DISCHARGE),
    (r"跛|一拐一拐|瘸", LIMP),
    (r"軟便", SOFT_STOOL),
]]
_ATE_BY_MISTAKE = re.compile("誤食")
WATERY_TEXT = re.compile(r"水樣便|水便|拉水")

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


def _owner_text(profile: PetProfile) -> str:
    return "\n".join(_texts({k: v for k, v in profile.get("owner_report", {}).items() if k != "history"}))


def _current_text(profile: PetProfile) -> str:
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
    intake = profile.get("intake", {})
    reasons = _graded(profile, text, "soon")
    reasons += [reason for question, code, reason in SOON_CODES if code in (intake.get(question) or [])]
    reasons += [reason for sign, reason in SOON_PHOTO_RULES.items() if sign in profile.get("photo_signs", [])]
    reasons += _eye_text(profile, EYE_SOON_TEXT, _NOT_SOON)
    reasons += [reason for pattern, reason in SOON_TEXT if _mentions(pattern, text, _NOT_SOON)]
    if BLOODY_EYE in reasons:
        reasons = [r for r in reasons if r != EYE_DISCHARGE]
    return list(dict.fromkeys(reasons))


def reminders(profile: PetProfile) -> list[str]:
    return [note for question, note in UNSURE_NOTES.items() if question in profile.get("unsure", [])]


def red_flags(profile: PetProfile) -> list[str]:
    species = profile["pet"]["species"]
    text = _current_text(profile)
    reasons = _code_flags(species, profile.get("intake", {}))
    reasons += _limit_flags(profile["pet"], profile.get("intake", {}))
    reasons += [reason for pattern, reason in RULES if _mentions(pattern, text, _NOT_URGENT)]
    reasons += [reason for pattern, reason in URGENT_TEXT if _mentions(pattern, text, _NOT_URGENT)]
    if HEATSTROKE in reasons and BREATHING in reasons:       # 熱天一直喘：講的是同一件事
        reasons.remove(BREATHING)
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
