from typing import Any

from petrag.llm.base import LLMClient, LLMError, parse_json_object

__all__ = ["LLMClient", "LLMError", "parse_json_object", "make_llm"]


def make_llm(cfg: dict[str, Any]) -> LLMClient:
    """cfg 是 config.yaml 的 llm 區塊。之後加 GPT：新增 llm/openai.py，這裡多一個分支。"""
    provider = cfg.get("provider", "gemini")
    if provider == "gemini":
        from petrag.llm.gemini import GeminiClient
        return GeminiClient(model=cfg.get("model", ""),
                            temperature=cfg.get("temperature"),
                            timeout=cfg.get("timeout", 120),
                            api_attempts=cfg.get("api_attempts", 3))
    raise LLMError(f"未知的 llm.provider：{provider!r}")
