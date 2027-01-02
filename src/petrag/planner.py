"""Planner：LLM 第 1 次呼叫（流程圖 ①＋②）。

PetProfile → PromptBuilder("plan") → llm.generate_json → 檢查 → QueryPlan

檢查不通過時，帶著錯誤訊息重組 prompt 再試（預設 1 次）；
仍不通過就把不合規的部分拿掉或截斷後回傳，並記 log。
"""
from __future__ import annotations

import logging
from typing import Any, NotRequired, TypedDict

from petrag.contracts import RetrievalQuery
from petrag.llm.base import LLMClient
from petrag.profile import PetProfile
from petrag.prompts import PromptBuilder
from petrag.text_signs import SIGNS, UNCLEAR, has_urgent

log = logging.getLogger(__name__)

MAX_QUERIES = 6          # doc/spec/retrieval.md〈RetrievalQuery〉：一次最多 6 句
MAX_PER_KB = 3           # A、B 各至多 3 句
MAX_Q_CHARS = 50         # 每句 50 字以內
MAX_PATTERNS = 3
MAX_NEEDS = 3


class QueryPlan(TypedDict):
    candidate_patterns: list[str]
    queries: list[RetrievalQuery]   # 只有這欄是共用約定
    needs: list[str]
    signs: NotRequired[list[str]]   # 飼主文字提到的狀況，見 text_signs；模型沒給時沒有這一欄
    unclear_signs: NotRequired[list[str]]   # 有提到、但資訊不足的狀況
    case_id: NotRequired[str]
    case: NotRequired[str]


class PlanError(Exception):
    """重試後仍產生不出任何可用的 queries。"""


def validate_plan(plan: Any, patterns: list[str], needs: list[str]) -> list[str]:
    """回傳錯誤訊息清單（繁中，會直接放進重試 prompt）。空清單代表通過。"""
    if not isinstance(plan, dict):
        return ["輸出必須是 JSON 物件"]
    errors: list[str] = []
    for key in ("candidate_patterns", "queries", "needs"):
        if not isinstance(plan.get(key), list):
            errors.append(f"缺少 {key} 或 {key} 不是陣列")
    if errors:
        return errors

    pats = plan["candidate_patterns"]
    if not 1 <= len(pats) <= MAX_PATTERNS:
        errors.append(f"candidate_patterns 要 1–{MAX_PATTERNS} 個，現在 {len(pats)} 個")
    bad = [p for p in pats if p not in patterns]
    if bad:
        errors.append(f"candidate_patterns 不在證型清單中：{'、'.join(map(str, bad))}")

    qs = plan["queries"]
    if not 1 <= len(qs) <= MAX_QUERIES:
        errors.append(f"queries 要 1–{MAX_QUERIES} 句，現在 {len(qs)} 句")
    count = {"A": 0, "B": 0}
    for i, q in enumerate(qs, 1):
        if not isinstance(q, dict) or q.get("kb") not in count:
            errors.append(f"第 {i} 句 queries 的 kb 必須是 A 或 B")
            continue
        count[q["kb"]] += 1
        text = q.get("q")
        if not isinstance(text, str) or not text.strip():
            errors.append(f"第 {i} 句 queries 的 q 是空的")
        elif len(text) > MAX_Q_CHARS:
            errors.append(f"第 {i} 句 queries 超過 {MAX_Q_CHARS} 字：{text}")
    for kb, n in count.items():
        if n == 0:
            errors.append(f"queries 至少要有 1 句查 {kb}")
        elif n > MAX_PER_KB:
            errors.append(f"查 {kb} 的 queries 最多 {MAX_PER_KB} 句，現在 {n} 句")

    ns = plan["needs"]
    if len(ns) > MAX_NEEDS:
        errors.append(f"needs 最多 {MAX_NEEDS} 個，現在 {len(ns)} 個")
    bad = [n for n in ns if n not in needs]
    if bad:
        errors.append(f"needs 不在需求標籤清單中：{'、'.join(map(str, bad))}")
    return errors


