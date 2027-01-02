# 開發、設定與除錯

更新：2026-12-13。狀態：目前本機執行方式。Node.js 22.13 以上；依賴由 package-lock 鎖定。

## 安裝與啟動

在 repository 根目錄操作。

### PowerShell

```powershell
npm install
npm start
```

### Git Bash

```bash
npm install
npm start
```

預設 [本機 App](http://127.0.0.1:8766/)。要改 host 或 port，改 config.yaml 的 `web`。保持本機監聽；正式部署尚未設計。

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

## 模式

示範模式用固定資料，不呼叫模型；成功、需重拍、全部未知及失敗只是測試情境。真實模式需要金鑰和模型名稱都有值，照片才會在按分析後送到 Google。每張模型呼叫最多 60 秒，不自動重送；回應錯誤不會偷偷換成示範成功。

## 本機資料

| 位置 | 保存內容 |
| --- | --- |
| data/ai-pet.sqlite | sessions、images、health_advice_requests；目前結果、回答、版本及內部狀態 |
| data/images/ | 原始照片檔案，閒置 30 天到期 |
| 瀏覽器 localStorage | 最近 session ID，用於恢復 |
| 瀏覽器預覽／請求記憶體 | 尚未按辨識的預覽；送出前不在伺服器保存 |
| data/migrations/ | 本機遷移快照與雜湊紀錄 |

上述 data 與 .env 排除 Git。原始照片已保存，可在 UI 直接重試保存原圖，不需選圖。下載 package 是公開交付格式，不是完整內部 storage JSON。

## 常見問題

| 現象 | 檢查 |
| --- | --- |
| Gemini 選項不能選 | 金鑰與模型名稱是否都設定；服務是否從該 terminal 啟動；重啟後是否刷新網頁 |
| 可以選 Gemini，但分析失敗 | 設定存在不代表權限或模型已驗證；看該張 error 代碼與訊息 |
| 修改程式後仍讀舊研究路徑 | Node 沒有熱重載，從原 terminal 停止再啟動 |
| 另一眼不見或提示側別重複 | 初次須一左一右，側別由 UI 指定，不按檔案順序推定 |
| 恢復紀錄卻無法重新分析 | 失敗照片按「重試照片辨識」；原圖到期或缺檔才需重傳 |
| 下載內容缺眼睛或舌像 | 允許不完整檢查，只交付已提供的資料 |
| 沒有新追問 | 可能無示範觸發特徵，或已答／跳過；不代表健康正常 |

測試操作見 [TESTING](testing.md)，契約與原型差異見 [API](../spec/api.md)。

## SQLite 與原圖保存：第一階段已實作

資料庫使用 Node 內建 node:sqlite，環境已驗證 24.19.0，最低需 22.13；原圖完整解碼依賴 sharp。資料位置、資料表與續期／清理細節見 [保存實作](../spec/storage.md)。data/ 均不納入 Git。

啟動時不匯入舊 data/sessions/，只移除其中直屬 UUID session JSON，不備份、不遞迴刪資料夾，不影響 research、原圖或 data/migrations。舊瀏覽器 session ID 查不到時（例如由另一個專案資料夾建立）會清除恢復記錄，並在該筆紀錄旁說明原因、引導開新檢查；寵物紀錄與未同步草稿保留在瀏覽器。

已有服務須先從原啟動 terminal 停止並重新啟動才能載入新程式；本次開發不會自行停止使用者既有服務。第二階段已接入 60 秒模型逾時與手動重試，移除原本自動重送。

第二階段操作狀態、重試方式、錯誤及 UI 恢復見 [照片辨識與恢復](../spec/photo-analysis.md)。直接重試沿用原分析方式；要從 mock 換成 live，可選擇 Gemini 後重新選圖辨識，避免將示範重試默默送到外部模型。

## 第三階段：兩個本機服務

Node 預設連 http://127.0.0.1:8767；port 和 UI 顯示的服務名稱在 config.yaml 的 `handoff.port`、`handoff.label`，Python 服務用同一個 port。Python 不啟動不影響照片與問卷，但送出健康建議後無法取得送達確認。兩個 terminal 的 PowerShell／Git Bash 指令、測試工具及再通知／中斷行為見 [交接實作](../spec/health-advice.md)。照片的 mock 模式不會自動替代健康建議下游。

VS Code 內嵌瀏覽器：重啟 Node 不會重新執行已開啟頁面的 JavaScript。更新前端後，按網頁網址列左側 Reload（內嵌瀏覽器亦提供 Ctrl+R／Hard Reload Ctrl+Shift+R），再確認新版選檔區顯示「更換照片／照片已保存」。只有重啟 terminal 的服務仍可能繼續使用舊介面。

## Groq 視覺備援（2026-12-17）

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
