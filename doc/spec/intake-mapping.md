# 問卷答案怎麼轉給建議流程

Node 送來的資料包，會轉成 Python 用的 `PetProfile`。程式在 `src/petrag/sources/session_package.py` 與 `intake_v1.py`。

- 有哪些題目、選項和必答規則：[questionnaire.md](questionnaire.md)
- 哪些答案會提示就醫：[vet-rules.md](vet-rules.md)
- 轉完之後怎麼用：[suggestion-pipeline.md](suggestion-pipeline.md)

舊版 11 題（`general-v0.1`）和以前存下的 `vomiting`、`emergency_signs` 仍然讀得懂，舊紀錄可以照樣送。

## 題目放到哪裡

| PetProfile 欄位 | 題目 | 說明 |
| --- | --- | --- |
| `pet.species`、`pet.weight_kg`、`pet.breed`、`pet.neutered` | 同名題目 | 直接對上 |
| `pet.age_years` | `age`（例如 `3y5m:estimated`） | 換算成 3.42 歲；估計的會在報告註明 |
| `owner_report.appetite` | `appetite`、`hours_since_meal`、`food_intake` | |
| `owner_report.stool` | `stool`、`stool_frequency` | |
| `owner_report.water_intake` | `water_intake`、`water_source`、`water_notes` | |
| `owner_report.activity` | `activity`、`activity_baseline`、`energy` | |
| `owner_report.current_food` | `diet`、`ration`、`extras`、`feeding` | |
| `owner_report.allergies` | `food_allergies`、`reactions`、`reaction_notes`，以及所有自由填寫的題目 | 見下方[過敏原](#過敏原) |
| `owner_report.history`（新增） | 病史、用藥、不良反應、疫苗 | 過去的事；就醫紅旗的關鍵字不看這一欄 |
| `owner_report.notes` | 其餘題目和照片追問 | 一題一行 |
| `intake`（就醫提示） | `energy`、`stool`、`urination`、`vomiting_days`、`vomiting_24h`、`appetite`、`hours_since_meal`、`skin_coat`、`ear_airway`、`behavior` | 原始答案，直接判斷；舊紀錄的 `vomiting`、`emergency_signs` 也讀。照片追問的 `eye_discharge_type`、`tongue_color_change`、`tongue_color_signs` 也放這裡 |
| `photo_signs`（就醫提示） | 眼睛的瞇眼、混濁、外傷出血、分泌物、發紅、眼皮腫脹；舌頭的偏藍紫、偏淡白 | 特徵代碼 |
| `unsure` | `appetite` 選了不確定（舊紀錄的 `emergency_signs` 也看） | 報告最上面提醒再確認 |
| `observations.tongue`、`observations.eyes` | 舌頭 19 項、眼睛 8 項特徵 | 代碼轉成中文 |
| 不使用 | `pet_name` | 和建議無關，也不送給 LLM |

## 舌頭偏紅

照片判成偏紅（`red_tongue`）時，依飼主在追問 `tongue_redness_onset` 的回答處理：

| 飼主回答 | 交給 LLM 的資料 |
| --- | --- |
| 再看一次其實是粉紅色 | 拿掉「舌體偏紅」和這題的回答，其他舌頭特徵照常；報告的資料限制會寫沒有採用偏紅 |
| 平常就有 | 照常交出，但提示詞要求只當參考：要有怕熱、口渴等其他跡象一起支持，才能推測證型 |
| 其他時間、不確定、沒回答 | 照常交出 |

快照和報告頁的「照片觀察」保留照片原本的判讀，不改寫。這是我們的做法，不是獸醫系文件的內容。

## 食物過敏與慢性病

| `question_id` | 題目 | 說明 |
| --- | --- | --- |
| `food_allergies`（可複選，必答） | 牠對哪些食物過敏，或吃了會不舒服？ | 對應 `ALLERGEN_GROUPS`；選「其他食物」時看飼主寫了什麼，沒寫就在報告註明沒有篩選 |

- `emergency_signs`（24 小時內的緊急狀況）同一天加上又拿掉，不再問，原因見 [decisions.md](../core/decisions.md#不為了篩急症另外開題)。舊紀錄已經存下的答案照樣顯示，勾了任何一項仍然只提示就醫，理由見 `red_flags.py` 的 `EMERGENCY_CODES`。
- 過敏也從任何一欄的文字找（`allergy_text.py`）：同一句裡要有「過敏、不能吃、吃了會癢」和食材才算，「沒有過敏」「對花粉過敏」不算。
- 慢性病、處方飼料、懷孕或哺乳從所有文字找（`conditions.py`），包括病史。只加提醒，不擋商品。`history` 選「有」但看不出是什麼病時也會提醒；只寫絕育手術不算。
- 不知道年齡時，不推薦幼年、離乳或標示歲數的商品，除非沒有別的可選。

## 過敏原

2027-01-02 起先看 `food_allergies` 和所有文字，見[食物過敏與慢性病](#食物過敏與慢性病)。下面是「是否曾對藥物、食物或疫苗出現疑似不良反應」那一題的判斷，舊紀錄只有這題：

- 回答「沒有」：當作沒有過敏。
- 回答「有」，說明裡提到食材（例如「吃雞肉會抓癢」）：排除含該類成分的商品，並在報告寫出是哪幾類。用關鍵字找，寧可多排除。
- 回答「有」，但看不出食材；或不確定、沒回答：不排除，報告會提醒沒有依過敏原篩選。

## 規則

- 不確定、跳過、未問都當作沒有資料，不當成「沒有」。
- 照片不是 `ok`（要重拍、失敗）就不放進 `observations`。
- 任一眼的照片看到瞇眼、混濁、外傷或出血，就只提示就醫，見 [vet-rules.md](vet-rules.md)。看不清楚（`unknown`）不算。
- 報告會附 `data_notes`，寫明缺了什麼、照片是不是示範資料。
- `tests/test_session_package.py` 會讀題目檔比對，改題目或選項時沒有一起改這裡，測試會失敗。

## 報告怎麼回傳

完成時把現有報告排成純文字，放進狀態回報的 `report`（`src/petrag/handoff/report_text.py`），顯示在網頁的完成畫面和歷史版本。
報告頁另外讀完整 JSON，位置是 `GET /api/health-advice-requests/{id}/report`。

## 還沒解決

- 追問的答案沒有寫是哪一眼，資料包裡只有題目代碼，左右眼都有問時分不出來。
- 問卷的排尿題沒有「反覆進出貓砂盆但尿量少」這個選項，目前只能從飼主文字看出來。程式預留了代碼 `frequent_small`。
