"""Pipeline：整條線上查詢流程，唯一知道呼叫順序的地方。

紅旗檢查 → ①② Planner → ③ Retriever（甲）→ ④ ProductFilter
→ 遮住段落裡的過敏食材 → ⑤⑥ Generator → ⑦ OutputGuard（不通過帶錯誤重試 1 次，仍失敗就清理）

回傳的 Result 多一個 status 欄位：
- "ok"：正常結果。vet_visit 是「近期看診」的理由，reminders 是要飼主再確認的事，沒有就是空清單
- "referral"：紅旗命中，只提示就醫
- "error"：檢索或 LLM 失敗，回友善訊息，不讓 app 當掉
"""
from __future__ import annotations

import logging
from typing import Any

from petrag import output_guard
from petrag.contracts import RetrievalError, RetrievalQuery, RetrievedChunk, Retriever
from petrag.food_allergens import mask_chunks
from petrag.generator import Generator
from petrag.llm.base import LLMClient, LLMError
from petrag.planner import Planner, PlanError
from petrag.product_filter import Product, ProductFilter
from petrag.profile import PetProfile
from petrag.prompts import PromptBuilder
from petrag.red_flags import red_flags, referral_result, reminders, visit_soon
from petrag.retrieval.merge import merge_results

log = logging.getLogger(__name__)


def error_result(message: str) -> dict[str, Any]:
    return {"status": "error", "message": message,
            "disclaimer": output_guard.DISCLAIMER}


class Pipeline:
    def __init__(self, llm: LLMClient, retriever: Retriever, products: list[Product],
                 builder: PromptBuilder | None = None, top_n: int = 8,
                 product_limit: int = 8, guard_retries: int = 1):
        builder = builder or PromptBuilder()
        self.planner = Planner(llm, builder)
        self.generator = Generator(llm, builder)
        self.retriever = retriever
        self.patterns = builder.patterns
        self.product_filter = ProductFilter(products)
        self.top_n = top_n
        self.product_limit = product_limit
        self.guard_retries = guard_retries

    def _retrieve(self, profile: PetProfile,
                  queries: list[RetrievalQuery]) -> list[RetrievedChunk]:
        """多拿一些段落，去掉只適用另一個物種的，再取前 top_n 段。

        retrieve() 的約定沒有物種參數，所以在這裡過濾；沒標 species 當作貓狗都適用。
        """
        species = profile["pet"]["species"]
        found = self.retriever.retrieve(queries, top_n=self.top_n * 3)
        fits = [(c, c["score"]) for c in found if species in (c.get("species") or [species])]
        return merge_results(queries, fits, self.top_n)

    def run(self, profile: PetProfile) -> dict[str, Any]:
        reasons = red_flags(profile)
        if reasons:
            return referral_result(reasons)
        try:
            plan = self.planner.plan(profile)                                      # ① ②
            chunks = self._retrieve(profile, plan["queries"])                      # ③
            products = self.product_filter.filter(profile, plan["needs"],
                                                  limit=self.product_limit)        # ④
            # LLM 只看得到遮住過敏食材的段落；結果的出處仍用原本的段落
            shown = mask_chunks(chunks, profile.get("owner_report", {}).get("allergies", []))
            result = self.generator.generate(profile, shown, products)             # ⑤ ⑥
            errors = output_guard.validate(result, chunks, products, profile,
                                           self.patterns)                          # ⑦
            retried = False
            for _ in range(self.guard_retries):
                if not errors:
                    break
                log.info("Result 沒通過 OutputGuard，帶錯誤重試：%s", errors)
                retried = True
                result = self.generator.generate(profile, shown, products,
                                                 errors=errors, previous_output=result)
                errors = output_guard.validate(result, chunks, products, profile,
                                               self.patterns)
            if errors:
                log.warning("重試後仍不通過，拿掉有問題的部分：%s", errors)
                result = output_guard.sanitize(result, chunks, products, profile, self.patterns)
        except RetrievalError as e:
            log.exception("檢索失敗")
            return error_result(f"知識庫查詢暫時失敗，請稍後再試。（{e}）")
        except (LLMError, PlanError) as e:
            log.exception("LLM 失敗")
            return error_result(f"AI 分析暫時失敗，請稍後再試。（{e}）")

        out = output_guard.finalize(result, products, profile)
        out["status"] = "ok"
        out["vet_visit"] = visit_soon(profile)
        out["reminders"] = reminders(profile)
        out["sources"] = [{"chunk_id": c["chunk_id"], "source": c["source"],
                           "section": c["section"]} for c in chunks]
        out["debug"] = {"plan": plan, "candidate_ids": [p["product_id"] for p in products],
                        "guard_retried": retried, "guard_errors": errors}
        return out
