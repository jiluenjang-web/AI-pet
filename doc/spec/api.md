# API 與串接

更新：2026-12-13。狀態：目前本機實作，尚非正式部署 API。預設網址 http://127.0.0.1:8766。

目前健康建議執行與重試規則以 [第三階段實作](health-advice.md) 為準；本頁下方分次決策中過去的未實作／待定時間註記不表示入口尚未提供。文字報告回傳規則見下方，服務認證仍未接入。

## 整合分支 general-intake-v1

網頁建立檢查時新增 `"intake_version":"general-intake-v1"`。省略沿用 v0.1。回傳 layout（依題序對應 general_questions.questions）、edits（各題最後修改時間）、missing（尚缺的必答題）。pet_id 可重用，session_id 由伺服器建立。物種只在建檔時確認。

- 新版的一般與補充問卷透過同一 answers 路徑分別送出，使用 [intake-edit](../../contracts/schemas/intake-edit.schema.json) 與[範例](../../contracts/examples/intake-edit.json)。從題目取得 question_instance_id。edited_at 為每次實際輸入的 Unix 毫秒，同題較新值勝出，相等時保留已存值，超前伺服器五分鐘以上會拒絕。清除用 cleared 配 null，伺服器保留時間，從答案中移除。時間與 cleared 都不進下游資料包。
- layout 的 hint 只供畫面顯示。
- 數字題（`vomiting_days` 0～7 天、`vomiting_24h` 0～99 次、`hours_since_meal` 0～168 小時前）的 value 是整數，範圍寫在題目的 constraints，單位寫在 unit。0 是明確回答，沒填不會當成 0。`vomiting_24h` 只在 `vomiting_days` 為 1 以上時保留，`hours_since_meal` 只在 `appetite` 為 `refuse` 時保留（layout 的 parent_value）。session 檢視的 retired_questions 只供顯示已停用題目的舊答案。
- 年齡字串格式為歲 y、月 m、冒號與 exact 或 estimated，例如 `3y5m:estimated`。不確定用 unknown 及 null。跳過選填題用 skipped。物種以外的 15 題必回應均接受 unknown。隱藏的補充細項不輸出。一般問卷由伺服器驗證，缺必答時建立健康建議請求回 422。同一份已完成快照重複送出回 409，網路重試請沿用原 request ID。
- GET /api/sessions/:id/history 由新到舊回傳陣列，每列包含 health_advice_request_id、created_at、status、report、package。report 可能為 null。POST /api/health-advice-requests/:id/status 在 completed 時可附最多 20,000 字純文字 [report](../../contracts/examples/health-advice-report.json)，與快照配對並保存。既有只回報狀態的服務仍可使用。使用本機展示模式時，摘要不經下游服務。
- 預設無登入權限管理。請限制在本機測試，不要對外公開。版本記錄由本機保存的 session_id 取得，沒有按 pet_id 枚舉所有使用者紀錄的端點。

## 入口一覽

| 方法／路徑 | 輸入 | 回覆 |
| --- | --- | --- |
| GET /api/config | 無 | live_available、eye/tongue labels、questionnaire_mode、health_advice_label、groq_available |
| POST /api/sessions | JSON：pet_id、species、選填 intake_version | 新 session 檢視，HTTP 201 |
| GET /api/sessions/:id | 路徑 session_id | 目前 session 檢視 |
| POST /api/sessions/:id/images | 下述 multipart | 更新後 session 檢視 |
| POST /api/sessions/:id/answers | intake-edit 或舊版 questionnaire-response | 更新後 session 檢視 |
| POST /api/sessions/:id/images/:image_id/analyze | 空 body 或 image-reanalysis-request | 單張重試，image-reanalysis-response |
| GET /api/sessions/:id/images/:image_id/analysis-status | 無 | image-analysis-status-response |
| GET /api/sessions/:id/images/:image_id | 路徑 ID | 未到期原圖 bytes；成功讀取續期 |
| GET /api/sessions/:id/package | 路徑 session_id | session-package，附下載檔名 |
| POST /api/health-advice-requests | health-advice-create-request | 201／200 health-advice-create-response |
| GET /api/health-advice-requests/:id | 無 | 固定快照 health-advice-request-data |
| GET /api/health-advice-requests/:id/status | 無 | health-advice-status-response |
| GET /api/health-advice-requests/:id/report-view | 無 | 報告頁 `/report.html?id=` 專用的唯讀資料。合併固定快照與 Python 已存的 `/report`，去掉除錯欄位。未完成回 409；Python 沒開時 analysis 為 null，text 帶原本的純文字報告 |
| POST /api/health-advice-requests/:id/status | health-advice-status-notification | health-advice-status-ack，限本機回報 |
| GET /api/health-advice-requests/:id/events | 無 | SSE status 與 delivery 事件 |
| GET /api/health-advice-requests/:id/delivery | 無 | health-advice-delivery-response |
| POST /api/health-advice-requests/:id/dispatch | 空 body | health-advice-delivery-response |
| POST /api/health-advice-requests/:id/cancel | 空 body | 202／200 health-advice-status-response |
| GET /api/research-index | 無 | title、content；既有來源 index 的 Markdown 文字 |

