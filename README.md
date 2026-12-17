# AI for Pets：視覺辨識與問卷

本機流程原型：**確認物種 → 上傳左右眼／舌像 → 記錄外觀 → 回答示範追問 → 保存本次資料 → 送出健康建議請求**。

正式一般問卷與追問題庫由同仁設計；目前確認狗／貓後，可試填五題型的一般問卷 Demo。健康建議交接已可連接獨立 Python 服務；實際多模態整合、辨證、風險與照護報告尚未接入。

## 快速開始

需要 Node.js 22.13 以上，在 repository 根目錄執行。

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

開啟 [本機 App](http://127.0.0.1:8766/)。預設示範模式不需金鑰，產生固定測試觀察，**不判讀照片真實內容**。Gemini／Groq 真實分析需先設定各自金鑰與模型名稱，見 [開發與設定](docs/DEVELOPMENT.md)。

## 最小操作

1. 確認物種，建立本次檢查。
2. 選左右眼各一張並指定側別，或先選一張舌照。
3. 執行分析；有問題的照片可單張更新，另一張結果保留。
4. 回答明確標示的流程示範題，或選不確定／跳過。
5. 下載 JSON。重新開頁可恢復本機紀錄；原圖已保存於本機；失敗照片可直接用保存原圖重試，不必重新選圖。

## 文件入口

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

視覺辨識支援手動選擇 Gemini 或 Groq。Groq 設定為 GROQ_API_KEY 與 GROQ_VISION_MODEL，未設定時選項停用；失敗照片可切換供應商後用保存原圖重試。詳見 [設定](docs/DEVELOPMENT.md)。

一般問卷 Demo 支援個別儲存、修改、不確定／跳過與重新開頁恢復；可未填完直接前往照片辨識。示範題不參與健康推論，詳見 [問卷介面](docs/QUESTIONNAIRE-INTERFACE.md)。
