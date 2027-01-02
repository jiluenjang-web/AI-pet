# 健康建議請求與資料存取設計

> 這是歷史，不是現行規格。現在看 [health-advice.md](../../spec/health-advice.md) 和 [storage.md](../../spec/storage.md)。

更新：2026-12-13。前三階段已接入 Node／UI：SQLite、照片重試、固定快照、Python HTTP 交接、取消／回報與 SSE。啟動方式與現況見 [交接實作](../../spec/health-advice.md)。正式 Python 健康建議與報告未接入；下文保留分次設計紀錄，其中「未實作」時間狀態由本段及實作文件取代。

## 已確認方向

- 目前在一台電腦執行，選用 SQLite 保存資料，不需要另外架設資料庫服務。
- 採兩個獨立服務：入口維持 Node，下游健康建議服務使用 Python；同機透過本機 HTTP（127.0.0.1）交換 JSON，各自啟動與重啟。
- 使用者按「完成並送出」才發起健康建議請求，不在每張照片分析後自動送出。
- UI 在送出前產生 health_advice_request_id；Node 驗證來源並成功保存快照與請求後，才主動通知下游。ID 已產生不代表保存成功。
- 下游收到 ID 後透過我們的 API 取得固定資料包，不直接查內部 SQL 表。
- session_id 表示一次檢查；health_advice_request_id 表示用當次資料發起的一次健康建議請求。
- 同次檢查修改後再次正式送出，建立新請求與新快照；同一通知因傳送失敗而重試，沿用原請求 ID。
- 收到通知不代表健康建議已完成；後續處理狀態與交付方式仍待協調。

```mermaid
sequenceDiagram
    participant U as 使用者
    participant A as Node 入口服務
    participant DB as SQLite
    participant B as Python 健康建議服務
    U->>A: UI 產生請求 ID，完成並送出
    A->>DB: 保存固定資料與請求 ID
    A->>B: HTTP／JSON 通知 health_advice_request_id
    B-->>A: HTTP／JSON 確認收到通知
    B->>A: HTTP 用請求 ID 取得資料
    A->>DB: 讀取該次快照
    DB-->>A: 固定資料包
    A-->>B: JSON
    B->>B: 後續整合與健康建議
```

這是目標流程，沒有宣稱圖中的通知或讀取 API 已存在。既有 session-package JSON 契約可繼續作為快照內容，SQL 儲存與對外 JSON 交接是不同層次。

## 服務邊界

Node 入口服務負責現有 UI、影像辨識與問卷流程，以及規劃中的 SQLite 保存、固定快照、通知與資料讀取 API。Python 下游服務負責收件、依請求 ID 去重、透過 Node 的 API 讀取資料，並執行多模態整合與健康建議。下游不直接查入口 SQLite。

HTTP 是兩個服務的傳輸方式，JSON Schema 規定交換內容；已確認的通知、收件確認、固定快照回覆、10 秒逾時與通知重試策略沿用。兩個服務使用不同連接埠，實際埠號、認證及 Python 框架尚未決定；通知 POST 與資料讀取 GET 路徑已確認，見下節。採本機溝通不代表 Gemini 等模型呼叫不需要網路。

SQLite 與原圖讀取 API 已於第一階段加入；Python 服務、健康建議通知與快照讀取 API 尚未接入。

## SQLite 檔案位置

已確認入口資料庫放在 repo 根目錄下的 data/ai-pet.sqlite，sessions、health_advice_requests 與 images 共用這個 SQLite 檔案，由 Node 管理，Python 不直接開啟查表。此為相對專案根目錄的資料位置，不依啟動 shell 所在目錄任意改變。

資料庫不納入 Git；現有 .gitignore 的 data/ 已涵蓋此檔及同目錄暫存／日誌檔，不需要另加規則。第一階段已實作三表與資料庫位置，使用 Node 內建 node:sqlite；舊 session JSON 移除原則見下節，新資料庫備份方式尚待後續。

## 舊 session JSON 不遷移

使用者已決定不匯入目前 data/sessions/ 的舊 session JSON，切換 SQLite 時直接移除舊 session 資料，不為本次切換另做舊 JSON 備份。新資料庫從新檢查開始使用；舊 session_id 的恢復入口不可假裝仍能讀到已移除資料。

第一階段已切換 SQLite，啟動時只移除 data/sessions/ 直屬 UUID session JSON，不遞迴刪資料夾，不包含 research、原圖、data/migrations/ 或整個 data/。UI 恢復舊 ID 查無資料時會清除該恢復記錄。

## 原始照片保留政策

已確認原圖採「成功讀取後重新起算 30 天」的保留政策。首次上傳並保存成功時，expires_at 為該時間後 30 天；原圖尚未到期時，每次成功讀取該張原圖（例如查看原圖或供照片辨識使用）都將 expires_at 更新為該次讀取時間後 30 天。uploaded_at 保留原始上傳保存成功時間，不被讀取覆寫；此規則取代先前「查看不延長」與固定從上傳日算一次的規則。

只讀取辨識結果、問卷、請求快照、任務狀態或檔案索引，不等於讀取原圖，不重設期限。重試健康建議分析使用既有特徵快照，不因該操作本身延長原圖。此政策是原圖閒置 30 天後到期：常被成功讀取的照片可持續保留，不保證上傳 30 天後即刪除。

到期後仍依既定規則停止提供新的原圖讀取，不能以讀取已到期檔案延長期限。到期刪除原圖不刪辨識結果、問卷或健康建議固定快照；原圖已刪除後重新執行照片辨識須重新上傳。

原圖保存於專案根目錄下 data/images/{session_id}/{image_id}.{副檔名}，檔案 bytes 不存入 SQLite；images 表記錄位置與期限。App 原圖政策不適用 research/vision 研究參考照片。五個欄位、讀取成功後期限更新與刪檔的並行一致性、背景讀取／瀏覽器快取是否觸發讀取的細節仍待實作設計；路徑識別與檔案類型須驗證。

第一階段已實作原圖保存、到期清理與讀取續期，為 Node 服務內的啟動／每小時工作，不是 ChatGPT 排程。

## 原圖讀取與保存失敗行為

下列原圖行為已於第一階段實作：

1. UI 經 Node 的 GET /api/sessions/{session_id}/images/{image_id} 讀取原圖。Node 查 images、核對所屬檢查及未到期後提供圖片；file_path 留在後端，不把硬碟路徑當 UI 讀取入口。
2. 找不到照片紀錄回 404 Not Found；原圖到期回 410 Gone，UI 顯示「原圖已到期」。可讀取時回圖片 bytes，成功讀取後依既定規則更新 expires_at。成功內容是圖片，不是包照片的 JSON；具體 404／410 錯誤 code／message 另待確認。
3. 原圖保存失敗時先不執行該張 AI 辨識，UI 顯示上傳失敗供重試，不建立看似保存成功的照片紀錄；其他已成功保存照片不受影響。檔案與 SQLite 保存的補償／一致性方式另待實作設計。
4. 讀圖續期只更新 images.expires_at，不增加 sessions.session_version，也不改已送出的固定快照；只有既定照片結果／問卷實際變動才更新資料版本。

先驗證未到期再讀取，不因失敗的讀取、純索引查詢或到期拒絕而續期。原圖意外遺失的畫面與格式／大小限制已定（見下節），其 HTTP／錯誤內容見本文件原圖讀取錯誤表，快取細節另待確認。

## 原圖格式、識別與遺失處理

下列原圖規則已於第一階段實作：