live_available 只代表金鑰與模型名稱都有設定，不代表已驗證權限、額度或模型可用性。未列出的檔案不提供任意路徑讀取。

## 建立檢查

pet_id 為非空字串，實作接受英數、底線、點、冒號與連字號，最多 128 字元；species 為 dog 或 cat。session_id 由伺服器建立。

## Session 檢視不是資料包本身

API 回覆包含 pet_id、session_id、session_version、species、created_at、questionnaire_mode，以及：

- health_advice_request_id：最近一次健康建議請求 ID，無則 null；僅 UI 恢復使用，不進 package。

- photos：目前採用照片、逐張結果與操作狀態，每筆符合 [session-photo-view](../../contracts/schemas/session-photo-view.schema.json)；僅 UI 使用。
- package：符合 [session-package](../../contracts/schemas/session-package.schema.json)。
- pending：符合 [question-set](../../contracts/schemas/question-set.schema.json)，只列待問題目。
- answered：目前可修改的題目與回答配對。

這個 UI 用 wrapper 尚未另建立 JSON Schema，不能說整份回覆就是 image-analysis-result 或 session-package。各子契約入口見 [契約索引](contracts.md)。

## 照片上傳：目前 multipart 綁定

| 欄位 | 內容 |
| --- | --- |
| metadata | JSON 字串，採 [photo-input-metadata](../../contracts/schemas/photo-input-metadata.schema.json) 的欄位 |
| image:<image_id> | 該張照片的二進位檔案；每個 ID 恰好一份 |
| mode | mock／live／groq，省略為 mock |
| scenario:<image_id> | 僅示範模式使用：success／retake／unknown／failure，省略為 success |

完整 metadata 範例見 [照片輸入](../../contracts/examples/photo-input-metadata.json)。檔案本體不是 JSON，也不是 Base64 塞進 metadata。

metadata 的 pet_id、session_id、species 必須與目前檢查相同，body_part 為 eye／tongue。初次眼睛上傳兩張且一左一右，舌像一張。已有兩眼結果後單側補件可只送一張；伺服器先與保留側組合，驗證完整 metadata，再產出完整兩眼結果。初次只送一側時回 400，訊息說明需要左右眼各一張。因此單張補件不是直接通過完整兩眼 Schema 的獨立文件。

已確認第一版格式／大小限制：JPEG（JPG）／PNG／WebP，每張最多 10 MB；保存與 AI 呼叫前應驗證實際類型及可否解碼。現行上傳在保存與 AI 呼叫前使用 sharp 完整解碼並依實際內容判定類型；短邊不足 200 px 提示重拍仍屬現有暫行做法。圖片 ID 在目前實作限英數、底線與連字號、最多 80 字元；以雜湊防止同 ID 靜默換內容。JSON Schema 的 ID 字串限制較寬，這項差異須留意。

## 回答

使用 [questionnaire-response](../../contracts/schemas/questionnaire-response.schema.json)。目前 answers 入口接受 followup／demo-0.1，以及 general／demo-general-0.1 的五題型 Demo。general 的物種答案仍由建立檢查產生，不允許在回答入口更改。

依伺服器保存的原題驗證 instance ID、版本、型別、選項及限制，不編譯客戶端提供的 constraints。拒絕不存在、失效的題目，以及客戶端提交 not_asked。示範答案結構見 [回答範例](../../contracts/examples/questionnaire-response.json)；該範例的 0.1 是契約示意版本，不能直接當成目前服務的 demo-0.1 題目實例提交。

## 錯誤

整份請求無法受理時，回 [request-error](../../contracts/schemas/request-error.schema.json)，含可追查的 request_id。常見 HTTP 狀態：400 格式或關聯錯誤、403 來源檢查失敗、404 無入口或 session、413 太大、415 不支援類型、503 真實分析未設定、500 未預期處理失敗。

某張模型處理失敗時，外層可正常回 200，該張為 processing_failed 並帶 error，另一張成功結果保留。需重拍屬正常結果。見 [單張失敗範例](../../contracts/examples/eye-partial-failure.json)。

## 後續交付

GET package 下載目前資料；正式送出則建立固定快照再通知 Python。設定及兩個服務的契約見 [交接實作](health-advice.md)。目前服務是本機原型，不提供帳號隔離或網際網路部署保證。

## 已實作：下游讀取固定快照

```http
GET /api/health-advice-requests/{health_advice_request_id}
```

