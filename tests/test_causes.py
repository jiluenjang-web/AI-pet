"""每個立刻就醫、近期看診的理由都要有可能的問題、依據和出處。"""
import json
from pathlib import Path

import pytest

from petrag import red_flags as rf
from petrag.handoff.report_text import report_text
from petrag.soon_causes import SOON_CAUSES
from petrag.urgent_causes import CAUSES, SOURCES, find_cause

REASONS = {
    *rf.EMERGENCY_CODES.values(),
    *(r for *_, r in rf.CODE_RULES), *(r for _, r in rf.RULES), *(r for _, r in rf.URGENT_TEXT),
    *(r for *_, r in rf.EYE_TEXT), *rf.PHOTO_RULES.values(), rf.CAT_LITTER, rf.ATE_SOMETHING, rf.REFUSING_UNKNOWN_HOURS,
    "過去 7 天有 2 天以上嘔吐", "24 小時內嘔吐 2 次以上", "給食物也完全不吃，距離上次進食已經 24 小時以上",
    "舌頭顏色偏紫，很喘或張口呼吸", "舌頭顏色蒼白，而且很喘或張口呼吸", "水樣便，而且精神變差"}


SOON = {*(r for *_, r in rf.SOON_CODES), *rf.SOON_PHOTO_RULES.values(), *(r for _, r in rf.SOON_TEXT),
        *(r for *_, r in rf.EYE_SOON_TEXT), rf.WATERY_STOOL, "舌頭顏色蒼白，沒精神", "舌頭顏色偏紫，不確定有沒有喘或沒精神"}


def profile(species="cat", notes="", **extra):
    return {"pet": {"species": species, "age_years": 3}, "owner_report": {"notes": notes}, "observations": {}, **extra}


def only(p):
    found = rf.urgent_details(rf.red_flags(p), p)
    assert len(found) == 1
    return found[0]


@pytest.mark.parametrize("species", ["cat", "dog"])
@pytest.mark.parametrize("young", [True, False])
def test_every_reason_has_a_cause(species, young):
    missing = [r for r in REASONS if find_cause(CAUSES, r, species, young) is None and not (r == rf.CAT_LITTER and species == "dog")]
    assert missing == []


def test_every_cause_is_used_and_cited():
    used = {id(find_cause(CAUSES, r, s, y)) for r in REASONS for s in ("cat", "dog") for y in (True, False)}
    assert [c.possible for c in CAUSES if id(c) not in used] == []
    assert all(c.sources for c in CAUSES) and all(c.sources for c in SOON_CAUSES)
    assert {s for c in [*CAUSES, *SOON_CAUSES] for s in c.sources} <= set(SOURCES)


def test_knowledge_base_sources_exist():
    lines = (Path(__file__).parents[1] / "fixtures/chunks.jsonl").read_text(encoding="utf-8").splitlines()
    ids = {json.loads(line)["chunk_id"] for line in lines}
    assert {s for s in SOURCES if s.startswith("B-")} <= ids
    assert all(v["url"].startswith("https://") for k, v in SOURCES.items() if not k.startswith("B-"))


def test_basis_says_where_it_was_seen():
    assert only(profile(photo_signs=["squinting"]))["basis"] == "眼睛照片"
    assert only(profile(photo_signs=["blue_purple_tongue"]))["basis"] == "舌頭照片"
    answered = {"tongue_color_change": "sudden", "tongue_color_signs": ["weak"]}
    assert only(profile(photo_signs=["pale_tongue"], intake=answered))["basis"] == "舌頭照片和追問的回答"
    assert only(profile(intake={"stool": ["blood"]}))["basis"] == "問卷的回答"
    assert only(profile(notes="早上有血便"))["basis"] == "你填寫的描述"


def test_cause_depends_on_species_and_age():
    bloated = {s: only(profile(s, "一直乾嘔")) for s in ("cat", "dog")}
    assert "胃扭轉" in bloated["dog"]["possible"] and "胃扭轉" not in bloated["cat"]["possible"]
    assert bloated["dog"]["finding"] == "乾嘔吐不出東西，或肚子鼓脹變硬"      # 猜測只放在可能的問題
    puppy = profile("dog", intake={"stool": ["blood"]})
    assert "小病毒" not in only(puppy)["possible"]
    puppy["pet"]["age_years"] = 0.3
    assert "小病毒" in only(puppy)["possible"]


def test_text_report_has_the_possible_problem():
    p = profile("dog", "一直乾嘔")
    text = report_text({"data_notes": [], "result": rf.referral_result(rf.red_flags(p), p)})
    assert "請盡快帶寵物就醫" in text and "可能的問題：胃扭轉" in text and "依據：你填寫的描述" in text


def test_every_visit_soon_reason_has_a_cause():
    found = {(r, s): find_cause(SOON_CAUSES, r, s, False) for r in SOON for s in ("cat", "dog")}
    assert [k for k, c in found.items() if c is None] == []
    assert {id(c) for c in found.values()} == {id(c) for c in SOON_CAUSES}


def test_visit_soon_details_and_text():
    p = profile("cat", "有口臭", photo_signs=["discharge"], intake={"stool": ["soft"]})
    reasons = rf.visit_soon(p)
    details = rf.soon_details(reasons, p)
    assert {d["finding"]: d["basis"] for d in details} == {
        rf.SOFT_STOOL: "問卷的回答", rf.EYE_DISCHARGE: "眼睛照片", rf.MOUTH: "你填寫的描述"}
    result = {"status": "ok", "health_status": {"summary": "s", "patterns": []}, "diet_advice": [], "products": [],
              "warnings": [], "disclaimer": "d", "vet_visit": reasons, "visit_details": details}
    text = report_text({"data_notes": [], "result": result})
    assert "可能的問題：牙結石、牙齦炎或牙周病" in text and "不算緊急" in text and "盡快帶寵物就醫" not in text
