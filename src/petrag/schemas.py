"""LLM 結構化輸出用的 JSON schema。

只用 Gemini 與 OpenAI 都支援的子集合（type、properties、required、items、enum）。
數量限制（例如 queries 最多 6 句）寫在 prompt 裡，並由 OutputGuard / Planner 用程式檢查，
不依賴 schema 的 maxItems。
"""

from petrag.text_signs import SIGNS, UNCLEAR

QUERY_PLAN_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "candidate_patterns": {"type": "array", "items": {"type": "string"}},
        "queries": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "kb": {"type": "string", "enum": ["A", "B"]},
                    "q": {"type": "string"},
                },
                "required": ["kb", "q"],
            },
        },
        "needs": {"type": "array", "items": {"type": "string"}},
        "signs": {"type": "array", "items": {"type": "string", "enum": [*SIGNS]}},
        "unclear_signs": {"type": "array", "items": {"type": "string", "enum": [*UNCLEAR]}},
    },
    "required": ["candidate_patterns", "queries", "needs", "signs", "unclear_signs"],
}

_SOURCES = {"type": "array", "items": {"type": "string"}}

RESULT_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "health_status": {
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "patterns": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "confidence": {"type": "string", "enum": ["高", "中", "低"]},
                            "evidence": {"type": "array", "items": {"type": "string"}},
                            "sources": _SOURCES,
                        },
                        "required": ["name", "confidence", "evidence", "sources"],
                    },
                },
            },
            "required": ["summary", "patterns"],
        },
        "diet_advice": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "advice": {"type": "string"},
                    "reason": {"type": "string"},
                    "sources": _SOURCES,
                },
                "required": ["advice", "reason", "sources"],
            },
        },
        "keep_current_diet": {"type": "boolean"},
        "products": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "product_id": {"type": "string"},
                    "reason": {"type": "string"},
                    "caution": {"type": "string"},
                },
                "required": ["product_id", "reason", "caution"],
            },
        },
        "warnings": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["health_status", "diet_advice", "keep_current_diet", "products", "warnings"],
}