此入口規劃由 Node 服務提供，Python 下游以收到的健康建議請求 ID 查詢；回覆採 [health-advice-request-data](../../contracts/schemas/health-advice-request-data.schema.json)，取得該次送出時的固定資料包。這個路徑已加入伺服器。已確認成功讀取回 200 OK 與固定資料包，查無請求回 404 Not Found 與錯誤，不另設資料準備中狀態。404 沿用 request-error，code 為 health_advice_request_not_found，message 為「找不到指定的健康建議請求。」；error.request_id 追查本次 HTTP 查詢，見 [錯誤範例](../../contracts/examples/health-advice-request-not-found.json)。其他故障與權限仍待確認；完整設計見 [交接設計](../history/design/health-advice-handoff.md)。

## 已實作：Python 接收通知

```http
POST /api/health-advice-requests
```

這個入口由獨立 Python 下游服務提供，不是現有 Node API。Node 傳送 [通知](../../contracts/schemas/health-advice-notification.schema.json)，Python 回 HTTP 202 Accepted，JSON 只回傳 health_advice_request_id，見 [收件確認](../../contracts/schemas/health-advice-notification-ack.schema.json)。同一請求 ID 去重，不重複建立任務。首次與重複通知都使用相同的 202 與 ID 回覆。Node 核對狀態碼、格式及 ID 相符才標記 delivered。Python 的主機／埠號、錯誤與認證仍待確認；尚未實作。

## 已實作：Python 取消分析

```http
POST /api/health-advice-requests/{health_advice_request_id}/cancel
```

Node 向 Python 的此入口要求取消指定健康建議任務；路徑參數沿用原請求 ID，重試中斷亦同，不建立新請求。回覆採 [取消結果](../../contracts/schemas/health-advice-cancellation-response.schema.json)：health_advice_request_id 加 status，值為 cancelling／cancelled／completed。Node 另核對 ID 相符；completed 的實際結果另行取得。HTTP 對應已確認為 cancelling → 202 Accepted、cancelled／completed → 200 OK；Node 另驗證 HTTP 與 JSON 狀態相符。取消請求 body 已確認留空，使用路徑 ID；其他失敗情況仍待確認。不能只因送出取消要求就視為已停止；流程見 [交接設計](../history/design/health-advice-handoff.md)。尚未實作。

## 已實作：Node 接收狀態通知

```http
POST /api/health-advice-requests/{health_advice_request_id}/status
```

Python 向 Node 的此入口主動回報任務已取消、已完成或分析失敗，以原請求 ID 指定任務，不建立新健康建議請求。通知 body 採 [狀態通知](../../contracts/schemas/health-advice-status-notification.schema.json)：health_advice_request_id 與 status（cancelled／completed／failed）。Node 核對 JSON 與路徑 ID 相同；通知不含結果內容。Node 驗證並保存狀態成功後回 HTTP 200 OK 與只含原請求 ID 的 [收件確認](../../contracts/schemas/health-advice-status-ack.schema.json)；Python 須核對狀態碼、格式及 ID。Python 每次等確認最多 10 秒，失敗後依序等 10 秒、30 秒重送，自動最多三次含第一次，沿用相同 ID 與狀態。Node 對已保存的相同狀態不重複觸發畫面切換，仍回 200 與原 ID；三次仍未確認時，Python 保留原結果／任務狀態與通知未確認紀錄，之後補送相同通知，不重新分析或建立新請求，也不將完成任務改為失敗；補送觸發方式與具體錯誤分類仍待確認。此路徑已接入；詳細流程見 [交接設計](../history/design/health-advice-handoff.md)。

狀態通知的 failed 表示 Python 分析本身失敗，Node 結束 loading 並顯示失敗提示，保留原照片結果與問卷；與通知未確認分開。failed 必須帶 error（code、message），其他狀態不帶 error。已確認範例為 analysis_failed 與「健康建議分析失敗，請稍後再試。」；message 可顯示給使用者，不含原始錯誤堆疊。完整錯誤代碼表另待確認。分析本身失敗後採手動「重新分析」，不自動重跑；這不改變通知傳送失敗的自動重送，手動重新分析建立新 health_advice_request_id，保留舊請求失敗紀錄；同次重跑操作的重複點擊仍去重。重跑沿用失敗請求的原固定快照；若要使用更新資料，返回資料頁修改後再正式送出。重新分析走一般建立新請求流程，不另設 /retry 入口；建立來源採 source，詳見下節；其他參數與去重方式仍待定。

## 已實作：Node 建立健康建議請求

```http
POST /api/health-advice-requests
```

UI 先產生 health_advice_request_id，兼任請求識別與送出去重；不再使用 submission_id。Node 驗證後以同一 ID 保存請求與快照，再通知 Python。Python 同名 POST 只是不同服務上的通知接收入口。

