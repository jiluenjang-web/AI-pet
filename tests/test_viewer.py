"""viewer/ demo 頁面：離線示範模式跑完整流程，不呼叫任何 API。"""
import sys
from pathlib import Path

import pytest

VIEWER = Path(__file__).resolve().parents[1] / "viewer"
sys.path.insert(0, str(VIEWER))

import streamlit as st  # noqa: E402

import demo_backend as backend  # noqa: E402
from petrag.contracts import RetrievalError  # noqa: E402
from petrag.handoff import JobStore  # noqa: E402
from petrag.sources import SourceError, from_session_package  # noqa: E402
from test_session_package import answer, package  # noqa: E402


@pytest.fixture(autouse=True)
def database(monkeypatch, tmp_path):
    """不用金鑰，也不讀開發者自己的 data/petrag.sqlite 或正在跑的 Node 服務。"""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    path = tmp_path / "petrag.sqlite"
    monkeypatch.setattr(backend, "report_database", lambda cfg: path)

    def no_node(cfg, job_id):
        raise SourceError("沒有開")
    monkeypatch.setattr(backend, "submitted_profile", no_node)
    st.cache_data.clear()
    return path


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


def test_offline_llm_ignores_question_titles():
    """問卷題目本身有「體重」「尿」，回答正常時不能因此選出體重控制或泌尿道。"""
    profile = from_session_package(package([
        answer("weight_trend", "stable"), answer("urine_volume", "same"), answer("vomiting", "zero")],
        version="general-intake-v1"))
    out = backend.build_pipeline({}, offline=True)[0].run(profile)
    assert out["debug"]["plan"]["needs"] == []


def test_uses_role_a_retriever():
    from petrag.retrieval import FakeRetriever
    retriever, note = backend.make_retriever({})
    assert isinstance(retriever, FakeRetriever) and "chunks.jsonl" in note


def test_chroma_without_index_reports_error(tmp_path):
    cfg = {"retrieval": {"impl": "chroma"}, "chroma": {"path": str(tmp_path)}}
    with pytest.raises(RetrievalError, match="build_index"):
        backend.make_retriever(cfg)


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


# ---------- 夥伴頁面送出的報告 ----------

def app():
    from streamlit.testing.v1 import AppTest
    return AppTest.from_file(str(VIEWER / "app.py"), default_timeout=30)


def page_text(at):
    return "\n".join(e.value for group in (at.markdown, at.info, at.error, at.caption, at.subheader) for e in group)


def save_report(path, job_id="job-1", pet=None):
    pet = pet or {"pet": {"species": "cat"}, "owner_report": {}, "observations": {}}
    store = JobStore(path)
    store.create(job_id)
    store.finish(job_id, "completed", report={
        "health_advice_request_id": job_id, "data_notes": ["沒有體重資料。"],
        "result": backend.build_pipeline({}, offline=True)[0].run(pet)})
    store.close()


def test_app_opens_on_submitted_report(database, monkeypatch):
    save_report(database)
    profile = from_session_package(package([
        answer("age_group", "senior"), answer("weight_kg", 4.2),
        answer("elimination", "changed"), answer("appetite_energy", "reduced")]))
    monkeypatch.setattr(backend, "submitted_profile", lambda cfg, job_id: profile)
    at = app().run()
    assert not at.exception
    text = page_text(at)
    for part in ("推薦商品", "飲食建議", "沒有體重資料", "熟齡", "4.2 kg", "排便與排尿：有改變", "未提供"):
        assert part in text, part


def test_submitted_report_shows_without_node_service(database):
    save_report(database)
    at = app().run()
    assert not at.exception
    assert "npm start" in page_text(at) and "推薦商品" in page_text(at)


def test_submitted_referral_report(database):
    save_report(database, pet={"pet": {"species": "cat"}, "owner_report": {}, "observations": {},
                               "photo_signs": ["squinting"]})
    text = page_text(app().run())
    assert "瞇眼" in text and "推薦商品" not in text


def test_new_report_is_selected_but_choice_is_kept(database):
    save_report(database, "old")
    at = app().run()
    store = JobStore(database)
    store.create("new")
    at.run()
    assert at.selectbox[0].value == "new" and "分析中" in page_text(at)
    at.selectbox[0].select("old").run()
    at.run()
    assert at.selectbox[0].value == "old"
    store.finish("new", "failed", error={"code": "x", "message": "分析失敗了"})
    at.selectbox[0].select("new").run()
    assert "分析失敗了" in page_text(at)
    store.close()


def test_no_reports_yet_explains_what_to_do(database):
    at = app().run()
    assert at.radio(key="page").value == "sample"
    at.radio(key="page").set_value("submitted").run()
    assert not at.exception
    assert "run_handoff.py" in page_text(at)
    assert not database.exists()                      # 只是看頁面，不要建立空的資料庫
