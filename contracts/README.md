# 資料契約

更新：2026-12-10。狀態：使用者確認的格式與目前 JSON Schema 草案。Schema 尚有跨物件及題目語意需程式另外驗證；正式版本策略待定。

## 交接索引

| 資料 | 交接方 | Schema | 完整範例 |
| --- | --- | --- | --- |
| 照片 metadata | UI → 影像入口 | [photo-input-metadata](schemas/photo-input-metadata.schema.json) | [輸入](examples/photo-input-metadata.json) |
| 逐張影像結果 | 影像 → UI／選題／彙整 | [image-analysis-result](schemas/image-analysis-result.schema.json) | [眼睛](examples/eye-result.json)、[舌像](examples/tongue-result.json)、[局部失敗](examples/eye-partial-failure.json) |
| 選題輸入 | 目前結果與已答 → 選題 | [followup-selection-request](schemas/followup-selection-request.schema.json) | [選題請求](examples/followup-selection-request.json) |
| 題目清單 | 問卷／追問 → UI | [question-set](schemas/question-set.schema.json) | [五種題型](examples/question-set.json)、[空待問](examples/no-followup.json) |
| 回答清單 | UI／流程 → 回答處理 | [questionnaire-response](schemas/questionnaire-response.schema.json) | [回答](examples/questionnaire-response.json) |
| 本次資料包 | 彙整 → 下載／未來下游 | [session-package](schemas/session-package.schema.json) | [資料包](examples/session-package.json) |
| 整份請求錯誤 | 接收端 → 呼叫端 | [request-error](schemas/request-error.schema.json) | [錯誤](examples/request-error.json) |

實際 API、UI session wrapper 及單張補件如何組合，見 [API](../docs/API.md)。本文件不代表下游已有接收程式。

## 格式與識別

使用 JSON Schema draft 2020-12。$id 是本地契約識別碼，驗證時預先載入本目錄 schema，不要求從網址下載。沒有擅加新的共用 schema_version；questionnaire_version 是另一個已確認欄位。

pet_id/session_id 配對同一寵物與同次檢查；image_id 辨認照片，meta.request_id 辨認分析執行。meta 由後端產生，包含 analyzed_at、source、model；mock 的 model=null。

照片輸入 species 必填 dog／cat；結果與下游是否另附物種快照仍待定。目前 session 另保存 species，general 回答也保留物種。

## 影像結果語意

| status | image_quality.overall | observations | retake_instructions | error |
| --- | --- | --- | --- | --- |
| ok | good | 至少一項可用觀察；其他可 unknown | [] | null |
| retake_required | poor，issues 非空 | null | 至少一項提示 | null |
| unable_to_assess | good 或 unknown | null | [] | null |
| processing_failed | 已知品質或 null | null | [] | code、message |

overall 是整體照片適用性，不是健康程度。局部品質問題可和其他可用觀察並存；需重拍是正常結果，不等於系統出錯。

眼睛 images 完整結果一左一右，各自八項三態字串；舌像一張，不帶 view，十九項為 finding／regions。完整定義、區域與判讀條件見 [FEATURES](../docs/FEATURES.md)。不帶 safety、辨證或健康風險。

品質共用代碼為 blur、too_dark、overexposed、glare、occluded、not_pet、low_resolution；部位專用 no_eye_visible／no_tongue_visible。提示是拍攝建議，不放診斷或就醫判斷。

## 問卷語意

題目有 question_id（種類）、question_instance_id（具體問題）、related_image_ids。單選／多選帶 options；文字／數字／日期不帶 options。數字可帶 unit，constraints 來自可信的伺服器題目。

| answer_state | value |
| --- | --- |
| answered | 依原題型別：選項代碼、代碼清單、文字、數字或 YYYY-MM-DD |
| unknown | null |
| skipped | null |
| not_asked | null，由流程記錄 |

不確定不是普通選項；none 表示「以上皆無」，多選時與其他選項互斥。未答、未問與不確定不當成否定或數字零。單位不塞進數字值。

questions 是目前待問清單；[] 不代表健康正常或資料完整。已答與跳過不自動重問，但可修改。實際示範題版本與可提交的實例由服務提供，範例不是可直接送往任意 session 的固定題目。

## 彙整與跨物件驗證

選題輸入與下游資料包使用 image_results、questionnaire_responses，保留各部位及問卷邊界。資料可不齊，只放目前採用的照片版本；下游決定是否可推論，不由彙整補答案。

Schema 之外仍需驗證：

1. 子物件 pet_id/session_id 一致，照片與題目 ID 不重複且關聯存在。
2. 依原題與版本檢查 value 型別、選項、none 互斥、文字 trim、日期與數字限制。
3. 具體追問對象、去重、not_asked 來源及已答歷史的真實流程。
4. 照片內容雜湊、替換、並行／重試及失效回答，不混入舊版本。
5. 視覺判讀的正確性；格式通過不等於看圖準確。

目前 src/validation 載入 schema，各模組另做相應關聯驗證；不要假設所有尚未定案的通用規則都已實作，缺口見 [ROADMAP](../docs/ROADMAP.md)。

## 相容性與維護

新格式不相容於原 eye-result v0.2；舊版留在眼睛分支。API 的 metadata 檔案綁定、補件、保存仍是暫行選擇。修改格式須同時更新 Schema、完整範例、使用者決策及相關驗證；不能在其他文件另造一套不一致的 JSON。

本目錄範例與 Schema 不因這次文件整理而改內容。驗證方法與結果集中於 [TESTING](../docs/TESTING.md)。
