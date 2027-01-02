# AI 寵物推薦系統：交接文件

Dec 9, 2026 · @Alan

我們要參加[法國皇家 AI for Pets 創新徵件計畫](https://contest.bhuntr.com/tw/AIforPets/)，提案書 **2027/1/6（三）17:00** 截止，距今天約四週。作品是一個寵物健康與飲食推薦系統：飼主上傳寵物舌頭、眼睛照片並填問卷，系統結合中獸醫理論與營養知識，給出健康狀態、飲食建議和皇家產品推薦。

## 目標與期限

| 項目 | 內容 |
| --- | --- |
| 比賽 | 2026 法國皇家 AI for Pets 創新徵件計畫，主題是 AI 貓犬照護創新提案 |
| 第一關交件 | 提案書，2027/1/6 17:00 前 |
| 報名條件 | 18 歲以上，每隊 1–5 人 |
| 要產出的東西 | 提案書，建議再附一個可以展示的原型（至少跑得動查詢流程） |

官網要求從四大挑戰主題選一個，提案書格式、頁數與評分標準還沒核對，列在待討論問題。

## 目前架構

系統是一個 RAG 流程，分兩條線。完整的模組職責、JSON 格式與介面寫在[RAG 模組互動規格](https://claude.ai/artifact/PaEuoMX3GmZwk673Ttpth5)，接手的人請先讀那份。

- **離線建索引**：知識庫 A（中獸醫基礎理論）與 B（飲食與保健）切塊、加 metadata、轉成向量後存進 Chroma 向量庫。
- **線上查詢**：照片與問卷整理成 PetProfile → ① Prompt 組裝（規劃模板）→ ② LLM 查詢規劃 → ③ 檢索 A、B 與 ④ 篩選商品 C（可並行）→ ⑤ Prompt 組裝（生成模板）→ ⑥ LLM 生成 → ⑦ 輸出驗證。
- **抽象層**：LLM 與 Embedding 各有一層，先做 Gemini，之後加 GPT。
- **原則**：每次呼叫 LLM 前都先經過 Prompt 組裝（Alan 已確認）。

兩張 Mermaid 圖如下，原始碼在專案檔案的 `architecture/` 資料夾（`rag-module-flow.mmd`、`rag-query-sequence.mmd`），可貼到 [mermaid.live](https://mermaid.live) 修改。

**模組互動圖**：建索引與查詢兩條流程，在向量庫交會。

&#91;image: 模組互動圖\]

**查詢時序圖**：一次查詢中各模組的呼叫順序。

&#91;image: 查詢時序圖\]

## 尚待團隊確認的設計

下列設計是規格文件提出的建議，團隊還沒拍板。第一週開會時逐項確認，不同意的寫下替代方案。

| 設計 | 建議做法 | 為什麼 |
| --- | --- | --- |
| 向量庫 | 白板上的 vector space 與 meta source 合成一個 Chroma | Chroma 會把向量、原文、metadata 存在一起，少一次查詢 |
| 商品資料 C | 不做向量化，用程式依物種、年齡層、過敏原硬篩，再依需求標籤排序 | 過敏原不能出錯，商品數量也少 |
| LLM 呼叫次數 | 每次查詢 2 次：查詢規劃、生成 | 先讓 LLM 決定要查什麼，檢索較準 |
| 輸出驗證 | 檢查商品在候選內、過敏原、引用來源；不通過重組 prompt 重試 1 次 | 防止 LLM 編造商品或來源 |
| 照片處理 | 照片先轉成文字 observations，RAG 只吃文字 | 檢索與 prompt 都好處理 |
| 實作語言 | Python | 向量庫與 LLM SDK 支援最完整 |
| 流程控制 | 加一個 pipeline 依序呼叫各模組（時序圖有畫，規格文件模組表還沒列） | Prompt 組裝只組訊息，不負責指揮流程 |

另外要注意：Gemini 最新的 `gemini-embedding-2` 不收 `task_type`，要改在文字前加前綴；舊版 `gemini-embedding-001` 才用 `task_type`（[官方文件](https://ai.google.dev/gemini-api/docs/embeddings)）。這個差異已設計在 Embedding 抽象層裡。

## 兩人分工

照「資料進來」和「答案出去」切成兩半，中間用規格文件裡的 JSON 格式（Chunk、QueryPlan、Product、Result）當約定。誰拿甲、誰拿乙還沒定。

| 角色 | 負責範圍 | 對應模組 | 交出去的東西 |
| --- | --- | --- | --- |
| 甲：知識庫與檢索 | 整理 A、B 文本，處理切塊與 metadata；embedding 抽象層與向量庫；檢索器，依 kb 分開查並去重 | Loader、Chunker、Embedding 抽象層、VectorStore、Retriever | `retrieve(queries) -> list[Chunk]` |
| 乙：推理與輸出 | Prompt 組裝的兩個模板、LLM 抽象層；商品資料 C 的整理與篩選；輸出驗證；問卷與照片輸入介面 | PromptBuilder、Planner、Generator、ProductFilter、OutputGuard、LLM 抽象層 | 可展示的查詢流程與 Result JSON |
| 一起 | 第一週定好 Chunk 與檢索結果格式；最後一週串接、跑測試案例、寫提案書 | 全部 | 提案書 |

甲完成前，乙可以先用假的 Chunk 資料測試。如果其中一人比較熟前端或比較會寫文案，可以把問卷介面或提案書多分給那個人。

## 待討論問題

- [ ] **書籍版權**：知識庫 A 來自《Fundamental Principles》等書，原文放進比賽作品有沒有版權疑慮？要不要改成自己整理的摘要並註明出處？最好第一週就決定，因為會影響甲的資料整理方式。
- [ ] **比賽規則**：我們屬於四大挑戰主題的哪一個？提案書格式、頁數、評分標準是什麼？是否需要附 demo？
- [ ] **A、B 的原始格式**：PDF、掃描檔還是筆記？掃描檔需要先 OCR。
- [ ] **照片由誰描述**：讓 Gemini 直接看圖（demo 效果好），還是給飼主選項勾選（結果較穩定）？
- [ ] **商品資料 C**：從哪裡取得、收錄幾個商品、needs 標籤清單由誰訂。
- [ ] **證型對照表**：要不要先人工整理「證型 → 食療原則」放進 B？資料少時比單靠檢索準。
- [ ] **就醫紅旗**：要不要在 LLM 之前加規則（例如血便、拒食超過 24 小時），直接提示就醫、不做推薦？
- [ ] **評估方式**：準備 10–20 個假想案例，檢查檢索段落是否相關、推薦是否違反過敏原。

## 下一步

剩下約四週，建議照下面的週次推進。日期是建議，可依期末考時程調整。

**第 1 週（12/10–12/16）：定約定**

- [ ] 決定誰拿甲、誰拿乙
- [ ] 確認「尚待團隊確認的設計」表格每一項
- [ ] 解決書籍版權與比賽規則兩個問題
- [ ] 定案 Chunk、QueryPlan、Product、Result 的 JSON 格式與 needs 標籤清單
- [ ] 開一個 GitHub repo，放規格文件裡的介面當起始程式

**第 2–3 週（12/17–12/30）：各自開發**

- [ ] 甲：整理 A、B 文本，建好索引，提供 `retrieve(queries)`
- [ ] 乙：寫兩個 prompt 模板與 Gemini 版 LLM 抽象層，先用假 Chunk 跑通整條查詢流程
- [ ] 乙：整理商品表 C，完成商品篩選與輸出驗證

**第 4 週（12/31–1/6）：串接與交件**

- [ ] 串接甲乙，跑 10–20 個測試案例
- [ ] 截 demo 畫面，寫提案書
- [ ] 1/6 17:00 前交件，建議提早一天交以防系統問題

## 相關連結

- [比賽官網](https://contest.bhuntr.com/tw/AIforPets/)
- [RAG 模組互動規格](https://claude.ai/artifact/PaEuoMX3GmZwk673Ttpth5)
- [Gemini Embeddings 文件](https://ai.google.dev/gemini-api/docs/embeddings)
