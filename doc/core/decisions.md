# Agent 共用決策

更新：2026-12-17。此頁是當前工作方向；歷史原文另存，不能拿舊未完成狀態覆蓋現況。規格已由本次使用者確認，不代表其他隊友已完成協調。

## 犬貓問卷整合分支交接

見[規劃、來源與驗收案例](../history/design/vision-intake-handoff.md)。已確認沿用共用服務與資料庫，採用 46 題、16 題必須回應及分階段填寫。新介面已接入 general-intake-v1，保留舊客戶端與已建立的 v0.1 檢查。自動儲存、逐題修改時間、離線續填、智慧帶入和歷史快照見[驗收紀錄](../history/records/intake-review-2026-12-25.md)。

## 2027-01-02：問卷拿掉「緊急狀況」題

使用者 Alan 決定：拿掉同一天稍早加入的必答題 `emergency_signs`，維持 2026-12-27「不為了篩急症另外開題」。`food_allergies` 保留，因為推薦商品需要。問卷共 52 題、17 題必答；Schema 與版本名稱不變。

- 急症仍由其他題目的答案、照片和飼主文字判斷，規則沒有改。文字規則會漏掉不少說法，改用 LLM 判讀飼主文字的做法還在討論，尚未決定。
- 舊紀錄已經存下的答案照樣顯示，勾了任何一項仍然只提示就醫。

## 2027-01-02：報告連結、照片錯誤、體重上限

使用者 JJL 要求修正四個操作問題：

- 報告完成後，重新整理或按「返回資料」，在「先認識這位小夥伴」區塊都有最近一份完成報告的連結；歷史版本裡每一版也有各自的連結。
- 選錯照片的原因寫在那張照片下方，辨識失敗的原因寫在辨識按鈕上方，不再只出現在頁面最上方。
- 換照片失敗後先不辨識，要重新選一張，或按「沿用原本的照片」。沒有選新檔時用已保存原圖重辨識（2026-12-17 的決策）不變。
- 體重上限：狗 160 公斤、貓 25 公斤，略高於有紀錄的最重犬貓，只用來擋打錯的數字，不是健康判斷。數字是我們的判斷。以前存下的超標體重會標成需要修正，改好才能送出。

## 2027-01-02：修正六項寵物安全問題，問卷加兩題

使用者 JJL 要求修正：急症漏報、誤報、過敏寫在別欄被忽略、慢性病與懷孕沒有提醒、年齡不確定時推薦幼犬糧、給獸醫的資訊漏了病史和用藥。

- 文字規則補上常見說法，並排除擔心、詢問、別的動物、已經好了、運動後的喘等情況。分不清楚時照樣提醒。
- 新增必答的 `emergency_signs`（24 小時內的緊急狀況）和 `food_allergies`（食物過敏），都可選「不確定」。問卷共 53 題、18 題必答。**這和下面 2026-12-27 Alan 決定「不為了篩急症另外開題」不同**：用沒有拿來調整規則的說法測試，文字規則仍漏掉大約一半，所以加這題。使用者 JJL 2027-01-02 決定兩題都保留，選項收在點開才展開的選單裡；`emergency_signs` 之後由 Alan 決定拿掉，見上方。
- 有慢性病、處方飼料、懷孕或哺乳時照樣列出商品（JJL 先前決定每次都要有商品），但在報告最上面和每個商品提醒先問獸醫；懷孕不推薦體重控制和絕育專用商品。這些情況，以及吃得或體重變少、模型有提醒事項時，不顯示「可以維持原本的飲食」。
- 新的急症分級是我們的判斷，待獸醫系確認。對照見 [intake-mapping](../spec/intake-mapping.md)。

## 2027-01-02：飼主文字的就醫判讀併進第一次 LLM 呼叫

使用者 Alan 決定：飼主自己寫的文字改由 LLM 讀意思，而且併在現有的呼叫裡，不多呼叫一次。以下做法是我們依這個決定實作的。

- 規劃查詢那次呼叫多輸出 `signs`：只從固定清單挑狀況代碼。等級由 `src/petrag/text_signs.py` 的對照表決定，LLM 不決定要不要就醫。
- 問卷選項、數字和照片仍先用規則判斷，有急症時完全不呼叫 LLM。文字有急症時呼叫 1 次就停，不檢索；正常報告維持 2 次。
- LLM 失敗或沒給代碼時，改用關鍵字規則。只有關鍵字命中、LLM 讀過認為不是時不攔，在報告最上面請飼主確認。
- 過去病史仍然不看。說別的動物、只是擔心或詢問、已經好了的事不算，是我們的判斷，獸醫系文件沒有寫。
- 這和 `doc/role-b-reasoning.md` 原本「呼叫 LLM 之前先檢查」不同，該文件已一起修改。

## 2027-01-02：追問的發生時間以 14 天區分

使用者 JJL 決定：問「何時發生」的題目，把「最近才出現」拆成 14 天內和超過 14 天，用來初步區分較短期和較長期的狀況。第 14 天算 14 天內。原本的「最近 7 天內／超過 7 天」會和 14 天重疊，一併由這兩項取代，是我們的判斷。14 天只描述時間長短，不是診斷，也不影響就醫提醒的分級。舊答案照原文顯示，不猜是哪一邊。對照見 [intake-mapping](../spec/intake-mapping.md)。

## 2027-01-02：設定集中在 config.yaml，.env 只放金鑰

使用者 Alan 決定：模型、port 等設定整合在同一份 `config.yaml`，Node 和 Python 都讀它，`.env` 只放金鑰。這取代先前用 GEMINI_VISION_MODEL、GROQ_VISION_MODEL、HEALTH_ADVICE_BASE_URL、HEALTH_ADVICE_LABEL、HOST、PORT 設定的做法；`.env` 還留著這些時不採用，只在啟動時提醒。Node 因此多用 `yaml` 套件。

## 2027-01-02：立刻就醫要說明可能的問題與依據

使用者 JJL 要求：顯示「請盡快帶牠就醫」時，要告訴飼主可能是什麼問題、依據是什麼。做法：用有出處的固定對照表（`src/petrag/urgent_causes.py`），寫成「可能」而不是診斷，不讓 LLM 自行推測急症。JJL 隨後要求「建議近期安排看診」也比照辦理（`src/petrag/soon_causes.py`）。哪些狀況要就醫的規則沒有改。對照表尚待獸醫審閱。

## 2027-01-02：疫苗日期與名稱分開填

使用者 JJL 決定：疫苗日期改成可選日期的欄位，放在疫苗名稱上面，名稱欄只填名稱。新增選填的 `vaccine_date`，問卷共 51 題、16 題必答；Schema 與版本名稱不變。舊紀錄見 [intake-mapping](../spec/intake-mapping.md)。

## 2027-01-02：商品廠牌、每次都有推薦商品、可以維持原本的飲食

使用者 JJL 決定：

- 推薦商品名稱前面都要有廠牌，例如「皇家 S33W 腸胃保健貓主食濕糧」。
- 每次都要有推薦商品：模型沒選時先請它重選，仍沒有就由程式補上一般選擇。立刻就醫的報告不放商品；過敏原等篩選後沒有任何商品可選時，也不硬塞。
- 系統判定不用改飲食時，加一行「可以維持原本的飲食」，商品照常顯示。建議近期看診時不顯示這一行，是我們的判斷。
- 健康建議每次呼叫 Gemini 的等待上限由 60 秒改成 120 秒。照片辨識維持 2026-12-12 確認的 60 秒。

## 2027-01-01：就醫提醒、單張眼睛照片與送出原因的修正

使用者 JJL 要求修正三件事：

