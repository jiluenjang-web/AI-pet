# 夥伴資料 → PetProfile 對照

2026-12-24，對照 `feat/vision-questionnaire` 的 `general-v0.1`、`followup-v0.1`。
程式在 `src/petrag/sources/session_package.py`，夥伴的契約沒有更動。

## 我們需要的欄位，他有沒有給

| PetProfile 欄位 | 夥伴的資料 | 狀況 |
| --- | --- | --- |
| `pet.species` | `species` | ✅ 直接對上 |
| `pet.weight_kg` | `weight_kg` | ✅ 直接對上 |
| `pet.age_years` | `age_group`（幼年／成年／熟齡） | ⚠️ 沒有歲數。我們加了選填欄位 `pet.age_group`；只知道熟齡時，不推薦標 11+、15+ 歲的商品 |
| `observations.tongue` | 舌頭照片 19 項特徵＋位置 | ✅ 代碼轉成中文 |
| `observations.eyes` | 眼睛照片 8 項特徵 | ✅ 代碼轉成中文，分左右眼 |
| `owner_report.appetite` | `appetite_energy` | ⚠️ 食慾和精神合成一題，分不開，放進 `notes` |
| `owner_report.stool` | `elimination` | ⚠️ 排便和排尿合成一題，只有「有改變」，放進 `notes` |
| `owner_report.activity` | `daily_activities` | ⚠️ 問的是活動種類，不是活動量，放進 `notes` |
| `owner_report.allergies` | 無 | ❌ 商品無法排除過敏原。結果的 `warnings` 會自動提醒 |
| `intake`（就醫紅旗的 `stool`、`vomiting`、`urination`） | 無 | ❌ 問卷代碼的紅旗不會觸發；46 題版有這三題 |
| `pet.breed`、`pet.neutered` | 無 | ❌ |
| `owner_report.water_intake`、`owner_report.current_food` | 無 | ❌ |

## 他有給、我們原本沒有欄位的

- 放進 `owner_report.notes`（一題一行中文）：生活環境、狀況何時開始、目前用藥、近期外傷或刺激接觸，以及所有眼睛、舌頭追問。
- 不使用：寵物名字、量體重日期。

## 規則

- 不確定、跳過、未問都當作沒有資料，不當成「沒有」。
- 照片不是 `ok`（要重拍、失敗）就不放進 `observations`。
- 任一眼的照片看到瞇眼、混濁、外傷或出血，就只提示就醫，不給飲食建議和商品（標準取自夥伴舊版眼睛模組的急症分流）。看不清楚（`unknown`）不算。
- 報告會附 `data_notes`，寫明缺了什麼、照片是不是示範資料。
- `tests/test_session_package.py` 會讀夥伴的題目檔比對，他改題目或選項時測試會失敗。

## 要和夥伴確認的

1. 問卷加過敏原（最重要，影響商品安全）、歲數；食慾／精神、排便／排尿拆成兩題。換成 46 題版前也請確認這幾項。
2. 舌頭追問「發紅」「顏色變淡」目前不會出現：`templates.mjs` 的 `tongueRules` 用 `redness`、`pallor`，照片特徵的名字是 `red_tongue`、`pale_tongue`。
3. 追問的答案沒有寫是哪一眼（資料包裡只有題目代碼），左右眼都有問時分不出來。
4. 舌頭照片看到出血、藍紫舌，或追問回答「口腔出血」時，要不要直接列為就醫紅旗。目前只交給 LLM 判斷。
5. 報告的格式和取得方式：契約只有「已完成」，還沒有報告。我們先提供 `GET /api/health-advice-requests/{id}/report` 給開發時查看。
