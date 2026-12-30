# 照片辨識與恢復

更新：2026-12-12。第二階段已實作；下游健康建議交接仍待第三階段。

## 操作

首次眼睛上傳左／右各一張，舌像一張；之後可只更新一側。保存成功後，失敗照片可按「重試照片辨識」，不必重新選檔。重試沿用 image_id、部位、側別及原分析方式；mock 重試採成功示範，不呼叫外部模型，live 重試使用目前服務設定的 Gemini 模型。要換照片用新 image_id；原圖到期或缺檔會提示重新上傳。

重新開頁會恢復目前採用照片、側別、結果與操作狀態；舊留存原圖不混入目前清單。本機尚未送出的新選圖仍只在瀏覽器，重新整理不會自動上傳。

## API 與契約

| 入口 | 輸入 | 回覆 |
| --- | --- | --- |
| POST /api/sessions/{session_id}/images | 既有 multipart | 保存後的 UI session 檢視 |
| POST /api/sessions/{session_id}/images/{image_id}/analyze | 空 body | HTTP 200，image-reanalysis-response；僅一張結果與保存後 session_version |
| GET /api/sessions/{session_id}/images/{image_id}/analysis-status | 無 | image-analysis-status-response，不呼叫 AI、不續期原圖 |

UI session 檢視增加 photos，每筆採 session-photo-view：image_id、body_part、眼睛 view、mode、result（未有保存結果時 null）、is_analyzing、last_error。此為 UI 專用投影，不增加下游 session-package 欄位，也不把執行中混成照片判讀 status。

初次雙眼逐張保存完成結果，尚未齊兩張結果時可在 UI 看進度；下游 image-analysis-result 仍要求左右眼各一筆，只有兩筆都可組合時才更新整個眼睛區塊。逐張結果已保存於內部 photo_results，服務重啟不會丟失已完成的另一側。操作資料及 image_inputs 留在 sessions.data_json，不新增資料表。

## 並行及保存

先短暫取得 session 修改佇列，驗證位置／檔案、保存原圖及執行中狀態；保存成功才呼叫 AI。等待模型期間釋放 session 佇列，問卷與另一張照片可繼續。模型完成時重讀最新 session，只合併該張結果、操作狀態與衍生題目，不把開始時的整份舊 session 寫回。

同一張照片或同一拍攝位置執行中，重複辨識、替換或改側別回 409 image_analysis_in_progress。另一眼／舌像互不阻擋。UI 只鎖正在處理照片的選檔及側別，保留看圖與問卷操作；結果更新時保留其他題尚未送出的選項。

操作開始／結束／last_error 不增加 session_version，單張結果實際變更且保存成功才增加。新結果與操作結束在同一次資料更新保存。健康建議固定快照不隨之變動。

## 失敗與逾時

照片模型呼叫上限 60 秒；HTTP 錯誤、網路失敗或逾時都不自動重新呼叫模型。逾時嘗試中止連線，保存 processing_failed／vision_timeout；遠端是否停止運算不作保證。每輪獨立執行，逾時後晚到的結果不寫回，也不覆蓋後續重試。

- 開始狀態保存失敗：500 image_analysis_state_save_failed，不呼叫 AI。
- 結果保存失敗：500 image_result_save_failed，保留原結果／版本；另嘗試將操作改為 false 並保存 last_error。若連此記錄都無法保存，服務記錄錯誤，不假裝資料已保存，需恢復儲存服務後重新確認狀態。
- AI 失敗但結果已保存：HTTP 200，照片結果 processing_failed／error；操作 is_analyzing=false、last_error=null。
- 原圖讀取失敗：沿用原圖 API 的 404／410／500，操作 last_error 記錄原因，不呼叫 AI。

## 斷線與重啟

瀏覽器斷線不取消 Node 已開始的操作。UI 提示「尚未確認辨識結果」，恢復後先讀 session，僅對等待照片每 2 秒查狀態；false 後讀已保存結果並停止查詢，不自動重跑。查詢失敗不當成 false。

Node 啟動將持久狀態中的遺留執行中操作改為 false／image_analysis_interrupted，保留結果且不自動重跑；使用者按重試恢復。這是照片辨識，不建立 health_advice_request_id，也不使用下游健康建議的 SSE。

## 驗證

photo-jobs.test 覆蓋單側重試、並行問卷與另一眼、重複／替換阻擋、初次雙眼進度、逾時及晚到丟棄、保存失敗、原圖到期、客戶端斷線與 Node 重啟。模型 transport 測試確認單次呼叫、錯誤不自動重送及 abort 訊號；不代表真實辨識準確率。

## 2026-12-16：逐張取消辨識

每張正在辨識的結果卡片顯示「取消辨識」；上傳／登記前暫不可按，伺服器確認任務後開放。POST /api/sessions/{session_id}/images/{image_id}/cancel，空 body，回 HTTP 200 與既有 image-analysis-status-response。取消成功 is_analyzing=false、last_error.code=image_analysis_cancelled，見 [範例](../contracts/examples/image-analysis-status-cancelled.json)。這是操作結果，不是照片 processing_failed 或疾病觀察。

