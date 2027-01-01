"""每個立刻就醫的理由都要有可能的問題、依據和出處。"""
import json
from pathlib import Path

import pytest

from petrag import red_flags as rf
from petrag.handoff.report_text import report_text
from petrag.urgent_causes import CAUSES, SOURCES, find_cause

REASONS = {
    *(r for *_, r in rf.CODE_RULES), *(r for _, r in rf.RULES), *(r for _, r in rf.URGENT_TEXT),
    *(r for *_, r in rf.EYE_TEXT), *rf.PHOTO_RULES.values(), rf.CAT_LITTER, rf.ATE_SOMETHING, rf.REFUSING_UNKNOWN_HOURS,
    "過去 7 天有 2 天以上嘔吐", "24 小時內嘔吐 2 次以上", "給食物也完全不吃，距離上次進食已經 24 小時以上",
    "舌頭顏色偏紫，很喘或張口呼吸", "舌頭顏色蒼白，而且很喘或張口呼吸", "水樣便，而且精神變差"}


def profile(species="cat", notes="", **extra):
    return {"pet": {"species": species, "age_years": 3}, "owner_report": {"notes": notes}, "observations": {}, **extra}


def only(p):
    found = rf.urgent_details(rf.red_flags(p), p)
    assert len(found) == 1
    return found[0]


@pytest.mark.parametrize("species", ["cat", "dog"])
@pytest.mark.parametrize("young", [True, False])
def test_every_reason_has_a_cause(species, young):
    missing = [r for r in REASONS if find_cause(r, species, young) is None and not (r == rf.CAT_LITTER and species == "dog")]
    assert missing == []


def test_every_cause_is_used_and_cited():
    used = {id(find_cause(r, s, y)) for r in REASONS for s in ("cat", "dog") for y in (True, False)}
    assert [c.possible for c in CAUSES if id(c) not in used] == []
    assert all(c.sources for c in CAUSES) and {s for c in CAUSES for s in c.sources} == set(SOURCES)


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
