"""AI 寵物健康飲食建議 demo。

執行：streamlit run viewer/app.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]

import streamlit as st  # noqa: E402

import demo_backend as backend  # noqa: E402
from petrag.sources import ProfileError, SourceError, load_profile, make_source  # noqa: E402

SPECIES = {"cat": "貓", "dog": "狗"}
STATUS_ICON = {"高": "🟢", "中": "🟡", "低": "⚪"}

st.set_page_config(page_title="AI 寵物健康飲食建議", page_icon="🐾", layout="wide")


@st.cache_resource(show_spinner=False)
def get_pipeline(offline: bool):
    return backend.build_pipeline(backend.load_demo_config(), offline)


# ---------- 側邊欄：資料來源與模式 ----------
cfg = backend.load_demo_config()
src_cfg = dict(cfg.get("source", {}))

with st.sidebar:
    st.header("設定")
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

# ---------- 主畫面 ----------
st.title("🐾 AI 寵物健康飲食建議")
st.caption("中獸醫理論＋飲食保健知識庫＋法國皇家商品資料，依寵物的舌象、眼象與狀況給出建議")

if impl == "file":
    ids = source.list_ids()
    pet_id = st.selectbox("選擇寵物", ids) if ids else None
else:
    pet_id = st.text_input("寵物 ID")

profile = None
if pet_id:
    try:
        profile = load_profile(source, pet_id)
    except (SourceError, ProfileError) as e:
        st.error(f"讀取寵物資料失敗：{e}")

if profile:
    pet, report, obs = profile["pet"], profile.get("owner_report", {}), profile.get("observations", {})
    c1, c2, c3 = st.columns(3)
    with c1:
        st.subheader("基本資料")
        st.write(f"**物種**：{SPECIES[pet['species']]}　**品種**：{pet.get('breed', '—')}")
        st.write(f"**年齡**：{pet.get('age_years', '—')} 歲　**體重**：{pet.get('weight_kg', '—')} kg")
        st.write(f"**結紮**：{'是' if pet.get('neutered') else '否' if 'neutered' in pet else '—'}")
    with c2:
        st.subheader("飼主描述")
        labels = {"activity": "活動量", "appetite": "食慾", "stool": "糞便", "water_intake": "飲水",
                  "current_food": "目前食物", "notes": "備註"}
        for k, label in labels.items():
            if report.get(k):
                st.write(f"**{label}**：{report[k]}")
        allergy = "、".join(report["allergies"]) or "無" if "allergies" in report else "未提供"
        st.write(f"**過敏原**：{allergy}")
    with c3:
        st.subheader("照片觀察")
        st.write(f"**舌象**：{obs.get('tongue', '—')}")
        st.write(f"**眼睛**：{obs.get('eyes', '—')}")

    if st.button("開始分析", type="primary"):
        with st.spinner("分析中…"):
            try:
                pipe, notes = get_pipeline(offline)
                st.session_state["result"] = pipe.run(profile)
                st.session_state["notes"] = notes
                st.session_state["result_for"] = pet_id
            except Exception as e:  # 設定錯誤（沒金鑰、找不到模型等）
                st.session_state["result"] = {"status": "error", "message": str(e)}
                st.session_state["notes"] = {}

result = st.session_state.get("result") if st.session_state.get("result_for") == pet_id else None


def source_chips(ids: list[str]) -> str:
    return " ".join(f"`{i}`" for i in ids)


if result:
    st.divider()
    status = result.get("status")
    if status == "error":
        st.error(result.get("message", "發生錯誤"))
    elif status == "referral":
        st.error("⚠️ 建議盡快就醫")
        for w in result["warnings"]:
            st.write(f"- {w}")
        st.caption(result["health_status"]["summary"])
    else:
        hs = result["health_status"]
        st.subheader("健康狀態")
        st.info(hs["summary"])
        for p in hs["patterns"]:
            st.markdown(f"{STATUS_ICON.get(p['confidence'], '')} **{p['name']}**（可能性：{p['confidence']}）"
                        f"　依據：{'、'.join(p['evidence'])}　出處：{source_chips(p['sources'])}")

        st.subheader("飲食建議")
        for a in result["diet_advice"]:
            st.markdown(f"- **{a['advice']}**　{a['reason']}　出處：{source_chips(a['sources'])}")
        if not result["diet_advice"]:
            st.caption("這次沒有可引用的飲食建議。")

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

        with st.expander("參考段落出處"):
            for s in result.get("sources", []):
                st.markdown(f"`{s['chunk_id']}`　{s['source']}　{s['section']}")

        with st.expander("開發用：查詢規劃與候選商品"):
            st.json(result.get("debug", {}))
            st.write(st.session_state.get("notes", {}))

    if result.get("disclaimer"):
        st.caption(result["disclaimer"])
