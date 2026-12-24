"""檢索評估（甲，role-a-retrieval 第 7 步）。

用乙的 fixtures/query_plans.json，每個 QueryPlan 跑一次 retrieve，輸出一張表：
case、名次、chunk_id、score、證型是否命中、是否相關（人工填）。

    python scripts/eval_retrieval.py                  # 用 config.yaml 的 retrieval.impl
    python scripts/eval_retrieval.py --impl fake      # 不呼叫 API

「證型命中」= 段落標的 patterns 和 QueryPlan 的 candidate_patterns 有交集，
只是自動的粗略指標；目標「8 段裡至少 5 段相關」要人工看「相關」欄。
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from petrag.config import load_config  # noqa: E402
from petrag.retrieval import make_retriever  # noqa: E402


def run(retriever, plans, top_n):
    rows = []
    for p in plans:
        out = retriever.retrieve(p["queries"], top_n=top_n)
        want = set(p["candidate_patterns"])
        for rank, c in enumerate(out, 1):
            rows.append({"case_id": p["case_id"], "rank": rank, "chunk_id": c["chunk_id"],
                         "score": round(c["score"], 3), "section": c["section"],
                         "pattern_hit": bool(want & set(c.get("patterns", []))), "relevant": ""})
        if not out:
            rows.append({"case_id": p["case_id"], "rank": 0, "chunk_id": "（沒有結果）",
                         "score": 0, "section": "", "pattern_hit": False, "relevant": ""})
    return rows


def summary(plans, rows):
    lines = ["| case | 段數 | 證型命中 | 要找的證型 |", "| --- | --- | --- | --- |"]
    for p in plans:
        rs = [r for r in rows if r["case_id"] == p["case_id"] and r["rank"] > 0]
        hit = sum(r["pattern_hit"] for r in rs)
        lines.append(f"| {p['case_id']} | {len(rs)} | {hit} | {'、'.join(p['candidate_patterns'])} |")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="config.yaml")
    ap.add_argument("--impl", choices=["fake", "chroma"])
    ap.add_argument("--plans", default=str(ROOT / "fixtures" / "query_plans.json"))
    ap.add_argument("--out", default=str(ROOT / "eval_runs"))
    args = ap.parse_args(argv)

    cfg_path = Path(args.config)
    cfg = load_config(cfg_path) if cfg_path.exists() else load_config(ROOT / "config.example.yaml")
    if args.impl:
        cfg.setdefault("retrieval", {})["impl"] = args.impl
    top_n = int(cfg.get("retrieval", {}).get("top_n", 8))
    plans = json.loads(Path(args.plans).read_text("utf-8"))
    rows = run(make_retriever(cfg), plans, top_n)

    out = Path(args.out) / f"retrieval-{datetime.now():%Y%m%d-%H%M%S}"
    out.mkdir(parents=True, exist_ok=True)
    with (out / "results.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    text = f"# 檢索評估\n\n- 實作：{cfg['retrieval']['impl']}\n- top_n：{top_n}\n\n{summary(plans, rows)}\n"
    (out / "summary.md").write_text(text, encoding="utf-8")
    print(text)
    print(f"明細：{out / 'results.csv'}（「relevant」欄請人工填 1 或 0）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