[建立 JSON](../../contracts/schemas/health-advice-create-request.schema.json) 帶外層請求 ID 與 source：use_previous_snapshot=false 時帶 session_id、session_version，Node 核對目前版本並保存快照；true 時只帶來源失敗請求的 health_advice_request_id，使用其固定快照。新舊請求 ID 須不同。舊 source.type 不再接受。完整範例見 [一般送出](../../contracts/examples/health-advice-create-session.json) 與 [原快照重跑](../../contracts/examples/health-advice-create-snapshot.json)。

session_version 為 Node 維護、UI 自動帶回的資料版本，不由使用者填寫，也不按每次送出遞增。照片結果或問卷內容實際改變且保存成功時，session_version 才加一；讀取、重新整理、重複保存相同內容及重試健康建議分析不增加版本。保存失敗不增加版本，內容與版本須一起成功保存。新請求版本過期回 409 Conflict，不建立請求；UI 更新資料並重檢缺漏，讓使用者看過後重新按送出，不自動改送新版。已保存原請求的相同建立內容重試仍回原請求。初始值已確認為 1；內容比對範圍仍待確認；版本衝突 JSON 見本文件四種拒絕回覆表。

[建立成功回覆](../../contracts/schemas/health-advice-create-response.schema.json) 只回原 health_advice_request_id，首次保存回 201 Created，同次重試取回原請求回 200 OK。Node 不必等 Python 收件；UI 核對 ID，這不代表分析完成。相同 ID／相同建立內容回原請求，即使 session 後續修改也不重建快照；相同 ID／不同內容回 409 Conflict，不建立或覆寫。

健康建議入口、去重與固定快照已於第三階段接入；session_version 保存已於第一階段加入。已定衝突錯誤內容與待實作的儲存／原子核對細節見 [交接設計](../history/design/health-advice-handoff.md)。

Node 建立請求另須保證同一 session_id 同時一筆進行中分析（包含原快照重跑）；等待、分析或中斷時不建立另一筆不同 ID 請求，完成、分析失敗或確認取消後才開放。相同 ID／相同建立內容的重試仍回原請求。拒絕建立的 HTTP／錯誤見本文件四種拒絕回覆表，並行約束仍待設計，尚未實作。

## 已實作：UI 讀取狀態

```http
GET /api/health-advice-requests/{health_advice_request_id}/status
```

由 UI 向 Node 讀取原請求已保存狀態，用於恢復畫面；不建立任務、不重新分析，不是 Node 定時查 Python。同路徑 POST 則是 Python 向 Node 回報狀態。GET 回覆採 [任務狀態](../../contracts/schemas/health-advice-status-response.schema.json)：health_advice_request_id 與 status（processing／cancelling／cancelled／completed／failed）。processing 包含通知等待與下游分析，不保證 Python 已開始，並與 request_status 分開。UI 另核對 ID。status=failed 時必須帶已保存的 error.code／message（沿用 Python 回報），其他狀態不帶 error，以便重新整理後恢復原失敗原因；不帶原始錯誤堆疊。找到請求且成功讀取回 200 OK，即使任務 failed；查無請求回 404 Not Found，沿用 [既有錯誤](../../contracts/examples/health-advice-request-not-found.json)（health_advice_request_not_found）。其他讀取故障仍待設計，尚未實作。

## 已實作：UI 訂閱 SSE 狀態

```http
GET /api/health-advice-requests/{health_advice_request_id}/events
```

Node 提供單筆請求的 SSE 訂閱，UI 接收狀態更新，不建立或重新執行分析。事件內 JSON 資料沿用 [任務狀態](../../contracts/schemas/health-advice-status-response.schema.json)；串流為 text/event-stream，不是單份 JSON 回覆。初次或重連成功後，Node 立即傳目前已保存狀態，再傳後續變化；即使先前已完成也會傳首則狀態。UI 收到 completed／failed／cancelled 並更新畫面後主動關閉 SSE、不再重連；processing／cancelling 繼續保持連線。單純斷線不代表終態。初次與後續事件名稱統一為 status，data 放既定 JSON，空白行結束事件，見 [SSE 範例](../../contracts/examples/health-advice-status-event.sse)。錯誤及訂閱一致性仍待確認，尚未實作。

Node 建立新健康建議請求前，須驗證所用資料至少有一張照片結果 status=ok；未達仍可保存 session，但不建立分析請求或通知 Python，具體拒絕回覆見本文件四種拒絕回覆表。這是建立流程的門檻，不改變 session-package 允許保存／下載不完整資料的契約。尚未實作。

## 已實作：UI 讀取原圖

```http
GET /api/sessions/{session_id}/images/{image_id}
```

Node 查 images 並核對照片所屬檢查及 expires_at，未到期才提供圖片。file_path 不回 UI，成功內容為圖片 bytes，不是 JSON。找不到照片紀錄回 404 Not Found；原圖已到期回 410 Gone，具體錯誤內容見本文件原圖讀取錯誤表。成功讀取後重新起算 30 天，只更新 images.expires_at，不變動 session_version 或請求快照。

