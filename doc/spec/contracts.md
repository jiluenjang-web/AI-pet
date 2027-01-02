# 資料契約

> 整合分支的新版規則見 [驗收與交接](../history/records/intake-review-2026-12-25.md) 及 [新版 API](api.md)。舊版示範與下游只回報狀態的說明仍適用於舊客戶端。

更新：2026-12-11。狀態：使用者確認的格式與目前 JSON Schema 草案。Schema 尚有跨物件及題目語意需程式另外驗證；正式版本策略待定。

## 交接索引

| 資料 | 交接方 | Schema | 完整範例 |
| --- | --- | --- | --- |
| 照片 metadata | UI → 影像入口 | [photo-input-metadata](../../contracts/schemas/photo-input-metadata.schema.json) | [輸入](../../contracts/examples/photo-input-metadata.json) |
| 逐張影像結果 | 影像 → UI／選題／彙整 | [image-analysis-result](../../contracts/schemas/image-analysis-result.schema.json) | [眼睛](../../contracts/examples/eye-result.json)、[舌像](../../contracts/examples/tongue-result.json)、[局部失敗](../../contracts/examples/eye-partial-failure.json) |
| 選題輸入 | 目前結果與已答 → 選題 | [followup-selection-request](../../contracts/schemas/followup-selection-request.schema.json) | [選題請求](../../contracts/examples/followup-selection-request.json) |
| 題目清單 | 問卷／追問 → UI | [question-set](../../contracts/schemas/question-set.schema.json) | [五種題型](../../contracts/examples/question-set.json)、[空待問](../../contracts/examples/no-followup.json) |
| 回答清單 | UI／流程 → 回答處理 | [questionnaire-response](../../contracts/schemas/questionnaire-response.schema.json) | [回答](../../contracts/examples/questionnaire-response.json) |
| 本次資料包 | 彙整 → 下載／未來下游 | [session-package](../../contracts/schemas/session-package.schema.json) | [資料包](../../contracts/examples/session-package.json) |
| 建立健康建議請求來源（已接入） | UI → Node | [health-advice-create-request](../../contracts/schemas/health-advice-create-request.schema.json) | [目前檢查](../../contracts/examples/health-advice-create-session.json)、[原快照重跑](../../contracts/examples/health-advice-create-snapshot.json) |
| 建立請求成功回覆（已接入） | Node → UI | [health-advice-create-response](../../contracts/schemas/health-advice-create-response.schema.json) | [建立成功](../../contracts/examples/health-advice-create-response.json) |
| 健康建議通知（已接入） | 入口 → 下游 | [health-advice-notification](../../contracts/schemas/health-advice-notification.schema.json) | [通知](../../contracts/examples/health-advice-notification.json) |
| 健康建議通知收件確認（已接入） | 下游 → 入口 | [health-advice-notification-ack](../../contracts/schemas/health-advice-notification-ack.schema.json) | [收件確認](../../contracts/examples/health-advice-notification-ack.json) |
| 健康建議請求資料（已接入） | 入口讀取 API → 下游 | [health-advice-request-data](../../contracts/schemas/health-advice-request-data.schema.json) | [固定資料包回覆](../../contracts/examples/health-advice-request-data.json) |
| 取消結果（已接入） | Python → Node | [health-advice-cancellation-response](../../contracts/schemas/health-advice-cancellation-response.schema.json) | [中斷中](../../contracts/examples/health-advice-cancellation-cancelling.json)、[已取消](../../contracts/examples/health-advice-cancellation-cancelled.json)、[已完成](../../contracts/examples/health-advice-cancellation-completed.json) |
| 主動狀態通知（已接入） | Python → Node | [health-advice-status-notification](../../contracts/schemas/health-advice-status-notification.schema.json) | [已取消](../../contracts/examples/health-advice-status-cancelled.json)、[已完成](../../contracts/examples/health-advice-status-completed.json)、[分析失敗](../../contracts/examples/health-advice-status-failed.json) |
| 狀態通知收件確認（已接入） | Node → Python | [health-advice-status-ack](../../contracts/schemas/health-advice-status-ack.schema.json) | [確認](../../contracts/examples/health-advice-status-ack.json) |
| UI 讀取任務狀態（已接入） | Node → UI | [health-advice-status-response](../../contracts/schemas/health-advice-status-response.schema.json) | [處理中](../../contracts/examples/health-advice-status-response-processing.json)、[中斷中](../../contracts/examples/health-advice-status-response-cancelling.json)、[已取消](../../contracts/examples/health-advice-status-response-cancelled.json)、[完成](../../contracts/examples/health-advice-status-response-completed.json)、[失敗](../../contracts/examples/health-advice-status-response-failed.json) |
| 整份請求錯誤 | 接收端 → 呼叫端 | [request-error](../../contracts/schemas/request-error.schema.json) | [錯誤](../../contracts/examples/request-error.json)、[健康建議請求不存在（設計）](../../contracts/examples/health-advice-request-not-found.json) |

