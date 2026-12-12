# 待決與後續工作

更新：2026-12-10。狀態：未完成／暫行選擇清單；不虛構負責人、期限或下游入口。

## 目前已能操作

general 確認物種、左右眼與舌像上傳、逐張結果及重試、固定示範追問、答案修改與保存、恢復和 JSON 下載。正式功能範圍見 [WORKFLOW](WORKFLOW.md)。

## 使用者明確暫緩

正式 general 問卷內容、完整追問題庫與觸發表。之後恢復設計時再確認基本資料／本次狀況的題目與必填；不因五種題型已支援，就把示範題當已驗證問卷。

## 下游仍在設計

已確認入口 Node 與下游 Python 採兩個獨立服務，同機透過 HTTP／JSON 溝通；埠號、API 路徑、認證與 Python 框架仍待定，尚未實作。

目前交付 [session-package](../contracts/schemas/session-package.schema.json)，尚無對方接收 API、認證或收件確認。已選定完成送出後通知 health_advice_request_id，由下游透過 API 讀固定快照；尚未實作。詳細設計與待決見 [健康建議交接](HEALTH-ADVICE-HANDOFF.md)。

## 現有暫行做法，尚非正式產品定案

| 項目 | 目前可跑方式 | 還需決定 |
| --- | --- | --- |
| 上傳 | metadata＋image:<id> 的 multipart | 正式綁定規範、限制與對外相容性 |
| 單張補件 | 同 API 與保留側組合後驗證 | 獨立補件契約、版本與並行策略 |
| 保存 | SQLite 三表、session 版本、原圖保存／讀取續期與清理 | 第一階段已完成；帳號隔離、備份與下游交接待後續 |
| 追問 | 兩種特徵的固定示範題 | 完整規則、飼主關切與跨題觸發 |
| 題目對象 | image_id＋示範特徵產生 instance | 通用 target 結構與區域多對象 |
| 題目限制 | 只使用伺服器自有題目 constraints | 可設定題庫的限制白名單與完整驗證 |
| 物種 | session、general 回答與照片輸入 | 交付結果是否需要物種快照 |
| 格式版本 | 已有問卷版本，無新共用 schema_version | 命名、演進與相容策略 |

## 視覺規格與驗證缺口

- 入鏡但無法定位區域、部分特徵可判讀與品質旗標的邊界規則。
- FEATURES 的定義需專業審閱；目前程式提示詞尚未逐項涵蓋研究表所有排除條件。
- 真實 Gemini 帳號可用性、模型版本與輸出穩定度應在實際環境驗證；流程測試替身不能替代。
- 標註照片、顏色基準、天然色素與犬貓差異、標註者一致性及模型效果評估。

## 文件維護

目前文件已分題整理；契約變更要同步範例與驗證，不把新規格只寫在聊天或程式註解。使用者的 Desktop Excalidraw 圖與 repo 架構圖需對照維護，不能互相覆蓋。

目前建立契約已合併為 UI 產生的 health_advice_request_id，source.use_previous_snapshot 區分目前 session 與原快照；一般送出核對 session_version。Schema 已同步，版本初始／更新與儲存約束已於第一階段完成，健康建議交接執行程式仍待完成。

原圖現行政策：上傳保存成功後 30 天，每次成功讀取未到期原圖重設 expires_at 為讀取後 30 天，uploaded_at 不變；結果與快照保留。重拍新 ID、不覆寫舊圖；刪檔失敗保留路徑、記錯誤，下輪再試。讀取與清理協調、SQL 約束與保存已於第一階段實作，見 [保存實作](STORAGE.md)。

資料庫已確認新增第三張 images 表，每張上傳原圖一筆，管理檔案位置與期限；與 sessions、health_advice_requests 共存 data/ai-pet.sqlite。images 五個基本欄位已定：image_id、session_id、file_path、uploaded_at、expires_at；識別已定 session_id + image_id，同組不同內容不得覆寫；SQL 約束、三表與原圖清理已於第一階段實作；完整下游交接尚未接入。

## 2026-12-12 實作階段

第一階段已完成：SQLite 三表、session_version、原圖驗證保存、HTTP 讀圖續期、啟動／每小時清理與舊 session JSON 移除。第二階段待完成：保存原圖重試 API／UI、照片狀態查詢、60 秒逾時與手動重試、辨識期間並行編輯。第三階段待完成：健康建議快照建立、Python 通知／取消／回報及 SSE；測試替身不取代下游健康建議實作。例行 SQL／函式拆分等技術細節由 Agent 處理，只有流程、分工或契約變更才再提決策。