def sanitize_plan(plan: dict[str, Any], patterns: list[str], needs: list[str]) -> QueryPlan:
    """重試後仍不合規時的最後手段：只留下合規的部分。"""
    pats = [p for p in plan.get("candidate_patterns") or [] if p in patterns][:MAX_PATTERNS]
    count = {"A": 0, "B": 0}
    queries: list[RetrievalQuery] = []
    for q in plan.get("queries") or []:
        if not isinstance(q, dict) or q.get("kb") not in count:
            continue
        text = q.get("q")
        if not isinstance(text, str) or not text.strip():
            continue
        if count[q["kb"]] >= MAX_PER_KB or len(queries) >= MAX_QUERIES:
            continue
        count[q["kb"]] += 1
        queries.append({"kb": q["kb"], "q": text.strip()[:MAX_Q_CHARS]})
    ns = [n for n in plan.get("needs") or [] if n in needs][:MAX_NEEDS]
    return {"candidate_patterns": pats, "queries": queries, "needs": ns}


def read_signs(plan: Any) -> list[str] | None:
    """模型挑的狀況代碼。沒有給，或給的全都不認得時回 None，由關鍵字規則接手。"""
    codes = plan.get("signs") if isinstance(plan, dict) else None
    if not isinstance(codes, list):
        return None
    known = [c for c in codes if isinstance(c, str) and c in SIGNS]
    if len(known) < len(codes):
        log.warning("signs 有不認得的代碼：%s", codes)
    return known if known or not codes else None


def read_unclear(plan: Any) -> list[str]:
    """模型回報「有提到、但資訊不足」的代碼。沒有給就當作沒有。"""
    codes = plan.get("unclear_signs") if isinstance(plan, dict) else None
    return [c for c in codes if isinstance(c, str) and c in UNCLEAR] if isinstance(codes, list) else []


class Planner:
    def __init__(self, llm: LLMClient, builder: PromptBuilder | None = None,
                 max_retries: int = 1):
        self.llm = llm
        self.builder = builder or PromptBuilder()
        self.max_retries = max_retries

    def plan(self, profile: PetProfile) -> QueryPlan:
        patterns, needs = self.builder.patterns, self.builder.needs
        prompt = self.builder.build("plan", profile=profile)
        raw = self.llm.generate_json(prompt.system, prompt.messages, schema=prompt.schema)
        errors = validate_plan(raw, patterns, needs)
        signs, unclear = read_signs(raw), read_unclear(raw)

        for _ in range(self.max_retries):
            if not errors or has_urgent(profile, signs or [], unclear):       # 急症不會用到查詢計畫，不必為了它重試
                break
            log.info("QueryPlan 不合規，帶錯誤重試：%s", errors)
            prompt = self.builder.build("plan", profile=profile,
                                        errors=errors, previous_output=raw)
            raw = self.llm.generate_json(prompt.system, prompt.messages, schema=prompt.schema)
            errors = validate_plan(raw, patterns, needs)
            again = read_signs(raw)
            if again is not None:               # 兩次挑的都算，不因為重試漏掉
                signs = list(dict.fromkeys([*(signs or []), *again]))
            unclear = list(dict.fromkeys([*unclear, *read_unclear(raw)]))

        found: dict[str, Any] = {} if signs is None else {"signs": signs, "unclear_signs": unclear}
        if not errors:
            return {"candidate_patterns": list(raw["candidate_patterns"]),
                    "queries": [{"kb": q["kb"], "q": q["q"].strip()} for q in raw["queries"]],
                    "needs": list(raw["needs"]), **found}

        log.warning("重試後 QueryPlan 仍不合規，改用清理後的結果：%s", errors)
        plan = sanitize_plan(raw if isinstance(raw, dict) else {}, patterns, needs)
        if not plan["queries"] and not has_urgent(profile, signs or [], unclear):
            raise PlanError(f"產生不出可用的 queries：{errors}")
        return {**plan, **found}