- 飼主文字的急症規則會排除否定（「沒有抽搐」），並補上血尿、糞便帶血、一直喘等說法，對照見 [intake-mapping](../spec/intake-mapping.md)。「一直喘」算呼吸困難是我們的判斷，待問獸醫系。
- 眼睛照片仍需左右各一張，契約不變；缺一側時，畫面在辨識前就說明還缺哪一側。
- 不能送出時，在送出鈕上方列出原因和該怎麼做。

## 2027-01-01：體質調養報告改成點選式四格

使用者 JJL 決定：報告內容改成一張紙卡上的四格，點哪一格就顯示哪一塊：體質傾向（辨證）、照片觀察（望診）、飼主回答（問診）、飲食調養（食養與推薦商品）。

- 就醫提醒固定在四格上方，注意事項和報告限制固定在下方，不用點就看得到。
- 「立刻就醫」與讀不到完整資料時的文字版不使用四格。列印時四塊全部印出。

## 2026-12-30：檢查頁改用報告頁的中醫風格

使用者 JJL 要求拍照介面和問卷改成與體質調養報告相同的視覺風格。只改版面、配色、字型和區塊標題，題目、答案、辨識、儲存與送出流程都不變。

- 標題字型是子集檔 `public/fonts/intake-kai.woff2`；`index.html`、`health-advice.js` 或問卷分類的標題新增用字時要重做，否則缺字會改用一般字型。

## 2026-12-30：新增中醫風格的體質調養報告頁

使用者 JJL 決定：結果另做一頁 `/report.html?id=<請求 ID>`，依辨證、望診、問診、食養排列，就醫提醒放最上面，立刻就醫時不出現飲食建議和商品。原本的完成畫面與所有既有功能不變，只多一個「查看體質調養報告」連結。

- 頁面只讀資料，不改契約、資料表和 Python 分析流程。
- 證型的白話解釋在 `src/health-advice/pattern-notes.mjs`，是草稿，待獸醫確認；確認後把 `reviewed` 改成 true。

## 2026-12-27：問卷只問療養需要的資訊，兩級就醫提示

使用者 Alan 決定：問卷以中獸醫療養建議為主，不為了篩急症另外開題；答案、飼主文字或照片剛好看得出來時才提示就醫。先前加的 `emergency` 題當天拿掉，改看飼主文字。

- 為療養分析新增選填的 `skin_coat`、`ear_airway`，`behavior` 加 `irritable`、`fearful`、`limp`。問卷共 50 題、16 題必答；Schema 與版本名稱不變。
- 舌頭照片偏藍紫或偏淡白時追問 `tongue_color_change`、`tongue_color_signs`，並修正追問規則的特徵名稱。
- 就醫提示分成「立刻就醫」（只提示就醫）與「近期看診」（照常給建議，報告最後提醒）。

規則與每一項的依據見 [intake-mapping](../spec/intake-mapping.md)。待獸醫系確認：水樣便、碰撞、化學品、眼睛紅腫、眼睛分泌物帶血的分級。

## 2026-12-27：嘔吐改填數字，拒食分兩步問

獸醫系看過就醫標準後，使用者 Alan 同意在整合分支修改問卷：`vomiting` 換成 `vomiting_days`（0～7 天，必答），新增 `vomiting_24h`（有嘔吐才問）；`appetite` 加選項 `refuse`（給牠食物也完全不吃），選了才問 `hours_since_meal`。數字題皆預設留空並保留不確定。當時共 48 題，必答 16 題；Schema 與版本名稱不變，舊答案仍可讀。欄位與就醫標準見 [intake-mapping](../spec/intake-mapping.md)。門檻先取獸醫系表格較嚴的一端，由 Alan 同意；拒食從上次有吃東西算起，獸醫系同日確認；時數維持不變，要調整時改 `LIMITS`。

## 2026-12-25：Python 端讀取 general-intake-v1 並回傳文字報告

Python 端（`src/petrag/`）已能讀 46 題問卷，並在 completed 附上純文字 `report`，由使用者 Alan 確認。契約沒有更動；欄位對照與待確認事項見 [intake-mapping](../spec/intake-mapping.md)。

## 2026-12-17：問卷 v0.1 初稿接入

使用者要求完成問卷設計，因此將原本 Demo 升級為固定、伺服器持有的 general-v0.1 與 followup-v0.1。general 收集物種以外的背景與本次狀況；眼睛／舌像追問由已保存影像結果的 observed 特徵觸發。題目不由模型臨時生成，unknown／skipped 與否定分開，已答可修改，題目版本與 image_id 關聯保留。這是可運作的產品初稿，必須經中獸醫／獸醫審閱與實際標註驗證後，才可當作正式醫療問卷。

## 2026-12-17：General 問卷 Demo

使用者授權加入 general 問卷 Demo UI。確認物種後提供五題型示範，不取代同仁的正式題庫設計；可個別儲存、修改、不確定／跳過、恢復及未填完繼續照片。answers 共用入口新增接受 general／demo-general-0.1，general_questions 使用既有 question-set；物種仍不可從問卷修改。示範回答不參與照片模型或新增健康推論。未填 Demo 題列入送出缺漏提示；不強制填完。

## 2026-12-17：人工測試判讀

使用者授權增加手動改判以測試流程。結果卡開啟測試編輯器，四種狀態、眼睛／舌像特徵與舌像位置皆可修改；套用後重算追問。原始模型結果保留，可還原；人工結果使用明確來源 manual_test（model=null），不偽裝供應商。新增來源會進入匯出與新健康建議快照，舊快照不改；下游需辨識測試來源。備份保存在 sessions.data_json.test_result_edits，UI 僅暴露選用 is_test_edited。版本與資料一起保存，仍在辨識時阻擋修改。正式問卷內容不變。

## 2026-12-17：辨識失敗顯示原因

使用者要求在辨識失敗時顯示 HTTP 狀態碼的常見原因。Gemini／Groq 皆將原因與處理建議寫入 error.message，保留既有 code；新錯誤涵蓋 401／403、404、429、503，舊保存資料不改寫。

## 2026-12-17：保存原圖可從主按鈕重辨識

使用者要求切換模型後仍能直接按辨識，不強制重新選檔。主辨識按鈕沒有新檔時，以該部位目前保存原圖及按下時的選定模式逐張重辨識；有新檔時沿用原更新流程。單張卡片重試邏輯保留。Groq 429 明確為限流／用量錯誤，不改成照片重拍；補充回答仍僅現行兩條示範規則，正式內容由同仁設計。

## 2026-12-17：Groq 手動備援

使用者確認新增 Groq，分析方式手動選 Gemini／Groq；不自動 fallback。Groq 使用 GROQ_API_KEY 與 GROQ_VISION_MODEL，預設 qwen/qwen3.8-27b，模型可設定；設定不代表權限與效果已驗證。兩家共用 model-contract.mjs，輸出來源新增 groq，模型名必填；下游其餘資料格式不變。

保存原圖重試維持原端點，可帶 image-reanalysis-request 的 mode 指定供應商；舊空 body 相容並沿用原模式。前端只有使用者手動變更分析方式才傳 mode，重試按鈕顯示將使用的供應商，避免重新開頁的示範預設值把 live 照片悄悄改成 mock。未設定先拒絕，不覆寫原資料。取消、60 秒逾時與不自動重送沿用。

## 2026-12-16：照片上傳時序修正

修正前端對尚未登記的照片 ID 提早讀原圖／查狀態造成 image_not_found。上傳中用本機預覽；輪詢先讀 session 確認登記，再查照片狀態。已斷線且確認 session 未保存該 ID 時停止無限輪詢、提示重新送出；伺服器連線失敗仍保留等待。不改照片／問卷／下游契約，也不改使用者資料。

## 2026-12-16：取消辨識與問卷分工

使用者授權補照片取消，正式問卷設計交由另一位同仁；本輪整理共用介面與交接概念。已新增逐張 cancel API／按鈕，先持久保存失效才中止等待，不改舊結果、快照或版本；取消狀態沿用 image-analysis-status-response／last_error.image_analysis_cancelled，詳見照片辨識文件。