1. 第一版接受 JPEG、PNG、WebP，每張最多 10 MB，其他格式提示轉檔後上傳。
2. 先檢查檔案大小、實際類型及可否解碼，通過後才保存並呼叫 AI；模糊、太暗等品質問題仍由影像辨識流程處理，不當成檔案格式損壞。第一階段已加入 sharp 完整解碼驗證，模型品質判讀仍獨立處理。
3. images 以 session_id + image_id 識別：同組 ID／相同檔案視為重試、沿用紀錄，不重設 uploaded_at；同組 ID／不同檔案拒絕覆寫，重拍或換圖使用新 image_id。成功讀原圖的續期規則仍適用。內容比對與 SQL 唯一約束實作仍待設計，不擅增第六個欄位。
4. 若紀錄存在但原圖意外遺失，UI 顯示「原圖無法取得，請重新上傳」，不刪既有辨識結果或健康建議快照、不自動重新分析。HTTP／錯誤 code 與紀錄修復方式仍待確認，不把意外遺失誤稱已到期清理。

## 照片預覽、辨識重試與畫面恢復

下列三項為目標 UI 行為：原圖保存已於第一階段完成，直接重試原圖與重新開頁預覽尚待第二階段：

1. 選照片與指定左右眼時先在瀏覽器預覽，按眼睛／舌像的「開始辨識」才上傳並保存；選錯後取消不在伺服器留下原圖，30 天初始期限不從本機選圖時算。
2. 原圖保存成功但 AI 照片辨識失敗時，保留原圖，提供「重試照片辨識」，Node 使用已保存且未到期的原圖，不要求重新選檔；原圖已到期才要求重新上傳。這與使用特徵快照的「重試健康建議分析」是不同操作，重試照片辨識成功讀原圖仍依既定規則續期。
3. 重新整理後恢復目前採用照片、左右眼標記與辨識結果。未到期原圖可載入，到期或遺失顯示相應提示；重拍留下的舊原圖雖仍保留，不混進目前採用照片清單，也不改已送出的舊快照。

保存檔案、images 紀錄與目前採用結果之間的更新一致性、保存原圖重試的 API 及畫面恢復細節仍待實作設計；原圖已保存，但重試 API／按鈕尚未接入，目前 UI 重試仍需選檔，不宣稱全部目標流程已存在。

## 重拍與原圖清理

已確認重拍使用新 image_id，不覆寫舊檔；目前檢查採用新照片，舊原圖保留至其當前 expires_at。舊圖若再被成功讀取，依同一續期規則更新期限。新原圖獨立起算，已送出的舊請求快照保持不變。

Node 每次啟動時檢查一次，運行期間每小時清理已到期原圖。Node 停止／關機時無法清理，逾期檔案在下次啟動處理。到期即不提供新的原圖讀取，即使實體檔案尚待清理；UI 顯示「原圖已到期」，只有刪檔成功才顯示已刪除並設 file_path=null。

已確認刪檔失敗時保留 file_path、記錄清理錯誤，下次啟動或每小時清理再試；仍禁止讀取到期原圖、不誤稱已刪除，並繼續清理其他符合條件的照片。錯誤紀錄保存位置與檔案遺失／更新中斷的恢復方式仍待設計。

清理刪檔與成功讀取續期須協調並在刪除前確認最新 expires_at，避免刪掉已續期原圖。已在進行中的檔案讀取／刪檔互斥細節另待實作設計；使用者本次選擇以讀取重設期限，先前「只等既有辨識完成才清理」未作為獨立保留例外定案。

## 已確認的三張資料表

| 表 | 責任 | 可修改內容 |
| --- | --- | --- |
| sessions | 保存檢查中的資料 | 照片結果、問卷及本次狀態可更新 |
| images | 每張上傳原圖的檔案紀錄，管理位置與保留期限 | 五個基本欄位已定，清理後的紀錄處理待定 |
| health_advice_requests | 保存一次健康建議請求、來源 session、固定 session-package 快照、任務與通知狀態 | 快照不變，任務及通知狀態可更新 |

送出時複製目前資料包，之後修改 session 不影響舊請求。第一版不將每項視覺特徵拆成 SQL 欄位。欄位、約束與保存實作尚待逐項確認。

## images 表責任

已確認新增 images 表，與 sessions、health_advice_requests 同存 data/ai-pet.sqlite，由 Node 管理。每張上傳原圖一筆紀錄，用於關聯照片與檢查、定位本機原圖，以及管理上傳保存與到期清理資訊。原圖 bytes 仍放 data/images/ 路徑，不存入 SQLite。

images 不取代 sessions 中的視覺辨識結果，也不把原圖到期當成刪除既有健康建議快照。此表只處理 App 上傳原圖，不管理 research/vision 研究參考照片。

表與五個欄位已於第一階段實作，採 session_id + image_id 複合主鍵、外鍵與到期索引；原圖讀取／清理由同一佇列協調，詳見 STORAGE。

## images 已確認基本欄位

| 欄位 | 用途 |
| --- | --- |
| image_id | 這張原圖的照片 ID |
| session_id | 所屬檢查 ID |
| file_path | 原圖本機相對路徑；到期刪除成功後改為 null |
| uploaded_at | 原始上傳保存成功時間，讀取原圖時不改動 |
| expires_at | 初始為 uploaded_at 後 30 天；成功讀取未到期原圖後改為該次讀取時間後 30 天 |

續期示例：若原圖於 2026-12-20T02:05:00.000Z 再次成功讀取，到期改為 2027-01-19T02:05:00.000Z，uploaded_at 不變；見 [續期範例](../../examples/image-row-renewed.json)。此示例不增加第六個欄位。

使用者已確認這五個基本欄位。每張上傳原圖一筆，不把辨識 observations 複製到此表；辨識結果仍放檢查資料與固定快照。虛構單筆範例見 [image-row](../../examples/image-row.json)。

已確認原圖到期且刪檔成功後，保留 images 的原紀錄，只將 file_path 改為 null；image_id、session_id、uploaded_at、expires_at 保留。UI 可顯示「原圖已到期刪除」，辨識結果與健康建議固定快照不隨之變動，見 [到期後範例](../../examples/image-row-expired.json)。

不能只因到期就宣稱已刪除或先清空路徑。第一階段已實作：刪檔成功或確認缺檔後才清空路徑，其他失敗保留路徑記錄錯誤，下輪重試；續期／清理由同一佇列協調。

## sessions 已確認欄位

| 欄位 | 用途 |
| --- | --- |
| session_id | 本次檢查唯一 ID |
| session_version | Node 維護的資料版本，與 data_json 一起成功保存 |
| pet_id | 寵物 ID |
| species | dog／cat |
| data_json | 可恢復本次流程的完整內部檢查資料 |
| created_at | 建立時間 |
| updated_at | 最近修改時間 |

sessions 目前確認七個欄位。session_version 與 data_json 一起成功保存，讀取時將版本一併回給 UI；Node 重啟不重設已保存版本。新 session 成功建立保存時 session_version=1；SQL 型別／約束仍待設計。

一筆示意紀錄見 [session-row](../../examples/session-row.json)，使用虛構 ID／時間；data_json 為 JSON 字串，內容依現有內部 state 示範，並非正式資料表已建立或公開 API 契約。

data_json 保留影像結果、問卷及恢復所需內部資料，不是直接交付下游的公開資料包。送出時仍由彙整模組產生 session-package，再固定保存於健康建議請求。SQL 型別與完整性約束另待設計。

## health_advice_requests 已確認核心欄位

