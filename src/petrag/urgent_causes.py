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
    # 症狀詳細說明（symptom_details.py）與新增的急症用
    **{key: {"name": "Cornell Feline Health Center：" + title, "url": "https://www.vet.cornell.edu/departments-centers-and-institutes/cornell-feline-health-center/health-information/feline-health-topics/" + path} for key, title, path in [
        ("cat-vestibular", "貓前庭症候群", "vestibular-syndrome"),
        ("cat-blind", "貓突然失明", "sudden-blindness"),
        ("cat-cornea", "貓角膜潰瘍", "corneal-ulcers"),
        ("cat-dental", "貓的牙齒疾病", "feline-dental-disease"),
        ("cat-uri", "貓呼吸道感染", "respiratory-infections"),
    ]},
    **{key: {"name": "Cornell Riney Canine Health Center：" + title, "url": "https://www.vet.cornell.edu/departments-centers-and-institutes/riney-canine-health-center/" + path} for key, title, path in [
        ("dog-pyometra", "狗子宮蓄膿", "canine-health-topics/pyometra"),
        ("tracheal", "狗氣管塌陷", "canine-health-topics/tracheal-collapse"),
        ("myelopathy", "狗退化性脊髓病變", "canine-health-topics/degenerative-myelopathy"),
        ("dog-dental", "狗的牙齒疾病", "canine-health-information/dental-disease-and-home-dental-care"),
        ("dog-birth", "狗難產", "canine-health-information/dystocia-dogs-understanding-difficult-births"),
    ]},
    **{key: {"name": "VCA Animal Hospitals：" + title, "url": "https://vcahospitals.com/know-your-pet/" + path} for key, title, path in [
        ("dog-vestibular", "狗前庭疾病", "vestibular-disease-in-dogs"),
        ("dog-ataxia", "狗走路不穩", "ataxia-in-dogs"),
        ("dog-jaundice", "狗黃疸", "icterus-or-jaundice-in-dogs"),
        ("cat-jaundice", "貓黃疸", "icterus-or-jaundice-in-cats"),
        ("dog-allergy", "狗嚴重過敏反應", "anaphylaxis-in-dogs"),
        ("dog-sting", "狗被蟲叮咬", "first-aid-for-insect-stings-in-dogs"),
        ("cat-sting", "貓被蟲叮咬", "first-aid-for-insect-stings-in-cats"),
        ("cat-pupil", "貓瞳孔大小不一", "anisocoria-in-cats"),
        ("dog-pupil", "狗瞳孔大小不一", "anisocoria-in-dogs"),
        ("cat-emergency", "貓的急症與急救", "emergencies-in-cats"),
        ("temperature", "量寵物體溫", "taking-your-pets-temperature"),
        ("dog-fever", "狗不明原因發燒", "fever-of-unknown-origin-in-dogs"),
        ("cat-fever", "貓不明原因發燒", "fever-of-unknown-origin-for-cats"),
        ("low-sugar", "低血糖", "testing-for-low-blood-sugar"),
        ("weakness", "虛弱無力", "testing-for-weakness"),
        ("breathing-rate", "在家數呼吸次數", "home-breathing-rate-evaluation"),
        ("cat-cough", "貓咳嗽與氣喘", "coughing-in-cats"),
        ("cat-acetaminophen", "貓普拿疼中毒", "acetaminophen-toxicity-in-cats"),
        ("thirst", "喝水和尿量變多", "testing-for-increased-thirst-and-urination"),
    ]},
    "seizure": {"name": "ACVIM 共識 (2024)：貓狗癲癇重積與叢集發作",
      "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10800221/"},
    "gdv-study": {"name": "英國急診研究 (2017)：狗胃扭轉的存活率",
      "url": "https://pubmed.ncbi.nlm.nih.gov/28833166/"},
    "gdv": {"name": "Merck Veterinary Manual：狗胃擴張與胃扭轉",
      "url": "https://www.msdvetmanual.com/digestive-system/diseases-of-the-stomach-and-intestines-in-small-animals/gastric-dilation-and-volvulus-in-small-animals"},
    "dog-gdv": {"name": "Cornell Riney Canine Health Center：狗胃扭轉",
      "url": "https://www.vet.cornell.edu/departments-centers-and-institutes/riney-canine-health-center/canine-health-topics/gastric-dilatation-volvulus-gdv-or-bloat"},
    "dog-belly": {"name": "VCA Animal Hospitals：狗肚子變大",
      "url": "https://vcahospitals.com/know-your-pet/testing-for-abdominal-enlargement-in-dogs"},
    "cat-belly": {"name": "VCA Animal Hospitals：貓肚子變大",
      "url": "https://vcahospitals.com/spring-creek/know-your-pet/testing-for-abdominal-enlargement-in-cats"},
    "dog-gag": {"name": "American Kennel Club：狗乾嘔",
      "url": "https://www.akc.org/expert-advice/health/gagging-in-dogs/"},
    "cat-gag": {"name": "PetMD：貓乾嘔",
      "url": "https://petmd.com/cat/symptoms/cat-gagging"},
    "clot-study": {"name": "Borgeat 等 (2014)：250 隻貓的動脈血栓",
      "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC4895537/"},
    "heat-study": {"name": "英國研究 (2020)：狗的中暑",
      "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC7303136/"},
    "cooling": {"name": "英國研究 (2023)：狗中暑的降溫方式",
      "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10385239/"},
    "highrise": {"name": "貓墜樓研究：119 例 (1998–2001)",
      "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC10822212/"},
    "lily": {"name": "美國食品藥物管理局 (FDA)：百合與貓",
      "url": "https://www.fda.gov/animal-veterinary/animal-health-literacy/lovely-lilies-and-curious-cats-dangerous-combination"},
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
        ("proptosis", "眼球脫出",
         "emergency-medicine-and-critical-care/ophthalmic-emergencies-in-small-animals/proptosis-in-small-animals"),
        ("retina", "視網膜剝離",
         "emergency-medicine-and-critical-care/ophthalmic-emergencies-in-small-animals/retinal-detachment-in-small-animals"),
        ("bite", "咬傷等傷口的處理",
         "emergency-medicine-and-critical-care/wound-management/management-of-specific-wounds-in-small-animals"),
        ("first-aid", "狗貓急救",
         "special-pet-topics/emergencies/what-to-do-in-a-dog-or-cat-emergency"),
        ("electric", "雷擊與觸電",
         "special-pet-topics/emergencies/lightning-strike-and-electrocution"),
        ("otc", "人用止痛藥中毒",
         "special-pet-topics/poisoning/poisoning-from-human-over-the-counter-drugs"),
        ("rodenticide", "抗凝血老鼠藥中毒",
         "toxicology/rodenticide-poisoning/anticoagulant-rodenticide-poisoning-in-animals"),
        ("onion", "大蒜與洋蔥中毒",
         "toxicology/food-hazards/garlic-and-onion-allium-spp-toxicosis-in-animals"),
        ("snake", "蛇咬傷",
         "toxicology/snakebite/snakebites-in-animals"),
        ("cold", "冬天的失溫與防凍劑",
         "news/editorial/2025/01/15/15/23/keeping-pets-safe-during-cold-winter-months"),
        ("heart", "心臟衰竭",
         "circulatory-system/heart-failure-in-dogs-and-cats/heart-failure-in-dogs-and-cats"),
        ("dog-anemia", "狗貧血",
         "dog-owners/blood-disorders-of-dogs/anemia-in-dogs"),
        ("cat-anemia", "貓貧血",
         "cat-owners/blood-disorders-of-cats/anemia-in-cats"),
        ("dog-paralysis", "狗的腳癱瘓",
         "dog-owners/brain-spinal-cord-and-nerve-disorders-of-dogs/leg-paralysis-in-dogs"),
        ("cat-spine", "貓的脊椎疾病",
         "cat-owners/brain-spinal-cord-and-nerve-disorders-of-cats/disorders-of-the-spinal-column-and-cord-in-cats"),
        ("cat-nerve", "貓的神經疾病",
         "cat-owners/brain,-spinal-cord,-and-nerve-disorders-of-cats/disorders-of-the-peripheral-nerves-in-cats"),
        ("cat-allergy", "貓嚴重過敏反應",
         "cat-owners/immune-disorders-of-cats/disorders-involving-anaphylactic-reactions-type-i-reactions-atopy-in-cats"),
        ("birth", "貓狗難產",
         "reproductive-system/reproductive-diseases-of-the-female-small-animal/dystocia-in-small-animals"),
        ("cat-repro", "母貓的生殖疾病",
         "cat-owners/reproductive-disorders-of-cats/reproductive-disorders-of-female-cats"),
        ("rectal", "直腸脫出",
         "digestive-system/diseases-of-the-rectum-and-anus/rectal-prolapse-in-animals"),
    ]},
}