共用五題型 UI 抽為 public/questionnaire.js；目前仍只接 followup，general 僅確認物種。正式 general 保存與可配置題庫匯入尚未接入，不以共用表單冒充已完成。給內容同仁的交付清單與接點見 [問卷介面](../history/design/questionnaire-interface.md)。不自行發明正式題目或觸發規則。

## 2026-12-13 第三階段現況

Node／UI 已完成固定快照交易、同 ID 去重、HTTP 送達／重送、Python 回報、SSE、取消與重啟恢復。預設 Node 8766、下游 8767，HEALTH_ADVICE_BASE_URL 只允許同機 HTTP origin；Python 框架不綁定。新增 health-advice-delivery-response 僅供 UI 顯示送達、次數與錯誤，status 事件契約不變。完整現況與啟動見 [交接實作](../spec/health-advice.md)。來源紀錄保存在 sessions.data_json，不增表、不影響版本或快照。

提供 tools/mock-health-advice.py（獨立 SQLite、取消先到保護、回報重送）供整合測試；不是正式健康分析，completed 暫顯示報告尚未接入。正式題庫與健康報告仍暫緩。下方歷史的未實作／未定案時間註記以本段為準，不能據此移除已完成交接。

## 1. 已確認的責任與流程

- 我們負責眼睛／舌像可見外觀、照片品質、問卷收答與本次資料配對。下游負責多模態整合、辨證、健康風險、就醫與照護建議。
- 先 general 確認 species（dog／cat），再照片分析。其他基本資料未知不阻擋。只把必要背景交給影像模型，不整份問卷送去猜照片特徵。
- 正式問卷內容與完整追問設計暫停；使用者要求先跑通流程。現在只能把固定示範題描述成示範。
- 眼睛左右各一張，預覽後使用者選寵物本身側別；舌像一張。逐張保留結果，單側失敗不丟另一側。
- 眼睛八項；舌像十九項，每項 finding＋regions；deep_red_tongue 已移除。不輸出 safety 或跨眼 anisocoria。
- 資料、狀態、錯誤、題型與回答語意以 [契約](../spec/contracts.md) 為主要文件；特徵操作定義在 [FEATURES](../spec/features.md)。
- 追問採固定題庫與規則。選題模組選題，UI 顯示收答；不臨時讓 AI 編題。不確定、跳過、未問與否定分開，已答可改。
- 影像與飼主回答各自保留、不互相覆蓋。pet_id/session_id 配對，資料可不齊；彙整不推論。後續接收模組仍在設計。

## 第一階段已實作：SQLite 與原圖保留

- 現行資料庫共三張表：sessions 保存目前檢查、health_advice_requests 保存請求／固定快照、images 管理每張上傳原圖的位置與期限。共存 data/ai-pet.sqlite；images 基本欄位已確認為 image_id、session_id、file_path、uploaded_at、expires_at；三表與約束、讀取續期與清理已實作；健康建議應用層交接已於第三階段接入。

- 現行原圖政策：首次保存後 30 天，每次成功讀取未到期原圖重設 expires_at 為該次讀取時間後 30 天，uploaded_at 不變；取代下方「查看不延長」的舊決策。已到期仍拒絕讀取。重拍新 image_id 不覆寫舊檔；刪檔失敗保留路徑並記錯誤，下輪清理再試。原圖到期不刪結果／快照，研究參考照片不適用。已於第一階段實作，詳見 docs/STORAGE.md。

## 第三階段已實作：健康建議交接

- 現行 request 欄位：request_status（pending／delivered／failed）記錄 Node → Python 開始分析 request 的送達狀態；request_attempts 記錄已嘗試發送次數，含第一次。取代舊 notification_status／notification_attempts。任務 status 及其他欄位名稱不變；下方舊名稱只作歷史追溯。 最近發送時間與錯誤現名為 last_request_at、last_request_error，取代 last_notification_at、last_notification_error；下方舊紀錄保留追溯。

- 現行建立契約（取代下方舊紀錄）：UI 先產生 health_advice_request_id，合併原 submission_id 並用於去重；Node 保存後回同 ID，不另產號。source.use_previous_snapshot=false 帶 session_id／session_version，true 帶來源失敗請求 ID；舊 source.type 移除。版本由 Node 維護、UI 自動帶回，初始 1，實際照片結果／問卷內容變更且成功保存才加一，第一階段已實作。詳見 [建立來源](../../contracts/schemas/health-advice-create-request.schema.json)。

- 現行收件契約：Python 回 HTTP 202 Accepted，JSON 僅含 health_advice_request_id；Node 驗證格式並核對 ID 一致才標記 delivered。首次與重複通知相同。下方歷史紀錄中的 received 已由本次修正移除。

- 入口為 Node 服務，下游為獨立 Python 服務；同機透過 127.0.0.1 的 HTTP／JSON 溝通，各自啟動與重啟。已定的交接契約、逾時及重試規則沿用；實際埠號與 Python 框架未定；已定路徑見交接設計。

單機採用 SQLite；UI 先產生請求 ID，完成並送出後 Node 保存固定快照與請求，再通知下游，讓對方透過 API 讀取。新送出用新 ID，通知重試沿用原 ID。通知收件不代表健康建議已完成。資料表、傳輸、讀取入口與遷移尚未定案，詳細區分見 [交接設計](../history/design/health-advice-handoff.md)。第一階段已切換 SQLite，不匯入舊 session JSON；固定快照建立與下游交接 API 已於第三階段接入。

## 2. 目前可跑的暫行實作

- 分支 feat/vision-questionnaire；一個 Node 本機服務，src 分 vision、questionnaire、session，UI 在 public，契約在根目錄 contracts。
- general 只記物種；示範追問只由 redness／dark_pigmentation 觸發。通用關切題與完整觸發表沒有完成。
- 真實 Gemini 路徑需設定金鑰與實際可用模型名稱；預設 mock，失敗不偷偷切成示範成功。程式與格式測試不代表辨識準確率。
- multipart 綁定與單側補件仍沿用原型；保存已切 SQLite，原圖驗證後寫檔，詳見 docs/STORAGE.md。
- 本機以 SQLite 保存結果與版本、檔案保存原圖，支援讀圖續期與啟動／每小時清理。下游目前仍僅下載 JSON，沒有自動後送或接收確認。第二階段已完成保存原圖單張重試、操作狀態、60 秒逾時、並行填答與恢復；第三階段待接入。

## 3. 資料與變更管理

- 原眼睛版本保留於 feature/eye-tcvm-analysis commit 3b02d21；legacy 工作目錄副本已核對後移除。來源與搬移細節見 [歷史紀錄](../history/records/folder-migration-2026-12-10.md)。
- 研究位於 research/vision（原 research/tongue，2026-12-12 改名）。sources/photos 只將 index.md 納入 Git，原圖、原文、manifest、問卷研究草案及 tools 腳本留本機。
- 原二十項研究候選保留歷史；正式採用十九項，不能把候選全部當現行 schema。
- 使用者核准目錄與文件規劃；目前文件依 [導航](../../README.md) 分題維護。不要再把所有狀態堆進 README。
- 不自行 commit、push 或刪除其他分支。未提交變更不代表只屬於目前分支；切換前須檢查。

## 4. 尚待決定

正式問卷、完整規則、通用題目 target、物種是否進結果快照、新 schema_version、正式上傳／補件與儲存政策、專業標註與效果評估、下游接收。完整清單見 [ROADMAP](../review/roadmap.md)，不以暫行程式替代產品決策。

## 5. 歷史與本輪紀錄