原圖保存失敗則不執行該張 AI 辨識，不留下看似已保存成功的照片紀錄，UI 顯示上傳失敗可重試；其他保存成功照片保留。讀取失敗與意外檔案遺失的回覆見本文件原圖讀取錯誤表；原圖保存錯誤見本文件照片上傳錯誤表，保存一致性另待設計。此入口與原圖保存已實作，見 [保存實作](storage.md)。

images 識別已定為 session_id + image_id，同組 ID／相同檔案作重試沿用，不重設 uploaded_at；不同檔案拒絕覆寫，重拍用新 ID。原圖紀錄存在但檔案意外遺失時，UI 顯示「原圖無法取得，請重新上傳」，保留辨識結果與快照、不自動重新分析。原圖保存／解碼驗證、唯一約束及相關 HTTP／錯誤內容仍待實作設計。

已確認目標流程：本機選圖先預覽，按眼睛／舌像開始辨識才上傳保存。原圖已保存但 AI 失敗時，可讀取已保存未到期原圖重試照片辨識，不重選檔；原圖過期需重傳。重新整理恢復目前採用照片／側別／結果，舊留存圖不混入目前清單。第二階段已接入保存原圖重試及恢復，細節見 [照片辨識與恢復](photo-analysis.md)。

## 已實作：UI 經 Node 取消

```http
POST /api/health-advice-requests/{health_advice_request_id}/cancel
```

此 Node 入口接收 UI 空 body 的取消要求；先停止該筆開始 request 的後續重送，再向 Python 同名路徑轉送空 body 取消。重複取消沿用原 ID，不建立任務。Python 須記住先到的取消，不能因之後晚到的開始 request 又啟動分析。Node 回 UI 沿用 [任務狀態](../../contracts/schemas/health-advice-status-response.schema.json)：cancelling 回 202；cancelled／completed／failed 回 200，failed 附原已保存的 error。Node 已保存終態時直接回原終態，不再轉送取消；查無請求回既有 404 health_advice_request_not_found。此取消回覆不使用 processing，Python 既定三態取消回覆不變。Python 須持久保存已取消 ID，重啟後仍阻止晚到開始；收到此類開始 request 仍回既定 202／原 ID 收件確認，不執行分析，並主動回報 cancelled。取消轉送失敗及紀錄保留期限仍待確認。尚未實作。

## 建立健康建議請求的四種拒絕回覆（已實作）

UI → Node 的 POST /api/health-advice-requests 使用既有 request-error Schema。各錯誤範例中的 request_id 是本次 HTTP 操作追查 ID，不是 health_advice_request_id。

| HTTP | error.code | error.message | UI 行為 |
| --- | --- | --- | --- |
| 409 | session_version_conflict | 資料已更新，請確認最新內容後重新送出。 | 更新資料並重檢缺漏，使用者檢視後再送，不自動送新版。 |
| 409 | health_advice_request_in_progress | 本次檢查已有分析進行中。 | 不建立第二筆請求。 |
| 422 | usable_image_required | 請先完成至少一張可判讀的照片辨識。 | 保留進度，完成至少一張 ok 照片結果後才能送出。 |
| 409 | health_advice_request_id_conflict | 送出內容與原請求不一致，請確認後再試。 | 保留原請求，不覆寫、不自動換 ID 重送。 |

這四種拒絕均不建立新請求、不通知 Python。相同請求 ID／相同建立內容仍回原請求，不因後來版本更新或目前已有進行中任務而拒絕原請求重試。多個拒絕條件同時成立時，依下方已確認的建立檢查順序處理。

## 建立請求的資料來源錯誤（已實作）

UI → Node 的 POST /api/health-advice-requests 沿用 request-error，不新增 Schema；error.request_id 為 HTTP 操作追查 ID。

| 情況 | HTTP | error.code | error.message | UI 行為 |
| --- | --- | --- | --- | --- |
| JSON 缺欄位或型別錯誤 | 400 | invalid_request | 送出資料格式有誤，請重新整理後再試。 | 保留填答，顯示錯誤。 |
| 一般送出找不到 session | 404 | session_not_found | 找不到本次檢查資料。 | 停止送出。 |
| 使用舊快照重試但找不到來源請求 | 404 | health_advice_request_not_found | 找不到指定的健康建議請求。 | 停止重試，沿用既有錯誤範例。 |
| 使用舊快照重試但來源不是 failed | 409 | source_request_not_failed | 此請求不是分析失敗狀態，無法使用失敗重試。 | 使用者可返回資料頁一般送出，不自動更換來源。 |

這四種錯誤均不建立新請求、不通知 Python。use_previous_snapshot=true 只允許來源為 failed 的健康建議請求；已完成、已取消或要採用修改後資料時，由資料頁一般送出。多個錯誤同時成立依下方已確認的建立檢查順序處理；相同 ID／相同建立內容取回已保存原請求的規則不變。

