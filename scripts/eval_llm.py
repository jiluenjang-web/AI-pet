"""用真的 LLM 跑 data/pets 的寵物，記錄每次呼叫並輸出評估報告。

    python scripts/eval_llm.py                      # 全部寵物各跑 1 輪
    python scripts/eval_llm.py --pets sample-cat-001 --runs 2
    python scripts/eval_llm.py --offline            # 不打 API，只驗證流程

每隻寵物一輪至少 2 次 LLM 呼叫（規劃＋生成），檢查不通過最多 4 次。
免費額度很少，所以用 --max-calls 設上限，超過就停。

輸出到 eval_runs/<時間>/：report.md（給人看）、runs.json（完整 prompt 與原始輸出）。
自動檢查只挑出「值得看一眼」的地方，建議好不好仍要人判斷。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_CHUNKS = ROOT / "tests" / "data" / "chunks_sample.jsonl"   # --all-chunks 用
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "viewer")]

import demo_backend as backend  # noqa: E402
from petrag import vocab  # noqa: E402
from petrag.llm import LLMError  # noqa: E402
from petrag.pipeline import Pipeline  # noqa: E402
from petrag.product_filter import allergen_groups, load_products  # noqa: E402
from petrag.prompts import PromptBuilder  # noqa: E402
from petrag.retrieval.fake import load_chunks  # noqa: E402
from petrag.sources import FileSource, load_profile  # noqa: E402

# 只在簡體出現的常用字；命中代表可能混入簡體
SIMPLIFIED = set("这们来时会对说为发经过还进动现实样应关气热证阴阳肾宠鸡鱼养护饮选择与点体湿温虚凉")
ASSERTIVE = ("確診", "罹患", "治癒", "根治", "一定是", "保證")


class CallLimit(LLMError):
    """超過 --max-calls。"""


class RecordingLLM:
    """包住任何 LLMClient，記下每次呼叫的 prompt、輸出與耗時。"""

    def __init__(self, inner: Any, max_calls: int | None = None):
        self.inner = inner
        self.model = inner.model
        self.max_calls = max_calls
        self.calls: list[dict[str, Any]] = []

    def _record(self, system: str, messages: list[dict], call: Any) -> Any:
        if self.max_calls is not None and len(self.calls) >= self.max_calls:
            raise CallLimit(f"已達呼叫上限 {self.max_calls} 次")
        rec: dict[str, Any] = {"system": system, "messages": messages}
        self.calls.append(rec)
        start = time.monotonic()
        try:
            rec["output"] = call()
            return rec["output"]
        except LLMError as e:
            rec["error"] = str(e)
            raise
        finally:
            rec["seconds"] = round(time.monotonic() - start, 2)

    def generate(self, system, messages, images=None) -> str:
        return self._record(system, messages,
                            lambda: self.inner.generate(system, messages, images))

    def generate_json(self, system, messages, schema) -> dict[str, Any]:
        return self._record(system, messages,
                            lambda: self.inner.generate_json(system, messages, schema))


def check_result(result: dict[str, Any], profile: dict[str, Any],
                 patterns: list[str]) -> list[str]:
    """回傳需要人看一眼的地方；OutputGuard 已經擋掉的錯誤不在這裡重複檢查。"""
    if result.get("status") == "referral":
        return ["紅旗命中，只提示就醫，沒有呼叫 LLM"]
    if result.get("status") != "ok":
        return [f"status 是 {result.get('status')}：{result.get('message', '')}"]
    notes: list[str] = []
    debug = result.get("debug", {})
    if debug.get("guard_retried"):
        notes.append("第一次輸出沒通過 OutputGuard，有重試")
    if debug.get("guard_errors"):
        notes.append(f"重試後仍不通過，已清理：{'；'.join(debug['guard_errors'])}")

    names = [p["name"] for p in result["health_status"]["patterns"]]
    outside = [n for n in names if n not in patterns]
    if outside:
        notes.append(f"證型不在清單中：{'、'.join(outside)}")
    dropped = [p for p in debug.get("plan", {}).get("candidate_patterns", []) if p not in names]
    if dropped:
        notes.append(f"規劃時推測、最後沒寫進結果的證型：{'、'.join(dropped)}")

    kb = {s["chunk_id"]: s["chunk_id"][:1] for s in result.get("sources", [])}
    for i, a in enumerate(result["diet_advice"], 1):
        if not any(kb.get(s) == "B" for s in a["sources"]):
            notes.append(f"第 {i} 條飲食建議沒有引用 B（飲食）段落")

    groups = {g for t in profile["owner_report"].get("allergies", []) for g in allergen_groups(t)}
    for i, a in enumerate(result["diet_advice"], 1):
        hits = groups & allergen_groups(a["advice"])
        if hits:
            notes.append(f"第 {i} 條飲食建議提到飼主的過敏原（{'、'.join(sorted(hits))}），"
                         "確認是叫飼主避開還是推薦")

    text = json.dumps({k: result[k] for k in ("health_status", "diet_advice", "warnings")}
                      | {"products": [{k: p.get(k) for k in ("reason", "caution")}
                                      for p in result["products"]]}, ensure_ascii=False)
    simp = sorted(set(text) & SIMPLIFIED)
    if simp:
        notes.append(f"可能混入簡體字：{'、'.join(simp)}")
    strong = [w for w in ASSERTIVE if w in text]
    if strong:
        notes.append(f"語氣可能太肯定：{'、'.join(strong)}")
    if not result["warnings"]:
        notes.append("warnings 是空的，確認這隻寵物真的沒有需要提醒就醫的狀況")
    return notes


def _run_md(run: dict[str, Any]) -> str:
    r = run["result"]
    lines = [f"## {run['pet_id']}（第 {run['round']} 輪）", "",
             f"LLM 呼叫 {len(run['calls'])} 次，共 {sum(c['seconds'] for c in run['calls']):.1f} 秒", "",
             "**寵物資料**", "", "```json",
             json.dumps(run["profile"], ensure_ascii=False, indent=2), "```", "", "**自動檢查**", ""]
    lines += [f"- {n}" for n in run["notes"]] or ["- 沒有挑出問題"]
    lines.append("")
    if r.get("status") != "ok":
        lines += [f"> {w}" for w in r.get("warnings", [])]
        return "\n".join(lines)
    plan = r["debug"]["plan"]
    lines += ["**規劃**", "", f"- 候選證型：{'、'.join(plan['candidate_patterns'])}",
              f"- needs：{'、'.join(plan['needs']) or '（無）'}"]
    lines += [f"- 查 {q['kb']}：{q['q']}" for q in plan["queries"]]
    lines += ["", "**健康狀態**", "", r["health_status"]["summary"], ""]
    for p in r["health_status"]["patterns"]:
        lines.append(f"- {p['name']}（{p['confidence']}）：{'；'.join(p['evidence'])} "
                     f"[{', '.join(p['sources'])}]")
    lines += ["", "**飲食建議**", ""]
    lines += [f"{i}. {a['advice']} 理由：{a['reason']} [{', '.join(a['sources'])}]"
              for i, a in enumerate(r["diet_advice"], 1)]
    lines += ["", "**商品**", ""]
    lines += [f"- {p['name']}（{p['product_id']}）：{p['reason']} 注意：{p['caution'] or '（無）'}"
              for p in r["products"]] or ["- （沒有推薦）"]
    lines += ["", "**提醒**", ""]
    lines += [f"- {w}" for w in r["warnings"]] or ["- （無）"]
    return "\n".join(lines)


def report_md(runs: list[dict[str, Any]], info: dict[str, str]) -> str:
    head = ["# LLM 建議品質評估", ""] + [f"- {k}：{v}" for k, v in info.items()]
    return "\n".join(head) + "\n\n" + "\n\n".join(_run_md(r) for r in runs) + "\n"


class AllChunks:
    """不檢索，直接給全部段落：把檢索好壞和 LLM 寫得好不好分開看。只適合段落很少的時候。"""

    def __init__(self, chunks: list[dict[str, Any]]):
        self.chunks = [{**c, "score": 1.0} for c in chunks]

    def retrieve(self, queries, top_n: int = 8):
        return self.chunks


def evaluate(llm: RecordingLLM, retriever: Any, patterns: list[str], pet_ids: list[str],
             source: Any, rounds: int = 1, top_n: int = 8,
             on_run: Any = None) -> list[dict[str, Any]]:
    pipe = Pipeline(llm, retriever, load_products(),
                    builder=PromptBuilder(patterns=patterns), top_n=top_n)
    runs = []
    for n in range(1, rounds + 1):
        for pet_id in pet_ids:
            if llm.max_calls is not None and len(llm.calls) >= llm.max_calls:
                print(f"已達呼叫上限 {llm.max_calls} 次，略過 {pet_id} 第 {n} 輪", file=sys.stderr)
                continue
            before = len(llm.calls)
            profile = load_profile(source, pet_id)
            result = pipe.run(profile)
            runs.append({"pet_id": pet_id, "round": n, "profile": profile, "result": result,
                         "notes": check_result(result, profile, patterns),
                         "calls": llm.calls[before:]})
            if on_run:
                on_run(runs)
    return runs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pets", nargs="*", help="預設跑 data/pets 全部")
    ap.add_argument("--runs", type=int, default=1, help="每隻寵物跑幾輪")
    ap.add_argument("--max-calls", type=int, default=10, help="LLM 呼叫上限")
    ap.add_argument("--model", help="暫時換模型，例如設定的模型忙碌時；預設讀 config")
    ap.add_argument("--all-chunks", action="store_true", help="不檢索，把測試段落全部給 LLM")
    ap.add_argument("--offline", action="store_true", help="用離線示範 LLM，不打 API")
    ap.add_argument("--out", type=Path, default=ROOT / "eval_runs")
    args = ap.parse_args(argv)

    cfg = backend.load_demo_config()
    if args.model:
        cfg["llm"] = {**cfg.get("llm", {}), "model": args.model}
    try:
        inner, llm_note = backend.make_llm(cfg, args.offline)
    except LLMError as e:
        print(e, file=sys.stderr)
        return 2
    llm = RecordingLLM(inner, max_calls=args.max_calls)
    retriever, ret_note = backend.make_retriever(cfg)
    if args.all_chunks:
        retriever, ret_note = AllChunks(load_chunks(SAMPLE_CHUNKS)), "不檢索，給全部測試段落（tests/data，非真實書籍內容）"
    patterns = vocab.load_list("patterns")
    source = FileSource(ROOT / "data" / "pets")
    now = datetime.now()
    out = args.out / now.strftime("%Y%m%d-%H%M%S-%f")
    out.mkdir(parents=True)

    def save(runs: list[dict[str, Any]]) -> None:
        """每跑完一隻就存檔，中途斷掉也不會白花額度。"""
        info = {"時間": now.strftime("%Y-%m-%d %H:%M"), "LLM": llm_note, "檢索": ret_note,
                "LLM 呼叫總數": str(len(llm.calls))}
        (out / "report.md").write_text(report_md(runs, info), encoding="utf-8")
        (out / "runs.json").write_text(json.dumps({"info": info, "runs": runs},
                                                  ensure_ascii=False, indent=2), encoding="utf-8")

    runs = evaluate(llm, retriever, patterns, args.pets or source.list_ids(), source,
                    rounds=args.runs, top_n=cfg.get("retrieval", {}).get("top_n", 8), on_run=save)
    for r in runs:
        print(f"{r['pet_id']} 第 {r['round']} 輪：{r['result']['status']}，"
              f"{len(r['calls'])} 次呼叫，{len(r['notes'])} 個要看的地方")
    print(f"報告：{out / 'report.md'}")
    return 0 if runs and all(r["result"]["status"] != "error" for r in runs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
