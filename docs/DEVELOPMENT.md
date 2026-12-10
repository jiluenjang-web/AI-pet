# 開發、設定與除錯

更新：2026-12-10。狀態：目前本機執行方式。Node.js 20.12 以上；依賴由 package-lock 鎖定。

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
| data/sessions/ | 每次檢查的本機 JSON，包含目前結果與回答、失效回答封存等內部資料 |
| 瀏覽器 localStorage | 最近 session ID，用於恢復 |
| 瀏覽器預覽／請求記憶體 | 原始照片；不寫入 session JSON |
| data/migrations/ | 本機遷移快照與雜湊紀錄 |

上述 data 與 .env 排除 Git。原始照片不保存，重新開頁後要重新選檔才能分析。下載 package 是公開交付格式，不是完整內部 storage JSON。

## 常見問題

| 現象 | 檢查 |
| --- | --- |
| Gemini 選項不能選 | 金鑰與模型名稱是否都設定；服務是否從該 terminal 啟動；重啟後是否刷新網頁 |
| 可以選 Gemini，但分析失敗 | 設定存在不代表權限或模型已驗證；看該張 error 代碼與訊息 |
| 修改程式後仍讀舊研究路徑 | Node 沒有熱重載，從原 terminal 停止再啟動 |
| 另一眼不見或提示側別重複 | 初次須一左一右，側別由 UI 指定，不按檔案順序推定 |
| 恢復紀錄卻無法重新分析 | 結果有保存，原圖沒有；先重新選擇照片 |
| 下載內容缺眼睛或舌像 | 允許不完整檢查，只交付已提供的資料 |
| 沒有新追問 | 可能無示範觸發特徵，或已答／跳過；不代表健康正常 |

測試操作見 [TESTING](TESTING.md)，契約與原型差異見 [API](API.md)。
