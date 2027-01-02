# 開發、設定與除錯

最短的安裝和啟動步驟在 [README](../../README.md#怎麼部署)。這一份寫各種啟動方式、設定和除錯。

## 啟動方式

需要 Node.js 22.13 以上、Python 3.11 以上。`npm ci` 依 `package-lock.json` 安裝，不會改到鎖定檔。下面的指令 PowerShell 和 Git Bash 相同，在 repo 根目錄執行。

| 指令 | 用途 | port |
| --- | --- | --- |
| `npm start` | 正式的網頁 | 8766 |
| `python scripts/run_handoff.py` | 正式的建議服務 | 8767 |
| `python scripts/run_handoff.py --offline` | 建議服務的離線示範，不呼叫 Gemini | 8767 |
| `npm run demo` | 只展示介面，不需要 Python，摘要只統計資料 | 8766 |
| `python tools/mock-health-advice.py` | 測通知、取消和回報流程，不產生建議 | 8767 |
| `streamlit run viewer/app.py` | 看報告出處 | 8501 |

同一個 port 不能同時開兩個。Python 沒開時，照片和問卷照常能用，送出後等不到報告。要放到別台電腦給其他人連，見 [deploy.md](deploy.md)。

拉了新版之後，先執行 `npm ci` 和 `pip install -r requirements.txt`，再重新啟動兩個服務，最後把開著的網頁重新載入。

## 設定檔

.env 只放金鑰；模型、port、服務名稱都在 config.yaml，Node 和 Python 讀同一份。可用的 Gemini 模型列在 config.example.yaml 最上面。沒有 config.yaml 或少了某一欄時，Node 使用 config.example.yaml 的值。.env 裡舊的 GEMINI_VISION_MODEL、GROQ_VISION_MODEL、HOST、PORT、HEALTH_ADVICE_BASE_URL、HEALTH_ADVICE_LABEL 不再使用，啟動時會提醒改到哪裡。

## Gemini 金鑰：選一種方式

### 方法一：本機 .env

從範本建立，不覆蓋現有設定。

#### PowerShell

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
if (-not (Test-Path -LiteralPath config.yaml)) { Copy-Item -LiteralPath config.example.yaml -Destination config.yaml }
```

#### Git Bash

```bash
[ -f .env ] || cp .env.example .env
[ -f config.yaml ] || cp config.example.yaml config.yaml
```

編輯 .env 的 GEMINI_API_KEY。要換照片分析的模型，改 config.yaml 的 `vision.gemini_model`；調養分析是 `llm.model`。金鑰不貼聊天、不寫進文件或 Git。設定後重啟服務並重新整理網頁。

### 方法二：同一個 terminal 設環境變數

以下佔位文字須替換成本機實值，不要把金鑰貼回對話。

#### PowerShell

```powershell
$env:GEMINI_API_KEY = 'YOUR_API_KEY'
npm start
```

#### Git Bash

```bash
export GEMINI_API_KEY='YOUR_API_KEY'
npm start
```

必須從同一個已設定的 terminal 啟動。另一個 terminal 的變數不會更新已執行的 Node 程序。重啟時也要保留設定所在的 terminal；不要為除錯而輸出金鑰。

## 照片的分析方式

示範模式用固定資料，不呼叫模型；成功、需重拍、全部未知及失敗只是測試情境。真實模式需要金鑰和模型名稱都有值，照片才會在按分析後送到 Google。每張模型呼叫最多 60 秒，不自動重送；回應錯誤不會偷偷換成示範成功。

## 本機資料

| 位置 | 保存內容 |
| --- | --- |
| data/ai-pet.sqlite | sessions、images、health_advice_requests；目前結果、回答、版本及內部狀態 |
| data/images/ | 原始照片檔案，閒置 30 天到期 |
| data/petrag.sqlite | Python 的請求狀態和完整報告 |
| chroma/ | 向量索引，用向量搜尋時才有 |
| 瀏覽器 localStorage | 最近 session ID，用於恢復 |
| 瀏覽器預覽／請求記憶體 | 尚未按辨識的預覽；送出前不在伺服器保存 |
| data/migrations/ | 本機遷移快照與雜湊紀錄 |

上述檔案與 .env 都不進 Git。原始照片已保存，可在 UI 直接重試保存原圖，不需選圖。下載 package 是公開交付格式，不是完整內部 storage JSON。

## 常見問題

| 現象 | 檢查 |
| --- | --- |
| Gemini 選項不能選 | 金鑰與模型名稱是否都設定；服務是否從該 terminal 啟動；重啟後是否刷新網頁 |
| 可以選 Gemini，但分析失敗 | 設定存在不代表權限或模型已驗證；看該張 error 代碼與訊息 |
| 修改程式後仍讀舊研究路徑 | Node 沒有熱重載，從原 terminal 停止再啟動 |
| 另一眼不見或提示側別重複 | 初次須一左一右，側別由 UI 指定，不按檔案順序推定 |
| 恢復紀錄卻無法重新分析 | 失敗照片按「重試照片辨識」；原圖到期或缺檔才需重傳 |
| 下載內容缺眼睛或舌像 | 允許不完整檢查，只交付已提供的資料 |
| 沒有新追問 | 照片沒有看到會觸發題目的特徵，或已答／跳過；不代表健康正常 |

怎麼測試見 [testing.md](testing.md)，使用上的問題見 [usage.md](usage.md#常見問題)。

啟動時只會移除 `data/sessions/` 底下以前的 session JSON，不影響研究資料、原圖和 `data/migrations/`。瀏覽器記住的檢查 ID 查不到時（例如由另一個資料夾的服務建立），會清除恢復記錄並引導開新檢查；寵物紀錄和未同步草稿保留在瀏覽器。

資料表和保存規則見 [storage.md](../spec/storage.md)，照片重試見 [photo-analysis.md](../spec/photo-analysis.md)，兩個服務的交接見 [health-advice.md](../spec/health-advice.md)。

VS Code 內嵌瀏覽器：重啟 Node 不會重新執行已開啟頁面的 JavaScript。更新前端後，按網頁網址列左側 Reload（內嵌瀏覽器亦提供 Ctrl+R／Hard Reload Ctrl+Shift+R），再確認新版選檔區顯示「更換照片／照片已保存」。只有重啟 terminal 的服務仍可能繼續使用舊介面。

## Groq 照片備援

在本機 .env 新增 GROQ_API_KEY；金鑰由伺服器讀取，不放進前端或 Git。模型在 config.yaml 的 `vision.groq_model`，預設 qwen/qwen3.8-27b，可改為帳號實際可用、支援圖片與嚴格 JSON Schema 的模型。選項是否可選只代表設定存在，未驗證實際權限、額度或模型準確度。

.env 範例（佔位值請自行在本機替換）：

```dotenv
GROQ_API_KEY=YOUR_GROQ_API_KEY
```

也可從同一個 terminal 設定：

### PowerShell

```powershell
$env:GROQ_API_KEY = 'YOUR_GROQ_API_KEY'
npm start
```

### Git Bash

```bash
export GROQ_API_KEY='YOUR_GROQ_API_KEY'
npm start
```

設定後重啟 Node，並按 VS Code 網頁自己的 Reload。分析方式可選示範、Gemini 或 Groq；未設定的供應商停用。選 Groq 時照片會送 Groq，選 Gemini 時送 Google，失敗不自動切換或重送。已有失敗照片時，可先切分析方式，再按結果卡片「重試照片辨識（Groq）」使用保存原圖，不必重新選檔。未手動變更下拉選單時，重試沿用原供應商，避免重新開頁預設示範模式誤換來源。

兩家共用 model-contract.mjs 的提示與特徵 JSON Schema；Groq 透過 chat/completions、data URL 圖片與 strict JSON Schema 呼叫，回覆仍經本機整理與驗證。參考 [Groq 視覺](https://console.groq.com/docs/vision)、[Structured Outputs](https://console.groq.com/docs/structured-outputs)；模型可用性及免費額度依帳號與官方現況為準。外觀辨識效果仍需實照評估。
