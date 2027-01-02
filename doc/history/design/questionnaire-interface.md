# 問卷介面與題庫設計交接

> 這是歷史，不是現行規格。現在看 [questionnaire.md](../../spec/questionnaire.md)。

> 整合分支的新版規則見 [驗收與交接](../records/intake-review-2026-12-25.md) 及 [新版 API](../../spec/api.md)。舊版示範與下游只回報狀態的說明仍適用於舊客戶端。

更新：2026-12-17。問卷 v0.1 已接入；本頁說明目前固定題庫、選題規則及介面邊界。題目是產品初稿，仍需專業審閱，不等同獸醫診斷。

## 使用者看到的流程

```mermaid
flowchart TD
    G["一般問卷 v0.1：物種與寵物背景"] --> V["眼睛／舌像照片辨識"]
    V --> S["條件追問：依照片觀察與部位選固定題"]
    S --> F["共用問卷表單
選擇／填寫 → 儲存回答、不確定或跳過"]
    F --> A["伺服器依原題、版本與允許值驗證"]
    A --> P["保存回答、顯示已答及允許修改"]
    P --> H["送出時與影像結果一起存固定快照"]
```

一般問卷不依照片選題；條件追問由選題模組決定，UI 只呈現與收答。眼睛與舌像使用相同題型元件，related_image_ids 區分題目關聯的照片；一般背景題為空陣列。

## 已可直接重用

[public/questionnaire.js](../../../public/questionnaire.js) 的 createQuestionForm 接收 question、answer、onSave、onSavingChange、onError，回傳 DOM form。單選、複選、文字、數字、日期五種題型共用同一元件；具備儲存中防重複、不確定／跳過、欄位錯誤、已答修改及未保存草稿標記。元件不自行選題、不連 API、不編寫題目。

[public/app.js](../../../public/app.js) 負責將 onSave 接到回答 API、刷新 session 及保留尚未保存草稿。general v0.1 與 followup v0.1 共用相同表單與 answers 入口；各題可個別儲存、修改、不確定或跳過，重新載入恢復。

目前 API 與格式：

| 接點 | 內容／契約 |
| --- | --- |
| Node → UI：session.pending | [question-set](../../../contracts/schemas/question-set.schema.json)，待問題目 |
| Node → UI：session.answered | 原題 question 與 answer 配對，供修改 |
| UI → Node：POST /api/sessions/{id}/answers | [questionnaire-response](../../../contracts/schemas/questionnaire-response.schema.json)，接受 followup／followup-v0.1 或 general／general-v0.1 |
| 保存 → 下游 | [session-package](../../../contracts/schemas/session-package.schema.json) 中 questionnaire_responses；影像與回答各自保存 |

完整資料範例：[五題型題目](../../../contracts/examples/question-set.json)、[回答](../../../contracts/examples/questionnaire-response.json)。範例版本是格式示意，實際回傳題目的 questionnaire_version 才是填答版本，不能任意混用。

question_id 是題目的穩定代號；question_instance_id 是「這次檢查、這張照片所問的這一次題目」。同一題可能分別問左眼、右眼，因此不能只用 question_id 去重。實例 ID 由程式產生，設計同仁不必手填。unknown 表示已問但不知道、skipped 表示主動跳過；not_asked 由系統記錄，不能讓 UI 偽造回答。它們都不等於否定答案。

## 請設計同仁交付什麼

每題提供：

- 穩定的 question_id、所屬 general／followup、題目文字與 answer_type。
- 選項的 value（穩定代號）及 label（顯示文字）；需要「以上皆無」時，現行 multiple_choice 使用 none 且不可與其他項並選。
- 數字單位與有效範圍，文字長度等限制；未決定的限制留待討論，不由介面推測。
- followup 另外寫明適用物種、眼睛／舌像、對應特徵、何種 finding 才出題，以及已有回答時是否仍需問。
- 題目／選項修改時的版本與舊答案處理需求；不要把題目顯示文字當作 ID。

可先用表格交付以上欄位；不要求同仁寫 JavaScript 或資料庫。這是交接清單，不代表已定案的新題庫匯入 Schema。

題庫規則目前沒有通用 JSON 匯入／管理後台。現行示範定義位於 [templates.mjs](../../../src/questionnaire/templates.mjs)，示範選題位於 [selection.mjs](../../../src/questionnaire/selection.mjs)，回答驗證位於 [answers.mjs](../../../src/questionnaire/answers.mjs)。同仁交付正式內容後，再依實際需要接入 general 問卷與可配置題庫；不能只替換題目文字就宣稱正式問卷已完成。

## 分工與驗收

題庫設計同仁負責內容、選項與選題條件；入口程式負責呈現、版本與關聯驗證、回答保存、修改與缺漏提示；後續模組負責多模態推論與健康建議。問卷與影像觀察互不覆寫。

接正式題庫時驗收：一般問卷能先填、照片後只問符合條件的題、已答不重問、改答案可保存、換圖舊追問不混入目前包、未知／跳過不當否定，以及健康建議快照保存的是送出當時資料。

## Questionnaire v0.1 已接入（2026-12-17）

確認物種後顯示一般問卷，包含稱呼、體重、生活環境、活動、量體重日期、年齡階段、本次狀況開始時間、食慾精神、排便排尿、用藥／保健品、外傷／刺激接觸。所有題目可不確定或跳過；內容只作資料收集，不推導疾病或健康結論。

UI session wrapper 新增 general_questions，符合既有 question-set。回答保存在既有 package.questionnaire_responses 的 general 區塊，不混入 followup。建立檢查保存的 species 不可從一般問卷覆寫；若要換物種需建立另一次檢查。內容改變照既有規則增加 session_version。

題目定義在 templates.mjs 的 generalQuestions；眼睛與舌頭追問由 questionsForFinding 依 observed 特徵選出。v0.1 不把一般回答送給影像模型，也不把影像觀察改寫成飼主回答。