- 2026-12-09～10 的原始決策原文完整保存在 [整理前快照](../history/decisions/before-documentation-2026-12-10.md)。其中有舊路徑、舊分支名與過期限制，只作追溯。
- 2026-12-10：使用者核准文件規劃並要求開始。已建立導航、架構、流程、API、特徵、設定、測試、後續工作及研究管理文件；契約說明集中語意，舊文件保留導航入口。這輪不改功能、Schema、範例或研究附件。

- 2026-12-10：使用者確認單機選 SQLite；健康建議請求與通知後讀取的設計已記錄。此輪只更新設計文件，不改儲存程式。

- 2026-12-10：使用者確認 SQLite 第一版採 sessions 與 health_advice_requests 兩張表；session 可更新、請求快照固定、通知狀態可更新。欄位與資料遷移仍待設計，尚未改儲存程式。

- 2026-12-10：使用者確認 sessions 六欄：session_id、pet_id、species、data_json、created_at、updated_at。data_json 為可恢復流程的內部狀態，不直接作為下游快照；尚未建立資料庫。

### 2026-12-10：原圖保存狀態澄清

- 目前本機 JSON 保存辨識結果與填答／操作進度，不是只存完成標記；SQLite 尚未實作。
- 原始照片目前未持久保存。這是暫行實作，不代表使用者已決定永久不保存原圖。
- 待決：是否保存原圖、存放位置與保留期限，以及回看、重新分析或人工核對等用途。
- 「原圖另存本機檔案，資料庫以 image_id 與檔案位置關聯」僅為候選方案，尚未確認。
- 本次僅記錄澄清與待決事項，不修改儲存程式或遷移資料。

- 2026-12-11：使用者確認 health_advice_requests 五個核心欄位：health_advice_request_id、session_id、snapshot_json、created_at、notification_status。前四項固定，通知狀態可更新；狀態值與重試欄位未定，尚未改動儲存程式。

- 2026-12-11：使用者確認通知三態 pending、delivered、failed。delivered 只表示下游確認收到通知；failed 表示未取得確認，不保證對方沒收到。通知重試沿用原健康建議請求 ID；重試欄位、策略與回覆格式仍待定。

- 2026-12-11：使用者確認 health_advice_requests 加入 notification_attempts（初始 0）、last_notification_at、last_notification_error（初始 null）；實際發送累加次數，成功清除錯誤，不更改固定快照或建立新 ID。自動重試策略未定；尚未修改儲存程式。

- 2026-12-11：通知第三次等待依使用者修正為第二次失敗後 30 秒（原提案 60 秒）；第二次等 10 秒。自動最多三次含第一次，手動再通知沿用請求 ID 並累加總次數；逾時與收件回覆仍待定，尚未實作。

- 2026-12-11：使用者確認每次通知送出後最多等待下游收件確認 10 秒；只等確認收到 health_advice_request_id，不等健康建議完成。逾時視為本次失敗，依已確認間隔重試並沿用原 ID；確認回覆格式仍待定，尚未實作。

- 2026-12-11：使用者確認下游收件回覆為 health_advice_request_id 與 received: true。入口須取得成功回覆、驗證格式並核對 ID 相同才標記 delivered；不表示健康建議完成。Schema／範例已補，通知及回覆檢查尚未接入程式；接收路徑、具體成功狀態碼與錯誤分類仍待定。

- 2026-12-11：使用者確認下游依 health_advice_request_id 去重，同一 ID 只建立一次健康建議任務；重複通知仍回覆相同 ID 與 received: true。新正式送出使用新 ID；去重持久化、並行與重啟處理仍需協調，尚未實作。

- 2026-12-11：使用者確認入口通知下游的 JSON 只含 health_advice_request_id。下游依 ID 透過入口 API 讀取固定資料包，入口 API 位址由下游設定；通知不重複傳送照片結果與問卷。通知 Schema／範例已補，傳送功能尚未實作。

- 2026-12-11：使用者確認資料讀取成功回覆包含 health_advice_request_id 與 session_package。後者沿用既有資料包契約，內容為該請求送出時的固定快照，不隨 session 後續修改而變；已補 Schema／完整範例，API 尚未實作。

- 2026-12-11：使用者確認採兩個 server，下游使用 Python；入口維持 Node，同機以 HTTP／JSON 通知與取資料。SQLite 由入口管理，下游透過 API 讀取；已確認的 Schema、收件、去重、逾時與重試設計沿用。尚未實作雙服務交接。

- 2026-12-11：使用者確認 Node 的下游資料讀取路徑為 GET /api/health-advice-requests/{health_advice_request_id}，Python 使用健康建議請求 ID 取得固定快照回覆；尚未實作。成功狀態碼、錯誤及權限仍待確認。

- 2026-12-11：使用者確認健康建議請求資料成功讀取回 200 OK 與固定資料包，查無請求回 404 Not Found 與錯誤。快照保存成功後才通知，不另設資料準備中狀態；錯誤代碼、訊息及權限仍待確認，尚未實作。

- 2026-12-11：使用者確認查無健康建議請求的 404 沿用 request-error：code=health_advice_request_not_found、message=「找不到指定的健康建議請求。」、request_id 追查本次 HTTP 查詢，與健康建議請求 ID 不同。已補範例；API 尚未實作。

- 2026-12-11：使用者確認 Python 下游通知接收入口為 POST /api/health-advice-requests。Node 傳送只含 health_advice_request_id 的通知，Python 回傳既有收件確認；資料讀取 GET 仍由 Node 提供。主機／埠號、通知成功狀態碼與認證仍待定；尚未實作。

- 2026-12-11：依使用者修正，收件確認移除 received，保留 health_advice_request_id；HTTP 202 Accepted 表示接受。首次與重複通知均使用此回覆，Node 須核對 202、JSON 格式及 ID 相符才標記 delivered，不代表健康建議完成。已同步 Schema／範例，尚未實作通知流程；本紀錄取代先前帶 received 的格式。

- 2026-12-11：使用者確認允許部分資料送出；UI 送出前列出缺漏及未成功項目，讓使用者確認，下游判斷資料是否足夠產生建議。入口保留現有結果與失敗／回答狀態，不補猜測。最低門檻及處理中送出等細節仍待定；尚未實作。

- 2026-12-11：使用者確認照片分析或資料存檔進行中先不開放送出，等待處理結束以避免快照漏掉即將完成的結果；部分分析失敗不阻擋確認缺漏後送出。仍須先成功保存快照才通知下游。尚未實作。

- 2026-12-11：使用者確認資料變動後須重新檢查缺漏，舊確認不沿用；僅有缺漏時要求確認，無缺漏則按送出後直接進入保存快照／通知，不彈額外確認，也不自動提交。分析／存檔中仍不可送出。尚未實作。

- 2026-12-11：使用者確認同一次正式送出的重複點擊或網路重試只建立一個健康建議請求，回傳原 ID 與原快照；修改資料後再次正式送出才建立新請求。通知重試不建立新請求。去重識別方式、唯一約束與原子保存仍待設計，尚未實作。

- 2026-12-11：使用者要求正式送出後切換「正在分析」loading 畫面，保留「中斷分析」按鈕。中斷的下游任務效果、取消協定與結果／狀態回傳仍待確認；不將離開畫面或中止 HTTP 等待視為已停止 Python 分析。尚未實作。

- 2026-12-11：使用者確認按「中斷分析」後向 Python 發出取消要求，UI 顯示「正在中斷」；等 Python 確認已停止才返回可編輯資料頁，保留照片辨識結果與問卷。取消 API／確認格式、失敗／逾時及完成競爭仍待設計，尚未實作。

- 2026-12-11：使用者修正取消等待文案為「正在中斷分析」；取得 Python 停止確認前不顯示已中斷。先前提出的取消等待 10 秒及提供重試中斷仍待確認，本次僅確認文案；尚未實作。

