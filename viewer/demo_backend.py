"""demo 頁面的後端組裝：把 pipeline 需要的零件依設定組起來。

- 資料來源：config 的 source 區塊（file 或組員的 http server）
- retriever：甲的 petrag.retrieval，用 config 的 retrieval.impl 選 fake（離線）或 chroma（向量索引）
- LLM：有 GEMINI_API_KEY 就用 Gemini；沒有就用 OfflineLLM 產生「離線示範」結果
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from petrag import retrieval
from petrag.handoff import JobStore, NodeClient
from petrag.pipeline import Pipeline
from petrag.product_filter import load_products
from petrag.profile import PetProfile
from petrag.prompts import PromptBuilder
from petrag.sources import from_session_package

ROOT = Path(__file__).resolve().parents[1]


# ---------- 檢索（甲的模組）----------

def make_retriever(cfg: dict[str, Any]) -> tuple[Any, str]:
    """回傳 (retriever, 說明文字)。"""
    retriever = retrieval.make_retriever(cfg)
    if cfg.get("retrieval", {}).get("impl", "fake") == "chroma":
        return retriever, "Chroma 向量索引"
    return retriever, "離線字面比對（FakeRetriever，fixtures/chunks.jsonl）"


# ---------- 離線示範 LLM ----------

PATTERN_HINTS = [  # (觀察到的字, 證型)
    (("淡白", "白膩", "軟便", "偏軟", "怕冷", "胖大"), ("脾虛濕盛", "氣血兩虛")),
    (("紅", "黃", "癢", "泛紅"), ("血熱生風", "濕熱蘊脾")),
    (("頻尿", "尿少"), ("膀胱濕熱",)),
    (("少苔", "便乾", "口渴"), ("陰虛火旺",)),
    (("緊張", "嘔吐"), ("肝鬱氣滯",)),
]
NEED_HINTS = [
    (("軟", "腹瀉", "嘔吐", "腸胃"), "腸胃敏感"), (("癢", "皮膚", "毛"), "皮膚毛髮"),
    (("胖", "體重", "過重"), "體重控制"), (("尿",), "泌尿道"), (("挑食", "挑嘴"), "挑嘴"),
    (("關節", "僵硬"), "關節"),
]


@dataclass
class OfflineLLM:
    """不打 API 的示範 LLM：用簡單規則產生 QueryPlan 和 Result，讓畫面能先做起來。"""

    model: str = "offline-demo"
    _plan: dict = field(default_factory=dict)

    def generate(self, system, messages, images=None) -> str:
        return json.dumps(self.generate_json(system, messages, {}), ensure_ascii=False)

    def generate_json(self, system, messages, schema) -> dict:
        text = messages[0]["content"]
        if "查詢規劃" in system:
            self._plan = self._make_plan(text)
            return self._plan
        return self._make_result(text)

    @staticmethod
    def _section(text: str, title: str) -> str:
        m = re.search(rf"【{title}】\n(.*?)(?=\n【|\Z)", text, re.S)
        return m.group(1) if m else ""

    def _make_plan(self, text: str) -> dict:
        profile = self._section(text, "寵物資料")
        patterns = re.findall(r"^- (.+)$", self._section(text, "證型清單"), re.M)
        needs_vocab = re.findall(r"^- (.+)$", self._section(text, "需求標籤清單"), re.M)
        # 只看回答，不看題目：「體重趨勢：大致穩定」不代表需要體重控制
        profile_answers = re.sub(r'[^：；"\\]+：', "", profile)
        picked = []
        for words, pats in PATTERN_HINTS:
            if any(w in profile_answers for w in words):
                picked += [p for p in pats if p in patterns and p not in picked]
        picked = picked[:2] or patterns[:1]
        species = "貓" if '"cat"' in profile else "狗"
        tongue = (re.search(r'"tongue": "([^"]+)"', profile) or [None, "舌象"])[1]
        queries = [{"kb": "A", "q": f"{tongue} 對應證型與臟腑"[:50]},
                   {"kb": "A", "q": f"{species} {picked[0]} 症狀 病機"[:50]},
                   {"kb": "B", "q": f"{species} {picked[0]} 食療原則 宜忌食材"[:50]}]
        if len(picked) > 1:
            queries.append({"kb": "B", "q": f"{picked[1]} 食療 食材"[:50]})
        needs = [n for words, n in NEED_HINTS if any(w in profile_answers for w in words) and n in needs_vocab]
        age = re.search(r'"age_years": ([\d.]+)', profile)
        if age and float(age.group(1)) >= 7 and "高齡" in needs_vocab:
            needs.append("高齡")
        return {"candidate_patterns": picked, "queries": queries, "needs": needs[:3]}

    def _make_result(self, text: str) -> dict:
        chunk_ids = re.findall(r"^\[([^\]]+)\] 來源", text, re.M)
        products = [json.loads(l) for l in self._section(text, "候選商品").splitlines()
                    if l.startswith("{")]
        a_ids = [c for c in chunk_ids if c.startswith("A")] or chunk_ids[:1]
        b_ids = [c for c in chunk_ids if c.startswith("B")] or chunk_ids[-1:]
        pats = self._plan.get("candidate_patterns", [])
        recs = []
        for p in products[:2]:
            caution = "（離線示範）轉換飼料請用 7 天漸進混合。"  # 成分提醒由 finalize 統一加
            recs.append({"product_id": p["product_id"],
                         "reason": f"（離線示範）符合需求：{'、'.join(p.get('needs', [])) or '一般保健'}",
                         "caution": caution})
        return {
            "health_status": {
                "summary": f"（離線示範，非 AI 分析）整體可能偏向{'、'.join(pats) or '平和'}，"
                           "建議調整飲食並持續觀察。",
                "patterns": [{"name": p, "confidence": "中" if i == 0 else "低",
                              "evidence": ["依舌象與飼主描述"], "sources": a_ids[:2]}
                             for i, p in enumerate(pats)] if a_ids else []},
            "diet_advice": [{"advice": "（離線示範）飲食以溫和、易消化為主，減少生冷與高油脂。",
                             "reason": "依檢索到的食療段落", "sources": b_ids[:2]}] if b_ids else [],
            "products": recs,
            "warnings": ["症狀持續或加重請就醫。"],
        }


# ---------- 組裝 ----------

def load_demo_config() -> dict[str, Any]:
    from petrag.config import load_config
    for name in ("config.yaml", "config.example.yaml"):
        path = ROOT / name
        if path.exists():
            return load_config(path, env=ROOT / ".env")
    return {}


def report_database(cfg: dict[str, Any]) -> Path:
    """scripts/run_handoff.py 存報告的地方；相對路徑從 repo 根目錄算。"""
    return ROOT / cfg.get("handoff", {}).get("database", "data/petrag.sqlite")


def recent_jobs(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """夥伴頁面送來的請求，最新在前。還沒啟動過接收服務（沒有資料庫）時回空清單。"""
    path = report_database(cfg)
    if not path.exists():
        return []
    store = JobStore(path)
    try:
        return store.recent()
    finally:
        store.close()


def submitted_profile(cfg: dict[str, Any], job_id: str) -> PetProfile:
    """我們不存問卷，要顯示時向夥伴的服務讀當次的固定快照。讀不到時 raise SourceError。"""
    node_url = cfg.get("handoff", {}).get("node_url", "http://127.0.0.1:8766")
    return from_session_package(NodeClient(node_url, timeout=2).session_package(job_id))


def make_llm(cfg: dict[str, Any], offline: bool):
    if offline:
        return OfflineLLM(), "離線示範（不呼叫 API）"
    from petrag.llm import make_llm as _make
    llm = _make(cfg.get("llm", {}))
    return llm, f"{cfg.get('llm', {}).get('provider', 'gemini')} · {llm.model}"


def build_pipeline(cfg: dict[str, Any], offline: bool,
                   wrap_llm: Callable[[Any], Any] | None = None) -> tuple[Pipeline, dict[str, str]]:
    llm, llm_note = make_llm(cfg, offline)
    if wrap_llm:
        llm = wrap_llm(llm)
    retriever, ret_note = make_retriever(cfg)
    pipe = Pipeline(llm, retriever, load_products(), top_n=cfg.get("retrieval", {}).get("top_n", 8))
    return pipe, {"LLM": llm_note, "檢索": ret_note}
