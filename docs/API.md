# API 與串接

更新：2026-12-10。狀態：目前本機實作，尚非正式部署 API。預設網址 http://127.0.0.1:8766。

## 入口一覽

| 方法／路徑 | 輸入 | 回覆 |
| --- | --- | --- |
| GET /api/config | 無 | live_available、eye/tongue labels、questionnaire_mode |
| POST /api/sessions | JSON：pet_id、species | 新 session 檢視，HTTP 201 |
| GET /api/sessions/:id | 路徑 session_id | 目前 session 檢視 |
| POST /api/sessions/:id/images | 下述 multipart | 更新後 session 檢視 |
| POST /api/sessions/:id/answers | questionnaire-response | 更新後 session 檢視 |
| GET /api/sessions/:id/package | 路徑 session_id | session-package，附下載檔名 |
| GET /api/research-index | 無 | title、content；既有來源 index 的 Markdown 文字 |

live_available 只代表金鑰與模型名稱都有設定，不代表已驗證權限、額度或模型可用性。未列出的檔案不提供任意路徑讀取。

## 建立檢查

pet_id 為非空字串，實作接受英數、底線、點、冒號與連字號，最多 128 字元；species 為 dog 或 cat。session_id 由伺服器建立。

## Session 檢視不是資料包本身

API 回覆包含 pet_id、session_id、species、created_at、questionnaire_mode，以及：

- package：符合 [session-package](../contracts/schemas/session-package.schema.json)。
- pending：符合 [question-set](../contracts/schemas/question-set.schema.json)，只列待問題目。
- answered：目前可修改的題目與回答配對。

這個 UI 用 wrapper 尚未另建立 JSON Schema，不能說整份回覆就是 image-analysis-result 或 session-package。各子契約入口見 [契約索引](../contracts/README.md)。

## 照片上傳：目前 multipart 綁定

| 欄位 | 內容 |
| --- | --- |
| metadata | JSON 字串，採 [photo-input-metadata](../contracts/schemas/photo-input-metadata.schema.json) 的欄位 |
| image:<image_id> | 該張照片的二進位檔案；每個 ID 恰好一份 |
| mode | mock／live，省略為 mock |
| scenario:<image_id> | 僅示範模式使用：success／retake／unknown／failure，省略為 success |

完整 metadata 範例見 [照片輸入](../contracts/examples/photo-input-metadata.json)。檔案本體不是 JSON，也不是 Base64 塞進 metadata。

metadata 的 pet_id、session_id、species 必須與目前檢查相同，body_part 為 eye／tongue。初次眼睛上傳兩張且一左一右，舌像一張。已有兩眼結果後單側補件可只送一張；伺服器先與保留側組合，驗證完整 metadata，再產出完整兩眼結果。因此單張補件不是直接通過完整兩眼 Schema 的獨立文件。

目前暫行限制：JPG／PNG／WebP，每張最多 10 MB；短邊不足 200 px 提示重拍。檔頭檢查不是完整解碼驗證。圖片 ID 在目前實作限英數、底線與連字號、最多 80 字元；以雜湊防止同 ID 靜默換內容。JSON Schema 的 ID 字串限制較寬，這項差異須留意。

## 回答

使用 [questionnaire-response](../contracts/schemas/questionnaire-response.schema.json)。目前寫入入口只接受 followup 與伺服器的 demo-0.1 版本；general 的物種答案由建立檢查時產生，沒有任意編輯 general 的 API。

依伺服器保存的原題驗證 instance ID、版本、型別、選項及限制，不編譯客戶端提供的 constraints。拒絕不存在、失效的題目，以及客戶端提交 not_asked。示範答案結構見 [回答範例](../contracts/examples/questionnaire-response.json)；該範例的 0.1 是契約示意版本，不能直接當成目前服務的 demo-0.1 題目實例提交。

## 錯誤

整份請求無法受理時，回 [request-error](../contracts/schemas/request-error.schema.json)，含可追查的 request_id。常見 HTTP 狀態：400 格式或關聯錯誤、403 來源檢查失敗、404 無入口或 session、413 太大、415 不支援類型、503 真實分析未設定、500 未預期處理失敗。

某張模型處理失敗時，外層可正常回 200，該張為 processing_failed 並帶 error，另一張成功結果保留。需重拍屬正常結果。見 [單張失敗範例](../contracts/examples/eye-partial-failure.json)。

## 後續交付

GET package 目前只下載本次資料；沒有下游網址、認證或接收成功回覆。後送方式待協調，見 [ROADMAP](ROADMAP.md)。目前服務是本機原型，不提供帳號隔離或網際網路部署保證。