| 欄位 | 用途 |
| --- | --- |
| health_advice_request_id | 這次健康建議請求的唯一 ID |
| session_id | 來源檢查 ID |
| snapshot_json | 送出當時固定的 session-package |
| created_at | 請求建立時間 |
| request_status | 通知送達狀態，不表示健康建議已完成 |
| status | 任務狀態：processing／cancelling／cancelled／completed／failed |
| error_json | 任務 failed 時的分析錯誤 code／message；其他狀態為 null |

一筆剛保存成功、尚未發送 request 的虛構紀錄見 [health-advice-request-row](../../examples/health-advice-request-row.json)。目前確認共十欄，snapshot_json 是 JSON 字串，內容與 [session-row](../../examples/session-row.json) 的資料配對。這是內部資料表示意，不是 HTTP API 回覆，也範例快照包含 ok 照片以符合已確認的最低門檻，不表示其他缺漏已補齊。

前四項建立後固定；任務 status、error_json 與 request_status 可更新。修改 session 不改舊快照，再次正式送出建立新請求。通知狀態值與重試紀錄欄位已確認；SQL 約束仍待定；通知重試策略見下節。

## 已確認保存任務 status

health_advice_requests 增加任務 status，值沿用 UI 契約的 processing、cancelling、cancelled、completed、failed。status 表示任務進度，request_status 只表示開始分析通知是否送達，不能互相代替。

Node 保存 status 後供狀態 GET、SSE 初始狀態及重啟／重新整理恢復使用；Python 主動通知或取消回覆的狀態須經驗證，再依規則更新保存。不能只保存在 SSE 連線或瀏覽器記憶體。

資料表已於第一階段建立，任務交接程式尚未接入。轉換約束、時間紀錄及重啟後如何確認下游實際狀態，仍待確認；保存的 processing 不保證 Python 程序仍在執行。

## 任務終態固定

已確認任務 completed、failed 或 cancelled 一旦經有效確認並保存，就固定為該終態，不被晚到訊息覆寫。相同 ID／相同終態的重複通知仍依既定收件規則確認，不重複觸發 UI。晚到的 cancelling 等舊訊息不得讓任務或畫面倒退；重新分析必須使用新請求 ID。

此規則不以 HTTP 到達順序取代 Python 的完成／取消先後：取消生效前已完成仍維持 completed，不可只因較早收到取消要求就在 Node 寫 cancelled。Node 只保存經驗證的確認狀態。若收到互相矛盾的不同終態，不覆寫已確認終態，衝突回覆與對帳方式另待設計。

此為已確認原則，尚未實作。Node／Python 的原子狀態更新、其他轉換約束與錯誤回覆仍待設計。

## 已確認保存分析 error_json

health_advice_requests 增加 error_json，任務 status=failed 時保存已驗證的 error 內容（code 與可顯示 message），其他任務狀態為 null。Node 狀態 GET／SSE 在 failed 時將此內容作為公開的 error 物件回傳；資料庫的 error_json 不作為對外欄位名稱。分析狀態與錯誤須一起保存，才可確認收件及通知 UI。

error_json 是健康建議分析失敗原因，與 last_request_error 的開始分析通知傳送錯誤分開。通知失敗不寫成分析錯誤，未取得收件確認也不能把分析標記 failed。SQL 型別與約束、錯誤內容安全檢查與並行保存另待設計；尚未建立資料庫或實作。

## 新請求保存成功的初始值

以下初始值已於第一階段建表設定；建立請求與快照的應用層程式仍待第三階段：

| 欄位 | 初始值 | 意義 |
| --- | --- | --- |
| status | processing | 已進入處理流程，不保證 Python 已開始 |
| error_json | null | 尚無分析錯誤 |
| request_status | pending | 等待向 Python 發送開始分析 request |
| request_attempts | 0 | 尚未嘗試發送 |

成功保存後才發送 request。實際每次發送增加 request_attempts；取得符合既定格式的 Python 202 收件確認後，request_status 改為 delivered，任務仍為 processing，直到其他有效任務狀態更新。相同請求的去重重送不重設這些初始值、不清除既有狀態或錯誤。

## request_status 已確認值

| 值 | 意思 |
| --- | --- |
| pending | 請求與快照已保存，等待通知下游 |
| delivered | 下游回覆確認收到通知，不代表已取資料或完成健康建議 |
| failed | 最近一次通知未取得送達確認，仍可重試 |

逾時不保證下游未收到；通知重試沿用同一 health_advice_request_id，讓下游辨認重複。下游依 health_advice_request_id 去重；收件確認、去重與重試策略見下節。

## 通知重試紀錄已確認欄位

health_advice_requests 的通知紀錄使用以下三欄；與七個核心欄位（含任務 status 與 error_json）合計十欄。

| 欄位 | 用途 | 初始值 |
| --- | --- | --- |
| request_attempts | 已嘗試發送 request 的次數：Node → Python 開始健康建議分析的 HTTP request，含第一次 | 0 |
| last_request_at | 最近一次嘗試向 Python 發送開始分析 request 的時間 | null |
| last_request_error | 最近一次發送 request 的失敗原因，成功確認後清空 | null |

這裡的「通知」指 Node 向 Python 的 POST /api/health-advice-requests 發送開始分析 request，不是使用者通知、分析執行次數或 Python 回報狀態的次數。依使用者修正，計數說明使用「已嘗試發送 request 的次數」；欄位現已依後續決策改名為 request_attempts。

每次實際發送時遞增次數並記錄時間。失敗保存原因，取得下游確認後狀態為 delivered。這些更新不改快照、不建立新請求。自動／手動重試策略見下節；每次等待收件確認最多 10 秒；確認回覆格式見下節。

## 通知重試策略

2026-12-11 使用者將第三次等待由提案的 60 秒調整為 30 秒。

| 嘗試 | 時機 |
| --- | --- |
| 第一次 | 快照保存成功後立即通知 |
| 第二次 | 第一次失敗後等待 10 秒 |
| 第三次 | 第二次失敗後等待 30 秒 |

等待時間從前次失敗起算，不包含該次請求等待回覆的時間。自動最多三次，包含第一次；只重試連線、逾時或下游暫時故障，格式或權限問題先修正。仍失敗保留 failed，顯示原因，可手動再通知一次。手動每次只再嘗試一次，累計次數不歸零、沿用原健康建議請求 ID；delivered 不再自動發送。

每次通知送出後，最多等待下游收件確認 **10 秒**。這只等待對方確認收到 health_advice_request_id，不等待取得資料或產生健康建議。超過 10 秒未取得確認，視為本次通知失敗，依上述間隔重試；沿用原請求 ID。

具體錯誤分類與重啟恢復仍待定。本節是設計，未加入程式。

## 通知內容

入口通知下游時，JSON 只包含 health_advice_request_id。完整格式見 [Schema](../../../contracts/schemas/health-advice-notification.schema.json) 與 [範例](../../../contracts/examples/health-advice-notification.json)。

下游收到 ID 後，透過我們的 API 讀取該請求的固定資料包。入口 API 位址由下游設定，不放進每次通知；照片結果與問卷不在通知中重複傳送。通知重試沿用同一 ID 與內容。

已確認通知接收入口由 Python 服務提供：

```http
POST /api/health-advice-requests
```

Node 對 Python 的這個入口送出通知 JSON；Python 回傳既有收件確認格式。此 POST 位於 Python，資料讀取 GET 位於 Node；雖然兩者路徑都使用 health-advice-requests，服務位址不同，責任也不同。

本節是已確認的設計，尚未加入程式。通知接收端主機／埠號與設定名稱另待確認；接受通知回 HTTP 202 Accepted。

