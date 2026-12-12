"""假的 LLM：測試與離線開發用，不呼叫任何 API。"""
from __future__ import annotations

import json
from typing import Any, Callable

from petrag.llm.base import LLMError


class FakeLLM:
    """依序回傳 responses；也可以給一個函式 (system, messages) -> 回應。

    回應是 dict 時 generate 會轉成 JSON 字串；generate_json 收到字串會先解析。
    每次呼叫都記在 self.calls，方便測試檢查 prompt。
    """

    model = "fake"

    def __init__(self, responses: list[Any] | Callable[[str, list[dict]], Any]):
        self._responses = responses
        self.calls: list[dict[str, Any]] = []

    def _next(self, system: str, messages: list[dict]) -> Any:
        self.calls.append({"system": system, "messages": messages})
        if callable(self._responses):
            return self._responses(system, messages)
        if not self._responses:
            raise LLMError("FakeLLM 沒有更多預設回應")
        resp = self._responses.pop(0)
        if isinstance(resp, Exception):
            raise resp
        return resp

    def generate(self, system: str, messages: list[dict[str, str]],
                 images: list[tuple[bytes, str]] | None = None) -> str:
        resp = self._next(system, messages)
        return resp if isinstance(resp, str) else json.dumps(resp, ensure_ascii=False)

    def generate_json(self, system: str, messages: list[dict[str, str]],
                      schema: dict) -> dict[str, Any]:
        resp = self._next(system, messages)
        return json.loads(resp) if isinstance(resp, str) else resp