Node 先保存操作失效再中止等待／呼叫的 AbortSignal；原圖與舊辨識結果／問卷保留，不增加 session_version，不改健康建議快照。左／右眼各自取消，另一側繼續。初次取消且尚無結果者保留空結果，可用原圖重試；完整眼睛 package 仍要求兩側有結果才形成。已完成／已取消重複按回當前狀態，不撤銷已保存結果。

取消保存失敗回 500 image_analysis_cancel_save_failed，不能顯示取消成功，原工作繼續。未知目前照片回 404 image_not_found，非空 body 回 400。原本等待中的單張 analyze POST 若被取消會回 409 image_analysis_cancelled；初次上傳仍回目前 session，保留另一側進度。晚到模型結果不保存，外部供應商是否已執行或計費無法由 AbortSignal 保證撤回。這和下游健康建議中斷 API 各自獨立。

## 上傳與輪詢的先後（2026-12-16 修正）

本機產生的 image_id 不表示伺服器已接收照片。新照片上傳中，結果卡片使用本機預覽，不以未登記 ID 讀原圖。每輪先讀目前 session 確認照片已登記，再查該張 analysis-status；上傳仍在等待時只繼續確認 session。斷線後確認 session 沒有該照片時，停止重查不存在的 ID 並提示重新送出照片；session 連線失敗則保留等待，不當成未保存。避免提早查圖／狀態造成 image_not_found 與誤顯示連線中斷。

拍照頁固定左眼、右眼、舌頭三格，各有「選照片／換一張」按鈕與狀態文字；上傳完成後清除瀏覽器原生 file input 的暫存選取，但仍顯示「辨識完成」與原圖預覽。首次只選一眼時不送出，該格顯示在等另一眼。失敗保留尚未上傳檔案。入口 HTML 的 app.js 加版本識別，避免嵌入瀏覽器保留舊模組；更新後須重新載入頁面。錯誤日誌加入 HTTP 方法與路徑（不含 query），便於確認 image_not_found 是原圖或狀態查詢。

## Groq 手動備援

下拉選單新增 Groq；使用者手動變更後，重試按鈕顯示選定供應商，並以 JSON mode 交給原重試入口。未手動變更時沿用該張原供應商。切換後的 mode 保存於 UI 內部紀錄，結果 meta.source／model 表示實際來源，恢復後仍可沿用。原圖與辨識結果的保存、60 秒截止、單張取消及晚到丟棄規則一致；不自動在 Gemini、Groq 或 mock 間切換。

## 切換模型後使用上方辨識按鈕（2026-12-17）

「辨識照片」只在有新選擇、可以送出的檔案時出現，眼睛與舌頭一起送。沒有新檔但已有保存原圖時，用「進階設定」的「用這個方式重新辨識已保存的照片」，依目前下拉選單的模式逐張重新辨識，不限於原結果失敗或需重拍。開始時固定選定模式，期間改選單不改已送出那一組工作。任一眼取消不阻止另一眼繼續；原圖到期或遺失仍需重新選圖。此操作不自動切換其他供應商或無限重送。

Groq 429 以 vision_quota／processing_failed 記錄，提示用量或速率限制，不代表照片不合格；有有效 Retry-After 秒數則提示最少等待時間。截圖中的 not_pet／no_eye_visible 屬模型正常回覆的照片觀察判斷，與 429 分開。提示詞補充「特寫看不到完整動物時不能僅以此判 other，物種線索不足填 unclear」，仍需實照驗證。

## 辨識失敗的 HTTP 原因提示

Gemini 與 Groq 共用 http-error.mjs，將供應商、HTTP 狀態碼、常見原因及處理建議寫入照片 error.message，結果卡會直接顯示；401／403 提示金鑰或權限，404 提示模型名稱或資源，429 提示頻率／token／配額，503 提示服務暫時無法接單。429 若有有效 Retry-After 秒數一併顯示。沿用既有 error.code，不新增欄位、不自動重試；新訊息只影響之後產生的失敗結果，舊保存訊息不回溯改寫。

## 測試：手動修改判讀

分析方式選「示範模式」時，每張已有結果且未在辨識中的照片卡片提供「測試：手動修改判讀」；真實分析時不顯示，已手動改過的照片仍可還原。可切換 ok／retake_required／unable_to_assess／processing_failed、修改眼睛八項或舌像十九項，以及舌像可見範圍與特徵位置。ok 至少一項可判讀；舌像 observed 必須提供位置，且明確位置要在可見範圍內。其他狀態不保存 observations；重拍預設模擬 blur，品質 overall 依狀態自動產生。

套用後立即保存結果並重算示範追問，結果 meta.source=manual_test、model=null，畫面標示人工測試；匯出及之後建立的資料快照亦保留這個來源，不冒充 Gemini／Groq。原圖不改。原模型結果在 sessions.data_json.test_result_edits 內保留，編輯器可「還原模型結果」；重複修改不覆寫原備份，重新啟動仍能還原。正常重新辨識成功保存新結果後，退出該張的人工測試覆寫。

單張修改保留另一眼，結果／版本一起保存，既有健康建議快照保持固定；一般照片仍可套用現在的原圖期限。題目觸發消失時，原關聯回答依既有規則移到 archive，還原後若再出題不會偷偷填回舊答案。人工編輯要求 session_version，版本過期回 409；該部位仍在辨識亦回 409，避免蓋掉執行中結果。
