"""Generator：LLM 第 2 次呼叫（流程圖 ⑤＋⑥）。"""
from __future__ import annotations

from typing import Any

from petrag.contracts import RetrievedChunk
from petrag.llm.base import LLMClient
from petrag.product_filter import Product
from petrag.profile import PetProfile
from petrag.prompts import PromptBuilder


class Generator:
    def __init__(self, llm: LLMClient, builder: PromptBuilder | None = None):
        self.llm = llm
        self.builder = builder or PromptBuilder()

    def generate(self, profile: PetProfile, chunks: list[RetrievedChunk],
                 products: list[Product], errors: list[str] | None = None,
                 previous_output: Any = None) -> dict[str, Any]:
        """errors 有值時是 OutputGuard 失敗後的重試：同一個模板加上錯誤重組。"""
        prompt = self.builder.build("generate", profile=profile, chunks=chunks,
                                    products=products, errors=errors,
                                    previous_output=previous_output)
        return self.llm.generate_json(prompt.system, prompt.messages, schema=prompt.schema)
