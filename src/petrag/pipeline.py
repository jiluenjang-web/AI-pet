"""Pipeline：整條線上查詢流程，唯一知道呼叫順序的地方。

紅旗檢查（選項、數字、照片）→ ①② Planner（順便讀飼主的文字，有急症就停）→ ③ Retriever（甲）→ ④ ProductFilter
→ 遮住段落裡的過敏食材 → ⑤⑥ Generator → ⑦ OutputGuard（不通過帶錯誤重試 1 次，仍失敗就清理）
→ 有候選卻沒選商品時，由程式補上一般選擇

回傳的 Result 多一個 status 欄位：
- "ok"：正常結果。vet_visit 是「近期看診」的理由，visit_details 是每個理由的依據和可能的問題，reminders 是要飼主再確認的事，沒有就是空清單
- "referral"：紅旗命中，只提示就醫
- "error"：檢索或 LLM 失敗，回友善訊息，不讓 app 當掉
"""
from __future__ import annotations

import logging
from typing import Any

from petrag import output_guard
from petrag.conditions import condition_reminder, conditions
from petrag.contracts import RetrievalError, RetrievalQuery, RetrievedChunk, Retriever
from petrag.food_allergens import mask_chunks
from petrag.generator import Generator
from petrag.llm.base import LLMClient, LLMError
from petrag.planner import Planner, PlanError
from petrag.product_filter import Product, ProductFilter, general_picks
from petrag.profile import PetProfile
from petrag.prompts import PromptBuilder
from petrag.red_flags import (NOT_READ, keyword_reminder, red_flags, referral_result, reminders, soon_details,
                              visit_soon)
from petrag.text_signs import owner_text, unclear_notes, unexplained, with_signs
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

    def _check(self, result: Any, chunks: list[RetrievedChunk], products: list[Product],
               profile: PetProfile) -> list[str]:
        """OutputGuard 的檢查，加上「有候選就一定要選商品」。"""
        errors = output_guard.validate(result, chunks, products, profile, self.patterns)
        if products and isinstance(result, dict) and result.get("products") == []:
            errors.append(output_guard.NO_PRODUCT)
        return errors

    def run(self, profile: PetProfile) -> dict[str, Any]:
        # 就醫判斷分兩段：選項、數字、照片先看；飼主寫的文字由 ② 順便讀。judged 只給就醫判斷用，不進 prompt
        judged = with_signs(profile, [])
        if reasons := red_flags(judged):
            return referral_result(reasons, judged)
        try:
            plan = self.planner.plan(profile)                                      # ① ②
        except (LLMError, PlanError) as e:
            log.exception("查詢規劃失敗，文字改用關鍵字檢查")
            if reasons := red_flags(profile):
                return referral_result(reasons, profile)
            return error_result(f"AI 分析暫時失敗，請稍後再試。（{e}）")

        wrote, by_keyword = bool(owner_text(profile)), red_flags(profile)
        text_notes: list[str] = []
        if not wrote:
            by_keyword = []
        elif "signs" in plan:
            judged = with_signs(profile, plan["signs"], plan.get("unclear_signs", []))
        else:
            judged, text_notes = profile, [NOT_READ]
        if reasons := red_flags(judged):
            log.info("飼主的文字提到急症，不再檢索：%s", reasons)
            return referral_result(reasons, judged)
        text_notes += unclear_notes(judged)
        if by_keyword := unexplained(judged, by_keyword):
            text_notes.append(keyword_reminder(by_keyword))

        try:
            chunks = self._retrieve(profile, plan["queries"])                      # ③
            eligible = self.product_filter.filter(profile, plan["needs"], limit=None)  # ④
            products = eligible[:self.product_limit]
            # LLM 只看得到遮住過敏食材的段落；結果的出處仍用原本的段落
            shown = mask_chunks(chunks, profile.get("owner_report", {}).get("allergies", []))
            result = self.generator.generate(profile, shown, products)             # ⑤ ⑥
            errors = self._check(result, chunks, products, profile)                # ⑦
            retried = False
            for _ in range(self.guard_retries):
                if not errors:
                    break
                log.info("Result 沒通過 OutputGuard，帶錯誤重試：%s", errors)
                retried = True
                only_products = errors == [output_guard.NO_PRODUCT]
                try:
                    again = self.generator.generate(profile, shown, products,
                                                    errors=errors, previous_output=result)
                except LLMError as e:
                    if not only_products:
                        raise
                    log.warning("重選商品時 LLM 失敗，沿用原本的分析：%s", e)
                    break
                again_errors = self._check(again, chunks, products, profile)
                if only_products and again_errors:
                    break       # 原本的分析沒有問題，只缺商品，不換成有錯的版本
                result, errors = again, again_errors
            broken = [e for e in errors if e != output_guard.NO_PRODUCT]
            if broken:
                log.warning("重試後仍不通過，拿掉有問題的部分：%s", errors)
                result = output_guard.sanitize(result, chunks, products, profile, self.patterns)
        except RetrievalError as e:
            log.exception("檢索失敗")
            return error_result(f"知識庫查詢暫時失敗，請稍後再試。（{e}）")
        except LLMError as e:
            log.exception("LLM 失敗")
            return error_result(f"AI 分析暫時失敗，請稍後再試。（{e}）")

        filled = bool(eligible) and not result["products"]
        if filled:
            log.info("模型沒有選商品，由程式補上一般選擇")
            result = {**result, "products": general_picks(eligible, profile, plan["needs"])}
        vet_visit = visit_soon(judged)
        # 內容被檢查清掉，或建議近期看診時，不能說可以維持原本的飲食
        keep = not broken and not vet_visit and output_guard.keeps_current_diet(result, profile)
        out = output_guard.finalize(result, eligible, profile)
        out["diet_note"] = ""
        if keep:
            out["diet_note"] = output_guard.KEEP_DIET_NOTE + (output_guard.KEEP_DIET_PRODUCTS if out["products"] else "")
        out["status"] = "ok"
        out["vet_visit"] = vet_visit
        out["visit_details"] = soon_details(vet_visit, judged)
        found = conditions(profile)
        out["reminders"] = ([condition_reminder(found)] if found else []) + text_notes + reminders(profile)
        out["sources"] = [{"chunk_id": c["chunk_id"], "source": c["source"],
                           "section": c["section"]} for c in chunks]
        out["debug"] = {"plan": plan, "candidate_ids": [p["product_id"] for p in products],
                        "guard_retried": retried, "guard_errors": errors, "products_filled": filled}
        return out
