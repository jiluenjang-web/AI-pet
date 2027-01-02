# 乙：推理與輸出

> 這是歷史，不是現行規格。現在看 [suggestion-pipeline.md](../../spec/suggestion-pipeline.md)。

2026-12-10

你負責「答案出去」這一半：把飼主的輸入整理成 PetProfile，規劃要查什麼，拿到甲的檢索結果和商品候選後生成建議，驗證後輸出，並做出可以展示的 demo。和甲之間的所有約定都寫在 [shared-contract.md](../../spec/retrieval.md)，開工前先讀那份。

你**不用等甲**：開發期間一律用 `FakeRetriever`（`config.retrieval.impl: fake`），等甲的索引好了再切換成 `chroma`。

## 你要交出去的東西

| 交付物 | 期限 | 說明 |
| --- | --- | --- |
| `fixtures/query_plans.json` | **12/13（六）** | 讓甲可以測試檢索品質 |
| Gemini 版 LLM 抽象層 ＋ 規劃模板 ＋ Planner | 12/20 | |
| 用 `FakeRetriever` 跑通整條查詢流程，輸出 Result JSON | 12/23 | |
| 商品表 C、ProductFilter、OutputGuard | 12/30 | |
| 問卷與 demo 介面 | 1/3 | |
| 串接甲的真索引，跑 10–20 個測試案例 | 12/31–1/5 | |

## 負責模組

全部放在 `src/petrag/` 下：

| 模組 | 檔案 | 職責 |
| --- | --- | --- |
| LLM 抽象層 | `llm/base.py`、`llm/gemini.py` | 統一 `generate()` 和 `generate_json()`；JSON 解析失敗時由抽象層自己重試 |
| PromptBuilder | `prompts/builder.py`、`prompts/templates/` | 每次呼叫 LLM 前都經過這裡。兩個模板：`plan`、`generate` |
| Planner | `planner.py` | LLM 第 1 次呼叫：推測證型，產生 queries 和 needs |
| ProductFilter | `product_filter.py` | 用程式規則篩商品表，再依 needs 排序 |
| Generator | `generator.py` | LLM 第 2 次呼叫，輸出 Result |
| OutputGuard | `output_guard.py` | 驗證 Result，不通過就重組 prompt 重試 1 次 |
| Pipeline | `pipeline.py` | 依序呼叫上面各模組，是唯一知道流程順序的地方 |
| 輸入介面 | `app/` | 問卷表單、照片上傳、結果頁 |

## 只有你自己用的資料格式