- 2026-12-11：使用者確認取消要求發出後等待 10 秒仍未取得停止確認時，維持「正在中斷分析」並顯示「重試中斷」按鈕，不顯示已中斷或直接返回資料頁。重試協定及其他失敗情況仍待設計，尚未實作。

- 2026-12-11：使用者確認按中斷就停止該請求後續的分析通知重試；已送出通知可能已抵達，仍須依取消流程確認 Python 已停止。分析通知重試與重試中斷分開處理；尚未實作。

- 2026-12-11：使用者確認「在取消之前完成，就當沒有取消」：Python 任務若在取消生效前完成，維持完成狀態並照常顯示結果，不標記已取消、不丟棄結果；按下中斷不等於取消生效。並行狀態控制與結果回傳仍待設計，尚未實作。

- 2026-12-11：使用者確認 Python 取消入口為 POST /api/health-advice-requests/{health_advice_request_id}/cancel；Node 與重試中斷皆使用原健康建議請求 ID 指定任務，不建立新請求。取消請求 body、回覆與 HTTP 狀態碼仍待確認；尚未實作。

- 2026-12-11：使用者確認 Python 取消回覆包含 health_advice_request_id 與 status：cancelling 維持中斷畫面、cancelled 返回資料頁、completed 照常顯示結果。已補 Schema 與三種範例；HTTP 狀態碼、請求 body 及結果取得方式仍待定，尚未實作。

- 2026-12-11：使用者確認取消回覆 HTTP 對應：cancelling → 202 Accepted；cancelled／completed → 200 OK。呼叫端須另核對 HTTP／JSON 狀態對應、格式與請求 ID，不以 202 當已停止。尚未實作。

- 2026-12-11：使用者選擇 Python 主動通知 Node 後續任務狀態，不採 Node 每 2 秒查詢 Python 的提案。取消先回 cancelling 後，以主動回報告知已取消或已完成；回報路徑、契約、重送及 UI 更新方式仍待確認，尚未實作。

- 2026-12-11：使用者確認 Node 狀態通知入口為 POST /api/health-advice-requests/{health_advice_request_id}/status，由 Python 以原請求 ID 回報已取消或已完成，只更新狀態，不建立新任務。JSON 契約、收件回覆及可靠傳送規則仍待確認；尚未實作。

- 2026-12-11：使用者確認 Python 主動狀態通知 JSON 為 health_advice_request_id 與 status，先採 cancelled／completed。Node 核對 JSON 與網址 ID 相同；已取消返回資料頁，已完成進入結果取得流程。已補 Schema 與兩份範例；結果交付與通知收件仍待定，尚未實作。

- 2026-12-11：使用者要求結果 UI 操作看起來連貫；結果頁負責方、切換方式與報告交付目前暫緩。Node 拉取結果與下游提供結果頁都未定案，不擅自實作。

- 2026-12-11：使用者確認 Node 驗證並保存狀態通知成功後回 HTTP 200 OK，JSON 只含原 health_advice_request_id；Python 核對 200、格式與 ID 相同才視為狀態已交付。已補 Schema／範例；尚未實作。

- 2026-12-11：使用者確認 Python 狀態通知每次等待收件確認最多 10 秒，失敗後分別等 10 秒、30 秒重送，自動最多三次含第一次，沿用相同請求 ID 與狀態。Node 對相同 ID／狀態不重複觸發畫面切換，已保存則仍回 200 與原 ID。耗盡後恢復、具體錯誤與狀態衝突處理仍待設計，尚未實作。

- 2026-12-11：使用者確認狀態通知三次仍未確認時，Python 保留原結果及通知未確認紀錄，之後補送相同 ID／狀態，不重新分析或建立新請求。通知失敗不將已完成分析改成失敗；補送觸發與保存方式仍待定，尚未實作。

- 2026-12-11：使用者確認主動狀態通知新增 failed，表示 Python 分析本身失敗；Node 結束 loading、顯示失敗提示並保留原照片結果與問卷，與通知未確認分開。已同步 Schema／範例；取消回覆三態不變，失敗原因與重試方式仍待定，尚未實作。

- 2026-12-11：使用者確認 failed 主動通知帶 error.code、error.message，其他狀態不帶 error。範例 code=analysis_failed、message=「健康建議分析失敗，請稍後再試。」；message 可顯示且不含 Python 原始堆疊。已同步 Schema／範例，完整錯誤代碼表與分析重試仍待定，尚未實作。

- 2026-12-11：使用者確認下游分析本身失敗後不自動重新分析；顯示原因並提供「重新分析」，由使用者按下才啟動下一次分析。原照片結果與問卷保留，既定通知自動重送規則不變。重跑 ID、快照來源與 API 仍待定，尚未實作。

- 2026-12-11：使用者確認每次手動重新分析建立新 health_advice_request_id，保留舊請求失敗紀錄，避免被 Python 當成舊通知去重。即使資料未改也使用新 ID；同次操作的重複點擊／網路重送仍去重。快照來源、API 與識別方式仍待定，尚未實作。

- 2026-12-11：使用者確認「重新分析」沿用失敗那次請求的固定快照，使用新 ID，不默默採用目前 session 的修改。若要改答案或重拍，返回資料頁修改後再按「完成並送出」，建立使用更新資料的新請求。重跑 API 與去重識別仍待定，尚未實作。

- 2026-12-11：使用者確認重新分析直接當成新請求，走一般建立請求流程，不另設 /retry 入口。資料來源維持失敗那次固定快照，建立新 ID 後通知 Python。一般建立入口格式、來源識別與去重方式仍待定，尚未實作。

- 2026-12-11：使用者確認 UI 向 Node 的 POST /api/health-advice-requests 建立新健康建議請求，Node 保存快照、產生 ID 再通知 Python。一般送出與手動重新分析共用；Python 的同名 POST 是不同服務的通知入口。建立 JSON／回覆與去重細節仍待定，尚未實作。

- 2026-12-11：使用者確認 Node 建立請求的 source：一般送出為 type=session 加 session_id；重新分析為 type=request_snapshot 加失敗請求 health_advice_request_id。UI 只傳來源 ID，Node 取已保存資料，兩種來源欄位不可混用。已補 Schema／兩份範例；版本、權限、去重等仍待設計，尚未實作。

- 2026-12-11：使用者確認建立請求帶 UI 產生的 submission_id，同次重複點擊或網路重送沿用，Node 回原請求；新一次送出或手動重新分析換新值。health_advice_request_id 仍由 Node 建立。已同步 Schema／兩份範例；去重保存與同 ID 資料衝突仍待定，尚未實作。

- 2026-12-11：使用者確認同一 submission_id 若送來不同資料，Node 回 409 Conflict，不建立或覆寫原請求；確實送不同資料時 UI 產生新 submission_id。具體錯誤內容、資料比對及版本綁定仍待設計，尚未實作。

- 2026-12-11：使用者確認 Node 建立成功回覆包含 submission_id 與 health_advice_request_id，保存快照及請求成功後即回，不必等 Python 收件。UI 核對 submission_id 並保存請求 ID；此回覆不代表下游已收件或分析完成。已補 Schema／範例，HTTP 狀態碼仍待定，尚未實作。

- 2026-12-11：使用者確認 Node 首次成功建立健康建議請求回 201 Created，同次送出重試取回原請求回 200 OK，皆回 submission_id 與 health_advice_request_id；同 ID 資料衝突維持 409 Conflict。UI 對成功回覆延續分析等待，不代表 Python 已完成。尚未實作。

- 2026-12-11：使用者確認保留固定 session_id，另加資料版本號；Node 於照片結果／問卷變動更新版本，UI 一般送出帶所見版本，相符才建快照，不符先更新並重檢缺漏。原請求已建立的重試仍回原請求。版本欄位名稱、格式與保存方式待定，尚未實作或加入 Schema。