## 建立請求的檢查順序（已實作）

UI → Node 的 POST /api/health-advice-requests 依下列順序處理，發現錯誤即停止，不繼續建立或通知 Python：

1. 檢查 JSON 格式與建立請求 Schema；缺欄位或型別錯誤回 400 invalid_request。
2. 查 health_advice_request_id 是否已保存。相同建立內容回原請求（200），不同內容回 409 health_advice_request_id_conflict。相同內容的原請求重試在此結束，不重新套用來源現況、版本、進行中限制或照片門檻。
3. 僅新請求檢查來源：一般送出先確認 session 存在（否則 404 session_not_found），再核對 session_version（不同回 409 session_version_conflict）；舊快照重試先確認來源請求存在（否則 404 health_advice_request_not_found），再確認其 status=failed（否則 409 source_request_not_failed）。
4. 檢查來源所屬 session 是否已有進行中分析（有則 409 health_advice_request_in_progress），再檢查來源資料至少一張照片結果 status=ok（否則 422 usable_image_required）。全部通過才保存新請求及固定快照，保存成功後才通知 Python。

例如原請求已建立，之後 session 改版，重送相同 ID／相同建立內容仍於第 2 步回原請求，不會因新版本而被擋住。實作仍須確保並行時核對與保存的一致性；此順序不代表可以只靠互不相連的查詢阻止並行建立。建立內容的精確比對及 SQL 約束仍待設計，不在本輪擅自定案。

## 原圖讀取錯誤（第一階段已實作）

UI → Node 的 GET /api/sessions/{session_id}/images/{image_id} 成功回圖片 bytes；失敗回 application/json，沿用 request-error Schema。error.request_id 追查本次 HTTP 操作，不是 image_id 或健康建議請求 ID。

| 情況 | HTTP | error.code | error.message |
| --- | --- | --- | --- |
| 找不到該 session 下的照片紀錄 | 404 | image_not_found | 找不到指定的照片。 |
| 原圖已到期，包含尚未清理實體檔案 | 410 | image_expired | 原圖已到期，請重新上傳。 |
| 紀錄存在且未到期，但原圖檔案遺失 | 404 | image_file_missing | 原圖無法取得，請重新上傳。 |
| 其他檔案讀取故障，例如權限問題 | 500 | image_read_failed | 原圖暫時無法讀取，請稍後再試。 |

四種失敗均不延長 expires_at、不刪除辨識結果或固定快照、不自動重新分析。image_read_failed 讓使用者稍後重試讀取，不立即要求重傳。已到期依既定規則拒絕讀取，不因實體檔案尚在而提供原圖。到期／刪檔紀錄政策不變，本輪不另決定意外遺失檔案的資料庫修復方式。

## 照片上傳錯誤（第一階段已實作）

UI → Node 的照片上傳流程沿用 request-error JSON；error.request_id 追查本次 HTTP 操作。正式保存／重試 API 仍待設計，本段只確認上傳失敗的語意與回覆。

| 情況 | HTTP | error.code | error.message |
| --- | --- | --- | --- |
| 單張超過 10 MB | 413 | image_too_large | 照片超過 10 MB，請縮小後重新上傳。 |
| 實際檔案不是 JPEG、PNG、WebP | 415 | unsupported_image_type | 請上傳 JPEG、PNG 或 WebP 照片。 |
| 類型支援，但照片損壞或無法解碼 | 422 | invalid_image_data | 照片無法讀取，請重新選擇檔案。 |
| 驗證通過，但伺服器保存失敗 | 500 | image_save_failed | 照片保存失敗，請稍後再試。 |

四種情況均不呼叫該張照片的 AI 辨識，不留下看似保存成功的照片紀錄，其他已成功照片保留。模糊、太暗仍進入照片品質判讀並由辨識結果提供重拍提示，不作為上述檔案格式錯誤。第一階段已實作原圖保存與完整解碼，檔案／SQLite 登記失敗的補償與限制見 [保存實作](storage.md)。

## 已實作：已保存照片重試辨識

AI 失敗保留原圖與其他成功結果，該張依既有 image-analysis-result 記 processing_failed、observations=null 及 error。使用者手動重試，不自動重複呼叫 AI；沿用原 image_id 讀取未到期原圖。重試時保留原結果，成功保存新結果後才更新，內容改變且保存成功才增加 session_version，不改健康建議固定快照。同一張照片同時只執行一次，UI 與後端均防重複；重試入口、回覆與並行拒絕細節仍待設計。尚未實作。

## 已保存照片重試 API（第二階段已實作）

POST /api/sessions/{session_id}/images/{image_id}/analyze，由 UI 呼叫 Node，一次處理指定照片，眼睛與舌頭共用。body 留空；Node 從保存資料取得原圖、部位及左右眼標記，不要求重新上傳或填選。此入口仍須遵守原圖期限、同圖單次執行及原結果保留規則。