_NOT_EATING = r"完全不吃|沒有進食"
_VOMITING = r"^持續嘔吐|反覆嘔吐|天以上嘔吐|內嘔吐 \d+ 次"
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
    (r"發白、發紫", "貧血、失血、休克或嚴重缺氧", "發白常是失血或貧血，發紫常是心臟、肺或呼吸道的問題，都可能很快惡化。", ("triage", "emergency")),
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
    (r"被撞(?!、摔下)", "內出血、內臟破裂、骨折或頭部受傷", "有些傷要到 48 小時內才會出現症狀。", ("emergency",)),
    (r"化學品", "化學灼傷或角膜潰瘍", "表面看起來不嚴重，也可能已經傷到深處。", ("corrosive",)),
    (r"不敢著地", "骨折、關節受傷，或血栓堵住後腿的血管", "血栓多半和心臟病有關，後腳會很痛而且冰冷。", ("joint", "clot"), "cat"),
    (r"不敢著地", "骨折、韌帶或關節受傷，或椎間盤突出", "椎間盤突出壓迫脊髓時，太晚處理可能無法恢復。", ("joint", "disc")),

    # 2027-01-02 補上的急症
    (r"站不起來|癱瘓", "動脈血栓、脊椎受傷，或嚴重的貧血、心臟病", "血栓會讓後腳突然很痛而且冰冷，要馬上處理。", ("clot", "cat-spine", "weakness"), "cat"),
    (r"站不起來|癱瘓", "椎間盤突出、脊髓梗塞、受傷，或嚴重的貧血、心臟病", "脊髓被壓迫時，太晚處理可能無法恢復。", ("disc", "dog-paralysis", "weakness")),
    (r"走路歪斜", "平衡系統（前庭）的問題、中耳或內耳感染，或腦部疾病、中毒", "多數會慢慢好，但一開始分不出是不是嚴重的原因，要先檢查。",
     ("cat-vestibular", "cold"), "cat"),
    (r"走路歪斜", "平衡系統（前庭）的問題、中耳或內耳感染，或脊髓、腦部疾病、中毒", "多數會慢慢好，但一開始分不出是不是嚴重的原因，要先檢查。",
     ("dog-vestibular", "dog-ataxia")),
    (r"發黃", "肝臟疾病、膽管阻塞，或紅血球被大量破壞", "黃疸代表身體裡已經有別的疾病，有些會致命，要盡快找出原因。", ("cat-jaundice",), "cat"),
    (r"發黃", "紅血球被大量破壞、肝臟疾病或膽管阻塞", "黃疸代表身體裡已經有別的疾病，有些會致命，要盡快找出原因。", ("dog-jaundice",)),
    (r"眼球突出|突然看不見", "眼球脫出、視網膜剝離或青光眼", "拖越久，視力越難恢復，眼球也可能保不住。", ("proptosis", "retina", "glaucoma")),
    (r"瞳孔不一樣大", "角膜受傷、青光眼、眼睛內部發炎，或腦部、神經的問題", "突然發生時是急症，可能永久失明。", ("cat-pupil",), "cat"),
    (r"瞳孔不一樣大", "角膜受傷、青光眼、眼睛內部發炎，或腦部、神經的問題", "突然發生時是急症，可能永久失明。", ("dog-pupil",)),
    (r"臉部突然腫脹", "過敏反應，嚴重時是過敏性休克", "可能很快影響呼吸，過敏性休克會致命。", ("cat-allergy", "cat-sting"), "cat"),
    (r"臉部突然腫脹", "過敏反應，嚴重時是過敏性休克", "可能很快影響呼吸，過敏性休克會致命。", ("dog-allergy", "dog-sting")),
    (r"生產不順", "難產，例如子宮收縮無力、胎兒太大或胎位不正", "卡住的小貓很快就會死亡，媽媽也有危險。", ("birth", "cat-repro"), "cat"),
    (r"生產不順", "難產，例如子宮收縮無力、胎兒太大或胎位不正", "拖延會危及幼犬和媽媽。", ("dog-birth", "birth")),
    (r"陰部流膿", "子宮蓄膿（子宮感染積膿）", "可能很快休克、死亡，是急症。", ("cat-repro",), "cat"),
    (r"陰部流膿", "子宮蓄膿（子宮感染積膿）", "沒有治療可能致命，是急症。", ("dog-pyometra",)),
    (r"體溫過低", "受寒失溫、休克或嚴重疾病", "體溫太低會讓休克更嚴重，幼年、年長和體型小的貓狗風險較高。", ("cold", "triage")),
    (r"發燒", "感染，也可能是發炎、腫瘤或中暑", "體溫超過 41°C 可能傷到腦部和凝血功能。", ("cat-fever", "temperature"), "cat"),
    (r"發燒", "感染，也可能是免疫疾病、腫瘤或中暑", "體溫超過 41°C 可能傷到腦部和凝血功能。", ("dog-fever", "temperature")),
    (r"吐血、咳血或流血不止", "外傷出血、腸胃潰瘍，或老鼠藥中毒等凝血問題", "大量失血會造成休克。", ("first-aid", "ulcer", "rodenticide", "emergency")),
    (r"被撞、摔下、被咬、觸電或燒燙傷", "內出血、骨折、深層傷口，或肺部受傷", "表面看起來不嚴重，裡面也可能受傷，有些傷要到 48 小時內才會出現症狀。",
     ("emergency", "bite", "electric")),
    (r"被動物咬傷", "深層組織或內臟受傷、傷口感染化膿", "皮膚上可能只有小洞，主要的傷常在底下。", ("bite",)),
    (r"被蛇咬", "蛇毒中毒，或嚴重過敏反應", "蛇毒一進入身體就開始作用，傷害可能無法恢復。", ("snake", "cat-sting", "dog-sting")),
    (r"觸電", "肺部積水（觸電、溺水都可能）、口腔灼傷，或大面積、深層的燒燙傷", "表面看起來輕微，之後也可能惡化或休克。", ("electric", "triage", "first-aid")),
    (r"直腸脫出", "嚴重腹瀉、腸炎、腸道寄生蟲，或一直用力排便造成", "脫出的組織會腫脹、壞死，要盡早復位。", ("rectal",)),

    (r"眼睛流血|外傷或出血", "眼球或角膜受傷、眼睛內部出血", "眼睛受傷可能影響視力，有些傷從外面看不出來。", ("uveitis", "cornea", "emergency")),
    (r"瞇眼|混濁", "角膜受傷或潰瘍、青光眼，或眼睛內部發炎", _EYE_WHY, ("cornea", "glaucoma", "uveitis")),
]]


def find_cause(causes: list[Cause], reason: str, species: str, young: bool) -> Cause | None:
    return next((c for c in causes if c.reason.search(reason) and c.species in (None, species)
                 and (young or not c.young)), None)
