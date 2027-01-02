"""每個就醫理由都要有詳細說明，每一條說明都要有出處和摘句。"""
import json
import runpy
from pathlib import Path

import pytest

from petrag import red_flags as rf
from petrag.soon_causes import SOON_CAUSES
from petrag.symptom_details import SOON_NOTES, URGENT_NOTES, find_notes
from petrag.urgent_causes import CAUSES, SOURCES
from test_causes import REASONS, SOON, only, profile

ROOT = Path(__file__).parents[1]
NOTES = [*URGENT_NOTES, *SOON_NOTES]
WHO = [(s, y) for s in ("cat", "dog") for y in (True, False)]


@pytest.mark.parametrize("table, reasons", [(URGENT_NOTES, REASONS), (SOON_NOTES, SOON)])
def test_every_reason_has_details_and_none_is_unused(table, reasons):
    found = {(r, s, y): find_notes(table, r, s, y) for r in reasons for s, y in WHO if not (r == rf.CAT_LITTER and s == "dog")}
    assert [k for k, n in found.items() if n is None] == []
    assert [n.reason.pattern for n in table if id(n) not in {id(f) for f in found.values()}] == []


def test_every_detail_is_cited():
    assert all(n.details and all(d.sources for d in n.details) for n in NOTES)
    used = {s for c in [*CAUSES, *SOON_CAUSES] for s in c.sources}
    used |= {s for n in NOTES for ids in (n.care_sources, *(d.sources for d in n.details)) for s in ids}
    assert used == set(SOURCES)
    quotes = json.loads((ROOT / "research/symptom-evidence.json").read_text(encoding="utf-8"))
    assert {s for s in SOURCES if not s.startswith("B-")} == set(quotes) and all(quotes.values())


def test_shown_text_stays_short():
    """care 直接顯示在報告上，太長會蓋過就醫提醒。"""
    assert [n.care for n in NOTES if len(n.care) > 85] == []
    assert [d.name for n in NOTES for d in n.details if len(d.text) > 85] == []


def test_details_depend_on_species_and_age():
    names = {s: [d["name"] for d in only(profile(s, "不小心吃到洋蔥"))["details"]] for s in ("cat", "dog")}
    assert "百合" in names["cat"] and "葡萄、葡萄乾" in names["dog"] and "百合" not in names["dog"]
    young = profile("cat", "抽搐")
    assert "先天的肝臟血管異常" not in [d["name"] for d in only(young)["details"]]
    young["pet"]["age_years"] = 0.2
    assert "先天的肝臟血管異常" in [d["name"] for d in only(young)["details"]]


def test_document_is_up_to_date():
    made = runpy.run_path(str(ROOT / "scripts/symptom_evidence.py"))["document"]()
    assert (ROOT / "doc/review/symptom-evidence.md").read_text(encoding="utf-8") == made


def test_finding_has_no_half_bracket():
    assert only(profile("cat", "尿不出來"))["finding"] == "無法排尿"
    assert [r for r in REASONS if (f := rf._GUESS.sub("", r)).count("（") != f.count("）")] == []
