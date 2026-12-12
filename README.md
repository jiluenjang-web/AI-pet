# AI-pet

分工與共用約定見 [doc/](doc/)。

## 開發

```bash
pip install -r requirements.txt
python -m pytest
```

## Prompt 組裝（乙）

每次呼叫 LLM 前都先經過 `src/petrag/prompts/builder.py`：

| 模板 | 用在 | 放進 prompt 的資料 |
| --- | --- | --- |
| `templates/plan.md` | ① 規劃（LLM 第 1 次呼叫前） | PetProfile、證型清單 `vocab/patterns.txt`、需求標籤 `vocab/needs.txt` |
| `templates/generate.md` | ⑤ 生成（LLM 第 2 次呼叫前） | PetProfile、檢索段落（附 `chunk_id`）、候選商品（只放名稱、needs、主要成分、熱量、summary） |
| `templates/retry.md` | OutputGuard 不通過時 | 錯誤訊息，接在原模板後面重組 |

```python
from petrag.prompts import PromptBuilder

p = PromptBuilder().build("plan", profile=profile)
plan = llm.generate_json(p.system, p.messages, schema=p.schema)
```

## 寵物資料來源

問卷不做，資料從組員的本地 server 拿，格式還沒定：

- `sources/file_source.py`：開發時讀 `data/pets/<pet_id>.json`
- `sources/http_source.py`：之後向 server 拿
- `sources/adapter.py`：原始 JSON → PetProfile。格式定了只要改 `FIELD_MAP`

用 `config.yaml` 的 `source.impl: file | http` 切換。

## LLM 與 Planner

- `llm/base.py`：`LLMClient` 介面（`generate`、`generate_json`）
- `llm/gemini.py`：Gemini 實作，模型名稱讀 `config.llm.model`，金鑰讀 `.env` 的 `GEMINI_API_KEY`
- `llm/fake.py`：測試用的假 LLM，不打 API
- `planner.py`：① 組 plan prompt → ② 呼叫 LLM → 檢查 QueryPlan（證型、needs 在清單內、queries 句數與字數），不合規就帶錯誤重試 1 次

`fixtures/query_plans.json` 是交給甲測檢索用的 8 個 QueryPlan。
