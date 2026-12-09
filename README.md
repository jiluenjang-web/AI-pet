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

## 交接給隊友：格式與串接方式

> 對象：負責舌頭模組，以及之後要把眼睛模組接進主 App 的隊友。
> 依據：眼睛模組 `schema_version: "0.2"`（v0.2.1，含新版預覽 UI）。
> 逐條細節、理由與待討論事項在 **[docs/TONGUE-HANDOFF.md](docs/TONGUE-HANDOFF.md)**；這一節是精簡版，照著做就能串起來。

### 1. 先把眼睛模組跑起來

```bash
git clone https://github.com/jiluenjang-web/AI-pet.git
cd AI-pet && git checkout feature/eye-tcvm-analysis
npm install
cp .env.example .env   # 填自己的 GEMINI_API_KEY（Google AI Studio 申請），不要提交
npm test               # 應全部通過
npm start              # http://127.0.0.1:8766/
```

沒有金鑰也能用模擬情境（`scenario` 不是 `live`）開發與測試，不會花到 Gemini 額度。

### 2. 整體流程

```
前端產生 pet_id、session_id（同一次檢查，眼睛和舌頭用同一組）
  │
  ├─► POST /api/analyze-eye      （照片）──► eye-result v0.2（含 safety）
  ├─► POST /api/analyze-tongue   （照片）──► tongue-result v0.2（含 safety）   ← 舌頭模組
  │
  ├─ 任一邊 safety.level = urgent → 直接提示就醫，不做辨證
  │
  ├─► 前端問一次全身症狀問卷，得到同一份 context
  ├─► POST /api/assess-eye-tcvm     （observations + context）
  ├─► POST /api/assess-tongue-tcvm  （observations + context）                 ← 舌頭模組
  │
  └─► 前端合併成 health_profile（見第 5 點）
```

### 3. 照片分析的格式（舌頭請用同一個外層）

```json
{
  "schema_version": "0.2",
  "body_part": "eye",
  "status": "ok",
  "meta": {
    "request_id": "伺服器產生的 UUID",
    "analyzed_at": "2026-12-07T08:00:00.000Z",
    "source": "gemini",
    "model": "gemini-3.5-flash-lite",
    "pet_id": "pet-123",
    "session_id": "session-abc"
  },
  "image_quality": { "overall": "good", "issues": [], "eyes_visible": "both", "subject": "dog", "width": 1200, "height": 900 },
  "observations": { "redness": "observed", "tearing": "observed", "cloudiness": "unknown", "...": "..." },
  "per_eye": [ { "side": "right", "findings": { "...": "..." } }, { "side": "left", "findings": { "...": "..." } } ],
  "safety": { "level": "soon", "reasons": ["redness"], "message": "繁中說明" },
  "retake_instructions": []
}
```

舌頭要照做的規則：

| 項目 | 規則 |
| --- | --- |
| 外層欄位 | 同上；`body_part` 改成 `"tongue"`；`per_eye` 舌頭不用，要分區就另加 `per_region` |
| `status` | 只有 `ok`、`retake_required`、`unable_to_assess`；不是 `ok` 時 `observations` 為 `null` |
| 觀察值 | 只有 `observed`、`not_observed`、`unknown`。顏色類（舌色淡／紅／紫）拆成多個欄位，例如 `pale_tongue`、`red_tongue` |
| `meta` | 六個欄位都要有；`pet_id`、`session_id` 由前端給、原樣帶回 |
| `image_quality.issues` | 共用代碼名稱一樣：`blur`、`too_dark`、`overexposed`、`glare`、`occluded`、`not_pet`、`low_resolution`；舌頭專用的用 `no_tongue_visible` 等 |
| `safety` | 照片分析就要帶，`level` 只有 `urgent` / `soon` / `none`，`reasons` 放英文 id |
| 左右 | 以寵物本身為準（寵物的右邊在照片左邊），值 `left` / `right` / `unknown` |
| 用詞 | 只寫「外觀記錄」「辨證參考」，不寫診斷、不推薦處方或藥名 |

### 4. 呼叫方式（可直接複製測試）

照片分析（模擬情境，不需要金鑰）：

```bash
curl -s http://127.0.0.1:8766/api/analyze-eye \
  -F "eye_image=@dog-eye.jpg;type=image/jpeg" \
  -F scenario=success -F pet_id=pet-123 -F session_id=session-abc
```

- `scenario`：`live` 才會呼叫 Gemini；`success`、`blurry_photo`、`no_usable_observations`、`urgent_signs` 是模擬。
- 照片：JPG、PNG、WebP，10 MB 以內，短邊至少 200 px。

辨證參考：

```bash
curl -s http://127.0.0.1:8766/api/assess-eye-tcvm \
  -H "Content-Type: application/json" \
  -d '{
    "observations": { "redness": "observed", "discharge": "not_observed", "tearing": "not_observed",
      "cloudiness": "not_observed", "eyelid_swelling": "not_observed", "squinting": "not_observed",
      "third_eyelid_protrusion": "not_observed", "injury_or_bleeding": "not_observed", "anisocoria": "not_observed" },
    "context": { "itching_or_rubbing": true, "yellow_urine_or_dry_stool": true },
    "species": "dog",
    "request_id": "照片分析回傳的 meta.request_id",
    "pet_id": "pet-123",
    "session_id": "session-abc"
  }'
```

回傳重點：

