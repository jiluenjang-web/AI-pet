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
| `templates/generate.md` | ⑤ 生成（LLM 第 2 次呼叫前） | PetProfile、檢索段落（附 `chunk_id`）、證型清單、候選商品（只放名稱、needs、主要成分、熱量、summary） |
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

## 整條查詢流程（`pipeline.py`）

紅旗檢查（`red_flags.py`）→ Planner → Retriever（甲）→ ProductFilter → Generator → OutputGuard

- `red_flags.py`：看問卷代碼（PetProfile 的選填欄位 `intake`，例如 `{"stool": ["blood"]}`）和飼主描述的關鍵字，任一命中就只提示就醫。範例：`data/pets/sample-cat-referral.json`
- `product_filter.py`：物種、年齡層、商品名稱標示的歲數（例如 11+ 歲）、犬隻體型、過敏原硬篩，再依 needs 排序
- 商品表 `data/products/products.json`：法國皇家台灣官網 71 個零售商品（貓 38、狗 33，2026-12-12 抓取），由 `scripts/build_products.py` 從 `royalcanin_tw.tsv` 產生。needs、年齡層是規則標的，還沒人工核對；過敏原已用官網完整成分核對，並由 Alan 確認（2026-12-23，`allergens_verified: true`），新增商品時請先填 0。成分有未標明來源的項目（例如「肉及相關產品」「動物脂肪」「穀物」）的商品（`allergens_uncertain`）不排除，但飼主有過敏原時 caution 一定會加上確認提醒
- 測試用的假商品表在 `tests/data/products_sample.json`
- `output_guard.py`：檢查欄位、商品在候選內、過敏原、引用的 chunk_id；不通過由 pipeline 帶錯誤重試 1 次，仍失敗就拿掉有問題的部分
- 回傳的 `status`：`ok`、`referral`（紅旗，只提示就醫）、`error`（檢索或 LLM 失敗）
- 串接測試在 `tests/test_pipeline.py`，用假 LLM 和 `tests/stub_retriever.py`（等甲的 FakeRetriever）

## Demo 頁面（`viewer/`）

```bash
streamlit run viewer/app.py
```

沒有 `GEMINI_API_KEY` 時會用離線示範模式，詳見 [viewer/README.md](viewer/README.md)。

## 評估建議品質（`scripts/eval_llm.py`）

```bash
cp config.example.yaml config.yaml     # 第一次才需要；金鑰放 .env 的 GEMINI_API_KEY
python scripts/eval_llm.py             # data/pets 全部各跑 1 輪
python scripts/eval_llm.py --offline   # 不打 API，只確認流程
```

- 每隻寵物一輪 2–4 次 LLM 呼叫，`--max-calls`（預設 10）是上限，避免用完免費額度（2026-12-23 實測：免費版每個模型一天 20 次，失敗的重試看起來也會算）
- 設定的模型忙碌（503）時可用 `--model` 換一個；`--all-chunks` 不檢索、給全部測試段落，用來單獨看生成的品質
- 輸出在 `eval_runs/<時間>/`（不進 git）：`report.md` 給人看，`runs.json` 有完整 prompt 與原始輸出
- 自動檢查只挑出要看一眼的地方，建議好不好仍由人判斷
- 甲的知識庫還沒交之前用的是測試段落，只能評估「有沒有照段落寫、語氣、格式、就醫提醒」，不能評估中獸醫內容對不對
