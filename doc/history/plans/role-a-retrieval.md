# 甲：知識庫與檢索

> 這是歷史，不是現行規格。現在看 [retrieval.md](../../spec/retrieval.md) 和 [知識庫說明](../../../data/kb/README.md)。

2026-12-10

你負責「資料進來」這一半：把知識庫 A、B 整理成可以檢索的段落，並提供 `Retriever.retrieve()` 給乙使用。和乙之間的所有約定都寫在 [shared-contract.md](../../spec/retrieval.md)，開工前先讀那份。

## 你要交出去的東西

| 交付物 | 期限 | 說明 |
| --- | --- | --- |
| `fixtures/chunks.jsonl` ＋ `FakeRetriever` | **12/13（六）** | 讓乙不用等你也能開發，越早越好 |
| `vocab/patterns.txt` 證型清單初版 | 12/16 | 乙的 Planner prompt 要用 |
| `ChromaRetriever` 可以查 A | 12/23 | 先用一部分 A 跑通整條流程 |
| A、B 全部建好索引、通過檢索評估 | 12/30 | |
| 串接、修正 | 12/31–1/5 | |

## 負責模組

全部放在 `src/petrag/` 下：

| 模組 | 檔案 | 職責 |
| --- | --- | --- |
| Loader | `indexing/loader.py` | 讀 A、B 原始檔（PDF、txt、md），清掉頁首、頁尾和頁碼 |
| Chunker | `indexing/chunker.py` | 依標題切塊並標 metadata，輸出 `list[Chunk]` |
| Embedding 抽象層 | `embedding/base.py`、`embedding/gemini.py` | 把文字轉成向量，呼叫端不需要知道用的是哪家模型 |
| VectorStore | `store/chroma_store.py` | 存向量、原文和 metadata；依相似度和 `kb` 條件搜尋 |
| Retriever | `retrieval/chroma_retriever.py`、`retrieval/fake.py` | 實作 `contracts.Retriever` |
| 建索引指令 | `indexing/build_index.py` | `python -m petrag.indexing.build_index` 一鍵重建 |

## 工作步驟

### 1. 整理原始資料（第 1 週）

- 確認 A、B 的原始格式。掃描版 PDF 要先 OCR，文字版 PDF 可以直接用 `pypdf` 或 `pymupdf` 抽文字。
- 原始檔放在 `data/raw/`，**不進 git**。書籍 PDF 目前放在 repo 根目錄，記得移進 `data/raw/`。
- 和乙一起決定 `text` 要用中文摘要還是英文原文（見共用文件第 7 節）。
  - 如果用中文摘要：每段由你（或用 LLM 輔助、再人工校對）改寫成 300–500 字，`source` 註明原書章節。
  - 如果用英文原文：`lang` 填 `"en"`，切塊依原書標題。

### 2. 切塊與 metadata

- 依標題切，每段 300–500 字，前後重疊約 50 字。
- **一個證型或一個食材條目不要切開**，寧可超過 500 字，但不能超過 800 字的硬上限。
- `chunk_id` 用 `{kb}-{章節代碼}-{三位序號}`，同一段內容重新切塊後 id 要維持不變。
- `topics`、`patterns` 先用關鍵字規則自動標，再人工檢查。B 的食療段落一定要標 `patterns`。
- 每次切完輸出一份 `chunks.jsonl`，人工翻一遍，看切得好不好。

### 3. 證型清單

- 從書中整理出會用到的證型，繁體中文寫成 `vocab/patterns.txt`，並另外做一份英中對照 `vocab/patterns_en.tsv`。
- 第一版控制在 20–40 個常見證型就好，之後新增屬於「相容的變更」。

### 4. Embedding 抽象層

