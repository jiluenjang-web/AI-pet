# 操作與狀態流程

更新：2026-12-10。狀態：已確認流程與目前原型；正式問卷設計仍暫停。

## 1. 先確認 general

目前畫面只收寵物 ID 與物種，伺服器建立 session_id，物種另外保存為 general 回答。species 只允許 dog／cat，照片分析前必填。身高、體重、生日等未知不阻擋分析，但這些正式題目目前尚未加入。

已確認的產品方向是已有資料先帶入供確認；目前尚未建立持久寵物基本資料庫，因此不是完整的 profile 功能。不把整份 general 問卷直接交給看圖模型。

## 2. 上傳與分析

- 左右眼各一張，預覽後由使用者填選寵物本身的 left／right，不靠檔案順序猜側別。
- 舌像一張，不使用眼睛 view。
- 眼睛或舌像可先做其中一項，不必等兩部位齊全。
- 示範模式明確標示固定結果，不判讀照片；真實模式會把照片送到 Google，金鑰與模型設定完整才開放。
- 每張有自己的 image_id 與分析 meta；同檔重新分析有新的 request_id。更換檔案使用新 image_id。

## 3. 照片狀態

| status | UI 動作 | observations | error |
| --- | --- | --- | --- |
| ok | 顯示可用觀察，個別特徵仍可 unknown | 各部位的完整特徵 | null |
| retake_required | 依提示換照片，可只更新該張 | null | null |
| unable_to_assess | 說明沒有可用觀察，可換角度／光線 | null | null |
| processing_failed | 重新分析，不把系統故障當拍攝問題 | null | 代碼與訊息 |

完整狀態與 overall 對應以 [契約語意](../contracts/README.md) 為準。ok／good 不代表健康正常，空問卷或未知也不代表正常。

## 4. 單張更新

已有兩眼結果後，可只送一側；另一眼保留。新結果依側別取代目前結果，舌像則取代舊舌照。未採用的舊照片不混入目前資料包。

目前沒有保存照片 bytes。重新開頁雖可恢復結果，但重試要重新選圖。尚未點分析的新預覽，不會取代已保存結果。

## 5. 條件追問

已確認的規格方向：固定題庫與規則，根據 observed、飼主關切與已答內容選題；unknown 本身不啟動外觀追問。使用者原始回答與照片觀察分開，不互相改寫。

目前實作只有眼睛 redness 與舌像 dark_pigmentation 的 baseline 示範題，沒有完整關切題、全身題或正式規則表。畫面逐題標示流程示範。

追問模組選題，UI 顯示與收答；同題同對象去重，不同眼或特徵對象可以分問。同一具體問題重顯沿用 instance ID。目前 ID 由 session、image_id 與示範特徵生成。

answered、unknown、skipped 均不自動重問，但已答紀錄可修改；not_asked 由流程紀錄，不能由 UI 自行宣稱。待問題目清單 questions=[] 表示目前無待問，不能當作資料完整。

照片換新或不再觸發示範題時，相關已答內容移至本機 answer_archive，不再出現在目前 package。

## 6. 彙整、恢復與交接

本次資料以 pet_id/session_id 配對，image_results 與 questionnaire_responses 分開保留。資料尚未齊全也能保存和下載，由下游自行決定能否繼續推論。

目前可下載 JSON，沒有自動後送。下游還在設計；不把「下載成功」描述為「對方已接收」。儲存及傳輸細節見 [API](API.md) 與 [開發說明](DEVELOPMENT.md)。
