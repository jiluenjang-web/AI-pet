# 夥伴資料 → PetProfile 對照

2026-12-27，對照本分支的 `general-intake-v1`（51 題）和 `followup-v0.1`（照片追問）。
程式在 `src/petrag/sources/session_package.py` 與 `intake_v1.py`。
問卷原本是夥伴 `integration/vision-questionnaire-intake`（0dddcd8）的 46 題，我們在 2026-12-27 改了嘔吐和食慾的問法、加上皮膚、耳朵口鼻兩題和舌頭追問，見「嘔吐與拒食」「皮膚、耳朵口鼻與行為」「舌頭追問」。
舊版 11 題（`general-v0.1`）仍然讀得懂，已建立的舊紀錄可以照樣送。

## 51 題放到哪裡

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
| `intake`（就醫提示） | `energy`、`stool`、`urination`、`vomiting_days`、`vomiting_24h`、`appetite`、`hours_since_meal`、`skin_coat`、`ear_airway`、`behavior` | 原始答案，直接判斷；舊紀錄的 `vomiting` 也讀。照片追問的 `eye_discharge_type`、`tongue_color_change`、`tongue_color_signs` 也放這裡 |
| `photo_signs`（就醫提示） | 眼睛的瞇眼、混濁、外傷出血、分泌物、發紅、眼皮腫脹；舌頭的偏藍紫、偏淡白 | 特徵代碼 |
| `unsure` | `appetite` 選了不確定 | 報告最上面提醒再確認 |
| `observations.tongue`、`observations.eyes` | 舌頭 19 項、眼睛 8 項特徵 | 代碼轉成中文 |
| 不使用 | `pet_name` | 和建議無關，也不送給 LLM |

## 疫苗日期與名稱（2027-01-02）

`vaccination` 選「有」才出現兩題選填：`vaccine_date`（最近一次接種日期，`date` 題型，1990-01-01 到今天）和 `vaccine_notes`（疫苗名稱）。以前日期和名稱一起寫在 `vaccine_notes`，所以 ID 保留不變，舊答案照原文顯示和帶入，不拆日期。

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
- 從「上次有吃東西」算起，睡覺的時間也算。獸醫系 2026-12-27 確認：從上次有吃東西開始算；給食物不吃是發現症狀的時間點，不等於空腹時間。
- 選了 `refuse`，但時數是不確定、跳過或沒填：從嚴，直接提示就醫。
- `appetite` 選不確定：不攔，報告最上面提醒先隔開單獨餵食、觀察。
- 飼主自己寫「兩天不吃了」「昨晚到現在都沒吃」等一天左右以上的說法，也會提示就醫（`FASTING_TEXT`，不分年齡）；「整天沒吃零食」「兩天沒吃藥」不算。

## 皮膚、耳朵口鼻與行為（2026-12-27）

為了療養分析加的選填題，答案放進 `owner_report.notes` 給 AI 推測證型和搜尋。不確定用既有的「不確定」按鈕。

| `question_id` | 選項代碼 |
| --- | --- |
| `skin_coat`（可複選） | `itchy` 很癢、`red` 發紅或流膿、`greasy` 毛油膩或有異味、`flaky` 毛乾有細屑、`shedding` 掉毛變多、`none` |
| `ear_airway`（可複選） | `ear_discharge` 耳朵分泌物多或有臭味、`ear_dry` 耳朵乾、發紅或脫屑、`bad_breath` 口臭、`sneeze` 流鼻涕或常打噴嚏、`dry_cough` 乾咳、`wet_cough` 有痰的濕咳、`none` |
| `behavior` 新增選項 | `irritable` 易怒或有攻擊性、`fearful` 變得膽小、怕聲音、`limp` 走路一跛一跛 |

這一頁的標題從「活動、睡眠與日常行為」改成「活動、行為與身體狀況」。

## 舌頭追問（2026-12-27）

照片的 `blue_purple_tongue` 或 `pale_tongue` 是 `observed` 時，問 `tongue_color_change`（`usual`／`changed_within_14_days`／`changed_over_14_days`／`pink`，舊紀錄另有 `sudden`）和 `tongue_color_signs`（可複選 `breathing`／`weak`／`none`）。兩種顏色都看到時只問一次，照偏紫判斷。原本的 `tongue_pallor_onset` 因為名稱對不上，從來沒有出現過，由這兩題取代；`tongue_redness_onset` 改成由 `red_tongue` 觸發。

| 飼主回答 | 偏紫 | 蒼白 |
| --- | --- | --- |
| 很喘或張口呼吸 | 立刻就醫 | 立刻就醫 |
| 變了顏色（不論 14 天內或超過 14 天），而且沒精神 | 立刻就醫 | 立刻就醫 |
| 只有變了顏色（不論 14 天內或超過 14 天），或只有沒精神 | 立刻就醫 | 近期看診 |
| 不確定（或沒回答）有沒有變 | 立刻就醫 | 近期看診 |
| 平常就這樣或其實是粉紅色，不確定有沒有喘或沒精神 | 近期看診 | 近期看診 |
| 平常就這樣或其實是粉紅色，也沒有其他症狀 | 照常分析 | 照常分析 |

倒數第二列是實作時補上的，討論的表格沒有這一格。

## 發生時間以 14 天區分（2027-01-02）

照片追問裡問「何時開始／注意到」的題目（`*_onset`）和 `tongue_color_change`，用 14 天粗略分成較短期和較長期，第 14 天算 14 天內。

| 選項 | 代碼 | 給 AI 的說法 |
| --- | --- | --- |
| 今天才注意到、14 天內 | `today`、`within_14_days`、`changed_within_14_days` | 14 天內的變化：（哪些狀況） |
| 超過 14 天 | `over_14_days`、`changed_over_14_days` | 持續超過 14 天：（哪些狀況） |
| 反覆出現、平常就有、不確定 | `recurring`、`longstanding`、`unknown` | 不歸類 |