- 2026-12-11：使用者授權同步合併後契約：移除 submission_id，由 UI 先產生 health_advice_request_id，Node 保存後原樣回覆；同次重送沿用，刻意新送出／重試健康建議分析換新 ID。source.type 改為 use_previous_snapshot；false 帶 session_id／session_version，true 帶失敗來源請求 ID。session_version 為 Node 維護的資料版本、UI 自動帶回，採正整數格式，初始／更新粒度待定。新版 Schema／範例與文件已同步；取代先前雙 ID、來源 type 與 Node 產生請求 ID 的紀錄，未修改執行程式。

- 2026-12-11：使用者確認 照片結果或問卷內容實際改變且保存成功時，session_version 才加一；讀取、重新整理、重複保存相同內容及重試健康建議分析不增加版本。保存失敗不增加版本，內容與版本須一起成功保存。 初始值與內容比對範圍仍待定，尚未實作；本次僅同步說明，Schema 結構不變。

- 2026-12-11：使用者確認新請求的資料版本過期回 409 Conflict，不建立請求；UI 更新資料並重檢缺漏，讓使用者看過更新後再按送出，不自動改送新版。原請求已保存的相同內容重試仍回原請求；版本衝突 JSON 錯誤內容仍待確認，尚未實作。

- 2026-12-11：使用者同意重新整理時恢復原請求的狀態：仍分析則等待、正在中斷維持畫面、已完成或失敗顯示對應狀態；不建立新請求或重新分析。已取消依既定規則返回資料頁。狀態讀取與 UI 更新機制仍待設計，尚未實作。

- 2026-12-11：使用者確認同一 session_id 同時僅一筆進行中健康建議分析；等待、分析或中斷時不建立第二筆，完成、分析失敗或確認取消後可再送。相同 ID 的網路重試仍回原請求，通知失敗／取消逾時不視為任務終止。拒絕回覆及並行約束仍待設計，尚未實作。

- 2026-12-11：使用者確認 UI 向 Node 的 GET /api/health-advice-requests/{health_advice_request_id}/status 讀取已保存狀態以恢復原請求畫面；不建立新請求或重新分析，也不代表 Node 定時查詢 Python。同路徑 POST 保留給 Python 回報。回覆與 HTTP／錯誤仍待定，尚未實作。

- 2026-12-11：使用者確認 UI 狀態 GET 回覆為 health_advice_request_id 與 status 五態：processing／cancelling／cancelled／completed／failed。processing 包含等待通知與下游分析，不保證 Python 已開始；任務狀態與 notification_status 分開。已補 Schema／五份範例，HTTP 與失敗原因欄位仍待定，尚未實作。

- 2026-12-11：使用者確認 UI 狀態 GET 回覆 status=failed 時附已保存的 error.code／message，沿用 Python 失敗回報，其他狀態不帶 error。重新整理仍顯示原失敗原因，不回原始堆疊；已同步 Schema／範例，尚未實作。

- 2026-12-11：使用者確認 UI 狀態查詢成功讀取回 200 OK，任務 failed 亦同；找不到請求回 404 Not Found，沿用 health_advice_request_not_found 的 request-error 格式。任務失敗與查詢失敗分開，其他讀取故障仍待設計，尚未實作。

- 2026-12-11：使用者確認 Node 保存新狀態後主動通知 UI 更新畫面；重新整理或斷線重連時再以既定 GET 讀最新狀態，不持續定時查詢、不因重連建立新任務。具體技術、事件 JSON 與一致性仍待定，尚未實作。

- 2026-12-11：使用者確認 Node → UI 即時通知 JSON 沿用狀態 GET 的 health-advice-status-response，health_advice_request_id 加 status，僅 failed 帶 error。共用 Schema／範例，不另造格式；傳輸技術與封裝仍待定，尚未實作。

- 2026-12-11：使用者確認 Node → UI 主動狀態通知採 SSE，JSON 沿用 health-advice-status-response，送出與中斷仍走一般 HTTP API。訂閱入口、事件封裝與重連一致性仍待設計；尚未實作。

- 2026-12-11：使用者確認 UI 向 Node 的 GET /api/health-advice-requests/{health_advice_request_id}/events 訂閱單筆請求狀態，不建立或重新執行分析；JSON 沿用 health-advice-status-response。初始／重連狀態、事件封裝與連線規則仍待定，尚未實作。

- 2026-12-11：使用者確認 SSE 每次初次／重連成功後先立即傳目前已保存狀態，再傳後續變化，避免任務已結束卻等待新事件。事件封裝、終態關閉與讀取／訂閱一致性仍待定，尚未實作。

- 2026-12-11：使用者確認 UI 收到 completed／failed／cancelled 並更新畫面後主動關閉 SSE、不再重連；processing／cancelling 保持連線，首則狀態已終止亦同。重新整理可讀取已保存狀態，單純斷線不視為終態。尚未實作。

- 2026-12-11：使用者確認 SSE 初次狀態及後續更新均採 event: status，data 使用既定 health-advice-status-response JSON；每則事件以空白行結束。已補 .sse 傳輸範例，沿用現有 JSON Schema，不增加任務欄位，尚未實作。

- 2026-12-11：使用者確認 SSE 斷線時保留原等待／中斷畫面，顯示「連線中斷，正在重新連線。」；不當分析失敗、不建立新請求，重連後依 Node 目前已保存狀態更新。尚未實作。

- 2026-12-11：使用者確認 health_advice_requests 新增任務 status，採 processing／cancelling／cancelled／completed／failed，與 notification_status 分開保存，供重啟或 UI 重新整理恢復。核心六欄加通知紀錄三欄目前合計九欄；初始值、轉換約束及失敗原因保存另待定，尚未建立資料庫或實作。

- 2026-12-11：使用者確認 health_advice_requests 新增 error_json：任務 failed 時存分析錯誤 code／message，其他狀態存 null；與 last_notification_error 分開。對外仍使用 error 欄位，重新讀取或重連可還原原因。七個核心欄位加三個通知紀錄共十欄；SQL 約束與保存尚未實作。

- 2026-12-11：使用者確認 completed／failed／cancelled 經有效確認保存後固定，不被晚到訊息覆寫；相同終態重複通知仍確認收件、不重複觸發 UI。重新分析用新 ID。不同終態矛盾的回覆、對帳及原子更新仍待設計，尚未實作。

- 2026-12-12：使用者修正 notification_attempts 的說明為「已嘗試發送 request 的次數」，專指 Node 向 Python 發送開始健康建議分析的 HTTP request，包含首次與重送，不是分析次數或 UI 通知次數。本次僅修正說明，未改欄位名稱／Schema 或執行程式。

- 2026-12-12：使用者要求 notification_status 改名 request_status，notification_attempts 改名 request_attempts。用途、三態與計數規則不變，已同步現行設計、API 說明及 Schema 描述；last_notification_at／last_notification_error 未要求改名，維持原名。歷史紀錄保留並標明舊名稱已被取代；未修改執行程式或建立資料庫。

- 2026-12-12：使用者確認新健康建議請求保存成功時初始 status=processing、error_json=null、request_status=pending、request_attempts=0。保存後才發送 request，收件確認成功僅把 request_status 改 delivered，任務仍 processing；已存在請求的重送不重新初始化。尚未實作。

- 2026-12-12：使用者確認 session_version 放在 sessions 表，與 data_json 一起保存、讀取時回傳 UI，重啟不重設；目前 sessions 七欄。已補虛構單筆示意 docs/examples/session-row.json，data_json 依目前內部 state 示範為 JSON 字串，不是對外契約；尚未建立 SQLite 或修改程式。

- 2026-12-12：依使用者要求補 health_advice_requests 單筆範例 docs/examples/health-advice-request-row.json，採既定十欄與剛保存初始值，與 session-row 配對；snapshot_json 為固定 session-package JSON 字串。範例不新增欄位或決定最低送出門檻，未建立 SQLite 或修改程式。