辨識結束且結果成功保存後回 HTTP 200，JSON 為 session_version 與 result；result 保留照片結果的識別欄位與部位，images 恰好一張，引用 image-analysis-result 中的 eyeImage／tongueImage 單張定義；不直接引用要求左右眼各一筆的完整眼睛區塊。外層契約為 image-reanalysis-response.schema.json，眼睛／舌頭範例位於 contracts/examples/image-reanalysis-response-eye.json 與 image-reanalysis-response-tongue.json。UI 須核對回覆的 session_id／image_id 與目標相符。session_version 反映保存後版本，不改成每次 HTTP 呼叫都加一。

AI 失敗但該張 processing_failed 結果已保存時亦回 200，由單張 status／error 表達 AI 失敗；HTTP 200 不代表辨識成功。同圖正在辨識時回 409 image_analysis_in_progress，message 為「這張照片正在辨識，請稍候。」，沿用 request-error，不再次呼叫 AI。保存失敗及瀏覽器斷線行為見本文件「照片辨識保存失敗與斷線恢復」；執行中狀態契約及 Node 重啟恢復仍待確認。這個操作不建立 health_advice_request_id，也不啟動下游健康建議分析。

## 照片辨識保存失敗與斷線恢復（第二階段已實作）

1. AI 已完成但新結果保存失敗，回 HTTP 500，沿用 request-error，code=image_result_save_failed，message=「辨識結果保存失敗，請稍後再試。」；保留原結果，session_version 不增加。不把新結果冒充已保存成功，也不以原圖保存失敗的 image_save_failed 混用。
2. 瀏覽器斷線不代表辨識已停止；Node 繼續完成本次辨識並保存。UI 顯示「連線中斷，尚未確認辨識結果」，不自動再次呼叫 AI。此規則不宣稱 Node 程序重啟後原運算可繼續，重啟恢復另待設計。
3. 恢復連線後先重新讀取 session；新結果已保存則顯示，仍在辨識則等待，不因重連就重新分析。如何取得仍在執行的狀態與結果保存失敗後的恢復資訊，尚待定義契約；不能僅由舊結果推斷新辨識成功。
4. 辨識期間暫停替換該張照片或修改該張左右眼標記，避免晚到結果覆蓋新照片；問卷及其他照片仍可操作。後端亦須遵守同張執行限制；同時變更其他資料時，保存須保留最新問卷與其他照片，不能將整個舊 session 寫回造成資料遺失，具體並行保存方式另待設計。

這些是已確認行為，尚未實作；沿用既定照片結果改變且保存成功才增加版本，以及健康建議固定快照不被改動的規則。

## 單張照片辨識狀態查詢（第二階段已實作）

GET /api/sessions/{session_id}/images/{image_id}/analysis-status，由 UI 呼叫 Node，不觸發 AI。成功 JSON 為 session_id、image_id、is_analyzing、last_error，格式見 image-analysis-status-response Schema；UI 核對回覆照片與檢查 ID。

is_analyzing 為 boolean，涵蓋 AI 辨識與結果保存期間。last_error 為 null 或 {code,message}，保存最近一次操作的保存等錯誤，開始新一次辨識時清空；執行中 last_error=null。AI 本身失敗仍存照片結果的 error，不混入此操作錯誤。false 僅表示目前沒有執行，不表示辨識成功。

瀏覽器斷線恢復後若仍執行，每 2 秒僅查詢目前等待的照片；收到 false 即停止輪詢並重新讀取 session 顯示已保存結果。last_error 非 null 則顯示該操作失敗原因並保留原結果。不因查詢或連線恢復重新呼叫 AI。此為 UI → Node 的照片狀態查詢，不改健康建議流程 Python 主動通知 Node、Node SSE 通知 UI 的既定設計。

狀態保存於 sessions.data_json，Node 重啟恢復見下方專節；查詢錯誤與首次讀取／並行更新的一致性仍待決定，不新增資料表。查詢失敗不能當成 is_analyzing=false。

## 照片辨識操作狀態保存與重啟（第二階段已實作）

每張照片的 is_analyzing 與 last_error 保存在 sessions.data_json 的內部操作資料，不新增資料表，不加入照片觀察結果或下游 session-package／固定快照。內部範例使用 image_analysis_operations 陣列，以 image_id 配對；此為儲存示例，不增加對外結果欄位。

開始呼叫 AI 前先成功保存該張 is_analyzing=true 並清空 last_error；保存失敗不呼叫 AI，回錯誤。此階段的具體 HTTP 錯誤代碼尚待確認，不擅自套用只表示「新結果保存失敗」的錯誤。

