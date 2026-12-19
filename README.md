# AI for Pets · 犬貓眼睛照片與拍照問卷

使用 Node.js 24 或更新版本，內建 SQLite，無需額外安裝套件。PowerShell 和 Git Bash 均可執行 `npm start`，開啟 http://127.0.0.1:8770/ 。測試執行 `npm test`。

問卷可獨立使用。要檢查照片清晰度，請複製 .env.example 為 .env，填入 Gemini API 金鑰與可用模型後重啟。按下檢查才會將照片傳至 Google，問卷不隨照片送出。只檢查犬貓眼睛是否拍清楚，不產生健康推論。

## 問卷與資料

分頁暫存草稿，按「儲存至本機」才寫入 data/intakes.sqlite 的 intakes 表。填寫物種與年齡即可儲存，年齡可選不確定。可從清單載入舊問卷再儲存，修改會更新原紀錄。另一隻寵物請用「換一隻寵物」。下載 JSON 為獨立操作。

資料包含問卷 ID、版本、時間、回答與選取的照片檔名，不含原圖。資料庫未加密，供個人本機使用，共用此電腦的人可能讀取紀錄。請勿公開部署或上傳資料庫。備份時先關閉服務再複製資料庫。

GET /api/intakes 列出本機紀錄，GET /api/intakes/{id} 取得個別紀錄。POST /api/intakes 使用 general-intake-1 問卷格式，新建帶 revision 0，修改帶讀取到的 revision。衝突回 409，請先下載草稿，再重新載入比對。題目與選項代碼見 questions.mjs。
