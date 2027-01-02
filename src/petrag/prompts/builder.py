"""PromptBuilder：每次呼叫 LLM 前都經過這裡（流程圖 ① 與 ⑤）。

只負責「把資料組成 system + messages」，不呼叫 LLM、不決定流程順序。

用法：
    builder = PromptBuilder()
    p = builder.build("plan", profile=profile)
    plan = llm.generate_json(p.system, p.messages, schema=p.schema)

    p = builder.build("generate", profile=profile, chunks=chunks, products=products)
    # OutputGuard 不通過時，用同一個模板帶錯誤重組：
    p = builder.build("generate", profile=profile, chunks=chunks, products=products,
                      errors=["product_id C-9999 不在候選商品內"],
                      previous_output=result)

messages 的 role 只用 "user" 與 "assistant"，由 LLM 抽象層翻成各家格式
（例如 Gemini 的 "model"）。模板與 LLM 供應商無關。
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from petrag import vocab
from petrag.schemas import QUERY_PLAN_SCHEMA, RESULT_SCHEMA
from petrag.text_signs import owner_text, sign_list, unclear_list

TEMPLATES_DIR = Path(__file__).parent / "templates"

SYSTEM_MARK = "<!-- system -->"
USER_MARK = "<!-- user -->"
_VAR = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")

# 放進 prompt 的商品欄位（規格：只放名稱、needs、needs_minor、主要成分、熱量、summary）
PRODUCT_PROMPT_FIELDS = ("product_id", "name", "needs", "needs_minor", "main_ingredients",
                         "kcal_per_100g", "summary")

SCHEMAS: dict[str, dict] = {"plan": QUERY_PLAN_SCHEMA, "generate": RESULT_SCHEMA}


class PromptError(ValueError):
    """模板不存在、缺少必要資料或模板變數沒有填到。"""


@dataclass(frozen=True)
class Prompt:
    template: str
    system: str
    messages: list[dict[str, str]]
    schema: dict | None = field(default=None, repr=False)


def render(text: str, values: dict[str, str]) -> str:
    """把 {{name}} 換成 values[name]。只掃描一次，填進去的內容不會再被展開。"""
    missing = sorted({m.group(1) for m in _VAR.finditer(text)} - values.keys())
    if missing:
        raise PromptError(f"模板變數沒有提供：{', '.join(missing)}")
    return _VAR.sub(lambda m: values[m.group(1)], text)


def _split_template(raw: str, name: str) -> tuple[str, str]:
    if raw.count(SYSTEM_MARK) != 1 or raw.count(USER_MARK) != 1:
        raise PromptError(f"模板 {name} 必須各有一個 {SYSTEM_MARK} 和 {USER_MARK}")
    _, rest = raw.split(SYSTEM_MARK, 1)
    system, user = rest.split(USER_MARK, 1)
    return system.strip(), user.strip()


def _to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2)


def format_profile(profile: dict) -> str:
    # owner_texts 在 owner_report 已經有了；plan 模板另外放一段讓 LLM 專心讀
    return _to_json({k: v for k, v in profile.items() if k != "owner_texts"})


def format_list(items: Iterable[str]) -> str:
    return "\n".join(f"- {x}" for x in items)


def format_chunks(chunks: list[dict]) -> str:
    if not chunks:
        return "（沒有找到相關段落）"
    blocks = []
    for c in chunks:
        head = f"[{c['chunk_id']}] 來源：{c['source']}｜章節：{c['section']}"
        blocks.append(f"{head}\n{c['text'].strip()}")
    return "\n\n".join(blocks)


def format_products(products: list[dict], allergies: list[str] | None = None) -> str:
    if not products:
        return "（沒有符合條件的候選商品，products 請給空陣列）"
    has_allergy = any(a.strip() for a in allergies or [])
    lines = []
    for p in products:
        slim = {k: p[k] for k in PRODUCT_PROMPT_FIELDS if k in p}
        if has_allergy and p.get("allergens_uncertain"):
            slim["allergen_note"] = "成分未標明肉類來源，無法確認是否含飼主的過敏原"
        lines.append(json.dumps(slim, ensure_ascii=False))
    return "\n".join(lines)


def lang_note(chunks: list[dict]) -> str:
    if any(c.get("lang") == "en" for c in chunks):
        return "\n注意：部分參考段落是英文，請一律用繁體中文回答。"
    return ""


class PromptBuilder:
    def __init__(self, templates_dir: str | Path | None = None,
                 patterns: list[str] | None = None,
                 needs: list[str] | None = None):
        self.templates_dir = Path(templates_dir) if templates_dir else TEMPLATES_DIR
        # None 表示從 vocab/ 讀；測試或之後換清單時可以直接傳入
        self._patterns = patterns
        self._needs = needs

    @property
    def patterns(self) -> list[str]:
        return self._patterns if self._patterns is not None else vocab.load_list("patterns")

    @property
    def needs(self) -> list[str]:
        return self._needs if self._needs is not None else vocab.load_list("needs")

    def _read(self, name: str) -> str:
        path = self.templates_dir / f"{name}.md"
        if not path.exists():
            raise PromptError(f"找不到模板：{path}")
        return path.read_text(encoding="utf-8")

    def _values(self, template: str, context: dict[str, Any]) -> dict[str, str]:
        def need(key: str) -> Any:
            if context.get(key) is None:
                raise PromptError(f"模板 {template} 需要 {key}")
            return context[key]

        if template == "plan":
            patterns = context.get("patterns") or self.patterns
            needs = context.get("needs") or self.needs
            if not patterns:
                raise PromptError("證型清單是空的：請放 src/petrag/vocab/patterns.txt 或傳入 patterns")
            if not needs:
                raise PromptError("需求標籤清單是空的：請放 src/petrag/vocab/needs.txt 或傳入 needs")
            return {
                "profile": format_profile(need("profile")),
                "owner_text": owner_text(need("profile")) or "（沒有寫）",
                "signs": format_list(sign_list()),
                "unclear_signs": format_list(unclear_list()),
                "patterns": format_list(patterns),
                "needs": format_list(needs),
            }
        if template == "generate":
            chunks = need("chunks")
            patterns = context.get("patterns") or self.patterns
            return {
                "profile": format_profile(need("profile")),
                "patterns": format_list(patterns) or "（清單還沒提供，name 照參考段落的證型名稱）",
                "chunks": format_chunks(chunks),
                "products": format_products(
                    need("products"),
                    need("profile").get("owner_report", {}).get("allergies", [])),
                "lang_note": lang_note(chunks),
            }
        # 其他模板：context 直接當字串填入
        return {k: v if isinstance(v, str) else _to_json(v) for k, v in context.items()}

    def build(self, template: str, *, errors: list[str] | None = None,
              previous_output: Any = None, **context: Any) -> Prompt:
        system_t, user_t = _split_template(self._read(template), template)
        values = self._values(template, context)
        system = render(system_t, values)
        user = render(user_t, values).rstrip()

        messages: list[dict[str, str]] = [{"role": "user", "content": user}]
        if errors:
            retry = render(self._read("retry").strip(), {"errors": format_list(errors)})
            if previous_output is not None:
                prev = previous_output if isinstance(previous_output, str) else _to_json(previous_output)
                messages.append({"role": "assistant", "content": prev})
                messages.append({"role": "user", "content": retry})
            else:
                messages[0]["content"] = f"{user}\n\n{retry}"
        return Prompt(template=template, system=system, messages=messages,
                      schema=SCHEMAS.get(template))


_default: PromptBuilder | None = None


def build(template: str, **kwargs: Any) -> Prompt:
    """模組層級捷徑：prompts.build("plan", profile=...)。"""
    global _default
    if _default is None:
        _default = PromptBuilder()
    return _default.build(template, **kwargs)
