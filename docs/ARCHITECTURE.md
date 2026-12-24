# 模組架構

## 第三階段交接模組（已接入）

```mermaid
flowchart LR
    UI["public/health-advice.js"] -->|"POST health-advice-create-request"| Node["src/health-advice/service.mjs"]
    Node -->|"201/200 health-advice-create-response"| UI
    Node -->|"同交易：請求、快照與來源"| DB[("SQLite 三表")]
    Node -->|"POST health-advice-notification"| Python["獨立 Python 下游
附 tools/mock-health-advice.py 測試工具"]
    Python -->|"202 health-advice-notification-ack"| Node
    Python -->|"GET ID：health-advice-request-data"| Node
    Python -->|"POST health-advice-status-notification"| Node
    Node -->|"200 health-advice-status-ack"| Python
    Node -->|"SSE status：health-advice-status-response
delivery：health-advice-delivery-response"| UI
    UI -->|"POST cancel：空 body"| Node
    Node -->|"POST cancel：空 body"| Python
    Python -->|"health-advice-cancellation-response"| Node
```

Node 以既有 server.mjs 暴露 API；SQLite 與服務端處理集中在 health-advice/service.mjs。完整端點、回覆碼與取消語意見 [交接實作](HEALTH-ADVICE.md)。Python 測試工具不產生健康報告，正式下游尚未接入。


更新：2026-12-13。狀態：目前實作與已確認責任邊界。總覽中的虛線保留正式健康推論未接入的邊界；第三階段 HTTP 交接已接入，見上圖。
https://excalidraw.com/#room=a7a60da56e7ef8e462ce,GvdIXK8K2gL1yhRBoU6sYw

## 職責與交接

```mermaid
flowchart TB
    UI["UI：public/
確認物種、選照片、顯示題目與結果"]
    Server["API 入口：src/server.mjs"]
    Vision["影像：src/vision/
眼睛八項／舌像十九項
逐張品質與外觀"]
    Provider["Gemini／Groq 或固定示範來源"]
    Select["選題：questionnaire/selection
目前只有明確標示的示範規則"]
    Answer["回答：questionnaire/answers
依伺服器原題驗證"]
    Aggregate["彙整：session/aggregate
保留各模組資料，不推論"]
    Storage[("保存：session/storage
SQLite data/ai-pet.sqlite")]
    Next["後續模組：仍在設計
多模態整合與知識推論"]
    UI -->|"建立檢查／上傳／回答"| Server
    Server -->|"照片 metadata 與檔案"| Vision
    Vision -->|"內部模型輸出規格"| Provider
    Provider -->|"模型原始 JSON"| Vision
    Vision -->|"image-analysis-result"| Aggregate
    Aggregate -->|"目前影像結果與回答"| Select
    Select -->|"question-set"| Server
    Server -->|"結果與待問題目"| UI
    UI -->|"questionnaire-response"| Server
    Server --> Answer
    Answer --> Aggregate
    Aggregate -->|"內部 state／session_version"| Storage
    Storage -->|"恢復／下載"| Server
    Aggregate -.->|"未串接：交付契約已定"| Next
```

圖上的名稱是交換資料的契約，不是每個模組各自獨立的伺服器。現在只有一個 Node HTTP 服務，模組間主要是 JavaScript 函式呼叫。真正對外的入口見 [API](API.md)，正式資料形狀見 [契約](../contracts/README.md)。

## 程式對應

| 位置 | 責任 |
| --- | --- |
| public/ | 操作、預覽、顯示、收答；不自行推論健康狀態 |
| src/server.mjs | 路由、multipart、配對檢查與串接 |
| src/vision/eye.mjs、tongue.mjs | 各部位特徵名稱與專用觀察指示 |
| src/vision/features.mjs | 共用特徵註冊入口 |
| src/vision/gemini.mjs | 內部模型規格、提示詞與單次模型呼叫，不自動重送 |
| src/vision/jobs.mjs | 原圖重試、持久操作狀態、60 秒逾時及結果合併 |
| src/vision/analyze.mjs | 原始答案整理成公開契約，逐張處理失敗 |
| src/vision/image-quality.mjs | 檔頭尺寸、問題代碼與重拍提示 |
| src/questionnaire/templates.mjs | 目前的固定示範題及穩定 instance ID |
| src/questionnaire/selection.mjs | 選題、去重、待問及失效回答處理 |
| src/questionnaire/answers.mjs | 依原題與版本檢查回答 |
| src/session/photos.mjs | 目前採用照片與逐張結果的 UI 投影，不修改下游契約 |
| src/session/aggregate.mjs | 組合資料包與 UI 使用的 session 檢視 |
| src/session/storage.mjs | 同 session 排隊、SQLite 保存、版本與恢復 |
| src/session/database.mjs | SQLite 三表、索引及不可變快照／終態約束 |
| src/session/images.mjs | 原圖完整解碼、檔案保存、續期與到期清理 |
| src/validation.mjs | 載入根目錄 contracts/schemas 並驗證 |

## 兩種 JSON 不同

Gemini 原始答案包含每項 detail 與 finding，由 gemini.mjs 的 modelSchema 定義；對外結果由 [image-analysis-result Schema](../contracts/schemas/image-analysis-result.schema.json) 定義。analyze 會把不清楚的項目改為 unknown、整理區域與狀態，兩份格式不能直接互換。

## 範圍與資料來源

視覺模組描述可見外觀及品質；追問補資料；彙整只配對。辨證、風險、就醫分流及照護建議屬下游。新結果不帶 safety。

研究資料不是每次分析時即時查詢的知識服務。開發者／Agent 從 [來源索引](../research/vision/sources/index.md) 提出特徵定義，經使用者確認後落實到特徵規格、提示詞、Schema 與測試。正式採用的特徵見 [FEATURES](FEATURES.md)。

Desktop 的 flow.md 是使用者的 Excalidraw 圖，不放決策筆記，也不改成 Mermaid。本文 Mermaid 是 repository 的版本化架構說明；之後改邊界時須對照兩者，不互相覆蓋。

2026-12-12 第一階段已切換 SQLite，原圖以檔案保存並由 images 表管理；完整資料位置與一致性見 [保存實作](STORAGE.md)。下游健康建議 API 尚未接入。

Groq 供應商位於 src/vision/groq.mjs；兩家共用 src/vision/model-contract.mjs 的提示詞、輸出規格與整理檢查。UI mode=live 代表 Gemini、groq 代表 Groq；實際切換由使用者決定，沒有自動 fallback。