- 2026-12-12：使用者要求 last_notification_at 改名 last_request_at、last_notification_error 改名 last_request_error。用途維持最近一次開始分析 request 的發送時間與失敗原因，初始 null，成功收件後清除錯誤。已同步資料表設計與單筆範例；未修改執行程式或建立資料庫。

- 2026-12-12：使用者確認新 session 成功建立保存時 session_version 從 1 開始；相關內容實際變更且保存成功後加一，讀取、重新整理、同內容保存與重試健康建議分析不變。已同步設計與 Schema 說明（既有 minimum=1 不變），尚未實作。

- 2026-12-12：使用者確認 SQLite 檔案位置為專案根目錄下 data/ai-pet.sqlite，兩張表共用，由 Node 管理，不納入 Git。已確認現有 data/ 忽略規則涵蓋，不另改 .gitignore；尚未建立資料庫或遷移 JSON，驅動與備份仍待定。

- 2026-12-12：使用者拒絕匯入舊 session JSON，決定切換 SQLite 時直接移除舊 session 資料，不另留舊 JSON 備份。本輪仍為設計，未刪檔；移除範圍只含舊 session，不包含 research、照片、data/migrations/ 或整個 data/ 目錄。

- 2026-12-12：使用者確認健康建議送出最低門檻為至少一張 status=ok 照片結果；其餘缺漏仍可確認後送。未達可保存進度、不建立分析請求；Node 從保存資料驗證，拒絕回覆另待定。session-package 仍允許不完整資料，資料表範例補入既有虛構 ok 眼睛結果以符合門檻。尚未實作。

- 2026-12-12：使用者確認上傳原圖保留 30 天，到期自動刪除，辨識結果、問卷及固定快照繼續保留。期限起算、保存位置、索引與清理時機仍待定；尚未實作，本輪未刪照片。此政策不適用研究參考照片，也不改舊 session JSON 切換時移除的決策。

- 2026-12-12：使用者確認原圖從每張上傳並保存成功的時間起算 30 天；查看照片、修改問卷或重試健康建議分析不延長，重新上傳的新照片各自計算。保存位置、索引與清理細節仍待定，尚未實作或刪圖。

- 2026-12-12：使用者確認上傳原圖保存於 data/images/{session_id}/{image_id}.{副檔名}（相對 repo 根目錄），檔案不塞入 SQLite，資料庫記錄位置與期限，data/ 不納入 Git。索引表／欄位、重拍與清理細節另待定；尚未建立照片目錄或實作。

- 2026-12-12：使用者確認新增 images 表，每張上傳原圖一筆，管理照片／檢查關聯、檔案位置及期限。資料庫現為 sessions、health_advice_requests、images 三表，原圖 bytes 留本機檔案。images 欄位、約束與清理細節待定，尚未建立 SQLite 或修改程式。

- 2026-12-12：使用者確認 images 採五個基本欄位：image_id、session_id、file_path、uploaded_at、expires_at。uploaded_at 為上傳保存成功時間，expires_at 為其後 30 天。已補虛構 image-row 範例；SQL 約束、重拍及刪檔後紀錄處理仍待定，尚未實作。

- 2026-12-12：使用者確認原圖到期刪除後保留 images 紀錄，file_path 改 null，其餘照片 ID／所屬檢查／時間紀錄不變；UI 顯示原圖已到期刪除，辨識結果與快照保留。已補到期後示例；刪檔失敗／一致性另待設計，尚未實作或刪圖。

- 2026-12-12：使用者確認原圖到期清理由 Node 啟動時檢查一次、運行中每小時一次；關機／停機期間逾期檔案下次啟動處理，成功刪檔後 file_path=null。到期尚未清理時的存取、執行中任務與失敗恢復另待定；尚未實作或刪圖。

- 2026-12-12：使用者確認到期即停止提供原圖，不等下一輪清理。UI 顯示「原圖已到期」，Node 依 expires_at 拒絕新的讀取；實體刪檔成功後才把 file_path 設 null，不提前宣稱已刪除。尚未實作，執行中任務及失敗恢復待定。

- 2026-12-12：使用者同意重拍用新 image_id、不覆寫舊圖，舊圖依期限保留；同意刪檔失敗保留 file_path、記錯誤並下輪重試且繼續其他清理。並修正每次成功讀取原圖後重設 30 天，expires_at 更新、uploaded_at 不變，取代先前查看不延長。只讀結果／問卷／快照不續期；已到期仍不接受新原圖讀取。讀取／清理並行細節另待實作，未改程式或刪圖。

- 2026-12-12：使用者確認四項原圖決策：UI 經 Node GET /api/sessions/{session_id}/images/{image_id} 讀取，file_path 留後端；無紀錄 404、到期 410、成功回圖片；保存失敗不辨識該張、不留看似成功的紀錄，其他成功照片保留；成功讀圖續期只更新 expires_at、不增 session_version 或改快照。具體錯誤／一致性仍待定，尚未實作。

- 2026-12-12：使用者確認四項原圖規則：JPEG／PNG／WebP 每張最多 10 MB；大小、實際類型及可解碼檢查通過才保存／呼叫 AI；session_id + image_id 同檔重試沿用紀錄與 uploaded_at，不同檔拒覆寫，換圖新 ID；原圖意外遺失顯示請重傳，不刪結果／快照、不自動分析。完整解碼、保存及 SQL 約束尚未實作，相關 HTTP／錯誤細節待定。

- 2026-12-12：使用者確認三項照片操作：選圖與左右眼先本機預覽、按開始辨識才上傳保存；已保存但 AI 辨識失敗可直接讀未到期原圖重試，過期才重傳；重整恢復目前採用照片／側別／結果，舊留存圖不混入目前清單。區分重試照片辨識與重試健康建議分析；保存／重試 API 尚未實作。

- 2026-12-12：使用者確認四項取消規則：UI 經 Node POST /api/health-advice-requests/{health_advice_request_id}/cancel，Node 停開始 request 重送再轉 Python；兩段取消 body 留空、ID 在路徑；重複取消仍同 ID 不建新任務；Python 記住先到的取消，晚到開始不得啟動。Node 回 UI 細節及取消保存／恢復待定，尚未實作。

- 2026-12-12：使用者確認四項取消回覆／恢復規則：Node 取消回覆共用 health-advice-status-response，已保存終態直接回覆且不轉送，failed 附原錯誤；cancelling 回 202，cancelled／completed／failed 回 200，無請求沿用 404；Python 持久保存已取消 ID，重啟後仍阻止啟動；晚到開始仍回既定 202／原 ID、不分析並主動回報 cancelled。Python 取消三態 Schema 不變；紀錄保留期限及轉送失敗仍待定，未修改執行程式。

- 2026-12-12：使用者確認四種建立拒絕：版本過期 409 session_version_conflict；同 session 已有進行中分析 409 health_advice_request_in_progress；無 ok 照片結果 422 usable_image_required；同 ID 不同內容 409 health_advice_request_id_conflict。共用 request-error，保留原資料／請求，不建新請求或通知 Python；同 ID 同內容重試仍回原請求，衝突不自動換 ID。已補四份錯誤範例，未改執行程式；其他拒絕條件與檢查順序仍待定。

- 2026-12-12：使用者確認四種建立來源錯誤：格式不符 400 invalid_request（保留填答）；session 不存在 404 session_not_found；來源請求不存在沿用 404 health_advice_request_not_found；舊快照重試來源非 failed 回 409 source_request_not_failed。均共用 request-error，不建立新請求或通知 Python；完成／取消後或使用修改資料須從資料頁一般送出。新增三份範例並重用既有來源不存在範例；未改執行程式，錯誤檢查順序仍待確認。

