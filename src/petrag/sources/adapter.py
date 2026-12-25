"""原始寵物資料 → PetProfile。

FIELD_MAP 是「PetProfile 欄位 ← 原始 JSON 路徑」的對照表，路徑用點分隔。
現在的預設值假設原始 JSON 已經長得像 PetProfile。
組員給出真正的 JSON 範例後，改 FIELD_MAP（或傳自己的 field_map）即可。
"""
from typing import Any

from petrag.profile import PetProfile

# PetProfile 路徑 → 原始 JSON 路徑
FIELD_MAP: dict[str, str] = {
    "pet.species": "pet.species",
    "pet.breed": "pet.breed",
    "pet.age_years": "pet.age_years",
    "pet.weight_kg": "pet.weight_kg",
    "pet.neutered": "pet.neutered",
    "owner_report.activity": "owner_report.activity",
    "owner_report.appetite": "owner_report.appetite",
    "owner_report.stool": "owner_report.stool",
    "owner_report.water_intake": "owner_report.water_intake",
    "owner_report.current_food": "owner_report.current_food",
    "owner_report.allergies": "owner_report.allergies",
    "owner_report.history": "owner_report.history",
    "owner_report.notes": "owner_report.notes",
    "observations.tongue": "observations.tongue",
    "observations.eyes": "observations.eyes",
    "intake": "intake",
}

_SPECIES_ALIASES = {
    "cat": "cat", "貓": "cat", "猫": "cat", "feline": "cat",
    "dog": "dog", "狗": "dog", "犬": "dog", "canine": "dog",
}


class ProfileError(ValueError):
    """原始資料缺少必要欄位或值不合法。"""


_MISSING = object()


def _get(raw: dict[str, Any], path: str) -> Any:
    cur: Any = raw
    for key in path.split("."):
        if not isinstance(cur, dict) or key not in cur:
            return _MISSING
        cur = cur[key]
    return cur


def _set(out: dict[str, Any], path: str, value: Any) -> None:
    *parents, last = path.split(".")
    cur = out
    for key in parents:
        cur = cur.setdefault(key, {})
    cur[last] = value


def normalize_species(value: Any) -> str:
    key = str(value).strip().lower()
    if key not in _SPECIES_ALIASES:
        raise ProfileError(f"不支援的物種：{value!r}（只支援 dog、cat）")
    return _SPECIES_ALIASES[key]


def _to_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        parts = value.replace("、", ",").replace("，", ",").split(",")
        return [p.strip() for p in parts if p.strip()]
    return [str(v).strip() for v in value if str(v).strip()]


def to_profile(raw: dict[str, Any],
               field_map: dict[str, str] | None = None) -> PetProfile:
    fmap = FIELD_MAP if field_map is None else field_map
    out: dict[str, Any] = {"pet": {}, "owner_report": {}, "observations": {}}
    for target, source in fmap.items():
        value = _get(raw, source)
        if value is _MISSING or value is None or value == "":
            continue
        _set(out, target, value)

    if "species" not in out["pet"]:
        raise ProfileError("缺少物種（pet.species）")
    out["pet"]["species"] = normalize_species(out["pet"]["species"])
    for key in ("age_years", "weight_kg"):
        if key in out["pet"]:
            try:
                out["pet"][key] = float(out["pet"][key])
            except (TypeError, ValueError) as e:
                raise ProfileError(f"pet.{key} 必須是數字：{out['pet'][key]!r}") from e
    if "allergies" in out["owner_report"]:
        out["owner_report"]["allergies"] = _to_list(out["owner_report"]["allergies"])
    return out  # type: ignore[return-value]