## 下游收件確認格式

下游接受通知後回 HTTP 202 Accepted，JSON 只回傳 health_advice_request_id，不帶 received。完整格式見 [Schema](../../../contracts/schemas/health-advice-notification-ack.schema.json) 與 [範例](../../../contracts/examples/health-advice-notification-ack.json)。

入口須取得 HTTP 202、驗證 JSON 格式，並核對回覆 ID 與本次通知的 ID 一致，才將 request_status 設為 delivered。狀態碼非 202、缺欄位、格式錯誤或 ID 不符，均不能視為已確認收件；這些情況的具體錯誤分類仍待定。收件不代表已讀取資料或健康建議已完成。

此為已確認的設計契約，通知與回覆檢查尚未接入程式；通知接收路徑與 HTTP 202 收件狀態碼已確認。

## 下游重複通知處理

下游以 health_advice_request_id 辨認同一請求；同一 ID 只建立一次健康建議任務。再次收到相同 ID 時，不重複建立任務，仍回 HTTP 202 與只包含相同 ID 的收件確認，讓入口停止通知重試。

這項規則包含前次已收件但確認回覆遺失的情況。同一 session 修改後再次正式送出會取得新的請求 ID，屬於新請求，不受舊 ID 去重影響。

此為已確認的交接行為；下游如何持久保存去重紀錄、處理同時抵達的通知與重啟恢復，仍需協調實作，不能宣稱目前已具備。收件確認格式不變。

## 資料讀取成功回覆

已確認讀取入口由 Node 提供：

```http
GET /api/health-advice-requests/{health_advice_request_id}
```

Python 將路徑中的參數替換為收到的請求 ID；使用 health_advice_request_id，不使用 session_id。這是已確認路徑，尚未實作。

下游以 health_advice_request_id 讀取時，入口回傳兩個欄位：health_advice_request_id 與 session_package。完整格式見 [Schema](../../../contracts/schemas/health-advice-request-data.schema.json) 與 [範例](../../../contracts/examples/health-advice-request-data.json)。session_package 直接引用既有資料包契約，不另造影像或問卷格式。

session_package 取自該請求建立時保存的 snapshot_json，不重新彙整目前的 session。之後修改回答或重拍，不影響舊請求的讀取內容。下游須核對回覆的請求 ID 與查詢一致；快照對應與不變性由保存／讀取流程保證，不能只靠 JSON Schema 驗證。

已確認的查詢狀態：

| 情況 | HTTP 狀態 | 回覆 |
| --- | --- | --- |
| 找到該請求且成功讀取快照 | 200 OK | health-advice-request-data 固定資料包回覆 |
| 找不到該請求 | 404 Not Found | request-error，code 為 health_advice_request_not_found |

404 沿用 [request-error Schema](../../../contracts/schemas/request-error.schema.json)，code 為 health_advice_request_not_found，message 為「找不到指定的健康建議請求。」；完整內容見 [範例](../../../contracts/examples/health-advice-request-not-found.json)。error.request_id 用於追查本次 HTTP 查詢，與 health_advice_request_id 不同。

快照保存成功後才通知下游，因此此流程不另設「資料準備中」狀態。儲存讀取失敗等伺服器故障不應冒充查無請求，具體故障規格另待定。

此為已確認設計，尚未實作 API。查無請求的錯誤內容已確認；權限與其他故障規格仍待確認。範例沿用既有完整資料包，並非送出完整度的額外規定。

## 部分資料送出與缺漏確認

最低送出門檻已確認：本次使用的資料至少有一張照片結果 status=ok，眼睛或舌像皆可。未達門檻仍可保存進度，但不建立健康建議請求、不通知 Python；達門檻後其餘缺漏仍依既定確認流程處理。這裡的 ok 是照片可判讀，不是健康正常。Node 須從已保存資料驗證，不相信 UI 自稱符合。原快照重跑亦使用該固定資料內容，不以目前 session 的照片替代。

使用者已確認允許部分資料送出，不要求左右眼、舌像及必要問卷全部完成才可送出。UI 僅在有缺漏或未成功取得觀察的項目時列出清單，讓使用者確認後繼續；例如右眼需要重拍、舌像未上傳或問卷未答。是否足夠產生健康建議，由下游判斷，入口不代替下游判定。

資料包保留目前已有結果及原本的失敗、無法判讀與回答狀態，不補猜測或將缺漏當成否定。缺漏提示不代表新增資料包欄位；正式問卷內容仍暫停設計。

已確認：照片分析或本次資料存檔仍在進行時，先不開放送出；等待正在進行的分析與存檔結束，避免固定快照漏掉即將完成的結果。處理結束後，即使部分分析失敗，仍可列出缺漏讓使用者確認後送出；不要求所有照片辨識成功。存檔失敗不能視為已成功保存，沿用先保存快照再通知的順序。

已確認：使用者按送出時，若資料無缺漏，直接保存快照並進入通知流程，不彈出額外確認。這不代表未按送出就自動提交。

看過缺漏清單後若修改答案、重拍或資料結果改變，原確認不沿用；待分析與存檔結束，再依最新資料重新檢查。仍有缺漏才再次要求確認，已無缺漏則不彈窗，使用者按送出即可繼續。最後保存的快照須對應本次檢查／確認的資料，避免使用過期清單送出其他版本；版本校驗方式另待實作設計。

這是已確認的目標流程，送出與缺漏確認 UI 尚未實作。最低門檻已確認為至少一張 status=ok；未達時的 HTTP／錯誤回覆另待定。

## 正式送出的重複處理

已確認：同一次正式送出的重複點擊或網路重試，只建立一個 health_advice_request_id 與一份固定快照；若原請求已建立，回傳原本那筆，不重複建立或覆寫快照。不能只靠停用 UI 按鈕，伺服器也須保證此行為。

使用者修改資料後再次正式送出會建立新請求與新快照；分析失敗後手動「重新分析」亦建立新請求 ID，見下節。這與通知重試不同：通知重試不建立新請求，也不重新擷取目前 session 資料。

這是已確認行為，尚未實作。同一次送出以 UI 產生的 health_advice_request_id 識別；唯一約束、原子保存及資料版本核對實作仍待設計，不因本決策擅增契約或資料表欄位。

## 送出後的分析等待畫面

使用者要求正式送出後切換到「正在分析」的 loading 畫面，並保留「中斷分析」按鈕。有缺漏時仍先完成既定缺漏確認，才進入正式送出流程；無缺漏不額外彈確認。

這是健康建議請求的等待畫面，與送出前的逐張影像辨識不同。畫面名稱不表示 Python 已實際開始運算；保存快照、通知、等待下游分析完成仍是不同階段，HTTP 202 或 delivered 只表示收件，不能當作分析完成。

已確認中斷流程：使用者按「中斷分析」後，入口向 Python 送出這次任務的取消要求，畫面先顯示「正在中斷分析」。等 Python 確認任務已停止，才返回可編輯的資料頁，保留原本照片辨識結果與問卷資料。收到取消要求不等於已停止；不能將離開 loading 畫面或中止 HTTP 等待，當成 Python 已停止。

已確認：發出取消要求後等待 10 秒，若仍未取得停止確認，維持「正在中斷分析」，並顯示「重試中斷」按鈕，不顯示「已中斷」。這個 10 秒是顯示重試選項的等待門檻，不代表 Python 已停止，也不因逾時直接返回資料頁。

