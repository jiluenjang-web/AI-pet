"""報告 → 給飼主看的純文字，跟著「已完成」一起回報給 Node，顯示在夥伴的頁面。

夥伴的契約（health-advice-status-notification 的 report）只收純文字、最多 20,000 字，
沒有規定段落格式；這裡只是把現有報告排成文字，不增減內容。
"""
from __future__ import annotations

from typing import Any

from petrag.red_flags import VISIT_SOON, soon_line

MAX_CHARS = 20_000
_CUT = "\n…（內容過長，後面省略）"


def _section(title: str, lines: list[str]) -> list[str]:
    return [f"【{title}】\n" + "\n".join(lines)] if lines else []


def _product(p: dict[str, Any]) -> str:
    lines = [f"・{p['name']}", f"　推薦原因：{p['reason']}"]
    if p.get("caution"):
        lines.append(f"　注意：{p['caution']}")
    if p.get("url"):
        lines.append(f"　{p['url']}")
    return "\n".join(lines)


def report_text(report: dict[str, Any]) -> str:
    """report 是 AdviceService 存下來的 {"result": Pipeline 的結果, "data_notes": [...]}。"""
    result = report["result"]
    health = result["health_status"]
    warnings = [f"・{w}" for w in result["warnings"]]
    if result["status"] == "referral":
        parts = _section("建議盡快就醫", [health["summary"], *warnings])
    else:
        patterns = []
        for p in health["patterns"]:
            why = f"，依據：{'、'.join(p['evidence'])}" if p.get("evidence") else ""
            patterns.append(f"・{p['name']}（可能性：{p['confidence']}{why}）")
        parts = [
            *_section("請先再確認", [f"・{r}" for r in result.get("reminders", [])]),
            *_section("健康狀態", [health["summary"], *patterns]),
            *_section("飲食建議", [f"・{a['advice']}\n　原因：{a['reason']}" for a in result["diet_advice"]]
                      or [result.get("diet_note") or "這次沒有可引用的飲食建議。"]),
            *_section("推薦商品", [_product(p) for p in result["products"]] or ["沒有符合條件的商品。"]),
            *_section("注意事項", warnings),
        ]
    parts += _section("這份報告的限制", [f"・{n}" for n in report["data_notes"]])
    visit = [f"・{r}" for r in map(soon_line, result.get("visit_details", []))] \
        or [f"・{r}" for r in result.get("vet_visit", [])]
    last = [*_section("建議近期安排看診", [VISIT_SOON, *visit] if visit else []), result["disclaimer"]]
    text, end = "\n\n".join(parts), "\n\n" + "\n\n".join(last)
    if len(text) + len(end) > MAX_CHARS:           # 看診提醒和免責聲明一定要留著
        text = text[:MAX_CHARS - len(end) - len(_CUT)] + _CUT
    return text + end
