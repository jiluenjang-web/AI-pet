# Node 與 Python 的交接

送出之後，Node 怎麼通知 Python、Python 怎麼回報，以及失敗、重送、取消怎麼處理。畫面上的行為看 [workflow.md](workflow.md)，建議內容怎麼產生看 [suggestion-pipeline.md](suggestion-pipeline.md)。

正式的 Python 服務是 `python scripts/run_handoff.py`，啟動方式見 [development.md](../guide/development.md)。`tools/mock-health-advice.py` 是流程測試工具，只測通知、取消和回報，不產生健康建議。兩者用同一個 port，不能同時開。

## 用測試工具跑流程

需要 Node.js 22.13 以上和 Python 3。在 repository 根目錄開兩個 terminal。用測試工具時，先把 config.yaml 的 `handoff.label` 改成「交接測試服務（不產生健康建議）」，測完改回來。已有 Node 須先在原 terminal 停止，再啟動新版；同一份資料只由一個 Node 管理。

### PowerShell

Terminal 1：

```powershell
npm start
```

Terminal 2：

```powershell
python tools/mock-health-advice.py --node-url http://127.0.0.1:8766 --port 8767
```

### Git Bash

Terminal 1：

```bash
npm start
```

Terminal 2：

```bash
python tools/mock-health-advice.py --node-url http://127.0.0.1:8766 --port 8767
```

開啟 http://127.0.0.1:8766，確認物種、完成至少一張可判讀照片，按「完成並送出」。缺照片、未成功結果、未答示範題或未保存的表單修改會列出確認清單；沒有缺漏就直接進入「正在分析」。未保存的表單值不會偷偷加入快照。

測試工具預設等待 3 秒後回報 completed；可加 `--delay 15` 測中斷、`--outcome failed` 測分析失敗。這些參數不影響照片的 mock／Gemini 選擇。測試工具不附報告，完成畫面會說明沒有文字報告。

## 每條線的契約

以下 Node 路徑以前綴 `/api/health-advice-requests` 為基準；`{id}` 都是 health_advice_request_id。Schema 與完整範例見 [契約索引](contracts.md)。

| 方向／方法 | 路徑 | JSON Schema／回覆 |
| --- | --- | --- |
| UI → Node POST | 基準路徑 | health-advice-create-request → health-advice-create-response；首次 201、原內容重試 200 |
| Node → Python POST | 基準路徑 | health-advice-notification → 202 health-advice-notification-ack |
| Python → Node GET | /{id} | 200 health-advice-request-data；固定 session_package |
| UI → Node GET | /{id}/status | 200 health-advice-status-response |
| Python → Node POST | /{id}/status | health-advice-status-notification → 200 health-advice-status-ack |
| UI → Node GET | /{id}/events | text/event-stream；status 事件用 health-advice-status-response |
| UI → Node GET | /{id}/delivery | 200 health-advice-delivery-response |
| UI → Node POST | /{id}/dispatch | 空 body → 200 health-advice-delivery-response；再通知一次 |
| UI → Node POST | /{id}/cancel | 空 body → health-advice-status-response；cancelling 202，其餘終態 200 |
| Node → Python POST | /{id}/cancel | 空 body → health-advice-cancellation-response；cancelling 202，cancelled／completed 200 |

SSE 首次連線／重連立即送已保存的 status，再送 delivery；變化時送對應事件。delivery 是入口 UI 顯示送達狀態的事件，採新契約 health-advice-delivery-response，不改 status 事件內容。任務終態後 UI 關閉訂閱；斷線只重連，不建立新分析。未知 ID 回既有 request-error／404；不同終態衝突回 409 health_advice_status_conflict。

## ID、固定資料與資料庫

UI 先產生 health_advice_request_id；Node 核對 source、session_version、一個 session 一筆進行中任務及至少一張 ok 結果。照片仍在辨識／保存時不送。使用的是 session-package 已收錄的結果；未形成完整兩眼區塊的內部單側暫存不另塞入下游快照。

一般送出 use_previous_snapshot=false，使用目前 session 與版本；失敗後「重新分析」為 true，使用舊失敗請求的固定快照，外層換新 ID。相同 ID／相同 source 重試回原請求；不同 source 回 409，不覆寫。資料更新後再送才使用新的內容，session_version 由 Node 維護。

SQLite 仍為三張表。請求列、固定 snapshot_json 與 sessions.data_json 內來源紀錄以同一交易保存，成功後才開始發送。來源紀錄用於重啟後去重，不增加 session_version，不進 session-package。已存在的快照與任務終態不能覆寫；之後改問卷／照片不影響原快照。

## 送達、重試與取消

- 任務 status 是 processing／cancelling／cancelled／completed／failed；request_status 是 pending／delivered／failed，兩者分開。送達失敗不表示 Python 分析失敗。
- Node 等收件確認最多 10 秒；暫時網路錯誤、408／429／500／502／503／504 才自動重送，失敗後等 10 秒、30 秒，最多三次含第一次。錯誤格式或 ID 不符不自動重送。request_attempts 記錄實際發送次數。
- 自動重送耗盡後，仍保留原任務等待；「再通知一次」只發一次原 ID，累計次數不歸零。已 delivered 不重送。Node 重啟只恢復尚未完成的 pending 發送額度，不重送已確認送達任務、不重跑健康分析。
- 按「中斷分析」停止後續開始請求重試，保存 cancelling，向 Python 要求取消。10 秒仍未確認時顯示「重試中斷」，維持「正在中斷分析」。Python 離線不能假裝取消成功。
- Python 必須持久記住先到的取消；之後收到晚到開始仍回 202／原 ID，但不執行分析，並回報 cancelled。Node 重啟會再轉送原先未確認的 cancelling。
- Python 先完成就保留 completed。Node 先保存的有效終態固定，重複同態回報照常確認，不重複切畫面；不同終態拒絕覆寫。
- Python 回報終態後等待 Node 確認最多 10 秒，失敗後等 10 秒、30 秒，共三次。測試工具保存未確認終態，重啟後補送，不重新分析；服務執行期間不無限自動補送。

原圖期限與清理依 [storage.md](storage.md)。讀固定快照不讀取原圖 bytes，不延長原圖期限。測試工具自己的持久資料是 data/mock-health-advice.sqlite，與 Node 的 data/ai-pet.sqlite 分開，均不進 Git。

## 連線與安全

Node 連同機的 http://127.0.0.1:8767，port 在 config.yaml 的 `handoff.port`，Python 服務用同一個。`handoff.label` 只控制 UI 名稱，不會驗證服務是否可用。Node 預設入口是 127.0.0.1:8766，Python 依 Node 的實際網址讀快照、回報狀態。

換成別的 Python 服務時，要實作上表的 Python 入口、去重、先取消後開始、持久終態及回報確認。Node 接收狀態回報限本機連線，沿用既有 Origin 檢查；這不是完整的服務認證，對外開放前要先處理，見 [deploy.md](../guide/deploy.md)。

## 報告怎麼回來

Python 回報 `completed` 時可以附最多 20,000 字的純文字 `report`，Node 和快照配對保存。完整 JSON 留在 Python，報告頁透過 Node 的 `GET /api/health-advice-requests/{id}/report-view` 讀取；Python 沒開時只顯示純文字報告。沒有附 `report` 的服務仍可使用。
