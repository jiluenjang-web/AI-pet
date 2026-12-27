# 夥伴資料 → PetProfile 對照

2026-12-27，對照本分支的 `general-intake-v1`（49 題）和 `followup-v0.1`（照片追問）。
程式在 `src/petrag/sources/session_package.py` 與 `intake_v1.py`。
問卷原本是夥伴 `integration/vision-questionnaire-intake`（0dddcd8）的 46 題，我們在 2026-12-27 改了嘔吐和食慾的問法、加上緊急狀況題和舌頭追問，見「嘔吐與拒食」「緊急狀況與舌頭追問」。
舊版 11 題（`general-v0.1`）仍然讀得懂，已建立的舊紀錄可以照樣送。

## 49 題放到哪裡

| PetProfile 欄位 | 夥伴的題目 | 說明 |
| --- | --- | --- |
| `pet.species`、`pet.weight_kg`、`pet.breed`、`pet.neutered` | 同名題目 | 直接對上 |
| `pet.age_years` | `age`（例如 `3y5m:estimated`） | 換算成 3.42 歲；估計的會在報告註明 |
| `owner_report.appetite` | `appetite`、`hours_since_meal`、`food_intake` | |
| `owner_report.stool` | `stool`、`stool_frequency` | |
| `owner_report.water_intake` | `water_intake`、`water_source`、`water_notes` | |
| `owner_report.activity` | `activity`、`activity_baseline`、`energy` | |
| `owner_report.current_food` | `diet`、`ration`、`extras`、`feeding` | |
| `owner_report.allergies` | `reactions`、`reaction_notes` | ⚠️ 見下方「過敏原」 |
| `owner_report.history`（新增） | 病史、用藥、不良反應、疫苗 | 過去的事；就醫紅旗的關鍵字不看這一欄 |
| `owner_report.notes` | 其餘題目和照片追問 | 一題一行 |
| `intake`（就醫提示） | `emergency`、`energy`、`stool`、`urination`、`vomiting_days`、`vomiting_24h`、`appetite`、`hours_since_meal` | 原始答案，直接判斷；舊紀錄的 `vomiting` 也讀。照片追問的 `eye_discharge_type`、`tongue_color_change`、`tongue_color_signs` 也放這裡 |
| `photo_signs`（就醫提示） | 眼睛的瞇眼、混濁、外傷出血、分泌物；舌頭的偏藍紫、偏淡白 | 特徵代碼 |
| `unsure` | `emergency`、`appetite` 選了不確定 | 報告最上面提醒再確認 |
| `observations.tongue`、`observations.eyes` | 舌頭 19 項、眼睛 8 項特徵 | 代碼轉成中文 |
| 不使用 | `pet_name` | 和建議無關，也不送給 LLM |

## 嘔吐與拒食（2026-12-27）

獸醫系看過就醫標準後的調整，由 Alan 同意在整合分支修改。

| `question_id` | 題目 | 值 | 顯示時機 |
| --- | --- | --- | --- |
| `vomiting_days` | 過去 7 天內，有幾天出現嘔吐？ | 整數 0～7，單位天 | 必答（可選不確定），取代 `vomiting` |
| `vomiting_24h` | 最近 24 小時內吐了幾次？ | 整數 0～99，單位次 | 選填，`vomiting_days` 為 1 以上才出現 |
| `appetite` | 近期食慾 | 原有選項加上 `refuse`（給牠食物也完全不吃） | 必答（可選不確定） |
| `hours_since_meal` | 你上次親眼看到牠吃東西，大約是幾小時前？ | 整數 0～168，單位小時前 | 選填，`appetite` 為 `refuse` 才出現 |

- 三個數字題都是既有的 `number` 題型，畫面用 －／＋ 按鈕，一開始留空。不確定是 `answer_state: "unknown"`、`value: null`。JSON Schema 和 `general-intake-v1` 版本名稱沒有改。
- 舊紀錄的 `vomiting`（`zero`／`one`／`few`／`many`）仍讀得懂；分不出幾天時用區間裡最多的天數判斷。同一份資料兩題都有時只看 `vomiting_days`。
- 還沒送出的舊草稿會被要求補答 `vomiting_days`。

就醫標準在 `src/petrag/red_flags.py` 的 `LIMITS`，達到數字（含）就只提示就醫，改標準不用改問卷：

| | 幼年 | 成年 | 老年 |
| --- | --- | --- | --- |
| 過去 7 天嘔吐天數 | 2 | 2 | 2 |
| 24 小時嘔吐次數 | 2 | 2 | 2 |
| 拒食時，上次進食是幾小時前 | 8 | 24 | 12 |

獸醫系的表寫範圍時取較嚴的一端。年齡層的分法和商品篩選相同（貓 1 歲、7 歲；犬依體型）；不知道年齡時用成年的標準。

拒食的判斷：

- 選了 `refuse` 才看時數。只是還沒到用餐時間，隔再久也不算。
- 從「上次有吃東西」算起，睡覺的時間也算。算法和時數還在請獸醫系確認。
- 選了 `refuse`，但時數是不確定、跳過或沒填：從嚴，直接提示就醫。
- `appetite` 選不確定：不攔，報告最上面提醒先隔開單獨餵食、觀察。
- 飼主自己寫「兩天不吃了」「昨晚到現在都沒吃」等一天左右以上的說法，也會提示就醫（`FASTING_TEXT`，不分年齡）；「整天沒吃零食」「兩天沒吃藥」不算。

## 緊急狀況與舌頭追問（2026-12-27）

