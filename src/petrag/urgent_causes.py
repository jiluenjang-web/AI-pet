"""立刻就醫的理由 → 可能是什麼問題、為什麼不能等、出處。近期看診的在 soon_causes.py，出處共用這裡的 SOURCES。

固定對照表，不經過 LLM：急症只能說有出處的內容。都是「可能」，不是診斷，獸醫系還沒看過。
知識庫（data/kb）有的急症引用知識庫，id 列在出處後面；知識庫沒有的查 Merck、VCA 這類獸醫手冊，
2027-01-02 逐頁看過。改內容時出處要一起改，新增急症理由時這裡也要加，tests/test_causes.py 會檢查。
"""
from __future__ import annotations

import re
from typing import NamedTuple, TypedDict


class Source(TypedDict):
    name: str
    url: str


class Cause(NamedTuple):
    reason: re.Pattern[str]      # 比對 red_flags() 回傳的理由
    possible: str
    why: str
    sources: tuple[str, ...]     # SOURCES 的代號
    species: str | None = None   # None 表示貓狗都適用
    young: bool = False          # True 表示只適用未滿 1 歲


_MERCK, _MERCK_URL = "Merck Veterinary Manual：", "https://www.merckvetmanual.com/"
_CASE = "Case 等 (2011). Canine and Feline Nutrition 第 3 版："
SOURCES: dict[str, Source] = {
    # 知識庫已有的內容
    "B-case-009": {"name": _CASE + "尿石症", "url": ""},
    "B-case-026": {"name": _CASE + "胃擴張扭轉", "url": ""},
    "B-case-037": {"name": _CASE + "貓脂肪肝", "url": ""},
    "B-case-050": {"name": _CASE + "大蒜與洋蔥", "url": ""},
    "B-cornell-004": {"name": "Cornell Feline Health Center：貓的下泌尿道疾病",
                      "url": "https://www.vet.cornell.edu/departments-centers-and-institutes/cornell-feline-health-center/"
                             "health-information/feline-health-topics/feline-lower-urinary-tract-disease"},
    # 知識庫沒有、另外查的獸醫手冊
    "cat-anorexia": {"name": "Cornell Feline Health Center：貓不吃東西",
                     "url": "https://www.vet.cornell.edu/departments-centers-and-institutes/cornell-feline-health-center/"
                            "health-information/feline-health-topics/anorexia"},
    "B-case-004": {"name": _CASE + "異位性皮膚炎", "url": ""},
    "B-case-005": {"name": _CASE + "食物不良反應", "url": ""},
    "B-case-095": {"name": _CASE + "牙周病與口臭", "url": ""},
    "B-case-101": {"name": _CASE + "骨關節炎", "url": ""},
    "cat-diarrhea": {"name": "Cornell Feline Health Center：貓腹瀉",
                     "url": "https://www.vet.cornell.edu/departments-centers-and-institutes/cornell-feline-health-center/"
                            "health-information/feline-health-topics/diarrhea"},
    "dog-diarrhea": {"name": "Cornell Riney Canine Health Center：狗腹瀉",
                     "url": "https://www.vet.cornell.edu/departments-centers-and-institutes/riney-canine-health-center/"
                            "canine-health-topics/diarrhea"},
    "dog-anorexia": {"name": "VCA Animal Hospitals：狗不吃東西",
                     "url": "https://vcahospitals.com/know-your-pet/anorexia-in-dogs"},
    **{key: {"name": _MERCK + title, "url": _MERCK_URL + path} for key, title, path in [
        ("obstruction", "泌尿道阻塞", "urinary-system/noninfectious-diseases-of-the-urinary-system-in-small-animals/"
                                 "obstructive-uropathy-in-dogs-and-cats"),
        ("cystitis", "細菌性膀胱炎", "urinary-system/infectious-diseases-of-the-urinary-system-in-small-animals/"
                                "bacterial-cystitis-in-small-animals"),
        ("colitis", "大腸炎", "digestive-system/diseases-of-the-large-intestine-in-small-animals/colitis-in-small-animals"),
        ("gastritis", "胃炎", "digestive-system/diseases-of-the-stomach-in-small-animals/gastritis-in-small-animals"),
        ("ulcer", "腸胃潰瘍", "digestive-system/diseases-of-the-stomach-in-small-animals/"
                           "gastrointestinal-ulcers-in-small-animals"),
        ("dog-gut", "狗的腸胃疾病", "dog-owners/digestive-disorders-of-dogs/disorders-of-the-stomach-and-intestines-in-dogs"),
        ("dog-vomiting", "狗嘔吐", "dog-owners/digestive-disorders-of-dogs/vomiting-in-dogs"),
        ("cat-vomiting", "貓嘔吐", "cat-owners/digestive-disorders-of-cats/vomiting-in-cats"),
        ("dog-digestive", "狗的消化疾病", "dog-owners/digestive-disorders-of-dogs/introduction-to-digestive-disorders-of-dogs"),
        ("parvo", "犬小病毒", "digestive-system/infectious-diseases-of-the-gastrointestinal-tract-in-small-animals/"
                          "canine-parvovirus-infection-parvoviral-enteritis-in-dogs"),
        ("panleukopenia", "貓瘟", "digestive-system/infectious-diseases-of-the-gastrointestinal-tract-in-small-animals/"
                                "feline-panleukopenia"),
        ("gut-block", "腸胃道阻塞", "digestive-system/surgical-problems-of-the-gastrointestinal-tract-in-small-animals/"
                               "gastrointestinal-obstruction-in-small-animals"),
        ("triage", "急診檢傷", "emergency-medicine-and-critical-care/evaluation-and-initial-treatment-of-small-animal-"
                           "emergency-patients/initial-triage-and-resuscitation-of-small-animal-emergency-patients"),
        ("emergency", "狗貓急診", "special-pet-topics/emergencies/evaluation-and-initial-treatment-of-dog-and-cat-emergencies"),
        ("epilepsy", "癲癇與抽搐", "nervous-system/epilepsy-in-small-animals/epilepsy-in-small-animals"),
        ("heat", "夏天的中暑", "news/editorial/2025/05/28/17/27/protecting-pets-during-hot-summer-months"),
        ("food", "有毒的食物", "special-pet-topics/poisoning/food-hazards"),
        ("plants", "有毒的植物", "special-pet-topics/poisoning/plants-poisonous-to-animals"),
        ("corrosive", "腐蝕性化學品", "toxicology/toxicoses-from-household-hazards/toxicoses-from-corrosive-agents-in-animals"),
        ("joint", "關節外傷", "musculoskeletal-system/arthropathies-and-related-disorders-in-small-animals/"
                          "joint-trauma-in-dogs-and-cats"),
        ("disc", "狗的脊椎疾病", "dog-owners/brain-spinal-cord-and-nerve-disorders-of-dogs/"
                            "disorders-of-the-spinal-column-and-cord-in-dogs"),
        ("clot", "動脈血栓", "circulatory-system/various-cardiovascular-diseases-in-dogs-and-cats/"
                         "arterial-thromboembolism-in-dogs-and-cats"),
        ("cornea", "狗的角膜疾病", "dog-owners/eye-disorders-of-dogs/disorders-of-the-cornea-in-dogs"),
        ("glaucoma", "急性青光眼", "emergency-medicine-and-critical-care/ophthalmic-emergencies-in-small-animals/"
                              "acute-glaucoma-in-small-animals"),
        ("itch", "皮膚搔癢", "integumentary-system/integumentary-system-introduction/pruritus-in-animals"),
        ("dog-hair", "狗掉毛", "dog-owners/skin-disorders-of-dogs/hair-loss-alopecia-in-dogs"),
        ("cat-hair", "貓掉毛", "cat-owners/skin-disorders-of-cats/hair-loss-alopecia-in-cats"),
        ("ear", "外耳炎", "ear-disorders/otitis-externa/otitis-externa-in-animals"),
        ("nose", "鼻炎與鼻竇炎", "respiratory-system/respiratory-diseases-of-small-animals/rhinitis-and-sinusitis-in-dogs-and-cats"),
        ("conjunctiva", "結膜疾病", "eye-diseases-and-disorders/ophthalmology/the-conjunctiva-in-animals"),
        ("arthritis", "骨關節炎", "musculoskeletal-system/osteoarthritis-in-dogs-and-cats/osteoarthritis-in-dogs-and-cats"),
        ("uveitis", "葡萄膜炎", "emergency-medicine-and-critical-care/ophthalmic-emergencies-in-small-animals/"
                            "anterior-uveitis-in-small-animals"),
        ("female", "母狗的生殖疾病", "dog-owners/reproductive-disorders-of-dogs/reproductive-disorders-of-female-dogs"),
        ("prolapse", "直腸脫出", "digestive-system/diseases-of-the-rectum-and-anus/rectal-prolapse-in-animals"),
    ]},
    "avma": {"name": "美國獸醫學會（AVMA）：13 種需要立刻就醫的狀況",
             "url": "https://www.avma.org/public/EmergencyCare/Pages/animal-emergencies.aspx"},
    **{key: {"name": "VCA Animal Hospitals：" + title, "url": "https://vcahospitals.com/know-your-pet/" + path}
       for key, title, path in [
           ("temperature", "量寵物的體溫", "taking-your-pets-temperature"),
           ("jaundice", "狗的黃疸", "icterus-or-jaundice-in-dogs"),
           ("anisocoria", "狗的瞳孔大小不一", "anisocoria-in-dogs"),
           ("insect", "狗的蚊蟲叮咬反應", "insect-bite-reaction-in-dogs"),
       ]},
}

