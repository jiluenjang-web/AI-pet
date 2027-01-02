# AI-pet

這個 repo 有兩個各自啟動的程式：

| 部分 | 負責 | 程式 | 文件 | 測試 |
| --- | --- | --- | --- | --- |
| 視覺辨識與問卷（Node 22.13+） | 照片、問卷、保存、送出健康建議請求 | `src/server.mjs`、`src/vision`、`src/questionnaire`、`src/session`、`src/health-advice`、`public/`、`contracts/` | [docs/](docs/README.md)、[contracts/](contracts/README.md) | `npm test`、`npm run test:python`（`test/`） |
| 推理與輸出（Python 3.11+） | Prompt 組裝、LLM、商品篩選、輸出檢查、Demo 頁 | `src/petrag/`、`viewer/`、`scripts/` | [doc/](doc/) | `python -m pytest`（`tests/`） |

### 兩邊一起跑

開三個 terminal，都在 repo 根目錄，PowerShell 和 Git Bash 的指令相同：

```bash
python scripts/run_handoff.py   # 健康建議服務，127.0.0.1:8767；沒有金鑰或加 --offline 時用離線示範
```

```bash
npm start                       # 問卷與照片，127.0.0.1:8766（不要用 npm run demo，它不會送資料給我們）
```

```bash
streamlit run viewer/app.py     # 看報告，localhost:8501
```

開啟 <http://127.0.0.1:8766/>，完成問卷和照片後按「完成並送出」，報告會以純文字顯示在同一頁，也會出現在 demo 頁的「夥伴頁面送出的報告」（有商品連結、出處和候選商品）。流程：Node 通知請求 ID → `petrag` 向 Node 讀固定快照 → 轉成 `PetProfile` → 跑 pipeline → 存報告 → 把狀態和純文字報告回報 Node。

- 夥伴的頁面只收純文字（最多 20,000 字），由 `src/petrag/handoff/report_text.py` 產生。原始 JSON 在 `http://127.0.0.1:8767/api/health-advice-requests/<請求 ID>/report`。
- 我們的資料庫 `data/petrag.sqlite` 只存請求狀態和報告；問卷和照片結果由 Node 的 `data/ai-pet.sqlite` 保存，不重複存一份。
- 欄位對照與缺的資料見 [doc/intake-mapping.md](doc/intake-mapping.md)。
- 就醫提示的驗收步驟見 [doc/acceptance.md](doc/acceptance.md)。
- 不要和 `tools/mock-health-advice.py` 同時開，兩者用同一個 port。

設定只有兩個檔案，兩邊共用：`.env` 只放金鑰（範例見 `.env.example`）；模型、port 等其他設定都在 `config.yaml`（範例和可用的 Gemini 模型見 `config.example.yaml`）。改完要重新啟動。

## 視覺辨識與問卷（Node，`src/server.mjs`）

**基本資料 → 拍照 → 辨識期間填問卷 → 補充追問 → 送出與檢視版本**。一般問卷 52 題，分成六頁。17 題必須回應，支援自動儲存、離線續填與同一台裝置的智慧帶入。

首次展示使用 `npm run demo`，可直接完成本機測試。正式串接使用 `npm start` 搭配下游服務。見[實際操作、測試紀錄和待確認事項](docs/INTAKE-REVIEW.md)。

### 快速開始

需要 Node.js 22.13 以上，在 repository 根目錄執行。

#### PowerShell

```powershell
npm install
npm run demo
```

#### Git Bash

```bash
npm install
npm run demo
```