**`emergency`**：問卷第一題，可複選，必答。選了任一種狀況，頁面立刻提醒就醫，報告也只提示就醫。

| 選項代碼 | 狀況 |
| --- | --- |
| `gdv` | 一直乾嘔但吐不出東西，或肚子突然鼓脹變硬 |
| `heatstroke` | 在高溫環境後狂喘、流濃稠口水、走路不穩，或體溫超過 40°C |
| `blue_tongue` | 舌頭突然變藍紫色 |
| `toxic` | 吃到或舔到有毒的東西 |
| `foreign_body` | 吞下不能吃的東西 |
| `trauma` | 被車撞、從高處摔下或受到重擊 |
| `chemical` | 化學品沾到眼睛或皮膚 |
| `lameness` | 腳不敢著地、拖行，或走路痛到叫 |
| `none` | 以上都沒有，不可和其他選項並選 |

不確定用既有的「不確定」按鈕（`answer_state: "unknown"`），不攔，報告最上面請飼主再確認。

**舌頭追問**：照片的 `blue_purple_tongue` 或 `pale_tongue` 是 `observed` 時，問 `tongue_color_change`（`usual`／`sudden`／`pink`）和 `tongue_color_signs`（可複選 `breathing`／`weak`／`none`）。兩種顏色都看到時只問一次，照偏紫判斷。原本的 `tongue_pallor_onset` 因為名稱對不上，從來沒有出現過，由這兩題取代；`tongue_redness_onset` 改成由 `red_tongue` 觸發。

| 飼主回答 | 偏紫 | 蒼白 |
| --- | --- | --- |
| 很喘或張口呼吸 | 立刻就醫 | 立刻就醫 |
| 突然變，而且沒精神 | 立刻就醫 | 立刻就醫 |
| 只有突然變，或只有沒精神 | 立刻就醫 | 近期看診 |
| 不確定（或沒回答）是不是突然變的 | 立刻就醫 | 近期看診 |
| 平常就這樣或其實是粉紅色，不確定有沒有喘或沒精神 | 近期看診 | 近期看診 |
| 平常就這樣或其實是粉紅色，也沒有其他症狀 | 照常分析 | 照常分析 |

倒數第二列是實作時補上的，討論的表格沒有這一格。

## 兩級就醫提示

- **立刻就醫**（`red_flags()`）：`status` 是 `referral`，不給飲食建議和商品。
- **近期看診**（`visit_soon()`）：照常給建議和商品，結果多一個 `vet_visit` 清單，報告最上面提醒安排看診。

| 近期看診的狀況 | 從哪裡知道 |
| --- | --- |
| 軟便 | 問卷 `stool` 選 `soft`，或飼主文字 |
| 水樣便 | 問卷 `stool` 選 `liquid`，或飼主文字；未滿 1 歲、同時嘔吐或 `energy` 選 `less` 時是立刻就醫 |
| 眼睛有分泌物 | 眼睛照片 `discharge`，或飼主文字；追問 `eye_discharge_type` 回答 `bloody` 時是立刻就醫 |
| 舌頭偏紫或蒼白 | 見上表 |
| 皮膚紅腫搔癢、脫毛、耳朵不適、口臭牙結石、打噴嚏或鼻涕、輕度跛行 | **問卷沒有題目問**，只有飼主自己寫到才抓得到（口臭在舌頭有潰瘍時會追問） |

飼主文字的規則在 `red_flags.py` 的 `URGENT_TEXT` 和 `SOON_TEXT`，不看病史欄位。

## 過敏原

問卷沒有專門的過敏題，只有「是否曾對藥物、食物或疫苗出現疑似不良反應」加一欄說明，所以：

- 回答「沒有」：當作沒有過敏。
- 回答「有」，說明裡提到食材（例如「吃雞肉會抓癢」）：排除含該類成分的商品，並在報告寫出是哪幾類。用關鍵字找，寧可多排除。
- 回答「有」，但看不出食材；或不確定、沒回答：不排除，報告會提醒沒有依過敏原篩選。

## 規則

- 不確定、跳過、未問都當作沒有資料，不當成「沒有」。
- 照片不是 `ok`（要重拍、失敗）就不放進 `observations`。
- 任一眼的照片看到瞇眼、混濁、外傷或出血，就只提示就醫，不給飲食建議和商品（標準取自夥伴舊版眼睛模組的急症分流）。看不清楚（`unknown`）不算。
- 報告會附 `data_notes`，寫明缺了什麼、照片是不是示範資料。
- `tests/test_session_package.py` 會讀夥伴的題目檔比對，他改題目或選項時測試會失敗。

## 報告怎麼回傳

完成時把現有報告排成純文字，放進狀態回報的 `report`（`src/petrag/handoff/report_text.py`），顯示在夥伴的頁面和歷史版本。
證型名稱沒有改；報告的 JSON 多了 `vet_visit` 和 `reminders` 兩個清單。完整 JSON 仍在 `GET /api/health-advice-requests/{id}/report`。

## 要和夥伴確認的

1. 排尿情況加選項「（貓）反覆進出貓砂盆但尿量少」。我們的紅旗已經預留，代碼暫定 `frequent_small`。
2. （2026-12-27 已在整合分支修好）舌頭追問的名稱和照片特徵對不上。
3. 不良反應能不能分開問食物，並提供過敏原選項。
4. 追問的答案沒有寫是哪一眼（資料包裡只有題目代碼），左右眼都有問時分不出來。
5. 舌頭照片看到出血，或追問回答「口腔出血」時，要不要直接列為就醫紅旗。目前只交給 LLM 判斷。
