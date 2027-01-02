# 架構

兩個程式、一份資料庫。Node 是飼主看到的網頁，負責照片、問卷和保存；Python 在背後產生建議。

```mermaid
flowchart LR
    UI["網頁 public/"] <-->|"HTTP／SSE"| Node["Node src/server.mjs<br/>port 8766"]
    Node -->|"照片"| AI1["Gemini 或 Groq<br/>描述外觀"]
    Node <--> DB[("data/ai-pet.sqlite<br/>data/images/")]
    Node -->|"通知：只帶請求 ID"| Py["Python src/petrag/<br/>port 8767"]
    Py -->|"用 ID 讀固定快照<br/>回報狀態與報告"| Node
    Py --> AI2["Gemini<br/>規劃、寫建議"]
    Py --> KB[("data/kb/ 知識庫<br/>data/products/ 商品表")]
    Py <--> PDB[("data/petrag.sqlite<br/>請求狀態與報告")]
```

- 兩個服務各自啟動，只用同一台電腦的 HTTP 溝通。Python 不直接讀 Node 的資料庫。
- Python 沒開時，照片和問卷照常能用，只是送出後等不到報告。
- Demo 頁 `viewer/`（port 8501）只給開發者看報告和出處，不是正式入口。

## 一次檢查的十個步驟

其中三步（藍框）用生成式 AI，其他都是固定規則的程式。

<img src="../images/check-flow.svg" alt="一次檢查的十步流程：網頁負責問卷、照片和快照，Python 負責就醫檢查、檢索、選商品和寫建議" width="760">

### 1. 填寫問卷

- **做什麼**：收集年齡、體重、食慾、排便、皮膚、耳朵、飲食、過敏、病史等資料，邊填邊存。只問給建議需要的事，飼主也可以用自己的話補充。
- **為什麼**：照片看不出食慾和排便，要靠飼主描述。
- **技術**：網頁用 JavaScript，後端用 Node.js，資料存在本機的 SQLite。斷線時答案先暫存在瀏覽器。
- **規格**：[questionnaire.md](questionnaire.md)、[workflow.md](workflow.md)

### 2. 辨識照片（AI）

- **做什麼**：AI 看照片，逐項回答「有看到、沒看到、無法判斷」。眼睛 8 項，舌頭 19 項。看到特定外觀時，從固定題庫多問幾題。例如舌頭看起來偏紫或蒼白，會請飼主在自然光下再看一次，並問有沒有很喘或沒精神。
- **為什麼**：只請 AI 描述外觀，不請它判斷疾病，結果比較好檢查。光線會讓照片偏色，所以舌頭顏色要再問過飼主。
- **技術**：Gemini 看圖，也可以手動改用 Groq。用 JSON Schema（事先規定好的欄位格式）限制 AI 只能照格式回答。
- **規格**：[photo-analysis.md](photo-analysis.md)、[features.md](features.md)

### 3. 存成固定快照並通知

- **做什麼**：按下送出時，把當時的答案和照片結果存成一份不會再變的副本，再把編號通知 Python。
- **為什麼**：之後改答案，也不會影響正在進行的分析，舊報告也對得回當時的資料。
- **技術**：通知只帶編號，內容由 Python 自己回來拿，沒送到會自動重試。網頁用 SSE（伺服器主動推送）更新進度。
- **規格**：[health-advice.md](health-advice.md)、[storage.md](storage.md)

### 4. 讀快照，轉成統一格式

- **做什麼**：把問卷代碼轉成一份中文的寵物資料，程式裡叫 PetProfile。
- **為什麼**：後面的步驟只認識 PetProfile。問卷改版時，只要改這個轉換，不用動後面的程式。
- **技術**：沒回答就當作沒有資料，不會猜成「沒有這個症狀」。
- **規格**：[intake-mapping.md](intake-mapping.md)

### 5. 檢查就醫紅旗

- **做什麼**：看問卷選項、數字和照片特徵，分成兩級。**立刻就醫**會停止分析，只提示就醫。**近期看診**照常給建議和商品，報告最上面會提醒安排看診。
- **為什麼**：緊急狀況不能等 AI 判斷，也不該推薦飼料。
- **技術**：寫死的規則。多久沒進食的標準依年齡不同。
- **規格**：[vet-rules.md](vet-rules.md)

### 6. 規劃要查什麼（AI）