下面這些格式不屬於共用約定，你可以自己改，不用通知甲。完整範例見 [RAG 模組互動規格](https://claude.ai/artifact/PaEuoMX3GmZwk673Ttpth5)。

- **PetProfile**：`pet`、`questionnaire`、`observations`。`species` 要用共用的 `"dog"`、`"cat"`。
- **QueryPlan**：其中只有 `queries` 是共用約定（每句 `{kb, q}`，最多 6 句，A、B 各至多 3 句），其餘欄位你自己決定。
- **Product**：放在 `data/products/products.json`。
- **needs 標籤清單**：Planner 和商品表都是你負責，所以清單由你訂，寫在 `src/petrag/vocab/needs.txt`。
- **Result**：最後輸出給前端的格式。

## 工作步驟

### 1. 輸入與 PetProfile

- 問卷欄位：物種、品種、年齡、體重、是否結紮、活動量、食慾、糞便、飲水量、目前食物、過敏原、備註。選項盡量用單選或複選，少用自由填寫。
- 照片轉成文字 `observations`，有兩種做法，第一週決定：
  - **A. Gemini 看圖**：呼叫 `llm.generate(system, messages, images=[...])`，demo 效果好。
  - **B. 飼主勾選**：舌色、舌苔、眼睛分泌物等用選項勾選，結果較穩定。
  - 建議兩種都做：預設用 A，並把結果顯示給飼主確認或修改。
- **就醫紅旗**：問卷選項、數字和照片在呼叫 LLM 之前先用規則檢查，符合就直接提示就醫，不做推薦。飼主自己寫的文字由規劃那次呼叫順便讀（2027-01-02 改，原本是呼叫前用關鍵字檢查），急症在檢索前停下。LLM 沒讀到時才用關鍵字。

### 2. LLM 抽象層

- 介面照規格文件：`generate(system, messages, images=None) -> str`、`generate_json(system, messages, schema) -> dict`。
- `generate_json` 使用 Gemini 的結構化輸出（指定 JSON schema）。解析失敗時在抽象層內重試，呼叫端只會拿到 dict。
- 模型名稱讀 `config.llm.model`，不要寫死在程式裡。
- 之後要加 GPT 時，只需要新增 `llm/openai.py`。

### 3. Prompt 模板

模板放在 `prompts/templates/plan.md` 和 `generate.md`，同一套模板 Gemini 和 GPT 共用。

- **plan 模板**：放入 PetProfile 和 `vocab/patterns.txt` 證型清單。要求 LLM 只能從清單選證型，並產生 4–6 句 queries（A、B 都要有）。另外從狀況代碼清單挑出飼主文字提到的狀況（`signs`），不多呼叫一次 LLM；要不要就醫由 `text_signs.py` 的對照表決定。
- **generate 模板**：放入 PetProfile、檢索到的段落（每段附 `chunk_id`、`source`）、候選商品（只放名稱、needs、needs_minor、主要成分、熱量、summary）。system prompt 要寫明以下規則：
  - 只能根據提供的段落回答，每個結論都要引用 `chunk_id`
  - 只能從候選商品裡挑 1–3 個
  - 輸出繁體中文，不做診斷，提醒就醫的情況
- **重試**：OutputGuard 失敗時，用同一個模板加上錯誤訊息重組，再呼叫一次。
- 段落如果是英文（`lang: "en"`），在 prompt 裡要求 LLM 用繁體中文回答。

### 4. 商品資料 C 與 ProductFilter

- 收集 Royal Canin 官網的貓、狗商品，先挑 30–50 個，整理成 `products.json`。每個商品的 `allergens` 要人工核對，因為這是硬條件。
- 訂出 needs 標籤清單（例如腸胃敏感、體重控制、泌尿道、皮膚毛髮、關節、高齡、挑嘴、化毛、牙齒），商品和 Planner 共用同一份清單。
- 年齡轉 `life_stage` 的對照表，照官方商品分類寫進程式。
- 篩選規則：
  1. 物種、`life_stage` 不符，超過官網年齡上限（`max_age_years`），或 `allergens` 和飼主填的過敏原有交集，一律排除。
  2. 剩下的依需求計分排序（主打 `needs` 2 分、附帶 `needs_minor` 1 分，2026-12-25 改），取前 5–10 個。

### 5. OutputGuard

依序檢查：

1. JSON 欄位齊全。
2. 每個 `product_id` 都在候選商品內。
3. 推薦的商品不含飼主的過敏原（再查一次）。
4. 每個 `sources` 裡的 id 都在這次的檢索結果中。

不通過就重試 1 次；仍失敗時，拿掉有問題的商品或引用後回傳，並記錄 log。商品因此變成空的時，由程式補上一般選擇。最後一律加上免責聲明。

### 6. Pipeline

```python
def run(profile) -> Result:
    if 選項、數字、照片有急症: return referral_result(...)
    plan = planner.plan(profile)                 # ① + ②，順便讀飼主的文字 → plan["signs"]
    if plan["signs"] 有急症: return referral_result(...)
    chunks = retriever.retrieve(plan["queries"]) # ③ 甲的模組
    products = product_filter.filter(profile, plan["needs"])  # ④
    result = generator.generate(profile, chunks, products)    # ⑤ + ⑥
    return output_guard.check(result, chunks, products)       # ⑦
```

- `retriever` 依 `config.retrieval.impl` 建立，pipeline 只認 `contracts.Retriever`。
- 遇到 `RetrievalError` 時，回傳友善的錯誤訊息，不要讓整個 app 當掉。
- ③ 和 ④ 可以並行，但第一版直接依序跑就好。

### 7. 測試案例與 demo

- 寫 10–20 個假想案例（貓、狗、不同年齡、有無過敏原、紅旗案例），放在 `tests/cases/`。
- 每個案例檢查：推薦有沒有違反過敏原、有沒有引用不存在的來源、紅旗案例有沒有被攔下。
- Demo 介面建議用 Streamlit 或 Gradio，最快做出問卷、上傳照片、結果頁三個畫面。結果頁要顯示每條建議引用的出處。

## 什麼時候要通知甲

照共用文件第 6 節判斷。和你最相關的是：

| 你要做的事 | 類型 |
| --- | --- |
| queries 句數超過 6 句、`q` 改成英文或改變寫法 | 破壞性：會影響甲的檢索效果，先講 |
| 需要 `retrieve` 支援新的 filter（例如依證型或物種篩） | 破壞性：改介面，先講 |
| 換 LLM 供應商或模型 | 內部：不影響甲，不用講 |
| 改 prompt、needs 標籤、商品表、Result 格式 | 內部：不用講 |
| 發現某些段落切得不好、檢索結果不相關 | 不是變更，但要把案例貼給甲 |

## 你需要從甲那裡拿到的東西

- `fixtures/chunks.jsonl` 和 `FakeRetriever`（12/13 前）。
- `vocab/patterns.txt` 證型清單（12/16 前）。
- 甲建好索引後，照共用文件 5.4 節自己建一份本機索引。

## 第 1 週檢查清單

- [ ] 決定照片描述用 Gemini 看圖、飼主勾選，或兩者都做
- [ ] 交出 `fixtures/query_plans.json`（12/13）
- [ ] 訂出 needs 標籤清單初版
- [ ] 開始收集商品資料 C，確認來源和收錄數量
- [ ] 選定 LLM 模型，填進 `config.example.yaml`