```json
{
  "schema_version": "0.2",
  "scope": "tcvm_reference_only",
  "status": "reference_available",
  "meta": { "request_id": "...", "analysis_request_id": "...", "assessed_at": "...", "species": "dog",
            "pet_id": "pet-123", "session_id": "session-abc", "knowledge_version": "0.2" },
  "candidates": [
    { "id": "liver_heat", "name_zh": "肝熱／肝火相關線索", "score": 5,
      "photo_matches": ["redness"], "context_matches": ["itching_or_rubbing", "yellow_urine_or_dry_stool"],
      "context_not_reported": ["photophobia"], "evidence_level": "low", "source_ids": ["S1", "S2"] }
  ],
  "safety": { "level": "soon", "reasons": ["redness"], "message": "..." }
}
```

- `status`：`urgent_referral`（`candidates` 一定是空的）、`reference_available`、`insufficient_context`。
- 候選門檻：至少 1 項照片線索 + 至少 2 項問卷症狀；`score` = 照片符合數 × 1 + 問卷符合數 × 2；最多 3 個。
- `context` 只接受知識庫 `context_questions` 的 id 與 `senior_or_weak`，值必須是布林。可用 `GET /api/eye-tcvm-knowledge` 取得完整題目與 id。

錯誤一律是 `{ "error": { "code", "message", "request_id" } }`，代碼與 HTTP 狀態見上面的 API 表格，舌頭請用同一套 `vision_*` 代碼。

### 5. 共用的 id（不要另取名字）

證型：`liver_heat`（肝熱／肝火）、`liver_kidney_yin_deficiency`（肝腎陰虛）、`liver_blood_deficiency`（肝血虛）、`lung_yin_deficiency_or_dryness`（肺陰不足／燥邪）。舌頭有同樣證型就用這些 id；`liver_heat` 已經把「舌色偏紅」列為需要的線索，是兩邊最直接接得起來的地方。

全身症狀問卷：`yellow_urine_or_dry_stool`、`low_energy`、`pale_mucosa`、`poor_coat_or_nails`、`dry_skin_or_coat`、`hair_loss_or_itching`、`low_mobility`、`dry_environment`、`senior_or_weak`。舌頭專屬題目用 `group: "tongue"`。

物種：只有 `dog`、`cat`。文獻 id：眼睛用 `S1`–`S4`，舌頭請用 `T1` 開始。

### 6. 合併成 `health_profile`（草案）

```json
{
  "profile_version": "0.1",
  "pet_id": "pet-123",
  "session_id": "session-abc",
  "species": "dog",
  "eye":    { "analysis": "<analyze-eye 回傳>",    "tcvm": "<assess-eye-tcvm 回傳>" },
  "tongue": { "analysis": "<analyze-tongue 回傳>", "tcvm": "<assess-tongue-tcvm 回傳>" },
  "safety": { "level": "取兩邊最高", "reasons": ["eye:redness", "tongue:purple_tongue"] }
}
```

- `safety.level` 取兩邊最高：`urgent` > `soon` > `none`；任一邊 `urgent` 就不顯示任何證型。
- `reasons` 加部位前綴 `eye:`、`tongue:`。
- 同一個證型 id 的候選，兩邊的 `photo_matches` 合在一起看。

### 7. 串接時要注意

- **`live` 只接受同源請求**：伺服器會檢查 `Origin`，不是 `http://<伺服器主機>` 就回 403 `invalid_origin`，而且沒有開 CORS。要從別的前端呼叫，請透過同一個伺服器提供頁面，或由後端轉呼叫；要改這個規則請先討論。
- **伺服器預設只綁 `127.0.0.1`**，只有本機連得到。要給其他裝置用，需要設定 `HOST`，並先想好權限與金鑰保護。
- **目前預覽頁沒有送 `pet_id`、`session_id`**（API 支援，只是頁面沒帶）。主 App 串接時請由前端產生並在兩個模組都帶同一組。
- **金鑰**只放 `.env`，各自用自己的 `GEMINI_API_KEY`，不要提交、不要貼在聊天或 issue 裡。
- 舌頭分開跑時用別的埠號（建議 `PORT=8767`）。
- `lib/image-info.mjs`（檢查照片真實格式與尺寸）可以直接共用。

### 8. 舌頭模組完成前的檢查清單

- [ ] 外層欄位和眼睛一樣，`body_part` 是 `"tongue"`
- [ ] `meta` 六個欄位都有，`pet_id`、`session_id` 原樣帶回
- [ ] 觀察值只有 `observed`、`not_observed`、`unknown`
- [ ] 照片分析本身就帶 `safety`；`urgent` 時辨證回 `urgent_referral`、`candidates` 為空
- [ ] 相同證型與全身症狀問卷使用上面的共用 id
- [ ] 錯誤格式與 `vision_*` 代碼一致
- [ ] 有測試檢查規則用到的欄位與問卷 id 都存在
- [ ] 不寫診斷、不推薦處方；金鑰只在 `.env`

要改共用格式時，請先開 issue 或直接討論，兩邊一起升 `schema_version`。

## 修改規則時

- 新增觀察欄位：改 `eye-result.schema.json` 的 `perEyeObservations` 與 `combinedObservations`、`eye-vision.mjs` 的 `requiredDetail`、知識庫的 `photo_observation_map`，再執行 `npm run examples`。
- 新增問卷題目：只要改知識庫的 `context_questions`，前端會自動顯示。
- `npm test` 會檢查每個證型用到的照片線索與問卷 key 是否真的存在。
