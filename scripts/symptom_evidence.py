"""把就醫理由的說明、出處和原文摘句整理成 doc/review/symptom-evidence.md，給獸醫審閱。

用法：PYTHONPATH=src python scripts/symptom_evidence.py
改了 urgent_causes.py、soon_causes.py、symptom_details.py 或 research/symptom-evidence.json 後重跑。
"""
from __future__ import annotations

import json
from pathlib import Path

from petrag.soon_causes import SOON_CAUSES
from petrag.symptom_details import SOON_NOTES, URGENT_NOTES, Notes
from petrag.urgent_causes import CAUSES, SOURCES, Cause

ROOT = Path(__file__).parents[1]
HEADER = """# 就醫理由的說明與證據（給獸醫審閱）

這份文件由 `scripts/symptom_evidence.py` 從程式裡的對照表產生，請不要直接改。
報告只會說「可能」，不是診斷。**全部內容還沒經過獸醫確認。**

- 「比對」是程式用來對應就醫理由的文字規則；由上往下，第一個符合的才會使用。
- 出處在 2027-01-02（台北時間）逐頁讀過，部分讀到的是網站的暫存版。文末的英文是從頁面摘出的句子，可能有省略；標「整理」的是中文摘要，不是原文。審閱時請以原網頁為準。
- `B-` 開頭的出處是專案知識庫裡的書籍摘要，沒有另外核對原書。
"""

VCA, CORNELL, MERCK = "https://vcahospitals.com/know-your-pet/", "https://www.vet.cornell.edu/departments-centers-and-institutes/", "https://www.merckvetmanual.com/"
OPEN = f"""## 請獸醫特別確認

- **中暑降溫方式，出處說法不同。** Merck 說不要把過熱的寵物浸入冷水；英國 2023 年的研究引用的急救指引則建議，年輕健康的狗可以用冷水浸泡。報告只寫兩邊都同意的「涼水淋身體加吹風」。
- **溺水只寫「可能造成肺部積水」。** 這是 Merck 急診檢傷頁唯一提到的內容。另外找到兩篇專門的文獻，但讀不到內文，所以沒有寫要觀察多久。
- **眼球脫出的居家處理沒有寫。** 讀到的資料只說明獸醫怎麼處理，沒有給飼主的做法。
- **狗尿道完全阻塞多久會致命，沒有找到數字。** 貓有（24 到 48 小時），所以狗只寫「很快」。

## 有證據、但目前不會提醒的症狀

獸醫系的近期看診清單沒有這些，所以程式沒有觸發規則，是否加入由 JJL 和獸醫決定。

| 症狀 | 可能的問題 | 看診的參考標準 | 出處 |
|---|---|---|---|
| 咳嗽（貓） | 支氣管炎、氣喘、病毒或細菌感染、心絲蟲 | 超過幾天、嚴重、反覆、有痰，或呼吸困難 | [VCA]({VCA}coughing-in-cats) |
| 咳嗽（狗） | 氣管塌陷、慢性支氣管炎，少數是心臟衰竭 | 呼吸困難、舌頭變藍、昏倒是急症 | [Cornell]({CORNELL}riney-canine-health-center/canine-health-topics/tracheal-collapse)、[Merck]({MERCK}circulatory-system/heart-failure-in-dogs-and-cats/heart-failure-in-dogs-and-cats) |
| 喝水、尿量變多 | 腎臟病、糖尿病、甲狀腺亢進、庫欣氏症、子宮蓄膿 | 量一天喝多少水，給獸醫參考 | [VCA]({VCA}testing-for-increased-thirst-and-urination) |
| 體重下降（貓） | 甲狀腺亢進、腎臟病、糖尿病、腸道疾病、腫瘤 | 沒有刻意減重卻少了 10% 以上 | [VCA]({VCA}abnormal-weight-loss-in-cats) |
| 便祕 | 毛髮、骨頭或貓砂堵住，巨結腸、骨盆狹窄 | 一直用力、不吃、嘔吐；貓要先排除尿道阻塞 | [Merck]({MERCK}digestive-system/diseases-of-the-large-intestine-in-small-animals/constipation-obstipation-and-megacolon-in-small-animals) |
| 腫塊 | 良性腫塊或腫瘤 | 變大、變色、變硬，或傷口一直不好 | [AVMA](https://www.avma.org/resources/pet-owners/petcare/cancer-pets) |
| 磨屁股 | 肛門腺阻塞、感染、膿瘍，老狗也可能是腫瘤 | 很痛、變色、流膿 | [Merck]({MERCK}digestive-system/diseases-of-the-rectum-and-anus/anal-sac-disease-in-dogs-and-cats) |
"""


def who(x: Cause | Notes) -> str:
    return {None: "貓狗", "cat": "貓", "dog": "狗"}[x.species] + ("（未滿 1 歲）" if x.young else "")


def cite(ids: tuple[str, ...]) -> str:
    return "、".join(f"[{i}](#{i.lower()})" for i in ids)


def table(title: str, causes: list[Cause], notes: list[Notes]) -> list[str]:
    out = [f"## {title}：報告上直接看到的摘要", "", "| 比對 | 對象 | 可能的問題 | 為什麼 | 出處 |", "|---|---|---|---|---|"]
    out += [f"| `{c.reason.pattern.replace('|', '／')}` | {who(c)} | {c.possible} | {c.why} | {cite(c.sources)} |" for c in causes]
    out += ["", f"## {title}：詳細說明", ""]
    for n in notes:
        out += [f"### {n.reason.pattern.replace('|', '／')}｜{who(n)}", ""]
        out += [f"- **{d.name}**：{d.text}（{cite(d.sources)}）" for d in n.details]
        if n.care:
            out.append(f"- 請注意：{n.care}" + (f"（{cite(n.care_sources)}）" if n.care_sources else "（一般提醒，沒有引用出處）"))
        out.append("")
    return out


def document() -> str:
    quotes = json.loads((ROOT / "research/symptom-evidence.json").read_text(encoding="utf-8"))
    lines = [HEADER, OPEN, *table("請盡快就醫", CAUSES, URGENT_NOTES), *table("建議近期看診", SOON_CAUSES, SOON_NOTES), "## 出處與原文摘句", ""]
    for key, s in SOURCES.items():
        lines += [f'<a id="{key.lower()}"></a>', f"**{key}**｜" + (f"[{s['name']}]({s['url']})" if s["url"] else s["name"]), ""]
        lines += [f"- {q}" for q in quotes.get(key, ["（知識庫的書籍或網頁摘要，見 fixtures/chunks.jsonl）"])] + [""]
    return "\n".join(lines)


if __name__ == "__main__":
    (ROOT / "doc/review/symptom-evidence.md").write_text(document(), encoding="utf-8")
