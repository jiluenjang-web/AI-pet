# AI-pet：眼睛模組

以 TCVM（中獸醫）為基礎的寵物健康專案中，**眼睛照片**的部分：

1. 用 Gemini 記錄犬貓眼睛照片中可見的外觀（逐眼、含左右）。
2. 先做**急症分流**，再結合問卷產生中獸醫辨證「參考」。
3. 輸出含共用 `meta` 欄位，之後可以和舌頭模組合併成 `health_profile`。

> **負責舌頭模組的隊友請先讀 [docs/TONGUE-HANDOFF.md](docs/TONGUE-HANDOFF.md)**：眼睛模組的技術選擇，以及舌頭模組需要保持一致的格式、命名、設定與版本。

> 這是外觀記錄與辨證參考，不是診斷。出現急症線索時，不提供任何證型。

## 快速開始

需要 Node.js 20.12 以上。

```bash
npm install          # 只安裝測試用的 ajv
cp .env.example .env # 填入 GEMINI_API_KEY（只有 Gemini 模式需要）
npm start            # http://127.0.0.1:8766/
npm test
```

沒有金鑰時，頁面上的模擬情境仍然可以使用。`.env` 已列在 `.gitignore`，請不要把金鑰提交到 repo。

## 檔案

| 檔案 | 用途 |
| --- | --- |
| `eye-server.mjs` | HTTP 伺服器與 API |
| `eye-vision.mjs` | 呼叫 Gemini（含重試）並把模型輸出整理成 schema 格式 |
| `lib/eye-tcvm.mjs` | 問卷驗證、急症優先、辨證候選 |
| `lib/eye-triage.mjs` | 急症分流規則（照片與問卷共用） |
| `lib/image-info.mjs` | 從檔頭判斷實際格式與尺寸 |
| `eye-result.schema.json` | 照片分析結果 schema（v0.2） |
| `eye-result.examples.json` | 符合 schema 的範例，由 `npm run examples` 產生 |
| `eye-tcvm-knowledge.json` | 觀察欄位、問卷、分流規則、證型、文獻來源 |
| `fixtures/mock-model-outputs.json` | 模擬情境用的模型輸出 |
| `index.html`、`eye-preview.js`、`eye-preview.css` | 本機預覽頁 |
| `docs/TONGUE-HANDOFF.md` | 給舌頭模組隊友的交接文件（技術與需要一致的地方） |

## API

### `POST /api/analyze-eye`

`multipart/form-data` 欄位：

- `eye_image`：JPG、PNG 或 WebP，10 MB 以內，短邊至少 200 px
- `scenario`：`live`（呼叫 Gemini），或模擬情境 `success`、`blurry_photo`、`no_usable_observations`、`urgent_signs`
- `pet_id`、`session_id`：可選，會原樣放進 `meta`

回傳格式見 `eye-result.schema.json`，重點欄位：

- `observations`：兩眼合併的觀察（任一眼有 → observed）
- `per_eye`：逐眼觀察，`side` 以寵物本身的左右為準
- `safety.level`：`urgent`、`soon` 或 `none`。照片分析本身就會帶出，不必等問卷
- 觀察欄位：發紅、分泌物、流淚、混濁、眼皮腫脹、瞇眼、第三眼瞼突出、外傷或出血、瞳孔大小不一（需兩眼入鏡）

錯誤回傳 `{ "error": { "code", "message", "request_id" } }`。伺服器 log 會用同一個 `request_id` 記錄 Gemini 的原始錯誤。

| code | HTTP | 說明 |
| --- | --- | --- |
| `vision_quota` | 429 | Gemini 用量上限 |
| `vision_upstream` | 502 | Gemini 5xx，已重試 2 次仍失敗 |
| `vision_access_denied` | 502 | 金鑰或權限問題 |
| `vision_model_unavailable` | 502 | 模型名稱錯誤 |
| `vision_bad_output` / `vision_incomplete` | 502 | 模型輸出格式錯誤或沒有完成 |
| `vision_blocked` | 422 | Gemini 安全機制拒絕這張照片 |
| `vision_timeout` | 504 | 單次請求超過 45 秒且重試後仍失敗 |

429 與 5xx、網路錯誤會自動以 1 秒、3 秒的間隔重試（若有 `Retry-After` 則依其設定，上限 10 秒）。

### `POST /api/assess-eye-tcvm`

```json
{
  "observations": { "...": "照片分析的 observations" },
  "context": { "photophobia": true, "dry_eye": false },
  "species": "dog",
  "request_id": "照片分析的 meta.request_id",
  "pet_id": null,
  "session_id": null
}
```

`context` 只接受 `eye-tcvm-knowledge.json` 中 `context_questions` 的 id 與 `senior_or_weak`，值必須是布林。

`status`：

- `urgent_referral`：照片或問卷有急症線索。`candidates` 一律為空
- `reference_available`：至少 1 項照片線索加上至少 2 項問卷症狀
- `insufficient_context`：資料不足

每個候選會列出 `photo_matches`、`context_matches`，以及尚未回報的 `context_not_reported`。

### `GET /api/eye-tcvm-knowledge`

回傳知識庫。前端用它產生欄位名稱與問卷。

## 和舌頭模組對齊

完整內容見 **[docs/TONGUE-HANDOFF.md](docs/TONGUE-HANDOFF.md)**。最重要的幾點：

| 項目 | 必須一致的內容 |
| --- | --- |
| 結果外層 | `schema_version`、`body_part`（`eye` / `tongue`）、`status`、`meta`、`image_quality`、`observations`、`safety`、`retake_instructions` |
| `meta` | `request_id`（伺服器 UUID）、`analyzed_at`（ISO 8601 UTC）、`source`、`model`、`pet_id`、`session_id`（前端產生，兩模組同值） |
| 觀察值 | 只有 `observed`、`not_observed`、`unknown` |
| 急症分流 | `safety.level` 為 `urgent` / `soon` / `none`；`urgent` 時不輸出任何證型 |
| 證型 id | 共用英文 id，例如 `liver_heat`、`liver_blood_deficiency` |
| 問卷 | 答案是布林值；全身症狀共用同一組 id（如 `low_energy`、`pale_mucosa`） |
| 左右 | 以寵物本身的左右為準，值為 `left` / `right` / `unknown` |
| 錯誤格式 | `{ "error": { "code", "message", "request_id" } }`，`vision_*` 代碼與 HTTP 狀態一致 |
| 環境 | Node.js 20.12 以上、ES Modules、`node:test`；共用 `GEMINI_API_KEY` |

合併成 `health_profile` 的草案格式與待討論事項也在交接文件裡。

## 修改規則時

- 新增觀察欄位：改 `eye-result.schema.json` 的 `perEyeObservations` 與 `combinedObservations`、`eye-vision.mjs` 的 `requiredDetail`、知識庫的 `photo_observation_map`，再執行 `npm run examples`。
- 新增問卷題目：只要改知識庫的 `context_questions`，前端會自動顯示。
- `npm test` 會檢查每個證型用到的照片線索與問卷 key 是否真的存在。