實際 API、UI session wrapper 及單張補件如何組合，見 [API](api.md)。本文件不代表下游已有接收程式。

## 格式與識別

使用 JSON Schema draft 2020-12。$id 是本地契約識別碼，驗證時預先載入本目錄 schema，不要求從網址下載。沒有擅加新的共用 schema_version；questionnaire_version 是另一個已確認欄位。

pet_id/session_id 配對同一寵物與同次檢查；image_id 辨認照片，meta.request_id 辨認分析執行。meta 由後端產生，包含 analyzed_at、source、model；mock 的 model=null。

照片輸入 species 必填 dog／cat；結果與下游是否另附物種快照仍待定。目前 session 另保存 species，general 回答也保留物種。

## 影像結果語意

| status | image_quality.overall | observations | retake_instructions | error |
| --- | --- | --- | --- | --- |
| ok | good | 至少一項可用觀察；其他可 unknown | [] | null |
| retake_required | poor，issues 非空 | null | 至少一項提示 | null |
| unable_to_assess | good 或 unknown | null | [] | null |
| processing_failed | 已知品質或 null | null | [] | code、message |

overall 是整體照片適用性，不是健康程度。局部品質問題可和其他可用觀察並存；需重拍是正常結果，不等於系統出錯。

眼睛 images 完整結果一左一右，各自八項三態字串；舌像一張，不帶 view，十九項為 finding／regions。完整定義、區域與判讀條件見 [FEATURES](features.md)。不帶 safety、辨證或健康風險。

品質共用代碼為 blur、too_dark、overexposed、glare、occluded、not_pet、low_resolution；部位專用 no_eye_visible／no_tongue_visible。提示是拍攝建議，不放診斷或就醫判斷。

## 問卷語意

題目有 question_id（種類）、question_instance_id（具體問題）、related_image_ids。單選／多選帶 options；文字／數字／日期不帶 options。數字可帶 unit，constraints 來自可信的伺服器題目。

| answer_state | value |
| --- | --- |
| answered | 依原題型別：選項代碼、代碼清單、文字、數字或 YYYY-MM-DD |
| unknown | null |
| skipped | null |
| not_asked | null，由流程記錄 |

不確定不是普通選項；none 表示「以上皆無」，多選時與其他選項互斥。未答、未問與不確定不當成否定或數字零。單位不塞進數字值。

questions 是目前待問清單；[] 不代表健康正常或資料完整。已答與跳過不自動重問，但可修改。實際示範題版本與可提交的實例由服務提供，範例不是可直接送往任意 session 的固定題目。

## 彙整與跨物件驗證

選題輸入與下游資料包使用 image_results、questionnaire_responses，保留各部位及問卷邊界。資料可不齊，只放目前採用的照片版本；下游決定是否可推論，不由彙整補答案。

Schema 之外仍需驗證：

1. 子物件 pet_id/session_id 一致，照片與題目 ID 不重複且關聯存在。
2. 依原題與版本檢查 value 型別、選項、none 互斥、文字 trim、日期與數字限制。
3. 具體追問對象、去重、not_asked 來源及已答歷史的真實流程。
4. 照片內容雜湊、替換、並行／重試及失效回答，不混入舊版本。
5. 視覺判讀的正確性；格式通過不等於看圖準確。

目前 src/validation 載入 schema，各模組另做相應關聯驗證；不要假設所有尚未定案的通用規則都已實作，缺口見 [ROADMAP](../review/roadmap.md)。

## 相容性與維護

新格式不相容於原 eye-result v0.2；舊版留在眼睛分支。API 的 metadata 檔案綁定、補件、保存仍是暫行選擇。修改格式須同時更新 Schema、完整範例、使用者決策及相關驗證；不能在其他文件另造一套不一致的 JSON。

健康建議收件確認 JSON 只含 health_advice_request_id，已移除 received；Schema 與範例已同步。通知流程尚未實作。呼叫端須另外核對回覆 ID 與送出的 health_advice_request_id 一致，且取得 HTTP 202 Accepted 後才可標記 delivered；Schema 本身無法跨請求比對 ID。驗證方法與結果集中於 [TESTING](../guide/testing.md)。

