# 問卷規格

題目、必答、追問、版本和帶入規則都看這一份。題數只寫在這裡，其他文件連過來，不要再抄一次。

- 答案怎麼轉給建議流程：[intake-mapping.md](intake-mapping.md)
- 哪些答案會提示就醫：[vet-rules.md](vet-rules.md)
- 送出與讀取的 API：[api.md](api.md)
- 為什麼這樣設計：[decisions.md](../core/decisions.md#問卷)；早期的設計討論在 [history/design](../history/design/questionnaire-interface.md)

> 題庫還沒經過中獸醫或獸醫審閱。它收集資料，不做診斷。

## 現況

| 問卷 | 版本 | 內容 |
| --- | --- | --- |
| 一般問卷 | `general-intake-v1` | **52 題，17 題必答**，分六頁 |
| 照片追問 | `followup-v0.1` | 依照片看到的特徵出題，最多幾題不固定 |
| 舊版一般問卷 | `general-v0.1` | 11 題，只給舊客戶端和舊紀錄 |

| 要改什麼 | 程式在哪裡 |
| --- | --- |
| 一般問卷的題目和選項 | `integration/intake/questions.mjs` |
| 必答、帶入、條件顯示、數字範圍 | `src/questionnaire/intake.mjs` |
| 照片追問的題目和觸發特徵 | `src/questionnaire/templates.mjs` |
| 選題、已答不重問 | `src/questionnaire/selection.mjs` |
| 回答驗證 | `src/questionnaire/answers.mjs` |
| 畫面 | `public/intake.js`、`public/questionnaire.js` |

改題目時要一起改的地方：本頁、[intake-mapping.md](intake-mapping.md)、`src/petrag/sources/intake_v1.py`。`tests/test_session_package.py` 會拿題目檔比對，漏改會失敗。

## 出題原則

1. 只問療養分析用得到的事，不為了篩急症另外開題。
2. 題目由伺服器持有，AI 不臨時編題。
3. 沒問、跳過、不確定，都不等於「沒有」。
4. `question_id` 和選項代碼是穩定代號，改文字時不要改代號。

## 一般問卷的題目

「新檢查時」指同一隻寵物開始新檢查時，舊答案怎麼處理，見[下面的說明](#同一隻寵物開始新檢查)。

### 第 1 頁：基本資料（9 題）

| `question_id` | 題目 | 題型 | 必答 | 新檢查時 |
| --- | --- | --- | --- | --- |
| `species` | 物種 | 單選 | ✓ | 自動帶入 |
| `age` | 目前年齡 | 年齡 | ✓ | 確認後帶入 |
| `pet_name` | 寵物稱呼 | 文字 |  | 自動帶入 |
| `breed` | 品種或混種（米克斯可直接填寫） | 文字 |  | 自動帶入 |
| `sex` | 性別 | 單選 | ✓ | 自動帶入 |
| `neutered` | 是否已結紮？ | 單選 | ✓ | 確認後帶入 |
| `weight_kg` | 最近量到的體重（公斤） | 數字 |  | 確認後帶入 |
| `weight_recency` | 這次體重是多久前量的？ | 單選 |  | 重新填 |
| `weight_trend` | 過去一個月的體重趨勢 | 單選 |  | 重新填 |

### 第 2 頁：本次紀錄與生活環境（7 題）

| `question_id` | 題目 | 題型 | 必答 | 新檢查時 |
| --- | --- | --- | --- | --- |
| `purpose` | 這次拍照的主要原因 | 單選 | ✓ | 重新填 |
| `concern` | 這次最想記錄什麼？可用自己的話描述 | 文字 |  | 重新填 |
| `observer` | 過去 7 天你有幾天親自照顧牠？ | 單選 |  | 重新填 |
| `living_environment` | 平常主要生活在哪裡？ | 單選 |  | 確認後帶入 |
| `environment_changes` | 近一個月的生活變動 | 複選 |  | 重新填 |
| `temperature_preference` | 平常同時有涼處和暖處可選時，牠常在哪裡休息？ | 單選 | ✓ | 確認後帶入 |
| `strangers` | 平常遇到陌生人，最常有什麼反應？ | 單選 |  | 確認後帶入 |

### 第 3 頁：日常飲食與飲水（11 題）

| `question_id` | 題目 | 題型 | 必答 | 新檢查時 |
| --- | --- | --- | --- | --- |
| `diet` | 平常吃哪些主食？ | 複選 | ✓ | 確認後帶入 |
| `ration` | 主食名稱、主要食材、每餐份量與單位、每天餐數、已吃多久 | 文字 |  | 確認後帶入 |
| `extras` | 平常的零食、潔牙骨、人食或包藥食物，請寫種類、份量及頻率 | 文字 |  | 確認後帶入 |
| `food_allergies` | 牠對哪些食物過敏，或吃了會不舒服？ | 複選 | ✓ | 確認後帶入 |
| `feeding` | 平常如何餵食？ | 單選 |  | 確認後帶入 |
| `appetite` | 近期食慾 | 單選 | ✓ | 重新填 |
| `hours_since_meal` | 你上次親眼看到牠吃東西，大約是幾小時前？；`appetite` 為 `refuse` 才出現 | 數字 |  | 重新填 |
| `food_intake` | 近期實際吃下的食量 | 單選 |  | 重新填 |
| `water_intake` | 近期主動喝水的量 | 單選 | ✓ | 重新填 |
| `water_source` | 如何觀察飲水量？ | 單選 |  | 確認後帶入 |
| `water_notes` | 若有紀錄，請寫每日飲水量（毫升）、量測天數與是否包含食物加水 | 文字 |  | 重新填 |

### 第 4 頁：近期排泄與消化（7 題）

| `question_id` | 題目 | 題型 | 必答 | 新檢查時 |
| --- | --- | --- | --- | --- |
| `stool_frequency` | 近期每天排便次數 | 單選 |  | 重新填 |
| `stool` | 近期看過的糞便外觀 | 複選 | ✓ | 重新填 |
| `urine_frequency` | 近期每天排尿次數 | 單選 |  | 重新填 |
| `urine_volume` | 近期每日總尿量或貓砂尿塊總量 | 單選 | ✓ | 重新填 |
| `urination` | 近期曾注意到哪些排尿情況？ | 複選 |  | 重新填 |
| `vomiting_days` | 過去 7 天內，有幾天出現嘔吐？ | 數字 | ✓ | 重新填 |
| `vomiting_24h` | 最近 24 小時內吐了幾次？；`vomiting_days` 為 1 以上才出現 | 數字 |  | 重新填 |

### 第 5 頁：活動、行為與身體狀況（8 題）

| `question_id` | 題目 | 題型 | 必答 | 新檢查時 |
| --- | --- | --- | --- | --- |
| `activity_baseline` | 平常每天主動散步、玩耍或奔跑多久？ | 單選 |  | 確認後帶入 |
| `energy` | 近期精神與互動意願 | 單選 | ✓ | 重新填 |
| `activity` | 近期活動量 | 單選 |  | 重新填 |
| `sleep` | 近期睡眠總時間 | 單選 | ✓ | 重新填 |
| `behavior` | 近期與平常相比，有哪些行為變化？ | 複選 |  | 重新填 |
| `skin_coat` | 近期皮膚與毛髮有哪些狀況？ | 複選 |  | 重新填 |
| `ear_airway` | 近期耳朵、口鼻與呼吸有哪些狀況？ | 複選 |  | 重新填 |
| `patterns` | 若有變化，常出現在何時？可記錄早晚、氣溫、潮濕或活動前後的差異 | 文字 |  | 重新填 |

### 第 6 頁：既往病史與照護（10 題）

`notes` 仍屬於這一組，但畫面上放在第四步「補充回答」，見 [workflow.md](workflow.md#分頁與步驟列)。

| `question_id` | 題目 | 題型 | 必答 | 新檢查時 |
| --- | --- | --- | --- | --- |
| `history` | 過去是否有獸醫確診的疾病、重大外傷或手術？ | 單選 | ✓ | 確認後帶入 |
| `history_notes` | 如有，請記錄名稱、約略年份、目前是否仍在追蹤及最近檢查結果；`history` 選「有」才出現 | 文字 |  | 確認後帶入 |
| `medications` | 目前或過去 30 天使用過哪些產品？ | 複選 | ✓ | 確認後帶入 |
| `medication_notes` | 如有，請逐項寫名稱、每次用量與單位、使用頻率、開始或停用日期；`medications` 選了產品才出現 | 文字 |  | 確認後帶入 |
| `reactions` | 過去是否曾對藥物、食物或疫苗出現疑似不良反應？ | 單選 |  | 確認後帶入 |
| `reaction_notes` | 如有，請記錄接觸項目、看到的反應及發生時間；`reactions` 選「有」才出現 | 文字 |  | 確認後帶入 |
| `vaccination` | 是否曾接種疫苗？ | 單選 |  | 確認後帶入 |
| `vaccine_date` | 最近一次接種日期；`vaccination` 選「有」才出現 | 日期 |  | 確認後帶入 |
| `vaccine_notes` | 疫苗名稱；`vaccination` 選「有」才出現 | 文字 |  | 確認後帶入 |
| `notes` | 其他希望補充的日常觀察或照護紀錄 | 文字 |  | 重新填 |

## 必答規則

- 物種一定要選狗或貓，建立檢查後不能改；要換物種就開新檢查。其餘 16 題可以選「不確定」。
- 必答題不能跳過。草稿可以留白、可以切換頁面，按送出時才逐題核對，缺的題目會列出來讓飼主跳過去補。
- 「沒有機會觀察」「未看到糞便」算有回答。
- 隱藏的細項不送出，父題改了答案，細項的舊答案會移除。

## 特殊題型

- **年齡**用一題填寫，存成 `3y5m:estimated` 或 `3y5m:exact`，讀回時還原成歲、月和是否估計。
- **體重**上限狗 160 公斤、貓 25 公斤，只擋打錯的數字。以前存下的超標體重要改好才能送出。
- **文字題**最多 500 字。

### 嘔吐與拒食

| `question_id` | 題目 | 值 | 顯示時機 |
| --- | --- | --- | --- |
| `vomiting_days` | 過去 7 天內，有幾天出現嘔吐？ | 整數 0～7，單位天 | 必答（可選不確定），取代 `vomiting` |
| `vomiting_24h` | 最近 24 小時內吐了幾次？ | 整數 0～99，單位次 | 選填，`vomiting_days` 為 1 以上才出現 |
| `appetite` | 近期食慾 | 原有選項加上 `refuse`（給牠食物也完全不吃） | 必答（可選不確定） |
| `hours_since_meal` | 你上次親眼看到牠吃東西，大約是幾小時前？ | 整數 0～168，單位小時前 | 選填，`appetite` 為 `refuse` 才出現 |

- 三個數字題都是既有的 `number` 題型，畫面用 －／＋ 按鈕，一開始留空。不確定是 `answer_state: "unknown"`、`value: null`。JSON Schema 和 `general-intake-v1` 版本名稱沒有改。
- 舊紀錄的 `vomiting`（`zero`／`one`／`few`／`many`）仍讀得懂；分不出幾天時用區間裡最多的天數判斷。同一份資料兩題都有時只看 `vomiting_days`。
- 還沒送出的舊草稿會被要求補答 `vomiting_days`。

### 疫苗日期與名稱

`vaccination` 選「有」才出現兩題選填：`vaccine_date`（最近一次接種日期，`date` 題型，1990-01-01 到今天）和 `vaccine_notes`（疫苗名稱）。以前日期和名稱一起寫在 `vaccine_notes`，所以 ID 保留不變，舊答案照原文顯示和帶入，不拆日期。

### 皮膚、耳朵口鼻與行為

為了療養分析加的選填題，答案放進 `owner_report.notes` 給 AI 推測證型和搜尋。不確定用既有的「不確定」按鈕。

| `question_id` | 選項代碼 |
| --- | --- |
| `skin_coat`（可複選） | `itchy` 很癢、`red` 發紅或流膿、`greasy` 毛油膩或有異味、`flaky` 毛乾有細屑、`shedding` 掉毛變多、`none` |
| `ear_airway`（可複選） | `ear_discharge` 耳朵分泌物多或有臭味、`ear_dry` 耳朵乾、發紅或脫屑、`bad_breath` 口臭、`sneeze` 流鼻涕或常打噴嚏、`dry_cough` 乾咳、`wet_cough` 有痰的濕咳、`none` |
| `behavior` 新增選項 | `irritable` 易怒或有攻擊性、`fearful` 變得膽小、怕聲音、`limp` 走路一跛一跛 |

## 照片追問

照片辨識後，特徵是 `observed`（有觀察到）才出題，`unknown` 不出題。眼睛的題目會分左右眼各問一次。

| 照片特徵 | 題目 |
| --- | --- |
| 眼睛 `redness`、`eyelid_swelling`、`tearing`、`third_eyelid_protrusion` | 大約何時開始（`*_onset`） |
| 眼睛 `discharge` | 分泌物接近哪一種（`eye_discharge_type`） |
| 眼睛 `squinting` | 有沒有瞇眼、怕光或揉眼睛（`eye_discomfort`） |
| 眼睛 `cloudiness` | 視力或行走有沒有改變（`eye_vision_change`） |
| 眼睛 `injury_or_bleeding` | 拍照前有沒有外傷或刺激物（`eye_incident`） |
| 舌頭 `dark_pigmentation` | 大約何時注意到（`tongue_dark_area_onset`） |
| 舌頭 `red_tongue` | 在自然光下再看一次，發紅大約何時開始（`tongue_redness_onset`）；比其他 `*_onset` 多一個選項「再看一次其實是粉紅色」（`pink`） |
| 舌頭 `blue_purple_tongue`、`pale_tongue` | 在自然光下再看一次顏色（`tongue_color_change`），現在有沒有很喘或沒精神（`tongue_color_signs`） |
| 舌頭 `ulcer_like_defect` | 有沒有口臭、流口水或吃變慢（`tongue_oral_discomfort`） |
| 舌頭 `visible_blood` | 有沒有看到出血（`tongue_bleeding`） |

- 舌頭兩種顏色都看到時只問一次。光線會讓照片偏色，所以要飼主再看一次，才決定就醫分級，見 [vet-rules.md](vet-rules.md#舌頭顏色)。
- 舌頭偏紅的追問選「再看一次其實是粉紅色」時，偏紅不交給調養分析；選「平常就有」時只當參考，見 [intake-mapping.md](intake-mapping.md#舌頭偏紅)。
- `question_instance_id` 代表「這次檢查、這張照片問的這一題」，由程式產生。去重要用它，不能只用 `question_id`。
- 換照片後不再觸發的題目，舊答案移到 `answer_archive`，不進資料包。

### 發生時間以 14 天區分

照片追問裡問「何時開始／注意到」的題目（`*_onset`）和 `tongue_color_change`，用 14 天粗略分成較短期和較長期，第 14 天算 14 天內。

| 選項 | 代碼 | 給 AI 的說法 |
| --- | --- | --- |
| 今天才注意到、14 天內 | `today`、`within_14_days`、`changed_within_14_days` | 14 天內的變化：（哪些狀況） |
| 超過 14 天 | `over_14_days`、`changed_over_14_days` | 持續超過 14 天：（哪些狀況） |
| 反覆出現、平常就有、其實是粉紅色、不確定 | `recurring`、`longstanding`、`pink`、`unknown` | 不歸類 |

- 舊選項 `within_7_days`、`over_7_days`、`new_change`、`sudden` 不再提供，但舊紀錄仍可打開、顯示和送出，不歸類。清單在 `templates.mjs` 的 `retiredOptions`。
- 舊版 11 題問卷的 `symptom_onset` 沒有改。
- 就醫分級不看 14 天。

## 儲存、離線與版本

- 每次修改自動儲存，逐題合併。同一題以最後修改時間為準，時間相同時保留伺服器已有的答案。裝置時鐘不準可能影響先後。
- 斷線時答案先存在瀏覽器，重連後補送，伺服器確認後才清掉暫存。第一次使用要連線；離線時不能送照片，也不能正式送出。
- 正式送出後仍可修改。每次送出各存一份快照並配一份報告，舊版本和舊報告都查得到。例如第一次送出體重 5 公斤，後來改成 7 公斤再送，第一版仍然是 5 公斤。
- 沒有帳號，也不跨裝置同步。清除瀏覽器紀錄不會刪除伺服器上的資料。

## 同一隻寵物開始新檢查

| 處理方式 | 哪些題目 |
| --- | --- |
| 自動帶入 | 物種、稱呼、品種、性別 |
| 顯示上次的答案，按「確認沿用」才算這次的 | 上表標「確認後帶入」的題目，例如年齡、體重、主食、病史 |
| 重新填 | 其餘當次觀察，例如食慾、糞便、精神 |

只從同一個瀏覽器記住的最近一次正式送出帶入，不會用寵物 ID 去查別人的歷史。照片和追問每次重新取得。

## 要停用題目或選項時

不要直接刪除。題目移到 `questions.mjs` 的 `retired`，追問選項移到 `templates.mjs` 的 `retiredOptions`，舊紀錄才打得開。目前停用的題目是 `vomiting` 和 `emergency_signs`。