- 介面是 `embed(texts, task) -> list[list[float]]`，`task` 為 `"document"` 或 `"query"`。
- 這個 `task` 要由實作翻譯成各家模型的寫法：
  - `gemini-embedding-001`：用 `task_type`（`RETRIEVAL_DOCUMENT`、`RETRIEVAL_QUERY`）。
  - `gemini-embedding-2`：不收 `task_type`，改在文字前面加前綴，例如查詢用 `task: search result | query: …`、文件用 `title: … | text: …`。
  - 詳見 [Gemini Embeddings 文件](https://ai.google.dev/gemini-api/docs/embeddings)。
- 建索引時 embed 的內容是「`section` ＋ `text`」，讓標題也參與比對。
- 一次送一批（約 50 段），遇到 429 或 5xx 錯誤要退避重試。
- `dim` 用 768。

### 5. VectorStore 與建索引

- 用 Chroma 的本機持久化模式，路徑讀 `config.chroma.path`。
- `upsert` 以 `chunk_id` 當主鍵，重跑時直接覆蓋。
- 建完寫一份 `chroma/index_meta.json`，記錄 `embedding_model`、`dim`、`chunk_count`、`built_at`。
- **換 embedding 模型一定要整批重建**，而且這屬於破壞性變更，要照共用文件的變更規則通知乙。

### 6. Retriever

實作 `retrieve(queries, top_n=8)`：

1. 對每句 query 呼叫 `embed([q], task="query")`。
2. 呼叫 `store.search(vec, k=per_query_k, where={"kb": kb})`。
3. 合併所有結果，依 `chunk_id` 去重；同一段出現多次時，保留最高分。
4. 依 `score` 由高到低排序，取前 `top_n` 段。
5. 建議保底：如果 queries 裡同時有 A 和 B，回傳結果裡兩邊各至少 2 段，避免某一邊被擠掉。
6. 錯誤處理照共用文件：查不到回傳 `[]`；API 失敗或索引不符就 raise `RetrievalError`。

`FakeRetriever` 從 `fixtures/chunks.jsonl` 讀資料，用 `q` 裡的關鍵字比對 `text`、`section`、`patterns` 打分數，不呼叫任何 API。

### 7. 檢索評估

- 用乙給的 `fixtures/query_plans.json`，每個 QueryPlan 跑一次 `retrieve`，人工標記回傳的 8 段裡有幾段相關。
- 寫成 `scripts/eval_retrieval.py`，輸出一張表：query、回傳的 `chunk_id`、score、是否相關。
- 目標：平均 8 段裡至少 5 段相關。達不到時，依序嘗試：調整切塊、補 metadata、改 embed 內容、加入「證型 → 食療原則」對照段落。

## 什麼時候要通知乙

照共用文件第 6 節判斷。和你最相關的是：

| 你要做的事 | 類型 |
| --- | --- |
| 換 embedding 模型或 dim | 破壞性：先講、PR 要乙 approve，並提醒乙重建索引 |
| `chunk_id` 格式改變、證型名稱改寫法 | 破壞性 |
| 改 `retrieve` 的回傳數量上限或錯誤行為 | 破壞性 |
| 新增證型、補 `topics`、`patterns` 這類選填欄位 | 相容：PR 加群組告知 |
| 調整切塊長度（未超過上限）、改去重或排序邏輯 | 相容：告知即可，因為會影響乙的 prompt 長度和結果 |
| 改 Loader 清理規則、換 PDF 解析套件 | 內部：不用講 |

## 你需要從乙那裡拿到的東西

- `fixtures/query_plans.json`（12/13 前），用來測試檢索品質。
- 乙對 `q` 的寫法如果有調整（例如改成英文、加上物種），要先告訴你，因為會影響檢索效果。

## 第 1 週檢查清單

- [ ] 確認 A、B 原始格式，並把書籍 PDF 移到 `data/raw/`
- [ ] 和乙決定 `text` 用中文摘要還是英文原文
- [ ] 交出 `fixtures/chunks.jsonl` 和 `FakeRetriever`（12/13）
- [ ] 交出 `vocab/patterns.txt` 初版
- [ ] 選定 embedding 模型，填進 `config.example.yaml`
