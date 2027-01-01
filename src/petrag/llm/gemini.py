"""Gemini 實作（google-genai SDK）。"""
from __future__ import annotations

import logging
import os
from typing import Any

from petrag.llm.base import LLMError, parse_json_object

log = logging.getLogger(__name__)

_ROLE = {"user": "user", "assistant": "model"}


def _reason(e: Exception) -> str:
    """給使用者看的簡短原因；完整錯誤在 log 的 traceback（raise ... from e）。"""
    code = getattr(e, "code", None)
    if code == 429:
        return "已達用量上限（429），免費額度每天會重置"
    if code in (500, 502, 503, 504):
        return f"模型目前忙碌（{code}），請稍後再試"
    return str(e)


class GeminiClient:
    def __init__(self, model: str, api_key: str | None = None,
                 client: Any = None, json_retries: int = 2,
                 temperature: float | None = None,
                 timeout: float = 120, api_attempts: int = 3):
        """
        model：讀 config.llm.model，不寫死。
        client：測試時可以塞假的 client；不給就用 GEMINI_API_KEY 建立。
        json_retries：generate_json 解析失敗時，額外再試幾次。
        timeout、api_attempts：單次呼叫逾時秒數；429、5xx（例如模型忙碌的 503）由 SDK
        退避重試，總共最多試 api_attempts 次。SDK 預設沒有逾時，demo 會卡住好幾分鐘。
        """
        if not model or model == "TBD":
            raise LLMError("請在 config.yaml 設定 llm.model")
        self.model = model
        self.json_retries = json_retries
        self.temperature = temperature
        if client is None:
            key = api_key or os.environ.get("GEMINI_API_KEY")
            if not key:
                raise LLMError("找不到 GEMINI_API_KEY，請放在 .env")
            from google import genai
            from google.genai import types
            client = genai.Client(api_key=key, http_options=types.HttpOptions(
                timeout=int(timeout * 1000),
                retry_options=types.HttpRetryOptions(attempts=api_attempts, initial_delay=2,
                                                     max_delay=15)))
        self._client = client

    # ---- 格式轉換 ----
    @staticmethod
    def _contents(messages: list[dict[str, str]],
                  images: list[tuple[bytes, str]] | None = None) -> list[Any]:
        from google.genai import types
        if not messages:
            raise LLMError("messages 不能是空的")
        contents = []
        for i, m in enumerate(messages):
            role = _ROLE.get(m["role"])
            if role is None:
                raise LLMError(f"不支援的 role：{m['role']!r}")
            parts = [types.Part.from_text(text=m["content"])]
            if images and i == len(messages) - 1:
                if role != "user":
                    raise LLMError("附圖片時最後一則訊息必須是 user")
                parts += [types.Part.from_bytes(data=b, mime_type=mt) for b, mt in images]
            contents.append(types.Content(role=role, parts=parts))
        return contents

    def _call(self, system: str, contents: list[Any], **config: Any) -> str:
        from google.genai import types
        if self.temperature is not None:
            config.setdefault("temperature", self.temperature)
        cfg = types.GenerateContentConfig(system_instruction=system, **config)
        try:
            resp = self._client.models.generate_content(
                model=self.model, contents=contents, config=cfg)
        except Exception as e:  # SDK 的 APIError、網路錯誤等
            raise LLMError(f"Gemini 呼叫失敗：{_reason(e)}") from e
        text = getattr(resp, "text", None)
        if not text:
            raise LLMError("Gemini 沒有回傳文字（可能被安全過濾擋下）")
        return text

    # ---- LLMClient 介面 ----
    def generate(self, system: str, messages: list[dict[str, str]],
                 images: list[tuple[bytes, str]] | None = None) -> str:
        return self._call(system, self._contents(messages, images))

    def generate_json(self, system: str, messages: list[dict[str, str]],
                      schema: dict) -> dict[str, Any]:
        contents = self._contents(messages)
        last_err: Exception | None = None
        for attempt in range(1 + self.json_retries):
            text = self._call(system, contents,
                              response_mime_type="application/json",
                              response_json_schema=schema)
            try:
                return parse_json_object(text)
            except ValueError as e:  # json.JSONDecodeError 也是 ValueError
                last_err = e
                log.warning("Gemini JSON 解析失敗（第 %d 次）：%s", attempt + 1, e)
        raise LLMError(f"重試 {self.json_retries} 次後仍拿不到合法 JSON：{last_err}")