- **做什麼**：AI 讀寵物資料，推測 1 到 3 個可能的證型，寫出 4 到 6 句搜尋問句，再選出商品需求，例如「泌尿道」。同一次呼叫順便讀飼主自己寫的文字，挑出需要就醫的狀況；有急症就在這裡停下。
- **為什麼**：飼主說「尿很少」，書上寫的是「膀胱濕熱」。先把日常描述換成書上的說法，才查得準。
- **技術**：每次呼叫前，都由 Prompt 組裝程式把資料填進固定模板。證型和狀況都只能從清單裡選，要不要就醫由程式的對照表決定。
- **規格**：[suggestion-pipeline.md](suggestion-pipeline.md)

### 7. 檢索知識

- **做什麼**：用上一步的問句一次查完兩個知識庫。A 庫是中獸醫理論，B 庫是飲食與保健。先多拿一些段落，去掉只適用另一個物種的，再留下最多 8 段。
- **為什麼**：讓 AI 根據找到的書面資料回答，而不是憑印象。這種做法叫 RAG（檢索增強生成）。
- **技術**：在設定檔切換兩種找法。**離線比對**（預設）看問句和段落有多少相同的字詞，不用金鑰。**向量搜尋**用 Embedding 把文字轉成 768 個數字，意思相近的文字數字也相近，再由 Chroma 找出最接近的段落，要先建索引。
- **規格**：[retrieval.md](retrieval.md)

### 8. 篩選商品

- **做什麼**：從 71 個商品排除物種、年齡、體型不合或含過敏原的，再依需求排序，留下最多 8 個。
- **為什麼**：過敏原不能出錯，所以由程式判斷，不交給 AI。
- **規格**：[suggestion-pipeline.md](suggestion-pipeline.md)

### 9. 寫出建議（AI）

- **做什麼**：程式先遮住段落裡的過敏食材，再請 AI 用寵物資料、段落和候選商品，寫出健康狀態、飲食建議，並推薦最多 3 個商品。
- **為什麼**：規則擅長排除，AI 擅長把很多資料寫成飼主看得懂的話。只遮食材、不丟整段，是為了保留其他能用的食材和飲食原則。
- **技術**：每個證型和飲食建議都要附上段落編號，當作出處。

### 10. 檢查並回傳

- **做什麼**：程式檢查出處是不是真的存在、商品是不是在候選名單、商品和飲食建議有沒有過敏原。不合格就把錯誤告訴 AI 重寫 1 次，還是不行就拿掉有問題的部分。一個商品都沒選時，由程式補上一般選擇。
- **為什麼**：AI 可能編造來源或商品，要有一道不靠 AI 的關卡。
- **技術**：檢查程式叫 OutputGuard。最後固定加上免責聲明和過敏提醒，再把報告送回網頁。

## 程式在哪裡

### Node

| 位置 | 責任 |
| --- | --- |
| `public/` | 網頁、報告頁、收答；不自行推論健康狀態 |
| `src/server.mjs` | 路由、上傳、來源檢查與串接 |
| `src/vision/` | 特徵名稱、提示詞、模型呼叫、逐張辨識工作與結果整理 |
| `src/questionnaire/` | 題目、選題、回答驗證、必答與帶入 |
| `src/session/` | SQLite、版本、原圖保存與清理、資料包 |
| `src/health-advice/` | 快照、通知 Python、重送、取消、狀態推送、報告頁資料 |
| `integration/intake/` | 一般問卷題目檔，以及眼睛清晰度檢查的來源檔 |
| `contracts/` | 兩個程式交換資料的 Schema 和範例 |

AI 的原始答案由 `src/vision/model-contract.mjs` 規定，對外結果由 [image-analysis-result](../../contracts/schemas/image-analysis-result.schema.json) 規定。中間會把看不清楚的項目改成 `unknown`、整理區域與狀態，兩份格式不能直接互換。

### Python

| 位置 | 責任 |
| --- | --- |
| `src/petrag/handoff/` | 接通知、讀快照、存報告、回報 |
| `src/petrag/sources/` | 資料包轉成 PetProfile |
| `src/petrag/pipeline.py` | 第 5 到 10 步的順序，改流程從這裡看起 |
| `src/petrag/prompts/` | Prompt 組裝與模板 |
| `src/petrag/indexing/`、`retrieval/`、`store/`、`embedding/` | 知識庫切段、建索引、檢索 |
| `data/kb/`、`data/products/` | 知識庫內容、商品表 |
| `scripts/` | 啟動、評估、建表的指令 |

測試在 `test/`（Node 與下游測試工具）和 `tests/`（Python）。

## 研究資料

`research/` 是當初選定照片特徵的來源，不是每次分析時查詢的知識庫。網頁會顯示其中的 [來源索引](../../research/vision/sources/index.md)。正式採用的特徵看 [features.md](features.md)。

## 架構圖

repo 裡的圖以這一份和 `doc/images/` 為準。照片與問卷組另有一份 Excalidraw 協作圖，兩邊不互相覆蓋。