- 2026-12-12：使用者確認建立請求的四階段順序：先驗 JSON 格式，再依請求 ID 取回同內容原請求或拒絕內容衝突；僅新請求檢查來源存在與 session 版本／來源 failed；最後依序檢查同 session 進行中任務及至少一張 ok 照片，通過後保存快照與請求，保存成功才通知 Python。原請求重試不因 session 後來改版而被擋。此紀錄取代前述檢查順序待定，尚未改程式；原子保存與內容精確比對仍待設計。

- 2026-12-12：使用者確認原圖 GET 四種錯誤：無該 session 照片紀錄 404 image_not_found；到期 410 image_expired；紀錄存在未到期但檔案遺失 404 image_file_missing；其他讀取故障 500 image_read_failed。均沿用 request-error，讀取失敗不續期、不刪辨識結果或快照、不自動分析；暫時讀取故障提示稍後重試，不立即要求重傳。已補四份範例，未改程式，遺失檔案的資料庫修復方式仍待定。

- 2026-12-12：使用者確認四種照片上傳錯誤：超過 10 MB 回 413 image_too_large；非 JPEG／PNG／WebP 回 415 unsupported_image_type；損壞或無法解碼回 422 invalid_image_data；保存失敗回 500 image_save_failed。共用 request-error，皆不呼叫該張 AI、不留看似成功的紀錄、保留其他成功照片。模糊／太暗仍由品質判讀處理。已補四份範例，未改執行程式；正式保存 API 與檔案／資料庫一致性仍待設計。

- 2026-12-12：使用者確認四項辨識重試規則：已保存照片 AI 失敗保留原圖，該張 processing_failed、observations=null 並帶 error，其他成功照片保留；手動重試未到期原圖、沿用 image_id，不自動重跑；重試期間保留原結果，新結果改變且保存成功才更新與遞增 session_version，固定快照不變；同圖同時僅一次辨識，UI 停用按鈕且後端防重複。已同步行為文件，未改 Schema 或程式；API／並行拒絕／逾時恢復仍待設計。

- 2026-12-12：使用者確認照片重試入口為 UI → Node POST /api/sessions/{session_id}/images/{image_id}/analyze，空 body，Node 取原部位／側別／原圖；保存完成回 200 與 session_version、result，result 沿用 image-analysis-result 且 images 僅一張；AI 失敗結果保存後亦回 200／processing_failed；同圖辨識中回 409 image_analysis_in_progress，不再次呼叫 AI。新增回覆 Schema、眼／舌範例與並行錯誤範例；未改執行程式，保存失敗／斷線恢復仍待定。

- 2026-12-12：重試契約驗證發現原 image-analysis-result 的完整眼睛區塊要求左右各一筆，不能直接供單張重試引用。新回覆改引用其中既有識別欄位與 eyeImage／tongueImage 單張定義，維持本次確認的單張結果；不放寬原雙眼契約，不改應用功能。

- 2026-12-12：使用者確認照片辨識四項保存／斷線規則：新結果保存失敗回 500 image_result_save_failed，保留原結果且 session_version 不增；瀏覽器斷線由 Node 繼續本次辨識保存，UI 提示「連線中斷，尚未確認辨識結果」，不自動重跑；重連先讀 session，新結果已存則顯示、仍執行則等待；辨識期間不替換該張照片或改其側別，問卷與其他照片仍可操作。已補錯誤範例並同步文件，未改程式；執行中狀態契約、並行保存及 Node 重啟恢復仍待定。

- 2026-12-12：使用者確認單張照片狀態 GET /api/sessions/{session_id}/images/{image_id}/analysis-status，不觸發 AI；JSON 帶 session_id、image_id、is_analyzing(boolean)、last_error(null 或 code/message)。辨識及保存期間為 true，新次開始清 last_error；AI 失敗仍在照片結果 error。斷線恢復仍執行則每 2 秒查等待照片，false 停查並讀 session、顯示操作錯誤；false 不代表辨識成功。新增 Schema 與三份範例，未改程式；狀態保存位置、重啟及查詢錯誤仍待定。

- 2026-12-12：使用者確認四項照片操作持久化規則：每張 is_analyzing／last_error 存 sessions.data_json，不新增表、不進下游快照；呼叫 AI 前先保存執行中及清錯誤，保存失敗不呼叫；Node 啟動把遺留執行中操作轉 false 與 image_analysis_interrupted（照片辨識因服務重啟而中斷，請重試。），保留原結果、不自動重跑；操作狀態變動不增加 session_version，僅結果／問卷內容實際改變且保存成功才增版。已補狀態範例及內部 session-row 操作示意，未改程式或建立資料庫。

- 2026-12-12：使用者確認照片 AI 呼叫自發出起最多 60 秒、不含上傳；逾時嘗試中止連線、不自動重送；結果 processing_failed 與 vision_timeout（照片辨識逾時，請重試。），保存成功後 is_analyzing=false／last_error=null，保存失敗沿用保存錯誤；晚到結果不採用、不覆蓋下一輪。已補範例並同步文件，未改程式；目前 Gemini 自動重送路徑須在實作時調整。

- 2026-12-12：使用者核准三階段實作，明確要求從第一階段開始；例行技術細節由 Agent 處理，僅重要流程／分工／契約決策再詢問。第一階段已實作 SQLite 三表、session_version、完整解碼後原圖保存、GET 原圖／續期、啟動與每小時清理、失敗保留紀錄與重試；舊 session JSON 按既定規則不匯入，啟動時只移除直屬 UUID JSON。採 Node 內建 node:sqlite，最低環境改為 22.13，目前 24.19.0；新增 sharp。第二、三階段尚未接入，詳見 docs/STORAGE.md 與 ROADMAP。

- 2026-12-12：第一階段驗證完成：41 項測試、53 份 JSON 範例及 SSE payload 通過；預設資料庫已初始化三表，5 筆舊 session JSON 已按先前決策移除，未匯入／備份，不影響研究／migrations，未停止使用者原服務。使用者重新啟動原服務後才載入新程式。未 commit／push。

- 2026-12-12：使用者要求 UI 點照片開啟檢視；已加入待上傳預覽與已保存結果縮圖的彈窗檢視，支援關閉按鈕、Esc、點背景返回。保存原圖每次開啟經既有 GET 取得並依既定規則續期，到期／缺檔顯示錯誤；本機預覽不因此上傳。未改辨識／下游契約。

- 2026-12-12：使用者要求研究目錄 tongue 改為直覺名稱；依同時涵蓋眼睛與舌像的內容改為 research/vision，sources／photos／tools 結構與所有附件保留。同步現行文件、來源索引 API、測試及 Git 忽略規則。照片分類中的 tongue 仍代表舌頭，歷史文件中的舊路徑保留追溯。未執行蒐集腳本、不改資料標籤；未重設使用者既有暫存區。

- 2026-12-12：使用者要求進入下一階段，第二階段已實作保存原圖單張重試、狀態 GET、開始先保存狀態、模型等待釋放 session 佇列、結果合併最新資料、60 秒逾時／手動重試、晚到丟棄、同照片／位置防重複，以及 UI 重新整理恢復與並行填答。新增 UI-only photos 視圖及 schema，內部 image_inputs／photo_results 保存目前照片與初次雙眼逐張進度，下游兩眼結果區塊格式不變。重試沿用原 mock/live 模式，mock 重試採成功示範；開始狀態保存失敗不呼叫 AI。第三階段健康建議交接未接入；詳細現況見 docs/PHOTO-ANALYSIS.md。

- 2026-12-12：第二階段完整測試 52 項、JSON 範例 56 份及 SSE payload 通過。瀏覽器驗證免重傳重試、並行填答、未送出草稿保留與重新整理恢復；修正完成後頂部等待提示。未呼叫真實 Gemini、未停止使用者既有服務，尚未 commit／push。