主動狀態通知 failed 必須帶 error.code 與 error.message，其他狀態不帶 error。code 供程式辨識，message 為可顯示給使用者的說明，不放 Python 原始錯誤堆疊；目前失敗範例採 analysis_failed。

建立健康建議請求必須帶 UI 產生的 health_advice_request_id 與 source，已合併並移除 submission_id。相同 ID／相同建立內容的重送回原請求；相同 ID／不同內容回 409 Conflict，不建立或覆寫。此跨請求規則與權限由伺服器驗證，ID 本身不代表已保存或具備存取權限。

source.use_previous_snapshot 為 boolean：false 時帶 session_id 與正整數 session_version，由 Node 核對後保存目前資料快照；true 時帶舊失敗請求的 health_advice_request_id，沿用其固定快照，新舊 ID 不同。兩種來源欄位不可混用，已移除舊 source.type。session_version 由 Node 維護，UI 讀取後自動帶回；照片結果或問卷內容實際改變且保存成功時，session_version 才加一；讀取、重新整理、重複保存相同內容及重試健康建議分析不增加版本。保存失敗不增加版本，內容與版本須一起成功保存。新 session 初始版本為 1，內容比對範圍另待確認，不加入照片、答案或 session-package。

建立成功回覆只帶原 health_advice_request_id，首次保存回 201，同次重試取回原請求回 200。版本衝突與去重錯誤見下方範例；此交接流程尚未實作。

UI 任務狀態讀取回覆在 failed 時必須附帶已保存的 error.code／message，沿用下游失敗通知內容；其他狀態不帶 error。此為任務失敗原因，不是狀態 GET 查詢本身的錯誤。

Node → UI 的即時狀態通知 JSON 與狀態 GET 共用 health-advice-status-response Schema／範例；僅 failed 帶 error。Node → UI 已選 SSE，JSON 為事件資料內容；具體事件封裝、訂閱入口與事件名稱仍待定，不另建立重複 JSON 契約。

SSE 初次狀態與後續更新的事件名稱統一為 status，data 放符合 health-advice-status-response 的 JSON，每則事件以空白行結束。完整傳輸範例見 [status 事件](../../contracts/examples/health-advice-status-event.sse)；SSE 外層不是 JSON，不另造重複 JSON Schema。

健康建議請求的建立流程須另驗證來源資料至少一張照片 status=ok；建立 JSON 只帶來源 ID，Schema 無法單獨驗證資料庫內容。session-package 仍可表示未完成檢查，不因送出門檻而強迫所有保存／下載資料包帶 ok 照片。

Node → UI 的取消 POST 回覆也沿用 health-advice-status-response：僅使用 cancelling／cancelled／completed／failed，failed 附原 error；HTTP 分別為 202／200／200／200。查無請求另回既有 404 request-error。Python → Node 的取消結果仍使用原三態 health-advice-cancellation-response。Python 已取消 ID 收到晚到開始時，沿用開始 request 的 202 收件確認，但不執行並主動回報 cancelled；收件確認不代表開始分析。尚未實作。

### 健康建議建立拒絕範例（設計，未實作）

四種拒絕共用 [request-error](../../contracts/schemas/request-error.schema.json)，不另增 Schema。HTTP 與 UI 行為見 [API](api.md)。

- HTTP 409：[ session_version_conflict ](../../contracts/examples/health-advice-create-error-session-version-conflict.json)
- HTTP 409：[ health_advice_request_in_progress ](../../contracts/examples/health-advice-create-error-health-advice-request-in-progress.json)
- HTTP 422：[ usable_image_required ](../../contracts/examples/health-advice-create-error-usable-image-required.json)
- HTTP 409：[ health_advice_request_id_conflict ](../../contracts/examples/health-advice-create-error-health-advice-request-id-conflict.json)

### 健康建議建立的資料來源錯誤（設計，未實作）

沿用 request-error；HTTP 與行為見 [API](api.md)。

- HTTP 400：[invalid_request](../../contracts/examples/health-advice-create-error-invalid-request.json)
- HTTP 404：[session_not_found](../../contracts/examples/health-advice-create-error-session-not-found.json)
- HTTP 404：[health_advice_request_not_found](../../contracts/examples/health-advice-request-not-found.json)
- HTTP 409：[source_request_not_failed](../../contracts/examples/health-advice-create-error-source-request-not-failed.json)

