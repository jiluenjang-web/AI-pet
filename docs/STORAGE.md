# SQLite 與原圖保存

更新：2026-12-13。第一階段已實作；照片獨立重試／狀態 API 已於第二階段接入，健康建議交接及新版歷史報告已接入。

## 執行環境與位置

使用 Node.js 22.13 以上的內建 node:sqlite（目前驗證環境 24.19.0），原圖解碼使用 sharp。資料路徑依 repository 位置，不依啟動 shell 的工作目錄。資料庫啟用外鍵、WAL 與 5 秒 busy timeout。依據：[Node SQLite 文件](https://nodejs.org/download/release/v22.13.0/docs/api/sqlite.html)。

- data/ai-pet.sqlite：三張表與 SQLite 日誌，均不納入 Git。
- data/images/{session_id}/{image_id}.{jpg|png|webp}：原始檔案，SQLite 不存圖片 bytes。
- data/sessions/：不再讀寫；啟動時只移除直屬、UUID 命名的舊 session JSON，不匯入、不備份；不遞迴刪資料夾，不影響 research、照片或 data/migrations。

## 三張表

| 表 | 欄位數 | 實作用途 |
| --- | --- | --- |
| sessions | 7 | 目前內部 state、版本與建立／更新時間 |
| images | 5 | session_id + image_id 複合主鍵，保存路徑與上傳／到期時間 |
| health_advice_requests | 11 | 固定快照及終態約束，完成時可附純文字 report。舊資料庫啟動時自動新增該欄。 |

定義以 src/session/database.mjs 為準。健康建議表已有每 session 一筆進行中任務的部分唯一索引；固定快照及終態不可被 UPDATE 改寫，不代表下游交接 API 已實作。

## 版本與一致性

新 session_version=1。照片結果、general 或追問回答內容實際變更且成功保存後加一；重存同內容、讀取、圖片雜湊或操作狀態變更不加一。版本與 data_json 在同一 SQLite UPDATE 保存，失敗保留舊資料及舊版本；回覆 UI 帶版本，下游 session-package 不加版本或操作資訊。

同 session 的修改排隊執行；保存前以原 data_json 比對，其他連線已改資料則拒絕覆寫（409 session_version_conflict）。data_json 保留內部狀態；照片操作恢復基礎已加入，啟動會將遺留執行中記錄標為中斷，啟動／查詢辨識操作的 API 已於第二階段接入。

## 上傳與原圖讀取

既有 POST /api/sessions/{session_id}/images 在原分析流程前，先驗證實際 JPEG／PNG／WebP、10 MiB 上限與完整解碼，再保存原圖及 images 紀錄，成功後讀保存的原圖交給辨識。副檔名或瀏覽器 MIME 不能取代內容驗證；模糊／太暗仍屬照片品質問題。

同組 ID／同檔重試沿用原 uploaded_at，不覆寫；同 ID／不同 bytes 回 409 image_id_conflict，換照片用新 ID。雜湊保留於 session 內部資料，不新增 images 第六欄。原圖保存失敗不執行該張 AI；新寫檔但 SQL 登記失敗時移除該新檔。異常關機留下但未登記的同路徑檔案，在相同 bytes 重試時可重新登記，不任意掃刪無紀錄檔案。

GET /api/sessions/{session_id}/images/{image_id} 提供原圖，成功為圖片 bytes 且 Cache-Control: no-store；不向 UI 回 file_path。錯誤沿用 request-error，見 API 的原圖錯誤表。

## 閒置 30 天與清理

首次保存後 30 天到期；成功讀取未到期原圖後重設 expires_at 為讀取後 30 天，uploaded_at 不變。讀 session／問卷／結果／快照不續期。到期即回 410，不等實體刪檔，不因重讀復活。伺服器完整讀取原圖且更新期限成功才回圖片；瀏覽器僅重用自己已有 bytes 不算伺服器讀取。

啟動時清理一次、運行中每小時清理。讀取、續期、原圖寫入與清理由同一佇列協調，避免執行中的有效讀取被刪檔。刪除成功後才設 file_path=null，保留其餘紀錄；缺檔視為已無檔可刪，完成清理紀錄。刪檔或更新失敗記錄到服務 logger，保留路徑並於下輪重試，不影響其他照片。清理不修改 session_version、辨識結果、問卷或固定快照。

目前僅支援一個 Node 入口服務管理此資料目錄；Python 不直接讀寫 SQLite。不要同時啟動兩個 Node 入口管理同一原圖目錄。保存原圖重試按鈕、重新開頁預覽與照片狀態查詢已於第二階段接入，詳見 [照片辨識與恢復](PHOTO-ANALYSIS.md)。

## 驗證

storage.test、images.test 與 persistence-api.test 涵蓋重啟持久化、版本／SQL 保存失敗、固定快照、同 ID 換圖、圖片解碼、原圖 HTTP、續期、到期、清理競態與刪檔重試。這些測試不代表模型辨識準確率，也沒有呼叫真實 Gemini。

## 第三階段：請求與來源同交易保存

health_advice_requests 的固定快照／請求列與 sessions.data_json.health_advice_requests 的 id/source 紀錄由同步 BEGIN IMMEDIATE 交易一起保存；失敗全部回滾，成功才發 HTTP。來源紀錄支援重啟後同 ID／同內容去重，不屬於版本內容、不進下游 package。保留三張表，新增 report 欄位。Python 透過 Node API 讀固定快照，不直接查 Node SQL；測試 Python 使用自己的 data/mock-health-advice.sqlite。見 [交接實作](HEALTH-ADVICE.md)。