已確認：按下「中斷分析」就停止這次請求後續的分析通知重試，不再安排要求 Python 開始分析的通知。已送出的通知仍可能已抵達或正在傳送，不能只因停止重試就當成已停止；此時仍按取消流程向 Python 確認任務停止。這項決策針對分析通知，不禁止「重試中斷」。

已確認：如果 Python 任務在取消生效前已完成，就當作沒有取消，保留完成狀態並照常顯示結果，不將該請求標記為已取消、不丟棄完成結果。使用者按下按鈕或送出取消要求，本身不等於取消已生效。完成與取消的先後由 Python 任務狀態判定；狀態更新如何避免同時寫入衝突仍需實作設計。

已確認取消入口由 Python 服務提供：

```http
POST /api/health-advice-requests/{health_advice_request_id}/cancel
```

Node 使用原本的 health_advice_request_id 要求取消對應任務；「重試中斷」也使用同一 ID，不建立新健康建議請求。這個路徑尚未實作；取消要求已確認 body 留空，回覆採下列既定取消結果格式。

已確認取消回覆 JSON 包含 health_advice_request_id 與 status，格式見 [Schema](../../../contracts/schemas/health-advice-cancellation-response.schema.json)，三種狀態如下：

| status | 意義與畫面行為 |
| --- | --- |
| cancelling | 尚在中斷，維持「正在中斷分析」，不能當作已停止 |
| cancelled | 已停止，返回資料頁並保留資料 |
| completed | 取消前已完成，照常顯示結果，不當作已取消 |

Node 須核對回覆 ID 與這次要求取消的 ID 相同。completed 回覆本身不含健康建議結果，結果取得方式另待設計。這三種值是取消回覆的範圍，不宣稱是完整任務狀態集合。

已確認取消回覆的 HTTP 狀態碼：

| JSON status | HTTP 狀態碼 |
| --- | --- |
| cancelling | 202 Accepted |
| cancelled | 200 OK |
| completed | 200 OK |

呼叫端須同時驗證 HTTP／JSON 狀態對應、回覆格式與請求 ID；HTTP 狀態碼不包含在 JSON Schema 本體內，須由通訊層另外檢查。202 不能當作已停止，200 亦須看 JSON 區分已取消或已完成。上述對應為已確認設計，尚未實作。

取消請求已確認空 body；其他失敗情況及重試協定細節仍待確認。失敗畫面與完成結果仍待設計；狀態回報方向見下節。

本節記錄 UI 與取消行為設計；尚未實作畫面、取消 API 或下游任務控制。

## UI 經 Node 要求取消的完整路徑

使用者已確認四項規則，尚未實作：

1. Node 提供 POST /api/health-advice-requests/{health_advice_request_id}/cancel 給 UI；收到後停止該筆開始分析 request 的後續重送，再向 Python 同名取消入口要求取消。UI 不直接呼叫 Python。
2. UI → Node 與 Node → Python 的取消要求皆使用網址中的原請求 ID，body 留空，不重送照片、問卷、快照或重複 JSON ID。
3. 重複按中斷或重試中斷仍取消同筆任務，沿用原 ID、不建立新任務或重新分析；Python 回既定 cancelling／cancelled／completed，由 Node 按既定規則保存狀態及更新 UI。不能把重送取消當成開始 request 的重送。
4. Python 若先收到取消 R1，再收到延遲的開始 R1，須記住該 ID 的取消決定，不能重新啟動分析。取消先到也必須有效，不能單因當下找不到運行中任務就遺忘取消。取消紀錄的保存／有效期、重啟恢復與晚到開始 request 的具體回覆另待設計。

UI → Node 取消入口的具體成功回覆、查無請求、原任務已失敗時的回覆與並行控制仍待逐項確認；不因此擅改既定 Python 取消回覆三態契約。

## Python 主動回報狀態

使用者選擇由 Python 主動透過 HTTP 通知 Node，回報稍後才確定的任務狀態；不採先前提出的 Node 每 2 秒向 Python 定時查詢方案。例如取消要求先回 cancelling，Python 確認停止後，再主動回報 cancelled；若取消生效前已完成，依既定規則回報完成，不視為已取消。

主動回報與取消 POST 的當次 HTTP 回覆是不同次通訊。Node 必須收到並驗證狀態通知，才能更新自己保存的任務狀態；Node 向 UI 的方向已確認採主動通知（見下節）；具體瀏覽器通知技術仍待選定。

已確認回報接收入口由 Node 提供：

```http
POST /api/health-advice-requests/{health_advice_request_id}/status
```

Python 使用原健康建議請求 ID 向此入口回報已取消或已完成；此入口只更新狀態，不建立新健康建議任務。與 Python 的取消入口分屬兩個服務。

已確認通知 JSON 包含 health_advice_request_id 與 status，格式見 [Schema](../../../contracts/schemas/health-advice-status-notification.schema.json) 與 [已取消](../../../contracts/examples/health-advice-status-cancelled.json)／[已完成](../../../contracts/examples/health-advice-status-completed.json) 範例。

主動通知 status 已確認為 cancelled／completed／failed：cancelled 確認停止並返回資料頁，completed 表示分析完成（結果交付暫緩），failed 表示 Python 分析本身失敗。Node 收到 failed 後結束 loading、顯示失敗提示，保留原照片辨識結果與問卷，見 [失敗範例](../../../contracts/examples/health-advice-status-failed.json)。

Node 須核對 JSON 與網址的請求 ID 相同。failed 與「通知未確認」是不同情況：後者不能將已完成的分析改為 failed。此通知不含健康建議結果；failed 通知必須帶 error 物件，內含非空 code 與 message；其他狀態不帶 error。已確認範例為 code: analysis_failed、message:「健康建議分析失敗，請稍後再試。」。code 供程式辨識，message 可顯示給使用者，不含 Python 原始錯誤堆疊；完整錯誤代碼表另待確認；分析失敗後的重跑原則見下節。取消 POST 的回覆狀態不因本次新增而改變。

已確認 Node 驗證並保存狀態成功後，回 HTTP 200 OK，JSON 僅包含原 health_advice_request_id，見 [Schema](../../../contracts/schemas/health-advice-status-ack.schema.json) 與 [範例](../../../contracts/examples/health-advice-status-ack.json)。Python 須核對 HTTP 200、JSON 格式及 ID 相同，才視為這次狀態通知已交付。未保存成功不能回成功收件。

已確認狀態通知重送規則：Python 每次最多等待 Node 收件確認 10 秒；第一次未取得確認後等 10 秒再送，第二次仍失敗後等 30 秒再送，自動最多三次（含第一次）。等待間隔自前次失敗起算，重送沿用相同 health_advice_request_id 與 status，不重新分析、不產生新請求。

Node 對同一請求 ID、同一狀態的重複通知，不重複觸發畫面切換；若該狀態已成功保存，仍回 HTTP 200 與原 ID 的收件確認。不同狀態並非此處的重複通知，已確認終態不可覆寫；矛盾終態的衝突回覆與對帳方式另待設計。

已確認：三次狀態通知仍未取得 Node 收件確認時，Python 保留原結果與「通知未確認」紀錄，之後可補送相同請求 ID 與狀態，不重新分析、不建立新請求。此規則亦保留已取消的任務狀態。通知未確認不等於任務失敗，不能將已完成任務改成分析失敗；Node 也可能已保存，只是確認回覆未抵達。

此為已確認行為，尚未實作。補送觸發時機、保存方式、具體可重試錯誤、去重保存方式與結果交付仍待確認。本節是已確認的通訊方向，尚未實作。

## Session 資料版本核對