- 舊選項 `within_7_days`、`over_7_days`、`new_change`、`sudden` 不再提供，但舊紀錄仍可打開、顯示和送出，不歸類。清單在 `templates.mjs` 的 `retiredOptions`。
- 舊版 11 題問卷的 `symptom_onset` 沒有改。
- 就醫分級不看 14 天。

## 兩級就醫提示

問卷只問療養建議需要的資訊，不為了篩急症另外開題（Alan，2026-12-27）。答案、飼主文字或照片剛好看得出來時才提示，飼主沒提到的就抓不到。

- **立刻就醫**（`red_flags()`）：`status` 是 `referral`，不給飲食建議和商品。
- **近期看診**（`visit_soon()`）：照常給建議和商品，結果多一個 `vet_visit` 清單，報告最後提醒安排看診。

| 立刻就醫 | 從哪裡知道 | 分級依據 |
| --- | --- | --- |
| 糞便帶血或黑色、排尿費力、只有幾滴、尿液粉紅或紅色 | 問卷 `stool`、`urination`；血便、血尿、尿不出來等也看文字 | 獸醫系 |
| 貓反覆進出貓砂盆但尿量少 | 飼主文字 | 獸醫系 |
| 嘔吐、拒食達到標準 | 問卷，標準見「嘔吐與拒食」；也看文字 | 獸醫系，範圍取較嚴的一端 |
| 吐血、呼吸困難、抽搐、昏迷癱軟 | 飼主文字 | 獸醫系；把「一直喘」算成呼吸困難是我們的判斷，待問獸醫系 |
| 吃到有毒的東西、吞下異物 | 飼主文字 | 獸醫系；有毒食物和異物的例子多半是我們補的 |
| 胃扭轉：乾嘔吐不出東西，或肚子鼓脹變硬 | 飼主文字描述的症狀 | 獸醫系 |
| 中暑：高溫後狂喘、走不穩，或體溫 40°C 以上 | 飼主文字描述的症狀 | 獸醫系 |
| 腳不敢著地、拖行、痛到叫 | 飼主文字 | 獸醫系 |
| 舌頭突然變藍紫，或偏紫、蒼白且有其他症狀 | 舌頭照片加追問；也看文字 | 獸醫系，各種組合的分級是我們的判斷 |
| 眼睛瞇眼、混濁、外傷或出血 | 眼睛照片或飼主文字 | 照片是獸醫系看過的；文字比照照片是我們的判斷 |
| 碰撞、從高處摔下、接觸化學品 | 飼主文字 | 我們的判斷 |
| 水樣便，而且未滿 1 歲、同時嘔吐或精神變差 | 問卷，水樣便也看文字 | 我們的判斷 |

兩級的每個理由都附上「依據」（眼睛照片、舌頭照片、問卷的回答或飼主填寫的描述）和「可能的問題」，放在結果的 `urgent`（立刻就醫）或 `visit_details`（近期看診）清單。內容來自 `src/petrag/urgent_causes.py` 和 `soon_causes.py` 的固定對照表，依物種和是否未滿 1 歲區分，不經過 LLM。知識庫只有泌尿道阻塞、胃扭轉、貓脂肪肝、洋蔥中毒等少數急症的內容，其餘引用 Merck、Cornell、VCA 的公開頁面；整張表還沒經獸醫審閱。新增就醫理由時，對照表也要加。

| 近期看診 | 從哪裡知道 | 分級依據 |
| --- | --- | --- |
| 軟便 | 問卷 `stool` 或飼主文字 | 獸醫系 |
| 皮膚紅腫、搔癢、皮屑 | 問卷 `skin_coat` 的 `itchy`、`red`、`flaky`，或飼主文字 | 獸醫系 |
| 脫毛 | 問卷 `skin_coat` 的 `shedding`，或飼主文字 | 獸醫系寫的是局部脫毛；「掉毛變多」也算是我們的判斷 |
| 耳朵不適、口臭、打噴嚏或鼻涕 | 問卷 `ear_airway`，或飼主文字 | 獸醫系 |
| 輕度跛行 | 問卷 `behavior` 的 `limp`，或飼主文字 | 獸醫系 |
| 眼睛有分泌物 | 眼睛照片或飼主文字 | 獸醫系 |
| 眼睛發紅或腫脹 | 眼睛照片或飼主文字 | 我們的判斷，待問獸醫系 |
| 眼睛分泌物帶血 | 照片追問或飼主文字 | 我們的判斷，待問獸醫系 |
| 水樣便，沒有上面的加重狀況 | 問卷 `stool` 或飼主文字 | 我們的判斷，待問獸醫系 |
| 舌頭偏紫或蒼白的部分組合 | 見「舌頭追問」 | 我們的判斷 |

毛油膩和咳嗽沒有明寫在獸醫系的清單上，只給療養分析用。

飼主文字不看病史欄位。「沒有抽搐」「沒有乾嘔」「差點被車撞」「不讓牠吃巧克力」「兩年前誤食」不算；「有點脹」「吃飽脹脹的」「偶爾乾嘔」「玩到狂喘」「運動後一直喘」「摸頭時瞇眼」也不攔。文字規則在 `red_flags.py` 的 `RULES`、`URGENT_TEXT`、`EYE_TEXT`、`SOON_TEXT`。

上面每一項都有驗收測試：`tests/test_vet_rules.py` 從問卷答案走到報告，確認停在哪一級。程式和文件還不一致的說法列在同一個檔案的 `KNOWN_MISSED`（漏掉）和 `KNOWN_FALSE_ALARMS`（誤攔）。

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