Node 啟動時將上次遺留的執行中照片操作轉為 is_analyzing=false，last_error={code:"image_analysis_interrupted",message:"照片辨識因服務重啟而中斷，請重試。"}。保留原辨識結果，不自動重跑 AI，使用者手動重試。必須依可讀取的持久狀態恢復，不把單純瀏覽器斷線當作服務重啟；重啟恢復本身保存失敗時的處理另待設計。

開始、執行中、操作保存錯誤與重啟中斷等操作狀態變更不增加 session_version；照片結果或問卷內容實際變更且保存成功才增加版本。這補充先前單張狀態查詢的保存位置與重啟行為，取代相關待定描述；照片狀態查詢錯誤及並行保存細節仍待定。

## 照片 AI 呼叫逾時（第二階段已實作）

每張照片的 AI 呼叫最多等待 60 秒，從 Node 發出模型請求起算，不含照片上傳時間；與健康建議交接的 HTTP 通知逾時分開。逾時結束本次等待，嘗試中止模型連線，不自動重送，由使用者手動重試；中止本機連線不保證遠端模型已停止運算。

逾時結果記為 processing_failed，observations=null，照片結果 error={code:"vision_timeout",message:"照片辨識逾時，請重試。"}。結果保存成功後 is_analyzing=false，操作層 last_error=null；若保存失敗，沿用 image_result_save_failed，保留原結果。版本仍依結果實際變更且成功保存才遞增。

逾時後晚到的結果不採用，不得覆蓋使用者後續重試結果。每輪操作的辨識／丟棄晚到回覆與保存一致性由實作保證，不因此新增對外請求 ID。現有 Gemini 程式仍有自動重送路徑，與本次確認的手動重試規格有差異，待實作時調整；本輪未改程式。

## 2026-12-12 第二階段現況

單張保存原圖重試、操作狀態查詢、60 秒模型逾時且不自動重送、照片期間並行填答及重新整理／重啟恢復已實作。新增 UI 專用 photos 投影，固定下游資料包格式不變。實際介面、保存邊界與初次雙眼進度以 [照片辨識與恢復](photo-analysis.md) 為準；本文件先前關於照片 API 待實作的段落已由此現況取代。健康建議建立、Python 通知／取消／回報及 SSE 仍待第三階段。

## 逐張取消照片辨識（已實作）

POST /api/sessions/{session_id}/images/{image_id}/cancel，空 body，回 200 [image-analysis-status-response](../../contracts/schemas/image-analysis-status-response.schema.json)。取消標記沿用操作 last_error：image_analysis_cancelled；不產生照片失敗結果，也不增加版本。完成前取消保存成功才中止等待，已完成則回原狀態。保存失敗回 500 image_analysis_cancel_save_failed；完整競態與前一 analyze HTTP 回覆見 [照片辨識](photo-analysis.md)。

## Groq 與手動切換照片供應商

上傳 mode 新增 groq，既有 live 仍代表 Gemini，mock 仍代表示範。GET /api/config 新增 groq_available；原 live_available 保留 Gemini 語意，不回傳金鑰。Groq 未設定回 503 vision_not_configured，不保存新照片或改動原分析方式。

POST /api/sessions/{session_id}/images/{image_id}/analyze 保留空 body 沿用原供應商；另接受 application/json 的 [image-reanalysis-request](../../contracts/schemas/image-reanalysis-request.schema.json)，例如 {"mode":"groq"}，指定用保存原圖切換供應商。僅允許 mode，一張重試，不自動切換另一眼。成功保存結果後的回覆仍為 image-reanalysis-response；失敗回覆既有 processing_failed，meta 記實際來源及模型。與原本照片逾時／取消／版本規則相同。

## 人工測試結果（本機測試工具）

- POST /api/sessions/{session_id}/images/{image_id}/test-result：採 [image-test-result-request](../../contracts/schemas/image-test-result-request.schema.json)。伺服器擁有圖片 ID、側別與人工來源，不接受偽造 meta。儲存成功回 200 session 檢視，同時重算追問。
- POST /api/sessions/{session_id}/images/{image_id}/test-result/restore：採 [image-test-result-restore](../../contracts/schemas/image-test-result-restore.schema.json)，帶 session_version，回 200 session 檢視。

兩個入口要求已有照片結果，版本衝突、無可還原記錄或該部位辨識中回 409；格式或位置錯誤回 400。保存失敗不改原結果或版本。UI photos 新增選用 is_test_edited=true，結果來源為 manual_test；照片 observations 格式不變。詳見 [照片辨識](photo-analysis.md)。

UI session 檢視新增 general_questions，採 question-set，列出五道一般問卷 Demo 題；原題答案從 package.questionnaire_responses 的 general 區塊取得。general 與 followup 以 questionnaire_id、questionnaire_version 及各自伺服器原題驗證，不允許混用、偽造題目或修改已確認 species。兩類回答共用既有 POST answers 路徑。
