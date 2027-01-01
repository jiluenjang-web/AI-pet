"""AI 寵物健康飲食建議 demo。

執行：streamlit run viewer/app.py

兩種內容：夥伴頁面送出後產生的報告（讀 data/petrag.sqlite），或用範例寵物當場分析。
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]

import streamlit as st  # noqa: E402

import demo_backend as backend  # noqa: E402
from petrag.red_flags import VISIT_SOON, soon_line  # noqa: E402
from petrag.sources import ProfileError, SourceError, load_profile, make_source  # noqa: E402

SPECIES = {"cat": "貓", "dog": "狗"}
AGE_GROUPS = {"young": "幼年", "adult": "成年", "senior": "熟齡"}
CONFIDENCE_ICON = {"高": "🟢", "中": "🟡", "低": "⚪"}
JOB_STATUS = {"processing": "分析中", "cancelling": "中斷中", "completed": "完成",
              "failed": "失敗", "cancelled": "已中斷"}

st.set_page_config(page_title="AI 寵物健康飲食建議", page_icon="🐾", layout="wide")


@st.cache_resource(show_spinner=False)
def get_pipeline(offline: bool):
    return backend.build_pipeline(backend.load_demo_config(), offline)


@st.cache_data(show_spinner=False, max_entries=50)
def get_submitted_profile(job_id: str) -> dict[str, Any]:
    """快照送出後不會變，讀到一次就留著；讀取失敗是例外，不會被快取。"""
    return backend.submitted_profile(backend.load_demo_config(), job_id)


# ---------- 共用的顯示 ----------

def source_chips(ids: list[str]) -> str:
    return " ".join(f"`{i}`" for i in ids)


def show_profile(profile: dict[str, Any]) -> None:
    pet, report, obs = profile["pet"], profile.get("owner_report", {}), profile.get("observations", {})
    c1, c2, c3 = st.columns(3)
    with c1:
        st.subheader("基本資料")
        age = f"{pet['age_years']} 歲" if "age_years" in pet else AGE_GROUPS.get(pet.get("age_group"), "—")
        weight = f"{pet['weight_kg']} kg" if "weight_kg" in pet else "—"
        st.write(f"**物種**：{SPECIES[pet['species']]}　**品種**：{pet.get('breed', '—')}")
        st.write(f"**年齡**：{age}　**體重**：{weight}")
        st.write(f"**結紮**：{'是' if pet.get('neutered') else '否' if 'neutered' in pet else '—'}")
    with c2:
        st.subheader("飼主描述")
        labels = {"activity": "活動量", "appetite": "食慾", "stool": "糞便", "water_intake": "飲水",
                  "current_food": "目前食物"}
        for k, label in labels.items():
            if report.get(k):
                st.write(f"**{label}**：{report[k]}")
        allergy = "、".join(report["allergies"]) or "無" if "allergies" in report else "未提供"
        st.write(f"**過敏原**：{allergy}")
        lines = [line for k in ("notes", "history") for line in report.get(k, "").splitlines()]
        if len(lines) == 1:
            st.write(f"**備註**：{lines[0]}")
        elif lines:                                   # 夥伴的問卷：一題一行「題目：回答」
            st.markdown("\n".join(f"- {line}" for line in lines))
    with c3:
        st.subheader("照片觀察")
        st.write(f"**舌象**：{obs.get('tongue', '—')}")
        st.write(f"**眼睛**：{obs.get('eyes', '—')}")


def show_result(result: dict[str, Any], parts: dict[str, str] | None = None) -> None:
    """顯示 Pipeline.run() 的結果。parts 是當場分析時用了哪些零件。"""
    status = result.get("status")
    if status == "error":
        st.error(result.get("message", "發生錯誤"))
    elif status == "referral":
        st.error("⚠️ 建議盡快就醫")
        for w in result["warnings"]:
            st.write(f"- {w}")
        st.caption(result["health_status"]["summary"])
    else:
        for note in result.get("reminders", []):
            st.error(f"**請先再確認**　{note}")
        hs = result["health_status"]
        st.subheader("健康狀態")
        st.info(hs["summary"])
        for p in hs["patterns"]:
            st.markdown(f"{CONFIDENCE_ICON.get(p['confidence'], '')} **{p['name']}**（可能性：{p['confidence']}）"
                        f"　依據：{'、'.join(p['evidence'])}　出處：{source_chips(p['sources'])}")

        st.subheader("飲食建議")
        for a in result["diet_advice"]:
            st.markdown(f"- **{a['advice']}**　{a['reason']}　出處：{source_chips(a['sources'])}")
        if not result["diet_advice"]:
            st.write(result.get("diet_note") or "這次沒有可引用的飲食建議。")

        st.subheader("推薦商品")
        if result["products"]:
            cols = st.columns(len(result["products"]))
            for col, p in zip(cols, result["products"]):
                with col, st.container(border=True):
                    st.markdown(f"**{p['name']}**")
                    st.write(p["reason"])
                    if p.get("caution"):
                        st.warning(p["caution"])
                    if p.get("url"):
                        st.link_button("官網商品頁", p["url"])
        else:
            st.caption("沒有符合條件的商品。")
        st.caption("商品資料整理自法國皇家台灣官網，過敏原依官網成分表整理，已人工核對；購買前仍請確認包裝標示。")

        if result.get("warnings"):
            st.subheader("注意事項")
            for w in result["warnings"]:
                st.write(f"- {w}")
        if result.get("vet_visit"):
            visit = [soon_line(d) for d in result.get("visit_details", [])] or result["vet_visit"]
            st.warning(f"**建議近期安排看診**　{VISIT_SOON}\n\n" + "\n".join(f"- {r}" for r in visit))

        with st.expander("參考段落出處"):
            for s in result.get("sources", []):
                st.markdown(f"`{s['chunk_id']}`　{s['source']}　{s['section']}")

        with st.expander("開發用：查詢規劃與候選商品"):
            st.json(result.get("debug", {}))
            if parts:
                st.write(parts)

    if result.get("disclaimer"):
        st.caption(result["disclaimer"])


# ---------- 內容一：夥伴頁面送出的報告 ----------

def job_label(job: dict[str, Any]) -> str:
    when = datetime.fromisoformat(job["created_at"]).astimezone()
    return f"{when:%m/%d %H:%M:%S}　{JOB_STATUS[job['status']]}　（{job['id'][:8]}）"


@st.fragment(run_every=3)
def submitted_page() -> None:
    """每 3 秒重讀一次，所以送出後不用重新整理。"""
    jobs = {j["id"]: j for j in backend.recent_jobs(cfg)}
    if not jobs:
        st.info("還沒有收到報告。請先啟動 `python scripts/run_handoff.py` 和 `npm start`，"
                "再到 http://127.0.0.1:8766 填問卷、上傳照片，按「完成並送出」。")
        return
    newest = next(iter(jobs))
    if st.session_state.get("newest_job") != newest:   # 有新的就跳到新的，平常保留使用者選的那份
        st.session_state["newest_job"] = st.session_state["job_id"] = newest
    job = jobs[st.selectbox("選擇報告（最新的在最上面）", list(jobs), key="job_id",
                            format_func=lambda i: job_label(jobs[i]))]

    try:
        show_profile(get_submitted_profile(job["id"]))
    except (SourceError, ProfileError):
        st.caption("讀不到這次的問卷和照片資料：資料存在夥伴的服務裡，要先執行 `npm start` 才能顯示。")

    st.divider()
    if job["status"] == "completed":
        report = json.loads(job["report_json"])
        if report["data_notes"]:
            with st.expander("這份報告的限制", expanded=True):
                st.markdown("\n".join(f"- {n}" for n in report["data_notes"]))
        show_result(report["result"])
    elif job["status"] == "failed":
        st.error(json.loads(job["error_json"])["message"])
    elif job["status"] == "cancelled":
        st.info("這次分析已中斷，沒有報告。")
    else:
        st.info("分析中，完成後會自動顯示。")


# ---------- 內容二：範例寵物 ----------

def sample_page() -> None:
    src_cfg = dict(cfg.get("source", {}))
    with st.sidebar:
        impl = st.radio("寵物資料來源", ["file", "http"],
                        index=0 if src_cfg.get("impl", "file") == "file" else 1,
                        format_func=lambda x: {"file": "本地 JSON（data/pets）", "http": "組員的本地 server"}[x])
        src_cfg["impl"] = impl
        if impl == "file":
            src_cfg["dir"] = str(HERE.parent / src_cfg.get("dir", "data/pets"))
        else:
            src_cfg["url"] = st.text_input("server 網址", src_cfg.get("url", "http://127.0.0.1:8000"))
            src_cfg["path"] = st.text_input("路徑", src_cfg.get("path", "/pets/{pet_id}"))

        has_key = bool(os.environ.get("GEMINI_API_KEY"))
        offline = st.toggle("離線示範模式（不呼叫 Gemini）", value=not has_key,
                            help="沒有 GEMINI_API_KEY 時只能用離線示範")
        if not offline and not has_key:
            st.warning("找不到 GEMINI_API_KEY，請放在 .env")

    source = make_source(src_cfg)
    if impl == "file":
        ids = source.list_ids()
        pet_id = st.selectbox("選擇寵物", ids) if ids else None
    else:
        pet_id = st.text_input("寵物 ID")
    if not pet_id:
        return
    try:
        profile = load_profile(source, pet_id)
    except (SourceError, ProfileError) as e:
        st.error(f"讀取寵物資料失敗：{e}")
        return

    show_profile(profile)
    if st.button("開始分析", type="primary"):
        with st.spinner("分析中…"):
            try:
                pipe, parts = get_pipeline(offline)
                result = pipe.run(profile)
            except Exception as e:  # 設定錯誤（沒金鑰、找不到模型等）
                result, parts = {"status": "error", "message": str(e)}, {}
        st.session_state.update(result=result, notes=parts, result_for=pet_id)

    if st.session_state.get("result_for") == pet_id:
        st.divider()
        show_result(st.session_state["result"], st.session_state["notes"])


# ---------- 主畫面 ----------
cfg = backend.load_demo_config()
PAGES = {"submitted": ("夥伴頁面送出的報告", submitted_page), "sample": ("範例寵物", sample_page)}

st.title("🐾 AI 寵物健康飲食建議")
st.caption("中獸醫理論＋飲食保健知識庫＋法國皇家商品資料，依寵物的舌象、眼象與狀況給出建議")
with st.sidebar:
    st.header("設定")
    if "page" not in st.session_state:      # 只在第一次決定：有收到過報告就先看報告
        st.session_state["page"] = "submitted" if backend.recent_jobs(cfg) else "sample"
    page = st.radio("顯示內容", list(PAGES), key="page", format_func=lambda k: PAGES[k][0])
PAGES[page][1]()