保留固定 session_id，另用 session_version 表示資料修改版本，不是送出次數。Node 維護版本，相關照片結果或問卷變動時更新，UI 讀取資料時取得版本，按送出時自動帶回；使用者不填寫、UI 不自行猜測版本。

一般送出 source.use_previous_snapshot=false，帶 session_id 與 session_version。新請求建立前，Node 核對版本一致才保存目前資料快照；不一致先不建立請求，更新 UI 並重檢缺漏，仍有缺漏才確認。版本是目前資料的核對值，不表示每一版完整資料都永久保存；本設計仍採送出請求時固定保存快照。

已確認新請求的 session_version 過期時回 HTTP 409 Conflict，不建立請求；UI 取得最新資料、重新檢查缺漏，讓使用者看過更新後再按送出，不自動換成新版本重送。原請求已保存的相同建立內容重試仍優先回原請求，不因目前 session 更新就誤判過期。版本衝突 code／message 見本文件四種拒絕回覆表。

已確認版本遞增規則：照片結果或問卷內容實際改變且保存成功時，session_version 才加一；讀取、重新整理、重複保存相同內容及重試健康建議分析不增加版本。保存失敗不增加版本，內容與版本須一起成功保存。

建立來源 Schema 使用 session_version 正整數，已確認新 session 成功建立保存時從 1 開始；相關內容實際變動且保存成功後才依序變為 2、3……。一次保存的內容比對範圍、UI 回覆位置及其他回覆細節仍待逐項確認；版本衝突 JSON 見下方四種拒絕回覆表。版本不加入每張照片、每個答案或 session-package，不擅改既有快照內容。session_version 已確認放在 sessions 表；SQL 約束另待設計。

## UI 建立健康建議請求入口

已確認由 Node 提供：

```http
POST /api/health-advice-requests
```

UI 在送出前產生 health_advice_request_id，Node 接受這個 ID，驗證並保存固定快照與請求後，再以同一 ID 通知 Python。一般送出與重試健康建議分析共用入口；Python 的同名 POST 屬於不同服務，僅接收分析通知，不負責替 UI 建立入口請求。

### 建立 JSON 與資料來源

完整格式見 [Schema](../../../contracts/schemas/health-advice-create-request.schema.json)，外層只含 health_advice_request_id 與 source：

| source.use_previous_snapshot | 必填來源欄位 | Node 取資料方式 |
| --- | --- | --- |
| false | session_id、session_version | 核對目前版本，保存一份新固定快照；見 [一般送出](../../../contracts/examples/health-advice-create-session.json) |
| true | health_advice_request_id | 取失敗來源請求的固定快照內容；見 [原快照重跑](../../../contracts/examples/health-advice-create-snapshot.json) |

true／false 為 JSON boolean，不接受字串或省略。兩種來源欄位不可混用；true 不帶 session_id 或 session_version。外層 ID 是這次新請求，source 內 ID 是舊失敗請求，Node 須驗證新舊不同與來源資格。UI 不上傳整份資料包，Node 讀取已保存內容。

舊 submission_id 已合併進 health_advice_request_id，舊 source.type 已改為 use_previous_snapshot；新版 Schema 不接受這兩個舊欄位。JSON Schema 的 type 關鍵字仍是正常的格式定義，不是來源欄位。

### 請求 ID 與重複送出

health_advice_request_id 由 UI 在每次刻意正式送出或手動重試健康建議分析前產生。同次重複點擊、網路重送或通知重試沿用相同 ID 與建立內容。新一次正式送出或手動重試分析換新 ID；資料未改而重試分析時，session_version 不因此增加。

Node 對已成功保存的相同 ID／相同建立內容回原請求，不重建任務、不重新讀目前 session 產生新快照；即使 session 後來更新也不影響。相同 ID 帶不同建立內容回 409 Conflict，不建立或覆寫原請求。資料一致的比對範圍、ID 格式、唯一約束、保存與重啟恢復仍待細定；ID 不是權限憑證。

### 成功回覆與 HTTP 狀態

Node 保存快照與請求成功後，JSON 只回原 health_advice_request_id，見 [Schema](../../../contracts/schemas/health-advice-create-response.schema.json) 與 [範例](../../../contracts/examples/health-advice-create-response.json)。UI 核對回覆 ID 與本次送出的 ID 一致。這個回覆不等待 Python 收件，也不代表分析完成；ID 已由 UI 產生本身更不能代表保存成功。

| 情況 | HTTP 狀態碼 | 回覆 |
| --- | --- | --- |
| 第一次成功保存請求與快照 | 201 Created | 原 health_advice_request_id |
| 同次重試，取回已保存原請求 | 200 OK | 原 health_advice_request_id |
| 同一 ID 帶不同建立內容 | 409 Conflict | 錯誤內容另待確認 |

UI 對 201／200 延續等待與狀態恢復流程，不因 200 重建任務，亦不能把 200 視為分析仍在進行的證明。

已確認重新整理時恢復原請求，不建立新請求、不重新分析：仍在分析則繼續等待，正在中斷則維持「正在中斷分析」，已完成或失敗則顯示對應狀態。已確認取消仍依既定規則返回資料頁，保留原資料。恢復時須取得服務端已保存的狀態，不把 UI 本機記錄當成任務仍在執行的證明；讀取狀態的契約、請求 ID 恢復與 UI 更新機制另待設計。結果頁分工及報告交付仍暫緩。

以上契約與行為已確認，但 API、版本維護與保存去重尚未實作。四種拒絕回覆已定；內容比對範圍、其他衝突錯誤、缺漏確認綁定及儲存細節仍待設計。

## 下游分析失敗後的手動重新分析

使用者已確認 Python 健康建議分析失敗後，不自動重新執行分析。UI 顯示失敗原因並提供「重新分析」，由使用者按下後才啟動下一次分析；原照片辨識結果與問卷保留。

此規則針對下游分析本身，與狀態通知／分析通知的傳送失敗重試分開，既定通知自動重送規則仍沿用。它不改變既有逐張影像模型的內部重試設定。

已確認：每次手動「重新分析」建立新的 health_advice_request_id，舊請求保留失敗紀錄，不將舊失敗狀態覆寫成新分析。這是新的一次分析，避免 Python 將其當成舊請求的重複通知而去重。資料是否修改不影響本項新 ID 規則。

同一次重新分析操作的重複點擊／網路重試，仍須遵守既定去重原則，不能每次 HTTP 重送就建立新請求。通知重送也仍沿用該次新 ID。

已確認：「重新分析」沿用失敗那次請求的固定 snapshot_json；建立新請求 ID，但資料包內容與來源失敗請求的快照相同，不重新彙整目前 session。即使目前 session 已有修改，也不能默默套用到這次重跑。

如果使用者要修改答案或重拍，先返回資料頁，修改後按「完成並送出」，依既定規則檢查最新資料及缺漏，建立使用更新資料的新請求。原失敗快照不變。

已確認：重新分析直接當成一筆新的健康建議請求，沿用一般建立請求流程，不另設 /retry 入口。差別僅在資料來源：一般送出採目前 session 資料，重新分析採失敗那次的固定快照；UI 先產生新 ID，後續保存與通知 Python 使用同一流程。

本節為已確認設計，尚未實作。建立請求 source 格式已確認，health_advice_request_id 合併去重識別已確認；其他建立參數與去重保存細節仍待確認。先前提出的 /retry 路徑不採用。

## UI 讀取 Node 已保存的狀態

已確認由 Node 提供：

```http
GET /api/health-advice-requests/{health_advice_request_id}/status
```