開啟 [本機 App](http://127.0.0.1:8766/)。預設示範模式不需金鑰，產生固定測試觀察，**不判讀照片真實內容**。Gemini／Groq 真實分析需先在 `.env` 設定各自金鑰，見 [開發與設定](docs/DEVELOPMENT.md)。

### 最小操作

1. 確認物種，建立本次檢查。
2. 選左右眼各一張並指定側別，或先選一張舌照。
3. 執行分析；有問題的照片可單張更新，另一張結果保留。
4. 填寫一般問卷和依照片產生的補充問卷。確認送出後，可返回修改並查看歷史版本。
5. 下載 JSON。重新開頁可恢復本機紀錄；原圖已保存於本機；失敗照片可直接用保存原圖重試，不必重新選圖。

### 文件入口

- [全部文件與閱讀順序](docs/README.md)
- [模組架構與交接圖](docs/ARCHITECTURE.md)
- [操作與狀態流程](docs/WORKFLOW.md)
- [資料契約與完整範例](contracts/README.md)
- [資料來源與照片管理](research/README.md)
- [測試與驗證範圍](docs/TESTING.md)
- [尚未完成與待決事項](docs/ROADMAP.md)

本機 session 位於 `data/ai-pet.sqlite`，原圖位於 `data/images/`，均不進 Git；目前沒有帳號或雲端同步。程式測試不代表模型辨識準確率已驗證。Agent 開始工作前讀 [AGENTS](AGENTS.md)。

第一階段已完成 SQLite、資料版本、原圖保存／讀取續期及到期清理，詳見 [保存實作](docs/STORAGE.md)。健康建議交接已於第三階段接入；既有舊 session JSON 不匯入，啟動時依既定規則移除。

第二階段已完成單張照片重試、狀態恢復、並行填答及 60 秒逾時；詳見 [照片辨識與恢復](docs/PHOTO-ANALYSIS.md)。第三階段已完成固定快照、Python HTTP 交接、送達重試、SSE 與中斷／恢復 UI；啟動兩個服務及契約見 [健康建議交接實作](docs/HEALTH-ADVICE.md)。附 Python 流程測試工具，不產生真正健康建議。

視覺辨識支援手動選擇 Gemini 或 Groq。Groq 要在 `.env` 設定 GROQ_API_KEY，未設定時選項停用，模型在 `config.yaml` 的 `vision.groq_model`；失敗照片可切換供應商後用保存原圖重試。詳見 [設定](docs/DEVELOPMENT.md)。

新版操作見 [問卷整合交接](docs/VISION-INTAKE-HANDOFF.md)。

## 推理與輸出（Python，`src/petrag/`）

分工與共用約定見 [doc/](doc/)。

### 開發

```bash
pip install -r requirements.txt
python -m pytest
```

### Prompt 組裝（乙）

每次呼叫 LLM 前都先經過 `src/petrag/prompts/builder.py`：

| 模板 | 用在 | 放進 prompt 的資料 |
| --- | --- | --- |
| `templates/plan.md` | ① 規劃（LLM 第 1 次呼叫前） | PetProfile、證型清單 `vocab/patterns.txt`、需求標籤 `vocab/needs.txt` |
| `templates/generate.md` | ⑤ 生成（LLM 第 2 次呼叫前） | PetProfile、檢索段落（附 `chunk_id`）、證型清單、候選商品（只放名稱、needs、needs_minor、主要成分、熱量、summary） |
| `templates/retry.md` | OutputGuard 不通過時 | 錯誤訊息，接在原模板後面重組 |

```python
from petrag.prompts import PromptBuilder

p = PromptBuilder().build("plan", profile=profile)
plan = llm.generate_json(p.system, p.messages, schema=p.schema)
```

### 寵物資料來源

問卷不做。正式資料由 `scripts/run_handoff.py` 接收，經 `sources/session_package.py` 轉成 PetProfile；下面是開發和 Demo 頁用的來源：

- `sources/file_source.py`：開發時讀 `data/pets/<pet_id>.json`
- `sources/http_source.py`：之後向 server 拿
- `sources/adapter.py`：原始 JSON → PetProfile。格式定了只要改 `FIELD_MAP`

用 `config.yaml` 的 `source.impl: file | http` 切換。

### LLM 與 Planner

- `llm/base.py`：`LLMClient` 介面（`generate`、`generate_json`）
- `llm/gemini.py`：Gemini 實作，模型名稱讀 `config.llm.model`，金鑰讀 `.env` 的 `GEMINI_API_KEY`
- `llm/fake.py`：測試用的假 LLM，不打 API
- `planner.py`：① 組 plan prompt → ② 呼叫 LLM → 檢查 QueryPlan（證型、needs 在清單內、queries 句數與字數），不合規就帶錯誤重試 1 次

`fixtures/query_plans.json` 是交給甲測檢索用的 8 個 QueryPlan。

### 整條查詢流程（`pipeline.py`）

紅旗檢查（`red_flags.py`）→ Planner（順便讀飼主的文字有沒有急症）→ Retriever（甲）→ ProductFilter → Generator → OutputGuard

- `red_flags.py`：看問卷代碼（PetProfile 的選填欄位 `intake`，例如 `{"stool": ["blood"]}`）、嘔吐天數與次數、拒食時多久沒進食（標準依年齡層，在 `LIMITS` 調整）、眼睛照片的急症特徵（`photo_signs`：瞇眼、混濁、外傷或出血），分成「立刻就醫」（只提示就醫）和「近期看診」（照常給建議，報告最後提醒）兩級，完整規則見 [doc/intake-mapping.md](doc/intake-mapping.md)。範例：`data/pets/sample-cat-referral.json`
- `text_signs.py`：飼主自己寫的文字由 Planner 那次 LLM 呼叫順便讀，只挑代碼，等級查這裡的對照表。LLM 失敗或沒給代碼時，改用 `red_flags.py` 的關鍵字規則。換模型或改 `plan.md` 後，用 `python scripts/eval_text_signs.py` 重測
- `product_filter.py`：物種、年齡層、商品名稱標示的歲數（例如 11+ 歲）、官網年齡上限、犬隻體型、過敏原硬篩，再依需求計分排序（主打 `needs` 2 分、附帶 `needs_minor` 1 分）
- 商品表 `data/products/products.json`：法國皇家台灣官網 71 個零售商品（貓 38、狗 33，2026-12-12 抓取），由 `scripts/build_products.py` 從 `royalcanin_tw.tsv` 產生。報告顯示的是 `display_name`（廠牌＋商品名，例如「皇家 S33W 腸胃保健貓主食濕糧」），新增商品時 TSV 的 `brand` 要填廠牌。needs、needs_minor、年齡層和年齡上限已對照官網核對，並由 Alan 確認（2026-12-25）；過敏原已用官網完整成分核對，並由 Alan 確認（2026-12-23，`allergens_verified: true`），新增商品時請先填 0。成分有未標明來源的項目（例如「肉及相關產品」「動物脂肪」「穀物」）的商品（`allergens_uncertain`）不排除，但飼主有過敏原時 caution 一定會加上確認提醒
- 測試用的假商品表在 `tests/data/products_sample.json`
- `output_guard.py`：檢查欄位、商品在候選內、過敏原、引用的 chunk_id；不通過由 pipeline 帶錯誤重試 1 次，仍失敗就拿掉有問題的部分。
  - 有候選商品但模型沒選時也會重試；還是空的，就由 `product_filter.general_picks` 補上 1–2 款，標明「一般選擇」。沒有任何商品通過年齡、體型、過敏原篩選時才會是空的
  - 模型明確判斷不用改飲食（`keep_current_diet`）時，飲食建議顯示「可以維持原本的飲食。」；資料不足、內容被檢查清掉或建議近期看診時不顯示
- 回傳的 `status`：`ok`、`referral`（紅旗，只提示就醫）、`error`（檢索或 LLM 失敗）
- 串接測試在 `tests/test_pipeline.py`，用假 LLM 和 `tests/stub_retriever.py`（等甲的 FakeRetriever）

### Demo 頁面（`viewer/`）

```bash
streamlit run viewer/app.py
```

沒有 `GEMINI_API_KEY` 時會用離線示範模式，詳見 [viewer/README.md](viewer/README.md)。

### 評估建議品質（`scripts/eval_llm.py`）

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
