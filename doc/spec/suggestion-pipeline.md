# 建議流程（Python）

這份給要改 Python 建議流程（`src/petrag/`）的人看。每一步在做什麼、為什麼，請看 [architecture.md](architecture.md)；逐個模組怎麼測，請看[模組測試教學](../guide/module-testing.md)。

## 和 Node 怎麼接

Node 通知請求 ID，`petrag` 向 Node 讀固定快照，轉成 `PetProfile` 後跑 pipeline，存下報告，再把狀態和純文字報告回報 Node。

- 網頁的完成畫面只收純文字（最多 20,000 字），由 `src/petrag/handoff/report_text.py` 產生。原始 JSON 在 `http://127.0.0.1:8767/api/health-advice-requests/<請求 ID>/report`。
- 我們的資料庫 `data/petrag.sqlite` 只存請求狀態和報告；問卷和照片結果由 Node 的 `data/ai-pet.sqlite` 保存，不重複存一份。
- 不要和 `tools/mock-health-advice.py` 同時開，兩者用同一個 port。
- 設定只有兩個檔案，兩邊共用，見 [development.md](../guide/development.md#設定檔)。
- 欄位對照見 [intake-mapping.md](intake-mapping.md)，就醫規則見 [vet-rules.md](vet-rules.md)，資料契約見 [contracts.md](contracts.md)。

## Prompt 組裝

每次呼叫 LLM 前都先經過 `src/petrag/prompts/builder.py`：

| 模板 | 用在 | 放進 prompt 的資料 |
| --- | --- | --- |
| `templates/plan.md` | ① 規劃（LLM 第 1 次呼叫前） | PetProfile、證型清單 `vocab/patterns.txt`、需求標籤 `vocab/needs.txt`、飼主文字的狀況清單 |
| `templates/generate.md` | ⑤ 生成（LLM 第 2 次呼叫前） | PetProfile、檢索段落（附 `chunk_id`）、證型清單、候選商品（只放名稱、needs、needs_minor、主要成分、熱量、summary） |
| `templates/retry.md` | OutputGuard 不通過時 | 錯誤訊息，接在原模板後面重組 |

```python
from petrag.prompts import PromptBuilder

p = PromptBuilder().build("plan", profile=profile)
plan = llm.generate_json(p.system, p.messages, schema=p.schema)
```

## 寵物資料來源

正式資料由 `scripts/run_handoff.py` 接收，經 `sources/session_package.py` 轉成 PetProfile；下面是開發和 Demo 頁用的來源：

- `sources/file_source.py`：開發時讀 `data/pets/<pet_id>.json`
- `sources/http_source.py`：向其他本機 server 拿，目前沒有用到
- `sources/adapter.py`：這兩種來源的原始 JSON → PetProfile，欄位對照在 `FIELD_MAP`

用 `config.yaml` 的 `source.impl: file | http` 切換。

## LLM 與 Planner

- `llm/base.py`：`LLMClient` 介面（`generate`、`generate_json`）
- `llm/gemini.py`：Gemini 實作，模型名稱讀 `config.llm.model`，金鑰讀 `.env` 的 `GEMINI_API_KEY`
- `llm/fake.py`：測試用的假 LLM，不打 API
- `planner.py`：① 組 plan prompt → ② 呼叫 LLM → 檢查 QueryPlan（證型、needs、signs、unclear_signs 在清單內、queries 句數與字數），不合規就帶錯誤重試 1 次

`fixtures/query_plans.json` 是測檢索用的 8 個 QueryPlan。

## 整條查詢流程（`pipeline.py`）

`pipeline.py` 是唯一知道流程順序的地方。

```
就醫檢查（red_flags.py）
→ 規劃 Planner，LLM 第 1 次（順便讀飼主文字 text_signs.py；有急症就停）
→ 檢索 Retriever
→ 選商品 ProductFilter
→ 遮住段落裡的過敏食材（food_allergens.py）
→ 寫建議 Generator，LLM 第 2 次
→ 檢查 OutputGuard（不通過就帶錯誤重寫 1 次）
```

一份正常報告呼叫 LLM 2 次，規劃或檢查不通過時各多 1 次。問卷或照片已經看得出急症時是 0 次，文字有急症時是 1 次。

回傳的 `status`：`ok`、`referral`（立刻就醫，只提示就醫）、`error`（檢索或 LLM 失敗）。

### 就醫檢查

`red_flags.py` 看問卷代碼、數字和照片特徵，`text_signs.py` 是飼主文字的狀況對照表。規則和門檻都在 [vet-rules.md](vet-rules.md)。範例：`data/pets/sample-cat-referral.json`。

### 選商品（`product_filter.py`）

- 先硬篩：物種、年齡層、商品名稱標示的歲數（例如 11+ 歲）、官網年齡上限、犬隻體型、過敏原。
- 再排序：主打 `needs` 2 分、附帶 `needs_minor` 1 分。
- 商品表 `data/products/products.json` 是法國皇家台灣官網 71 個零售商品（貓 38、狗 33，2026-12-12 抓取），由 `scripts/build_products.py` 從 `royalcanin_tw.tsv` 產生。
- 報告顯示的是 `display_name`（廠牌＋商品名，例如「皇家 S33W 腸胃保健貓主食濕糧」），新增商品時 TSV 的 `brand` 要填廠牌。
- needs、needs_minor、年齡層和年齡上限已對照官網核對（Alan，2026-12-25）。過敏原用官網完整成分核對（Alan，2026-12-23，`allergens_verified: true`）；新增商品時請先填 0。
- 成分有未標明來源的項目（例如「肉及相關產品」「動物脂肪」「穀物」）的商品標 `allergens_uncertain`，不排除，但飼主有過敏原時 caution 一定會加上確認提醒。

### 檢查輸出（`output_guard.py`）

依序檢查欄位、商品在候選內、過敏原、引用的 `chunk_id`。不通過由 pipeline 帶錯誤重試 1 次，仍失敗就拿掉有問題的部分。

- 有候選商品但模型沒選時也會重試。還是空的，就由 `product_filter.general_picks` 補上 1 到 2 款，標明「一般選擇」。沒有任何商品通過年齡、體型、過敏原篩選時才會是空的。
- 模型明確判斷不用改飲食（`keep_current_diet`）時，飲食建議顯示「可以維持原本的飲食。」。資料不足、內容被檢查清掉或建議近期看診時不顯示。
- 最後一律加上免責聲明。

### 測試

串接測試在 `tests/test_pipeline.py`，用假 LLM 和 `tests/stub_retriever.py`。測試用的假商品表在 `tests/data/products_sample.json`。

## 評估建議品質（`scripts/eval_llm.py`）

PowerShell 和 Git Bash 的指令相同。金鑰放 `.env` 的 `GEMINI_API_KEY`。

```bash
python scripts/eval_llm.py             # data/pets 全部各跑 1 輪
python scripts/eval_llm.py --offline   # 不打 API，只確認流程
```

- 每隻寵物一輪 2–4 次 LLM 呼叫，`--max-calls`（預設 10）是上限，避免用完免費額度（2026-12-23 實測：免費版每個模型一天 20 次，失敗的重試看起來也會算）
- 設定的模型忙碌（503）時可用 `--model` 換一個；`--all-chunks` 不檢索、給全部測試段落（`tests/data/chunks_sample.jsonl`），用來單獨看生成的品質
- 輸出在 `eval_runs/<時間>/`（不進 git）：`report.md` 給人看，`runs.json` 有完整 prompt 與原始輸出
- 自動檢查只挑出要看一眼的地方，建議好不好仍由人判斷
- 知識庫還沒經過獸醫審核，所以只能評估「有沒有照段落寫、語氣、格式、就醫提醒」，不能評估中獸醫內容對不對

## 換模型或改提示詞之後

- 改 `plan.md` 或換 `llm.model`：跑 `python scripts/eval_text_signs.py`，確認飼主文字的急症沒有漏掉。
- 改 `generate.md`：跑 `python scripts/eval_llm.py`，看報告內容。
- 兩個指令都會呼叫 Gemini，先看剩下多少額度。