UI 以原請求 ID 讀取 Node 已保存的狀態，供重新整理後恢復原畫面。這個 GET 不建立請求、不觸發健康建議分析，也不要求 Node 定時查詢 Python。Python 主動回報仍使用相同路徑的 POST，兩者方法與呼叫方不同。

已確認成功回覆包含 health_advice_request_id 與 status，格式見 [Schema](../../../contracts/schemas/health-advice-status-response.schema.json)：

| status | 意義 |
| --- | --- |
| processing | 處理中，包含等待通知及下游分析，不保證 Python 已開始運算 |
| cancelling | 正在中斷，尚未確認停止 |
| cancelled | 已確認取消 |
| completed | 分析完成，不代表報告已交付或顯示 |
| failed | 下游分析本身失敗，不是通知未確認 |

任務 status 與通知 request_status 分開：通知傳送失敗不能直接變成任務 failed。UI 須核對回覆 ID 與查詢 ID 相同。這五態僅補充 Node → UI 的讀取契約，不擴大 Python → Node 的主動通知範圍。

已確認 GET 回覆 status=failed 時必須帶 error，沿用 Python 主動通知中已保存的 code 與可顯示 message；其他狀態不帶 error。這讓重新整理後仍能顯示原失敗原因。不是每次查詢重新產生錯誤，也不回傳 Python 原始錯誤堆疊。GET 本身查詢失敗的錯誤與任務 failed 仍是不同層次。

已確認狀態查詢找到請求並成功讀取時回 HTTP 200 OK，包含任務 status=failed 的情況：這表示查詢成功，不是分析成功。找不到請求回 HTTP 404 Not Found，沿用既有 request-error 格式，code=health_advice_request_not_found、message=「找不到指定的健康建議請求。」、request_id 追查本次 HTTP 查詢，見 [錯誤範例](../../../contracts/examples/health-advice-request-not-found.json)。

此入口尚未實作。儲存讀取故障等其他錯誤仍待確認；UI 後續更新方向見下節；不能把讀取故障冒充查無請求。

## Node 主動更新 UI

已確認 Node 保存任務新狀態成功後，主動通知目前開著的 UI，讓等待／中斷畫面隨狀態更新。UI 不需要手動重新整理，也不採持續定時查詢作為正常更新方式。此方向同時適用取消後的狀態回報及正常完成／失敗回報。

重新整理或斷線重連時，UI 再以既定 GET /api/health-advice-requests/{health_advice_request_id}/status 讀取最新已保存狀態，以補回斷線期間漏掉的變化。不因重新連線建立新任務，不把連線中斷當作分析停止或失敗。

必須先保存狀態再通知 UI；資料庫中的狀態仍為恢復依據，不能只靠即時訊息保存任務結果。已確認即時通知的 JSON 內容直接沿用 [health-advice-status-response](../../../contracts/schemas/health-advice-status-response.schema.json)，不另定另一套狀態格式：health_advice_request_id 加 status，僅 failed 帶已保存的 error。UI 主動查詢與收到通知使用相同內容驗證與畫面處理，並核對請求 ID。

只共用 JSON 資料內容，SSE 的事件名稱與封裝見下節，其他連線控制另待細定；這亦不改動 Python → Node 主動通知的三態契約。已確認 Node → UI 使用 SSE（Server-Sent Events），讓 UI 建立持續的 HTTP 連線接收狀態更新；送出與中斷操作仍走一般 HTTP API。SSE 只負責 Node 到 UI 的通知，不改變 Python → Node 的 HTTP POST 回報。

SSE 的 JSON 資料內容沿用 health-advice-status-response，傳輸回應為 text/event-stream，不把整條事件串流當成單份 JSON 回覆。參考 [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events)。SSE 訂閱入口已確認，見下節；事件名稱與封裝見下節；讀取與訂閱的先後一致性及重連處理仍待確認。尚未實作。

## SSE 訂閱入口

已確認由 Node 提供：

```http
GET /api/health-advice-requests/{health_advice_request_id}/events
```

UI 以請求 ID 建立 SSE 連線，只訂閱該筆任務狀態變化，不建立請求、不要求重新分析。JSON 事件資料沿用 health-advice-status-response，僅 failed 帶 error；不另造狀態格式。

已確認每次 SSE 連線成功（初次或重連）後，Node 立即傳送該請求目前已保存的狀態，再持續傳送後續變化。即使任務在連線建立前已完成或取消，UI 也能從第一則狀態得知，不等待下一次變化。不要求回放所有中間狀態，歷史回放與事件序號不因本決策定案。

已確認 UI 收到 completed、failed 或 cancelled 並更新畫面後，主動關閉該請求的 SSE 訂閱，不再自動重連。processing 與 cancelling 繼續保持連線。若連線後第一則目前狀態已是終態，亦依同一規則更新後關閉；之後重新整理仍可讀取已保存狀態，不重新分析。

這是 UI 收到並處理終態後的關閉，不可把單純斷線或伺服器結束串流當作已完成／已取消；未收到終態前的斷線仍依重連恢復設計處理。

已確認分析尚未終止時 SSE 斷線，UI 保留原「正在分析」或「正在中斷分析」畫面，旁邊顯示「連線中斷，正在重新連線。」。不把斷線當作分析失敗，不建立新請求；重連後依 Node 傳來的目前已保存狀態更新畫面。只有收到有效狀態才更新任務結果，不根據連線錯誤推斷 Python 任務狀態。

已確認初次狀態與後續狀態更新都使用 event: status；data 放符合 health-advice-status-response 的 JSON，每則事件以空白行結束，見 [SSE 範例](../../../contracts/examples/health-advice-status-event.sse)。UI 依 status 事件接收並解析 JSON，再核對請求 ID 與資料格式。事件名稱不是資料內的任務 status 欄位，JSON 欄位不因此增加。

此入口尚未實作。認證與查無請求處理、首次讀取與訂閱的並行一致性仍待確認；須避免先送新狀態後又送舊狀態造成 UI 倒退。

## 同次檢查的進行中請求限制

已確認同一 session_id 同時只允許一筆進行中的健康建議分析。原請求還在等待、分析或中斷時，不建立另一筆不同 ID 的請求；原請求完成、分析失敗或確認取消後，才允許下一次正式送出。原快照重跑也須檢查該來源 session 是否已有進行中請求。

同一 ID／相同建立內容的網路重試是取回原請求，不是另一筆，仍依既定規則回原請求。兩個分頁同時建立不同 ID 時，伺服器也須保證限制，不能只靠 UI 按鈕。通知失敗或取消等待逾時不表示任務已終止，不直接據此釋放限制。

此為已確認規則，尚未實作。進行中狀態的保存方式、並行約束、拒絕新請求的 HTTP／錯誤內容見下方四種拒絕回覆表，無法確認狀態時的恢復方式另待設計。

## 結果 UI 與報告交付暫緩

使用者目前只要求整體操作看起來連貫，暫不決定結果 UI 由誰提供、是否跳頁或嵌入，以及報告內容如何交付。先前「Node 向 Python 讀取結果」與「下游提供結果頁」均為提案，未定案；不因此建立結果 API 或 UI 契約。completed 表示分析完成，不宣稱已取得或顯示報告。

## 下一步待確認

