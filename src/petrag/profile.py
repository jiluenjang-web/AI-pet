"""PetProfile：乙內部用的寵物資料格式（不屬於共用約定）。

資料來源（組員的本地 server 或本地 JSON）的原始格式還沒定，
一律先經過 sources.adapter.to_profile() 轉成這個格式，
後面的 PromptBuilder、ProductFilter、紅旗檢查都只認 PetProfile。
"""
from typing import Literal, NotRequired, TypedDict

from petrag.contracts import Species


class PetInfo(TypedDict):
    species: Species
    breed: NotRequired[str]
    age_years: NotRequired[float]
    age_group: NotRequired[Literal["young", "adult", "senior"]]   # 只知道年齡階段、不知道歲數時用
    weight_kg: NotRequired[float]
    neutered: NotRequired[bool]


class OwnerReport(TypedDict, total=False):
    """飼主或資料來源提供的狀況描述。欄位都選填，來源沒有就不放。

    allergies 要分清楚：空清單是飼主說沒有過敏；沒有這個欄位是沒問到。
    """
    activity: str
    appetite: str
    stool: str
    water_intake: str
    current_food: str
    allergies: list[str]
    history: str      # 過去的病史、用藥、不良反應、疫苗；就醫紅旗的關鍵字不看這一欄
    notes: str


class Observations(TypedDict, total=False):
    """照片的文字描述（舌、眼）。RAG 只吃文字。"""
    tongue: str
    eyes: str


# 夥伴問卷的原始答案：question_id → 選項代碼（單選是 str，複選是 list）或數字。
# 例如 {"stool": ["soft", "blood"], "vomiting_days": 3}。就醫紅旗用它做精準判斷。
IntakeCodes = dict[str, str | list[str] | float]


class PetProfile(TypedDict):
    pet: PetInfo
    owner_report: OwnerReport
    observations: Observations
    intake: NotRequired[IntakeCodes]
    photo_signs: NotRequired[list[str]]   # 和就醫提示有關的眼睛、舌頭照片特徵代碼，見 red_flags
    owner_texts: NotRequired[list[str]]   # 飼主自己打的字，一題一行，不含過去病史；給 LLM 讀有沒有就醫警示
    text_read: NotRequired[dict[str, list[str]]]   # LLM 讀完文字的結果，只在 pipeline 裡用，見 text_signs.with_signs
    unsure: NotRequired[list[str]]        # 飼主明確選「不確定」、要在報告提醒的題目，見 red_flags.UNSURE_NOTES
