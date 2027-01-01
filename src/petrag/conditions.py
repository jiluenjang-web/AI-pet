"""飼主寫到的慢性病、懷孕或處方飼料：這些情況一般商品不一定適合，要先問獸醫。

只找出飼主自己寫的，不判斷有沒有病。商品照樣列出（每份報告都要有商品），但提醒放在報告最前面和每個商品上。
"""
from __future__ import annotations

import re

from petrag.profile import PetProfile

PREGNANT = "懷孕或哺乳"
GENERIC = "獸醫確診過的疾病、重大外傷或手術"
_RULES: list[tuple[str, re.Pattern[str]]] = [(name, re.compile(p)) for name, p in [
    ("腎臟病", r"腎(?:臟)?(?:病|衰竭|不好|指數|功能|有問題|炎|結石|萎縮)|慢性腎|腎衰|CKD|氮血症|尿毒"),
    ("糖尿病", r"糖尿病|胰島素|血糖[^，。；：]{0,3}高"),
    ("胰臟炎", r"胰臟?炎|胰臟[^，。；：]{0,3}(?:發炎|問題|指數)"),
    ("心臟病", r"心臟(?:病|衰竭|不好|有問題|肥大|雜音)|心衰|心肌病|心雜音|二尖瓣|利尿劑"),
    ("肝膽疾病", r"肝(?:臟)?(?:病|炎|衰竭|不好|指數|功能|有問題|硬化)|脂肪肝|膽囊|膽管"),
    ("泌尿道結石", r"(?:尿|膀胱|腎)[^，。；：]{0,2}結石|結晶尿|草酸鈣|鳥糞石|尿道阻塞|尿路阻塞|尿結晶"),
    ("腫瘤", r"腫瘤|癌|淋巴瘤|化療"),
    ("甲狀腺疾病", r"甲狀腺|甲亢"),
    ("癲癇", r"癲癇"),
    ("腸道慢性病", r"炎症性腸|發炎性腸|IBD|巨食道"),
    ("處方飼料", r"處方(?:飼料|糧|罐|食品|食)"),
    (PREGNANT, r"懷孕|懷著?(?:寶寶|小狗|小貓)|有孕|待產|哺乳中|正在哺乳|餵奶|剛生[完產了]|生完(?:小|寶)"),
]]
_BEFORE = re.compile(r"(?:(?<!有)[沒没](?!有?(?:在|再)?(?:治療|控制|吃|追蹤|根治|好|精神|食慾|胃口|體力|力氣))有?|無|未|不是|並非|預防|避免|防止|擔心|怕|排除|如果|萬一|會不會)[^，。；：\n]{0,5}$|(?:假性?|不能|不會|家人|爸爸|媽媽|鄰居|朋友|另一隻|(?<!其)[他她]們?)[^，。；：\n]{0,5}$")
_LISTED = re.compile(r"(?<!有)[沒没](?!有?(?:在|再)?(?:治療|控制|吃|追蹤|根治|好|精神|食慾|胃口|體力|力氣))有?[^，。；：\n]*[、或和及][^，。；：、\n]{0,3}$")
_AFTER = re.compile(r"[^，。；：\n]{0,4}(?:都?正常|[沒没]有?(?:問題|異常)|陰性|[嗎吗]|指數正常|已?排除)")
_ONLY_NEUTERED = re.compile(r"^[^，。；：\n]{0,8}(?:絕育|結紮)[^，。；：\n]{0,8}$")


def _all_text(profile: PetProfile) -> str:
    return "\n".join(str(v) for k, v in profile.get("owner_report", {}).items() if k != "allergies" and isinstance(v, str))


def conditions(profile: PetProfile) -> list[str]:
    text = _all_text(profile)
    found = [name for name, rule in _RULES
             if any(not _BEFORE.search(text[max(0, m.start() - 12):m.start()])
                    and not _LISTED.search(text[max(0, m.start() - 40):m.start()]) and not _AFTER.match(text, m.end())
                    for m in rule.finditer(text))]
    if profile.get("pet", {}).get("neutered") is True and PREGNANT in found:
        found.remove(PREGNANT)      # 已結紮就不會懷孕，多半是在說別的事
    said_yes = re.search(r"^確診疾病、重大外傷或手術：有$", text, re.M)
    notes = re.search(r"^病史說明：(.*)$", text, re.M)
    if said_yes and not found and not (notes and _ONLY_NEUTERED.match(notes[1])):
        found.append(GENERIC)
    return found


def condition_reminder(found: list[str]) -> str:
    return (f"你提到{'、'.join(found)}。這些商品是依年齡、體型和過敏原挑的一般食品，不是針對這個狀況，"
            "更換飲食前請先問獸醫；正在吃處方飼料或用藥的話，不要自行停掉。")


def condition_caution(found: list[str]) -> str:
    return f"你提到{'、'.join(found)}，這是一般食品，請先問獸醫能不能吃再購買。"


def eats_or_weighs_less(profile: PetProfile) -> bool:
    """食慾、食量或體重減少時，不能說可以維持原本的飲食。"""
    report = profile.get("owner_report", {})
    return bool(re.search(r"^(?:減少|給牠食物也完全不吃)|實際吃下的食量：減少", report.get("appetite", ""))
                or "過去一個月的體重趨勢：減少" in report.get("notes", ""))