_NOT_EATING = r"完全不吃|沒有進食"
_VOMITING = r"^持續嘔吐|天以上嘔吐|內嘔吐 \d+ 次"
_DEHYDRATES = "一直吐或拉會脫水，嚴重時可能休克。"
_EYE_WHY = "這幾種都會痛或讓眼睛變混濁，其中青光眼可能造成無法恢復的失明。"

# 由上往下找，第一個符合的就用：特定物種、幼年的要排在通用的前面。
CAUSES: list[Cause] = [Cause(re.compile(p), *rest) for p, *rest in [
    (r"排尿費力|貓砂盆|無法排尿", "尿道阻塞、泌尿道結石或膀胱發炎",
     "尿完全排不出來時，一兩天內就可能有生命危險。", ("B-cornell-004", "B-case-009", "obstruction"), "cat"),
    (r"排尿費力|無法排尿", "尿道阻塞、泌尿道結石或膀胱發炎",
     "尿完全排不出來時，廢物會堆積在體內，很快就可能有生命危險。", ("B-case-009", "obstruction", "cystitis")),
    (r"血尿", "泌尿道結石或膀胱發炎", "如果結石堵住尿道，會變成急症。", ("B-cornell-004", "B-case-009", "cystitis"), "cat"),
    (r"血尿", "泌尿道結石或膀胱感染", "如果結石堵住尿道，會變成急症。", ("B-case-009", "cystitis", "obstruction")),

    (r"糞便帶血", "犬小病毒腸炎、腸胃發炎或出血", "幼犬感染小病毒會很快脫水，可能致命，疫苗沒打完的風險最高。",
     ("parvo", "dog-gut"), "dog", True),
    (r"糞便帶血", "急性出血性腸胃炎、大腸發炎或腸胃潰瘍", "黑色的便可能是胃或小腸出血，紅色的血常見於大腸發炎。",
     ("dog-gut", "dog-digestive", "colitis"), "dog"),
    (r"糞便帶血", "大腸發炎或腸胃出血", "出血的位置和原因要由獸醫檢查才知道。", ("colitis", "ulcer")),
    (r"嘔吐物帶血", "胃炎、腸胃潰瘍或腫瘤", "代表胃或腸可能正在出血。", ("gastritis", "ulcer")),

    (_VOMITING, "犬小病毒腸炎、吞入異物或其他腸胃疾病", "幼犬感染小病毒會很快脫水，可能致命，疫苗沒打完的風險最高。",
     ("parvo", "dog-vomiting", "gut-block"), "dog", True),
    (_VOMITING, "貓瘟、吞入異物或其他腸胃疾病", "幼貓感染貓瘟會很快脫水，可能致命，沒打疫苗的風險最高。",
     ("panleukopenia", "cat-vomiting", "gut-block"), "cat", True),
    (_VOMITING, "腸胃疾病、胰臟炎、腎臟或肝臟疾病，也可能是吞入異物", _DEHYDRATES,
     ("cat-vomiting", "gut-block"), "cat"),
    (_VOMITING, "腸胃疾病、胰臟炎、腎臟或肝臟疾病，也可能是吞入異物", _DEHYDRATES, ("dog-vomiting", "gut-block")),
    (r"水樣便", "犬小病毒腸炎或其他腸胃感染", "幼犬感染小病毒會很快脫水，可能致命，疫苗沒打完的風險最高。",
     ("parvo", "dog-digestive"), "dog", True),
    (r"水樣便", "貓瘟或其他腸胃感染、發炎", "幼貓感染貓瘟會很快脫水，可能致命，沒打疫苗的風險最高。",
     ("panleukopenia", "colitis"), "cat", True),
    (r"水樣便", "腸胃感染或發炎，也可能和腎臟、肝臟疾病有關", _DEHYDRATES, ("dog-digestive",), "dog"),
    (r"水樣便", "腸胃感染或發炎", _DEHYDRATES, ("colitis", "panleukopenia")),

    (_NOT_EATING, "脂肪肝、腎臟病、胰臟炎或牙齒疼痛", "貓完全不吃，只要一天就可能影響健康；不吃也會引發脂肪肝。",
     ("cat-anorexia", "B-case-037"), "cat"),
    (_NOT_EATING, "腸胃阻塞或潰瘍、腎臟病、感染，或嘴巴、身體疼痛", "完全不吃可能是嚴重疾病的徵兆，也容易脫水。",
     ("dog-anorexia",)),

    (r"呼吸困難", "心臟衰竭、肺炎、胸腔積水或呼吸道阻塞", "身體可能正在缺氧，狀況會很快變差。", ("triage",)),
    (r"藍紫色|偏紫", "嚴重缺氧或休克", "缺氧常和心臟、肺或呼吸道的問題有關，舌頭變色時通常已經不輕。", ("triage", "emergency")),
    (r"蒼白", "貧血或休克", "大量失血（包括看不到的體內出血）會讓舌頭和牙齦變白。", ("triage", "emergency")),
    (r"抽搐", "癲癇、低血糖、中毒，或腦部、肝臟疾病", "連續發作或停不下來時可能致命。", ("epilepsy",)),
    (r"意識不清", "休克、低血糖、中毒或腦部疾病", "這是最緊急的狀況之一，需要馬上處理。", ("triage", "emergency")),

    (r"乾嘔", "胃扭轉（胃脹大後扭轉）", "胃會壓迫血管造成休克，可能致命，大型、胸深的狗風險較高。", ("B-case-026",), "dog"),
    (r"乾嘔", "腸胃道阻塞，例如吞入異物", "阻塞可能讓腸子壞死、破裂。", ("gut-block", "cat-vomiting")),
    (r"高溫環境", "中暑", "體溫過高可能致命，幼年、年長、過重和短鼻的狗貓風險較高。", ("heat", "triage")),

    (r"有毒的東西", "中毒",
     "洋蔥會破壞紅血球，巧克力會影響心臟和神經，百合會造成貓腎衰竭。症狀可能過幾個小時才出現。",
     ("B-case-050", "food", "plants"), "cat"),
    (r"有毒的東西", "中毒",
     "洋蔥會破壞紅血球，巧克力會影響心臟和神經，葡萄可能造成腎衰竭，木糖醇會造成低血糖。症狀可能過幾個小時才出現。",
     ("B-case-050", "food")),
    (r"不能吃的東西", "腸胃道阻塞或穿孔", "線、繩這類細長的東西特別容易割破腸子。", ("gut-block",)),
    (r"誤食", "中毒或腸胃道阻塞", "症狀可能過一段時間才出現。", ("food", "gut-block")),
    (r"被撞", "內出血、內臟破裂、骨折或頭部受傷", "有些傷要到 48 小時內才會出現症狀。", ("emergency",)),
    (r"化學品", "化學灼傷或角膜潰瘍", "表面看起來不嚴重，也可能已經傷到深處。", ("corrosive",)),
    (r"不敢著地", "骨折、關節受傷，或血栓堵住後腿的血管", "血栓多半和心臟病有關，後腳會很痛而且冰冷。", ("joint", "clot"), "cat"),
    (r"不敢著地", "骨折、韌帶或關節受傷，或椎間盤突出", "椎間盤突出壓迫脊髓時，太晚處理可能無法恢復。", ("joint", "disc")),

    (r"眼睛流血|外傷或出血", "眼球或角膜受傷、眼睛內部出血", "眼睛受傷可能影響視力，有些傷從外面看不出來。", ("uveitis", "cornea", "emergency")),
    (r"瞇眼|混濁", "角膜受傷或潰瘍、青光眼，或眼睛內部發炎", _EYE_WHY, ("cornea", "glaucoma", "uveitis")),

    # 2027-01-02 新增的理由，先放簡短說明
    (r"反覆嘔吐", "腸胃疾病、胰臟炎、腎臟或肝臟疾病，也可能是吞入異物", _DEHYDRATES, ("cat-vomiting", "gut-block"), "cat"),
    (r"反覆嘔吐", "腸胃疾病、胰臟炎、腎臟或肝臟疾病，也可能是吞入異物", _DEHYDRATES, ("dog-vomiting", "gut-block")),
    (r"站不起來", "血栓堵住後腿的血管、脊椎受傷或極度虛弱", "突然不能走需要馬上檢查。", ("clot", "triage"), "cat"),
    (r"站不起來", "椎間盤突出、脊椎受傷或極度虛弱", "脊髓受壓迫時，太晚處理可能無法恢復。", ("disc", "triage")),
    (r"走路歪斜", "腦部、神經或內耳問題，也可能是中毒", "突然站不穩是需要就醫的警訊。", ("avma",)),
    (r"牙齦或舌頭發白", "貧血、休克或嚴重缺氧", "牙齦變色時通常已經不輕。", ("triage", "emergency")),
    (r"發黃", "黃疸，可能和肝臟、膽管疾病或紅血球被破壞有關", "發黃代表身體裡已經有其他疾病，要找出原因。", ("jaundice",)),
    (r"眼球突出", "眼球受傷、青光眼或眼睛內部疾病", "越早處理，越有機會保住視力。", ("avma", "glaucoma")),
    (r"瞳孔", "青光眼、眼睛內部發炎，或腦部、神經受傷", "突然發生時，立刻處理才能降低永久失明的機會。", ("anisocoria",)),
    (r"臉部突然腫脹", "蚊蟲叮咬或其他原因引起的過敏反應", "嚴重時會呼吸困難、過敏性休克。", ("insect",)),
    (r"生產不順", "胎兒太大、胎位不正或子宮收縮無力", "拖太久會危及媽媽和寶寶，可能需要剖腹。", ("female",)),
    (r"陰部流膿", "子宮蓄膿", "可能很快惡化成休克，甚至死亡。", ("female",)),
    (r"體溫過低", "受寒、休克或其他嚴重疾病", "體溫低於 37.2 度就算急症。", ("temperature", "triage")),
    (r"發燒到", "感染、發炎或中暑", "體溫高於 40 度就算急症。", ("temperature", "heat")),
    (r"吐血、咳血", "外傷、中毒，或腸胃、呼吸道出血", "大量失血會造成休克；流血超過 5 分鐘停不下來就要立刻就醫。", ("avma", "emergency")),
    (r"被動物咬傷", "深層傷口、感染或內部受傷", "咬傷的洞看起來小，裡面可能傷得很深。", ("emergency",)),
    (r"叮螫", "毒液中毒或過敏反應", "嚴重時會呼吸困難、休克。", ("emergency", "insect")),
    (r"^觸電", "燒燙傷、肺積水或呼吸道受傷", "觸電和溺水都可能造成肺積水，外表不一定看得出來。", ("triage", "emergency")),
    (r"直腸脫出", "嚴重腸炎、寄生蟲或直腸腫瘤，造成過度用力", "脫出的組織拖久了會壞死，可能要切除。", ("prolapse",)),
]]


def find_cause(causes: list[Cause], reason: str, species: str, young: bool) -> Cause | None:
    return next((c for c in causes if c.reason.search(reason) and c.species in (None, species)
                 and (young or not c.young)), None)