- 核心欄位已確認；SQL 型別／約束與重啟恢復仍待決定。
- 請求 ID 合併去重與 session_version 核對已確認；四種拒絕回覆已定；內容比對範圍、其他衝突錯誤、唯一約束與原子保存實作仍待設計。
- 通知接收服務的主機／埠號、錯誤分類、認證與讀取權限；POST 路徑已確認。
- 資料讀取 API 的其他故障規格；路徑、200 成功及 404 錯誤內容已確認。
- 部分資料送出已確認；最低門檻已定至少一張 status=ok；分析或存檔中先不開放送出，資料變動後重檢，僅有缺漏才確認。
- SQLite 位置已定 data/ai-pet.sqlite；舊 session JSON 已定不遷移、切換時移除；Node 驅動與新資料庫備份方式仍待定。
- 已確認送出後顯示「正在分析」與「中斷分析」按鈕；取消效果與返回資料頁流程已確認；取消等待 10 秒後顯示重試按鈕已確認；取消前已完成則照常顯示結果；取消協定、其他失敗情況、狀態更新並行控制、完成結果與狀態回傳仍待定。

三張表職責已確認，sessions／health_advice_requests 欄位及 images 欄位設計進度分述如上；此文件不擅自增加其他欄位、不建立資料庫、不改既有資料。通知、收件確認與資料讀取成功回覆已補 Schema 與範例；通知 POST 與資料讀取 GET 路徑已確認；通知成功狀態碼已確認為 202；錯誤及權限仍待確認。


## 取消回覆與 Python 重啟後的行為（已確認，尚未實作）

UI 向 Node 的取消 POST 回覆沿用 health-advice-status-response，包含 health_advice_request_id 與 status；failed 必須附原已保存的 error。Node 若已保存 completed、cancelled 或 failed，直接回該終態，不再向 Python 發送取消，不覆寫原結果或錯誤。Python → Node 的取消回覆仍沿用原本三態 Schema，不增加 failed。

Node 回 UI 的 HTTP 對應：cancelling 回 202 Accepted；cancelled、completed、failed 回 200 OK；Node 查無請求回 404 Not Found，沿用 health_advice_request_not_found 的 request-error。202 只代表正在中斷，UI 繼續等待確認；此取消回覆不使用 processing。Python 無法連線等取消操作錯誤的回覆仍待確認，不能冒充 cancelled。

Python 必須持久保存已取消的請求 ID，重啟後仍不得因晚到或重送的開始 request 而啟動該任務；具體保存方式由下游實作，紀錄保留期限尚未定案。對已取消 ID 收到的開始 request，仍回 202 與僅含原 health_advice_request_id 的既定收件確認，表示收到 request，不表示開始執行；並以既定狀態回報入口主動通知 Node cancelled，沿用既定通知重送規則。

## 建立健康建議請求的四種拒絕回覆（已確認，尚未實作）

UI → Node 的 POST /api/health-advice-requests 使用既有 request-error Schema。各錯誤範例中的 request_id 是本次 HTTP 操作追查 ID，不是 health_advice_request_id。

| HTTP | error.code | error.message | UI 行為 |
| --- | --- | --- | --- |
| 409 | session_version_conflict | 資料已更新，請確認最新內容後重新送出。 | 更新資料並重檢缺漏，使用者檢視後再送，不自動送新版。 |
| 409 | health_advice_request_in_progress | 本次檢查已有分析進行中。 | 不建立第二筆請求。 |
| 422 | usable_image_required | 請先完成至少一張可判讀的照片辨識。 | 保留進度，完成至少一張 ok 照片結果後才能送出。 |
| 409 | health_advice_request_id_conflict | 送出內容與原請求不一致，請確認後再試。 | 保留原請求，不覆寫、不自動換 ID 重送。 |

這四種拒絕均不建立新請求、不通知 Python。相同請求 ID／相同建立內容仍回原請求，不因後來版本更新或目前已有進行中任務而拒絕原請求重試。多個拒絕條件同時成立時，依下方已確認的建立檢查順序處理。

## 建立請求的資料來源錯誤（已確認，尚未實作）

UI → Node 的 POST /api/health-advice-requests 沿用 request-error，不新增 Schema；error.request_id 為 HTTP 操作追查 ID。

| 情況 | HTTP | error.code | error.message | UI 行為 |
| --- | --- | --- | --- | --- |
| JSON 缺欄位或型別錯誤 | 400 | invalid_request | 送出資料格式有誤，請重新整理後再試。 | 保留填答，顯示錯誤。 |
| 一般送出找不到 session | 404 | session_not_found | 找不到本次檢查資料。 | 停止送出。 |
| 使用舊快照重試但找不到來源請求 | 404 | health_advice_request_not_found | 找不到指定的健康建議請求。 | 停止重試，沿用既有錯誤範例。 |
| 使用舊快照重試但來源不是 failed | 409 | source_request_not_failed | 此請求不是分析失敗狀態，無法使用失敗重試。 | 使用者可返回資料頁一般送出，不自動更換來源。 |

這四種錯誤均不建立新請求、不通知 Python。use_previous_snapshot=true 只允許來源為 failed 的健康建議請求；已完成、已取消或要採用修改後資料時，由資料頁一般送出。多個錯誤同時成立依下方已確認的建立檢查順序處理；相同 ID／相同建立內容取回已保存原請求的規則不變。

## 建立請求的檢查順序（已確認，尚未實作）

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

四種情況均不呼叫該張照片的 AI 辨識，不留下看似保存成功的照片紀錄，其他已成功照片保留。模糊、太暗仍進入照片品質判讀並由辨識結果提供重拍提示，不作為上述檔案格式錯誤。這是目標設計；第一階段已實作原圖保存與完整解碼，檔案／SQL 保存補償見 STORAGE。

## 已保存照片的辨識重試（第二階段已實作）

1. 原圖保存成功後若 AI 辨識失敗，保留原圖，該張結果記為 processing_failed；observations=null，error 保存該張失敗原因，其他成功照片不受影響。沿用 image-analysis-result 的既有失敗語意，不將 AI 故障混成檔案保存失敗。
2. 採手動「重試照片辨識」，不自動重複呼叫 AI。重試讀取已保存且未到期的原圖，沿用同一 image_id；到期仍依既定規則要求重新上傳，成功讀取原圖的續期規則不變。
3. 重試期間保留原結果，不先清空畫面；收到並成功保存新結果後才更新。新結果實際改變且保存成功時，session_version 才加一；已建立健康建議請求的固定快照不變。AI 完成但保存失敗時，不將新結果冒充已保存成功。
4. 同一張照片同時只執行一次辨識，UI 執行中停用該張重試按鈕，後端亦須阻止重複執行。具體拒絕回覆、重試 API、逾時及服務重啟恢復仍待設計。

本輪僅確認行為；不增加 SQLite 表或任務欄位，不修改現有結果 Schema，不宣稱已實作保存原圖重試。既有「照片辨識／保存進行中不開放送出健康建議分析」規則繼續適用。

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

## 2026-12-12 第一階段實作範圍

SQLite 三表、版本、原圖驗證保存、讀取續期與清理已實作；照片操作狀態重啟恢復已有儲存基礎。照片獨立重試／操作狀態路由、60 秒手動重試流程尚待第二階段；下游快照建立、通知、取消、狀態與 SSE 尚待第三階段。本文其餘「尚未實作」描述須依此範圍判讀，不把已建表等同整個交接已完成。

## 2026-12-12 第二階段現況

單張保存原圖重試、操作狀態查詢、60 秒模型逾時且不自動重送、照片期間並行填答及重新整理／重啟恢復已實作。新增 UI 專用 photos 投影，固定下游資料包格式不變。實際介面、保存邊界與初次雙眼進度以 [照片辨識與恢復](../../spec/photo-analysis.md) 為準；本文件先前關於照片 API 待實作的段落已由此現況取代。健康建議建立、Python 通知／取消／回報及 SSE 仍待第三階段。
