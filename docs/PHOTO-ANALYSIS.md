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
