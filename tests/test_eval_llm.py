import importlib.util
import json
from pathlib import Path

import pytest

from petrag.llm import LLMError
from petrag.llm.fake import FakeLLM

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("eval_llm", ROOT / "scripts" / "eval_llm.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

MSGS = [{"role": "user", "content": "x"}]
PETS = ["sample-cat-001", "sample-dog-001"]
PATTERNS = ["脾虛濕盛", "氣血兩虛"]


def make_result(**over):
    r = {"status": "ok",
         "health_status": {"summary": "可能偏脾虛", "patterns": [
             {"name": "脾虛濕盛", "confidence": "中", "evidence": ["便軟"], "sources": ["A-1"]}]},
         "diet_advice": [{"advice": "溫和易消化的食物", "reason": "脾虛", "sources": ["B-1"]}],
         "products": [], "warnings": ["食慾持續下降請就醫"],
         "sources": [{"chunk_id": "A-1"}, {"chunk_id": "B-1"}],
         "debug": {"plan": {"candidate_patterns": ["脾虛濕盛"], "queries": [], "needs": []},
                   "guard_retried": False, "guard_errors": []}}
    return {**r, **over}


def test_recording_llm_records_and_limits():
    llm = ev.RecordingLLM(FakeLLM([{"a": 1}, LLMError("429")]), max_calls=2)
    assert llm.generate_json("S", MSGS, {}) == {"a": 1}
    with pytest.raises(LLMError, match="429"):
        llm.generate_json("S", MSGS, {})
    with pytest.raises(ev.CallLimit):
        llm.generate_json("S", MSGS, {})
    assert [c.get("output") for c in llm.calls] == [{"a": 1}, None]
    assert llm.calls[1]["error"] == "429" and "seconds" in llm.calls[1]


def test_check_result_clean(cat_profile):
    assert ev.check_result(make_result(), cat_profile, PATTERNS) == []


def test_check_result_flags_problems(cat_profile):
    r = make_result(
        health_status={"summary": "確診脾虚", "patterns": [
            {"name": "自創證型", "confidence": "高", "evidence": [], "sources": ["A-1"]}]},
        diet_advice=[{"advice": "多吃雞肉", "reason": "補氣", "sources": ["A-1"]}],
        warnings=[])
    notes = "\n".join(ev.check_result(r, cat_profile, PATTERNS))
    for expected in ("不在清單中：自創證型", "沒寫進結果的證型：脾虛濕盛", "沒有引用 B",
                     "過敏原（家禽）", "簡體字：虚", "確診", "warnings 是空的"):
        assert expected in notes


def test_check_result_error_status(cat_profile):
    assert "429" in ev.check_result({"status": "error", "message": "429"}, cat_profile, PATTERNS)[0]


def test_referral_pet_makes_no_llm_call(tmp_path):
    ev.main(["--offline", "--pets", "sample-cat-referral", "--out", str(tmp_path)])
    run = json.loads((next(tmp_path.iterdir()) / "runs.json").read_text("utf-8"))["runs"][0]
    assert run["calls"] == [] and "只提示就醫" in run["notes"][0]


def test_main_offline_writes_report(tmp_path):
    assert ev.main(["--offline", "--pets", *PETS, "--out", str(tmp_path)]) == 0
    out = next(tmp_path.iterdir())
    data = json.loads((out / "runs.json").read_text("utf-8"))
    assert [r["pet_id"] for r in data["runs"]] == PETS
    assert all(c["messages"] and c["output"] for r in data["runs"] for c in r["calls"])
    report = (out / "report.md").read_text("utf-8")
    assert "fixtures/chunks.jsonl" in report and "sample-dog-001" in report


def test_main_stops_at_call_limit(tmp_path):
    ev.main(["--offline", "--pets", *PETS, "--runs", "3", "--max-calls", "4", "--out", str(tmp_path)])
    data = json.loads((next(tmp_path.iterdir()) / "runs.json").read_text("utf-8"))
    assert len(data["runs"]) == 2


def test_main_without_key(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ev.backend, "load_demo_config", lambda: {"llm": {"model": "m"}})
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert ev.main(["--out", str(tmp_path)]) == 2
    assert "GEMINI_API_KEY" in capsys.readouterr().err
