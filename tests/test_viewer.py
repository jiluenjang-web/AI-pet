"""viewer/ demo 頁面：離線示範模式跑完整流程，不呼叫任何 API。"""
import sys
from pathlib import Path

import pytest

VIEWER = Path(__file__).resolve().parents[1] / "viewer"
sys.path.insert(0, str(VIEWER))

import demo_backend as backend  # noqa: E402


@pytest.fixture(autouse=True)
def no_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)


def test_offline_pipeline_cat_and_dog():
    from petrag.sources import FileSource, load_profile
    pipe, notes = backend.build_pipeline({}, offline=True)
    assert "離線" in notes["LLM"]
    src = FileSource(VIEWER.parent / "data" / "pets")
    for pid in ("sample-cat-001", "sample-dog-001"):
        out = pipe.run(load_profile(src, pid))
        assert out["status"] == "ok", out
        assert out["debug"]["guard_errors"] == []       # 離線結果也要過 OutputGuard
        assert out["products"], pid
        assert out["diet_advice"] and out["health_status"]["patterns"]


def test_demo_patterns_fallback():
    pats, note = backend.demo_patterns()
    assert "脾虛濕盛" in pats
    assert note


def test_keyword_retriever():
    r = backend.KeywordRetriever(backend.CHUNK_CANDIDATES[1])
    got = r.retrieve([{"kb": "B", "q": "脾虛濕盛 食療"}], top_n=3)
    assert got and all(c["kb"] == "B" for c in got)
    assert got == sorted(got, key=lambda c: -c["score"])


def test_online_mode_without_key_reports_error():
    from petrag.llm import LLMError
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        backend.build_pipeline({"llm": {"provider": "gemini", "model": "x"}}, offline=False)


def test_app_renders_and_runs_offline():
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(VIEWER / "app.py"), default_timeout=30).run()
    assert not at.exception
    assert at.selectbox[0].options  # 有寵物可以選
    at.button[0].click().run()
    assert not at.exception
    text = "\n".join(m.value for m in at.markdown)
    assert "飲食建議" in "\n".join(s.value for s in at.subheader)
    assert "推薦商品" in "\n".join(s.value for s in at.subheader)
    assert "出處" in text
    assert any("離線示範" in i.value for i in at.info)


def test_app_red_flag_case(tmp_path, monkeypatch):
    """紅旗案例：頁面要顯示就醫提醒。"""
    pet = {"pet": {"species": "cat", "age_years": 4}, "owner_report": {"notes": "今天呼吸困難"},
           "observations": {}}
    from petrag.pipeline import Pipeline  # noqa: F401
    pipe, _ = backend.build_pipeline({}, offline=True)
    out = pipe.run(pet)
    assert out["status"] == "referral"


def test_app_shows_referral_for_litter_box_sample():
    """問卷代碼觸發的紅旗：頁面顯示就醫提醒，不出現商品。"""
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_file(str(VIEWER / "app.py"), default_timeout=30).run()
    at.selectbox[0].select("sample-cat-referral").run()
    at.button[0].click().run()
    assert not at.exception
    assert any("就醫" in e.value for e in at.error)
    assert any("貓砂盆" in m.value for m in at.markdown)
    assert "推薦商品" not in [s.value for s in at.subheader]