建立請求的應用層檢查順序已確認：格式 → 已存在 ID 的去重／衝突 → 新請求來源與版本／失敗狀態 → 同 session 進行中限制 → 至少一張 ok 照片 → 保存請求及快照 → 通知 Python。相同 ID／相同內容優先回原請求，不重新套用來源現況；細節見 [API 的建立檢查順序](api.md#建立請求的檢查順序已實作)。Schema 只驗證資料格式，不能驗證資料庫現況或操作順序。尚未實作。

### 原圖讀取錯誤（設計，未實作）

成功回圖片 bytes；錯誤 JSON 沿用 [request-error](../../contracts/schemas/request-error.schema.json)，不另增 Schema。UI 行為見 [API](api.md)。

- HTTP 404：[image_not_found](../../contracts/examples/image-read-error-image-not-found.json)
- HTTP 410：[image_expired](../../contracts/examples/image-read-error-image-expired.json)
- HTTP 404：[image_file_missing](../../contracts/examples/image-read-error-image-file-missing.json)
- HTTP 500：[image_read_failed](../../contracts/examples/image-read-error-image-read-failed.json)

### 照片上傳錯誤（設計，未實作）

沿用 [request-error](../../contracts/schemas/request-error.schema.json)，不另增 Schema。HTTP 與行為見 [API](api.md)。

- HTTP 413：[image_too_large](../../contracts/examples/image-upload-error-image-too-large.json)
- HTTP 415：[unsupported_image_type](../../contracts/examples/image-upload-error-unsupported-image-type.json)
- HTTP 422：[invalid_image_data](../../contracts/examples/image-upload-error-invalid-image-data.json)
- HTTP 500：[image_save_failed](../../contracts/examples/image-upload-error-image-save-failed.json)

### 已保存照片重試（設計，未實作）

POST /api/sessions/{session_id}/images/{image_id}/analyze，空 body。保存結果後回 200，使用 [image-reanalysis-response](../../contracts/schemas/image-reanalysis-response.schema.json)，result 引用既有照片結果 Schema 的識別欄位及 eyeImage／tongueImage 單張定義，並限制一張照片（原完整眼睛區塊仍要求左右眼各一筆），外層另帶 session_version。範例：[眼睛](../../contracts/examples/image-reanalysis-response-eye.json)、[舌頭](../../contracts/examples/image-reanalysis-response-tongue.json)。AI 失敗結果已保存亦回 200；同圖執行中回 409，使用 [既有 request-error 格式範例](../../contracts/examples/image-analysis-in-progress.json)。尚未加入現有服務，詳見 [API](api.md)。

照片辨識新結果保存失敗回 HTTP 500，沿用 request-error，見 [image_result_save_failed](../../contracts/examples/image-result-save-failed.json)。此時保留原結果、不增加 session_version；與原圖保存失敗 image_save_failed 分開。瀏覽器斷線不自動再呼叫 AI，重連先恢復 session；執行中狀態查詢格式另待定，尚未實作。

### 單張照片辨識狀態（設計，未實作）

UI → Node GET /api/sessions/{session_id}/images/{image_id}/analysis-status，採 [image-analysis-status-response](../../contracts/schemas/image-analysis-status-response.schema.json)。範例：[執行中](../../contracts/examples/image-analysis-status-running.json)、[未執行](../../contracts/examples/image-analysis-status-idle.json)、[結果保存失敗](../../contracts/examples/image-analysis-status-save-failed.json)。is_analyzing 為 boolean，last_error 為 null 或 code/message，執行中必為 null；不觸發 AI。斷線恢復仍執行時，每 2 秒查等待照片；false 後停止並讀 session，不等於辨識成功。狀態保存於 sessions.data_json，重啟時遺留執行中操作轉為中斷，不自動重跑；細節見交接設計。

照片辨識狀態已確認保存在 sessions.data_json，不進下游快照，單純操作狀態不增加 session_version。Node 重啟遺留操作回覆見 [中斷範例](../../contracts/examples/image-analysis-status-interrupted.json)，沿用 image-analysis-status-response，last_error.code=image_analysis_interrupted；原結果保留，使用者手動重試。尚未實作。

照片模型呼叫上限已定為 60 秒（不含上傳），逾時不自動重送；結果採 processing_failed 與 vision_timeout，見 [逾時回覆](../../contracts/examples/image-reanalysis-response-timeout.json)。結果保存成功仍回 200；照片 error 記模型逾時、操作 last_error 維持 null。晚到結果不採用；尚未實作。

### 第二階段已接入的照片契約

- 保存原圖重試 POST 的回覆採 [image-reanalysis-response](../../contracts/schemas/image-reanalysis-response.schema.json)。
- 單張操作狀態 GET 採 [image-analysis-status-response](../../contracts/schemas/image-analysis-status-response.schema.json)。
- UI session wrapper 的 photos 每筆採 [session-photo-view](../../contracts/schemas/session-photo-view.schema.json)，範例：[執行中](../../contracts/examples/session-photo-view-running.json)、[完成](../../contracts/examples/session-photo-view-completed.json)。這些欄位不進 session-package。
- 開始操作狀態保存失敗回 500，沿用 [request-error 範例](../../contracts/examples/image-analysis-state-save-failed.json)，不呼叫模型。結果保存失敗沿用既有 image_result_save_failed。

上述已接入程式，取代前文相關「未實作」註記；HTTP／並行及初次雙眼結果的限制見 [照片辨識與恢復](photo-analysis.md)。健康建議契約已於第三階段接入，見下節。

### 第三階段已接入的健康建議契約

上列 health-advice 建立、通知、固定快照、取消及狀態契約已接入 Node／UI。Python 正式健康推論未接入，附獨立流程測試工具。前文「未實作」時間註記由本段取代，實際 API 與重試規則見 [交接實作](health-advice.md)。

UI 另使用 [health-advice-delivery-response](../../contracts/schemas/health-advice-delivery-response.schema.json)：[待確認](../../contracts/examples/health-advice-delivery-pending.json)、[已送達](../../contracts/examples/health-advice-delivery-delivered.json)、[送達失敗](../../contracts/examples/health-advice-delivery-failed.json)。用於 GET delivery、POST dispatch 與 SSE delivery 事件；request_status／request_attempts／last_request_error 表示開始請求的送達，不是健康分析結果。SSE status 事件仍沿用既有 health-advice-status-response。

### 逐張取消照片辨識

POST /api/sessions/{session_id}/images/{image_id}/cancel 空 body，回 image-analysis-status-response，不新增照片觀察狀態或下游欄位。[取消範例](../../contracts/examples/image-analysis-status-cancelled.json) 的 last_error.code=image_analysis_cancelled 表示操作已取消，不代表模型判讀失敗。HTTP、保存失敗與原等待請求的處理見 [照片辨識](photo-analysis.md)。

### Groq 視覺備援（2026-12-17）

image-analysis-result 的 meta.source 新增 groq，和 gemini 一樣要求非空 meta.model；mock 仍要求 null。照片觀察欄位不變，[Groq 舌像範例](../../contracts/examples/groq-result.json)。session-photo-view 的 mode 新增 groq，live 仍為 Gemini。

保存原圖重試除了既有空 body，現在可帶 [image-reanalysis-request](../../contracts/schemas/image-reanalysis-request.schema.json)：[手動切換 Groq](../../contracts/examples/image-reanalysis-request.json)。body 存在時必須有 mode（mock／live／groq），拒絕未知欄位。請求模式只是供應商選擇，不是新增下游照片格式；下游須接受來源 enum 的 groq。API 與設定見 [DEVELOPMENT](../guide/development.md)。

### 人工測試判讀

新增 [image-test-result-request](../../contracts/schemas/image-test-result-request.schema.json)／[修改範例](../../contracts/examples/image-test-result-request.json)，及 [image-test-result-restore](../../contracts/schemas/image-test-result-restore.schema.json)／[還原範例](../../contracts/examples/image-test-result-restore.json)。前者接收 session_version、status、observations；舌像另須 visible_regions。伺服器仍按照片部位驗證完整結果與區域關聯。

image-analysis-result 的 meta.source 新增 manual_test，model 必須為 null：[人工舌像範例](../../contracts/examples/manual-test-result.json)。這個來源會進入匯出與新快照，下游不能將其當成模型輸出。既有 mock／gemini／groq 格式相容。session-photo-view 新增選用 is_test_edited，僅 UI 使用；原結果備份不加入 session-package。見 [操作與保留規則](photo-analysis.md)。

### General 問卷 Demo

沿用 question-set／questionnaire-response，無新增題型。UI general_questions 使用 [五題型 Demo](../../contracts/examples/general-demo-question-set.json)，POST answers 可送 [General 回答](../../contracts/examples/general-demo-response.json)，questionnaire_id=general、questionnaire_version=demo-general-0.1。物種由建立檢查確認且不可透過此入口改寫；新存的一般問卷回答與物種一起保留於原 general 回覆區塊。詳見 [問卷介面](../history/design/questionnaire-interface.md)。
