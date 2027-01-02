"""用真的 Gemini 測「規劃查詢時順便讀飼主文字」準不準，用的是正式的 plan 模板。

    python scripts/eval_text_signs.py                     # 全部句子，30 筆一次，約 7 次呼叫
    python scripts/eval_text_signs.py --rows 161-186 --model gemini-3.7-flash   # 只跑其中幾筆，例如上次失敗的

句子和答案在 tests/data/text_signs_cases.tsv（物種、等級、飼主文字）；「提醒」是有提到但沒寫清楚，不攔，只在報告最上面提醒。都是我們自己寫的，真實飼主的說法會更多樣。
為了省免費額度，一次呼叫放多隻寵物；正式流程一次只有一隻。
"""
from __future__ import annotations

import argparse
import copy
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "viewer")]

import demo_backend as backend  # noqa: E402
from petrag.llm import LLMError, make_llm  # noqa: E402
from petrag.planner import read_signs, read_unclear  # noqa: E402
from petrag.profile import PetProfile  # noqa: E402
from petrag.prompts import PromptBuilder  # noqa: E402
from petrag.red_flags import red_flags, visit_soon  # noqa: E402
from petrag.text_signs import unclear_notes, with_signs  # noqa: E402

CASES = ROOT / "tests" / "data" / "text_signs_cases.tsv"


def load_cases() -> list[tuple[PetProfile, str]]:
    cases = []
    for line in CASES.read_text(encoding="utf-8").splitlines():
        species, want, text = line.split("\t")
        cases.append(({"pet": {"species": species, "age_years": 3}, "owner_report": {"notes": text},
                       "observations": {}, "owner_texts": [text]}, want))
    return cases      # type: ignore[return-value]


def level(profile: PetProfile) -> str:
    return "立刻" if red_flags(profile) else "提醒" if unclear_notes(profile) else "近期" if visit_soon(profile) else "照常"


def ask(llm: Any, builder: PromptBuilder, profiles: dict[int, PetProfile]) -> dict[int, tuple[list[str] | None, list[str]]]:
    """把多隻寵物的 plan prompt 合成一次呼叫。"""
    prompts = {i: builder.build("plan", profile=p) for i, p in profiles.items()}
    first = next(iter(prompts.values()))
    lists = first.messages[0]["content"].split("【證型清單】", 1)[1]
    pets = [f"===== id {i} =====\n" + p.messages[0]["content"].split("【證型清單】", 1)[0] for i, p in prompts.items()]
    item = copy.deepcopy(first.schema) or {}
    item["properties"] = {"id": {"type": "integer"}, **item["properties"]}
    item["required"] = ["id", *item["required"]]
    schema = {"type": "object", "properties": {"results": {"type": "array", "items": item}}, "required": ["results"]}
    message = "下面有多隻寵物，彼此無關，請分開處理，每個 id 都要輸出一筆。\n\n" + "".join(pets) + "【證型清單】" + lists
    out = llm.generate_json(first.system, [{"role": "user", "content": message}], schema)
    return {r["id"]: (read_signs(r), read_unclear(r)) for r in out["results"] if r.get("id") in profiles}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", help="預設用 config 的 llm.model")
    parser.add_argument("--batch", type=int, default=30, help="一次呼叫放幾筆")
    parser.add_argument("--rows", help="只跑第幾到第幾筆，例如 161-186")
    args = parser.parse_args()
    cfg = backend.load_demo_config().get("llm", {})
    llm = make_llm({**cfg, **({"model": args.model} if args.model else {})})
    builder, cases = PromptBuilder(), dict(enumerate(load_cases(), 1))
    first, last = map(int, args.rows.split("-")) if args.rows else (1, len(cases))
    ids = [i for i in cases if first <= i <= last]
    wrong, done = [], 0
    for start in range(0, len(ids), args.batch):
        part = {i: cases[i][0] for i in ids[start:start + args.batch]}
        begin = time.monotonic()
        try:
            found = ask(llm, builder, part)
        except LLMError as e:
            print(f"第 {min(part)}–{max(part)} 筆失敗：{e}")
            continue
        print(f"第 {min(part)}–{max(part)} 筆：{time.monotonic() - begin:.0f} 秒", flush=True)
        for i, (signs, unclear) in found.items():
            done += 1
            profile, want = cases[i]
            got = level(profile if signs is None else with_signs(profile, signs, unclear))
            if got != want:
                wrong.append(f"  應該{want}，判成{got} {signs} 資訊不足{unclear}：{profile['owner_texts'][0]}")
    print(f"{llm.model}：{done} 筆，等級不對 {len(wrong)} 筆", *wrong, sep="\n")


if __name__ == "__main__":
    main()
