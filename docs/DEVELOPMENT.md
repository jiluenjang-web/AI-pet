# 開發、設定與除錯

更新：2026-12-10。狀態：目前本機執行方式。Node.js 22.13 以上；依賴由 package-lock 鎖定。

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

預設 [本機 App](http://127.0.0.1:8766/)。HOST 預設 127.0.0.1，PORT 預設 8766。保持本機監聽；正式部署尚未設計。

## Gemini 設定：選一種方式

### 方法一：本機 .env

從範本建立，不覆蓋現有設定。

#### PowerShell

```powershell
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

#### Git Bash

```bash
[ -f .env ] || cp .env.example .env
```

編輯 .env 的 GEMINI_API_KEY 與 GEMINI_VISION_MODEL，模型名稱使用帳號實際可用的值；不在文件硬寫某個模型一定可用。金鑰不貼聊天、不寫進文件或 Git。設定後重啟服務並重新整理網頁。

### 方法二：同一個 terminal 設環境變數

以下佔位文字須替換成本機實值，不要把金鑰貼回對話。

#### PowerShell

```powershell
$env:GEMINI_API_KEY = 'YOUR_API_KEY'
$env:GEMINI_VISION_MODEL = 'YOUR_AVAILABLE_MODEL'
npm start
```

#### Git Bash

```bash
export GEMINI_API_KEY='YOUR_API_KEY'
export GEMINI_VISION_MODEL='YOUR_AVAILABLE_MODEL'
npm start
```

必須從同一個已設定的 terminal 啟動。另一個 terminal 的變數不會更新已執行的 Node 程序。重啟時也要保留設定所在的 terminal；不要為除錯而輸出金鑰。

## 模式

示範模式用固定資料，不呼叫模型；成功、需重拍、全部未知及失敗只是測試情境。真實模式需要兩項設定都有值，照片才會在按分析後送到 Google。45 秒單次逾時、最多重試兩次；回應錯誤不會偷偷換成示範成功。

## 本機資料

| 位置 | 保存內容 |
| --- | --- |
| data/ai-pet.sqlite | sessions、images、health_advice_requests；目前結果、回答、版本及內部狀態 |
| data/images/ | 原始照片檔案，閒置 30 天到期 |
| 瀏覽器 localStorage | 最近 session ID，用於恢復 |
| 瀏覽器預覽／請求記憶體 | 尚未按辨識的預覽；送出前不在伺服器保存 |
| data/migrations/ | 本機遷移快照與雜湊紀錄 |

上述 data 與 .env 排除 Git。原始照片已保存，直接重試保存原圖的 UI／API 尚待第二階段；目前原型仍需選圖發起重新分析。下載 package 是公開交付格式，不是完整內部 storage JSON。

## 常見問題

| 現象 | 檢查 |
| --- | --- |
| Gemini 選項不能選 | 金鑰與模型名稱是否都設定；服務是否從該 terminal 啟動；重啟後是否刷新網頁 |
| 可以選 Gemini，但分析失敗 | 設定存在不代表權限或模型已驗證；看該張 error 代碼與訊息 |
| 修改程式後仍讀舊研究路徑 | Node 沒有熱重載，從原 terminal 停止再啟動 |
| 另一眼不見或提示側別重複 | 初次須一左一右，側別由 UI 指定，不按檔案順序推定 |
| 恢復紀錄卻無法重新分析 | 結果與原圖已保存；直接重試功能尚待接入，目前先重新選擇照片 |
| 下載內容缺眼睛或舌像 | 允許不完整檢查，只交付已提供的資料 |
| 沒有新追問 | 可能無示範觸發特徵，或已答／跳過；不代表健康正常 |

測試操作見 [TESTING](TESTING.md)，契約與原型差異見 [API](API.md)。

## SQLite 與原圖保存：第一階段已實作

資料庫使用 Node 內建 node:sqlite，環境已驗證 24.19.0，最低需 22.13；原圖完整解碼依賴 sharp。資料位置、資料表與續期／清理細節見 [保存實作](STORAGE.md)。data/ 均不納入 Git。

啟動時不匯入舊 data/sessions/，只移除其中直屬 UUID session JSON，不備份、不遞迴刪資料夾，不影響 research、原圖或 data/migrations。舊瀏覽器 session ID 查不到時會清除恢復記錄，使用者重新建立檢查。

已有服務須先從原啟動 terminal 停止並重新啟動才能載入新程式；本次開發不會自行停止使用者既有服務。Gemini 呼叫的 60 秒／手動重試等調整仍屬第二階段，現行程式仍有既有 45 秒及自動重送行為。
