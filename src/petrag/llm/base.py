"""LLM 抽象層介面。業務程式只認 LLMClient，不知道背後是 Gemini 還是 GPT。

messages 格式：[{"role": "user" | "assistant", "content": str}, ...]，
由各實作翻成自家格式（例如 Gemini 的 "model"）。
"""
import json
import re
from typing import Any, Protocol


class LLMError(Exception):
    """呼叫 LLM 失敗：API 錯誤、沒有回應，或重試後仍拿不到合法 JSON。"""


class LLMClient(Protocol):
    model: str

    def generate(self, system: str, messages: list[dict[str, str]],
                 images: list[tuple[bytes, str]] | None = None) -> str:
        """回傳文字。images 是 [(圖片 bytes, mime_type), ...]，附在最後一則 user 訊息。"""
        ...

    def generate_json(self, system: str, messages: list[dict[str, str]],
                      schema: dict) -> dict[str, Any]:
        """回傳符合 schema 的 dict。解析失敗由實作自己重試，失敗才 raise LLMError。"""
        ...


_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL)


def parse_json_object(text: str) -> dict[str, Any]:
    """把 LLM 回的文字解析成 dict。容忍外面包一層 ```json ... ```。"""
    if text is None:
        raise ValueError("LLM 沒有回傳文字")
    m = _FENCE.match(text)
    body = m.group(1) if m else text
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError(f"預期 JSON 物件，拿到 {type(data).__name__}")
    return data
