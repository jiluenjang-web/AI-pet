# SQLite 與原圖保存

資料存在哪裡、三張表有哪些欄位、原圖保留多久。

## 執行環境與位置

使用 Node.js 22.13 以上的內建 node:sqlite（目前驗證環境 24.19.0），原圖解碼使用 sharp。資料路徑依 repository 位置，不依啟動 shell 的工作目錄。資料庫啟用外鍵、WAL 與 5 秒 busy timeout。依據：[Node SQLite 文件](https://nodejs.org/download/release/v22.13.0/docs/api/sqlite.html)。

- data/ai-pet.sqlite：三張表與 SQLite 日誌，均不納入 Git。
- data/images/{session_id}/{image_id}.{jpg|png|webp}：原始檔案，SQLite 不存圖片 bytes。
- data/sessions/：不再讀寫；啟動時只移除直屬、UUID 命名的舊 session JSON，不匯入、不備份；不遞迴刪資料夾，不影響 research、照片或 data/migrations。

## 三張表

定義以 `src/session/database.mjs` 為準。三張表在同一個檔案，只由 Node 讀寫。

### sessions：目前的檢查

| 欄位 | 用途 |
| --- | --- |
| `session_id` | 這次檢查的唯一 ID |
| `session_version` | Node 維護的資料版本，從 1 開始，和 `data_json` 一起保存 |
| `pet_id` | 寵物 ID |
| `species` | `dog` 或 `cat` |
| `data_json` | 可以恢復流程的完整內部資料，不是對外契約 |
| `created_at`、`updated_at` | 建立時間、最近修改時間 |

### images：每張上傳的原圖

主鍵是 `session_id` 加 `image_id`。

| 欄位 | 用途 |
| --- | --- |
| `image_id`、`session_id` | 照片 ID、所屬檢查 |
| `file_path` | 原圖的本機相對路徑，到期刪除成功後改為 null |
| `uploaded_at` | 保存成功的時間，讀取時不改 |
| `expires_at` | 一開始是 30 天後，每次成功讀取改成讀取時間後 30 天 |

### health_advice_requests：每次送出的請求

| 欄位 | 用途 |
| --- | --- |
| `health_advice_request_id` | 請求的唯一 ID，由網頁產生，兼任去重 |
| `session_id` | 來源檢查 |
| `snapshot_json` | 送出當時固定的資料包，不能再改 |
| `created_at` | 建立時間 |
| `status` | 任務狀態：`processing`、`cancelling`、`cancelled`、`completed`、`failed`。後三種固定後不能再改 |
| `error_json` | 只有 `failed` 時有值，是分析失敗的代碼和訊息 |
| `request_status` | 通知有沒有送達 Python：`pending`、`delivered`、`failed`。和任務狀態分開，送達不代表分析完成 |
| `request_attempts` | 已經嘗試通知的次數，含第一次 |
| `last_request_at`、`last_request_error` | 最近一次通知的時間和失敗原因，成功後清空原因 |
| `report` | 完成時附的純文字報告。舊資料庫啟動時會自動加上這一欄 |

同一份檢查同時只能有一筆 `processing` 或 `cancelling`，由資料庫的部分唯一索引保證。單筆資料的樣子見 [examples](../examples/session-row.json)。

## 版本與一致性

新 session_version=1。照片結果、general 或追問回答內容實際變更且成功保存後加一；重存同內容、讀取、圖片雜湊或操作狀態變更不加一。版本與 data_json 在同一 SQLite UPDATE 保存，失敗保留舊資料及舊版本；回覆 UI 帶版本，下游 session-package 不加版本或操作資訊。

同 session 的修改排隊執行；保存前以原 data_json 比對，其他連線已改資料則拒絕覆寫（409 session_version_conflict）。data_json 保留內部狀態；啟動時會將遺留的執行中辨識標為中斷。

## 上傳與原圖讀取

既有 POST /api/sessions/{session_id}/images 在原分析流程前，先驗證實際 JPEG／PNG／WebP、10 MiB 上限與完整解碼，再保存原圖及 images 紀錄，成功後讀保存的原圖交給辨識。副檔名或瀏覽器 MIME 不能取代內容驗證；模糊／太暗仍屬照片品質問題。

同組 ID／同檔重試沿用原 uploaded_at，不覆寫；同 ID／不同 bytes 回 409 image_id_conflict，換照片用新 ID。雜湊保留於 session 內部資料，不新增 images 第六欄。原圖保存失敗不執行該張 AI；新寫檔但 SQL 登記失敗時移除該新檔。異常關機留下但未登記的同路徑檔案，在相同 bytes 重試時可重新登記，不任意掃刪無紀錄檔案。

GET /api/sessions/{session_id}/images/{image_id} 提供原圖，成功為圖片 bytes 且 Cache-Control: no-store；不向 UI 回 file_path。錯誤沿用 request-error，見 API 的原圖錯誤表。

## 閒置 30 天與清理

首次保存後 30 天到期；成功讀取未到期原圖後重設 expires_at 為讀取後 30 天，uploaded_at 不變。讀 session／問卷／結果／快照不續期。到期即回 410，不等實體刪檔，不因重讀復活。伺服器完整讀取原圖且更新期限成功才回圖片；瀏覽器僅重用自己已有 bytes 不算伺服器讀取。

啟動時清理一次、運行中每小時清理。讀取、續期、原圖寫入與清理由同一佇列協調，避免執行中的有效讀取被刪檔。刪除成功後才設 file_path=null，保留其餘紀錄；缺檔視為已無檔可刪，完成清理紀錄。刪檔或更新失敗記錄到服務 logger，保留路徑並於下輪重試，不影響其他照片。清理不修改 session_version、辨識結果、問卷或固定快照。

目前僅支援一個 Node 入口服務管理此資料目錄；Python 不直接讀寫 SQLite。不要同時啟動兩個 Node 入口管理同一原圖目錄。重試與恢復見 [photo-analysis.md](photo-analysis.md)。

## 請求與快照同一個交易保存

health_advice_requests 的固定快照／請求列與 sessions.data_json.health_advice_requests 的 id/source 紀錄由同步 BEGIN IMMEDIATE 交易一起保存；失敗全部回滾，成功才發 HTTP。來源紀錄支援重啟後同 ID／同內容去重，不屬於版本內容、不進下游 package。Python 透過 Node API 讀固定快照，不直接查 Node SQL；正式的 Python 服務用自己的 `data/petrag.sqlite` 存請求狀態和完整報告，測試工具用 `data/mock-health-advice.sqlite`。交接規則見 [health-advice.md](health-advice.md)。

## 測試

`test/` 的 storage、images、persistence-api 三組測試涵蓋重啟、版本、保存失敗、固定快照、續期、到期與清理。
