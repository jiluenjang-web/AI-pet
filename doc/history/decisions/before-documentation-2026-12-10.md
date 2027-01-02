# 文件整理前的決策紀錄快照

> 這是歷史，不是現行規格。現在看 [decisions.md](../../core/decisions.md)。

狀態：歷史紀錄，2026-12-10 保存。包含當時尚未更新的描述，不能當成目前規格。現況見 [共用決策](../../core/decisions.md)。

---

# Agent 共用決策紀錄

更新日期：2026-12-10（Asia/Taipei）
來源：本次與使用者討論的分工及舌像輸出格式。這是目前使用者確認的工作方向，並不代表其他隊友已完成協調。

## 1. 已確認：舌像模組的責任邊界

舌像模組接收照片，輸出結構化的可見外觀特徵、照片品質與可判讀範圍，供後續整合使用。

本模組負責：

- 照片格式、大小、尺寸及品質檢查。
- 舌部是否入鏡、相關區域是否可判讀。
- 按明確定義記錄可見外觀；資訊不足時保留未知。
- 提供重拍提示及可追蹤的分析資料。

依目前分工，下列工作屬於下游整合／知識系統，不應因眼睛原型已有實作而自動要求舌像照搬：

- 整合眼睛、舌像與問卷。
- 五行體質或中獸醫辨證推論、候選證型、門檻與評分。
- 健康風險、就醫優先程度與 urgent／soon／none 分流。
- 飲食、照護、治療或就醫建議。

品質判斷與健康判斷必須區分：「照片需要重拍」屬於影像模組；「需要立即就醫」屬於下游判斷。照片可判讀不代表健康正常。

架構定位：影像特徵擷取可視為 AI 多模態分析的前處理或其中的影像子模組；圖中的精確部署邊界尚未定案。已確認的是職責，不是某一種部署方式。

## 2. 舊眼睛文件的格式約定（歷史基準，最新決策見第 6 節）

檢查基準：眼睛分支 feature/eye-tcvm-analysis，commit 3b02d21。

主要來源：

- docs/TONGUE-HANDOFF.md：第二部分 A～E，定義輸出格式。
- README.md：「照片分析的格式（舌頭請用同一個外層）」。
- eye-result.schema.json：僅是眼睛的正式 schema，不能直接用來驗證舌像。
- docs/TONGUE-HANDOFF.md：「還沒決定、需要一起討論的事」。

既有文件提出的約定如下；它們是串接起點，不代表使用者已逐項核准全部設計：

| 項目 | 文件中的約定 | 目前狀態 |
| --- | --- | --- |
| 外層 | schema_version、body_part、status、meta、image_quality、observations、safety、retake_instructions | safety 的責任歸屬需修訂，其餘可作為格式討論基礎 |
| 版本／部位 | schema_version 為字串 0.2；body_part 為 tongue | 既有約定 |
| 分析狀態 | ok、retake_required、unable_to_assess；非 ok 時 observations 為 null | 既有約定；ok 只代表有可用觀察 |
| meta | request_id、analyzed_at、source、model、pet_id、session_id | 既有約定；同次檢查需配對寵物及 session |
| 品質 | overall、issues、subject、width、height；另設舌像可見性欄位 | 舌像細節尚待定義 |
| 觀察值 | observed、not_observed、unknown | 既有文件要求三態；如需其他表達方式須明確修訂契約 |
| 舌色 | 文件建議拆成 pale_tongue、red_tongue、purple_tongue 等三態欄位 | 範例／建議，不是已確認的完整特徵清單 |
| 重拍 | retake_required 時提供繁中提示，其他狀態為空陣列 | 既有約定 |
| 分區 | 舌像不使用 per_eye；可考慮 per_region | 是否分區尚未定案 |

截至上述基準，分支沒有 tongue-result.schema.json、舌像 API 或舌像驗證程式。因此不能宣稱舌像輸出已被程式強制鎖定。

## 3. 與舊文件的衝突：需後續同步，尚未修改

舊交接文件要求舌像自行輸出 safety、執行急症分流與中獸醫辨證。這些要求與第 1 節確認的工作邊界不一致。

- 不因文件標註「必須」就直接新增這些下游職責。
- 不用 safety.level = none 假裝已完成風險判斷。
- 最新已確認：新的影像結果不輸出 safety，由下游負責風險分流；舊眼睛程式與交接文件尚未遷移，見第 6 節。
- 原始交接文件與眼睛程式目前保留，不因新增本紀錄而自動變更。

## 4. 初次盤點的待決清單（部分已於第 6 節確認）

- 舌像特徵清單、每個欄位的可觀察定義與判讀條件。
- 舌色的資料型別，及不同區域顏色並存時的表達方式。
- 天然色素、光線色偏、反光、食物染色與未知如何記錄。
- 是否分舌尖、舌邊、舌根，以及需要哪些可判讀範圍資料。
- 舌像正式 schema 與輸出範例。
- 下游接收契約、safety 的產生位置、版本是否調整。
- 共用或獨立伺服器、API 與程式目錄安排。

不要把舊文件中的舌色例子、證型規則或分流假設直接當成已驗證的需求。

## 5. 程式現況與工作規則

- 眼睛原型使用 Gemini 做照片外觀觀察，本地規則做分流與辨證；這描述既有實作，不代表舌像責任相同。
- 初次工作建立共用紀錄與入口；本輪另新增 docs/contracts 的 Schema 草案與範例。既有功能及原始交接文件未修改。
- 初期的唯讀／文件限制屬歷史階段；最新功能授權與實作範圍見第 7 節，使用者已要求先跑通流程。
- 此檔只存在於包含它的 checkout／分支；其他分支、其他 checkout 或未遵循 AGENTS.md 的工具不會自動同步。不要聲稱所有 agent 已讀取。

## 6. 最新已確認的契約決策（優先於歷史基準）

詳細規格與範例：[contracts/README.md](../../spec/contracts.md)。目前整合分支為 feat/vision-questionnaire，新 App 使用契約。舊 API 不自動遷移；legacy 副本已移除，原版本保留在眼睛分支，見第 8 節。

- 同次檢查以 pet_id/session_id 配對。眼睛左右各一張、預覽後選側；舌像一張、不帶 view。結果使用 images 清單。
- 每張結果有 image_id、meta、status、image_quality、observations、retake_instructions、error。眼睛分側保留，不自動合併。
- 四種 status：ok、retake_required、unable_to_assess、processing_failed。單張處理失敗保留其他結果；整份無法受理才使用外層 error。
- overall 為 good／poor／unknown；ok 對應 good，需重拍對應 poor，無法判讀可為 good／unknown。good 不代表健康正常。
- 眼睛八項三態字串，暫不做 anisocoria；舌像十九項，從研究二十項移除 deep_red_tongue。每項舌像特徵為 finding + regions，顏色可多區並存。
- 區域為 tip／body／root／unknown；observed 記位置或 [unknown]，其餘為 []。visible_regions 另記入鏡範圍。
- 新結果不帶 safety、辨證、風險或建議；下游負責。
- 題型為 single_choice、multiple_choice、text、number、date。題目與答案帶 questionnaire_id/version；每題有 question_instance_id 與 related_image_ids。
- 回答四態：answered、unknown、skipped、not_asked；後三者 value=null。unknown 不是普通選項，none 多選時互斥。
- 固定題庫與規則選題，依觀察、關切、已答內容觸發；unknown 本身不觸發外觀追問。追問選題、UI 收答，兩種資料不互相覆蓋。
- 按題目與具體追問對象去重；重顯同一具體題沿用 instance ID。已答／不確定／跳過不自動重問。questions=[] 只是目前無待問。
- 選題輸入與下游資料包使用 image_results、questionnaire_responses；只配對保存，不做推論；資料可不齊，舊照片結果不混入。
- 已建立 7 份 Schema 草案及 10 份範例，通過格式驗證；不代表模型辨識已驗證。跨物件配對、依原題驗證答案及照片版本仍需應用程式檢查。
- 尚待決定：multipart 檔案綁定與限制、單張補件／重試 API、新 schema_version、題目 target 細節、儲存及實作安排。
- 2026-12-10 已確認：先 general 再照片分析，species 由 general／已有寵物資料確認後帶入照片輸入，必填且只允許 dog／cat。身高、體重、生日等未知不阻擋分析；不把整份問卷交給看圖模型。結果與下游是否另附物種快照仍待定。

## 決策紀錄

- 2026-12-09：使用者確認犬貓共用舌象 tag，另以 species 提供物種資訊給判讀 agent；共用標籤不代表物種正常外觀或解讀門檻相同。
- 2026-12-09：使用者授權資料蒐集，目標整理 20 個兼顧西醫與中醫需求的 tag；原始資料存放 tougue-analysis/knowledge_source，僅 index.md 納入 Git，其餘內容排除。
- 2026-12-09：本輪蒐集補充兩小時停止條件；研究提出的 20 tag 定義放在該 index，尚非使用者逐項核准的正式 schema。

- 2026-12-09：使用者確認舌像聚焦影像特徵與品質，辨證及就醫分流歸下游。
- 2026-12-09：確認現有輸出限制主要來自交接文件，舌像正式 schema 與具體欄位尚未建立。
- 2026-12-09：使用者要求建立 repository 內的 agent 共用資料夾與決策文件；新增根目錄 AGENTS.md 作為入口。

- 2026-12-09：使用者逐項確認視覺與問卷契約，同意整理範例及 Schema。新增 docs/contracts，尚未修改功能。

- 2026-12-10：使用者確認先 general 問卷再照片分析；species 必填、其餘基本資料可未知。更新 photo-input-metadata Schema 與範例，功能流程未改。

## 7. 2026-12-10：問卷設計暫停，優先跑通流程

- 使用者要求之後再設計問卷，先把流程跑起來；這是本輪功能實作授權，不再限於唯讀或文件。
- 從 feat/tougue-analysis 建立「視覺辨識與問卷」分支，匯入 feature/eye-tcvm-analysis commit 3b02d21 至 legacy/eye，保留原檔與研究資料。這是檔案匯入，不是已完成 Git merge commit；未 commit／push。
- 新根目錄 App：general 只確認 species → 照片預覽與左右眼指定 → 眼睛／舌像逐張結果 → 明確標示的固定示範追問 → 回答保存／修改 → JSON 匯出與恢復。
- 不臨時補正式問卷或宣稱專業驗證。預設示範模式，不判讀照片；真實 Gemini 路徑需金鑰及實際可用模型名稱，本輪未呼叫真實服務。
- 上傳、補件與本機保存是讓流程可操作的暫時選擇，不代表所有正式部署設計已定案。詳見 docs/FLOW-PROTOTYPE.md。
- 新增 src、public、test 和根目錄 package；既有資料蒐集腳本與原始附件未改動。原圖 flow.md 沒有因本輪程式開發被覆蓋。
- 新流程二十項測試及原眼睛三十七項測試通過；瀏覽器確認雙眼上傳、單眼失敗重試、舌像、回答與下載及重新載入恢復。Schema 合法不代表照片辨識準確。

- 2026-12-10：整合分支由「視覺辨識與問卷」改名為 feat/vision-questionnaire。只改本地分支名稱並同步文件，未提交或推送；既有歷史名稱保留供追溯。

## 8. 2026-12-10：依模組重構目錄，移除 legacy

- 使用者核准目錄規劃與 legacy 移除；此輪只重構責任與路徑，不改既有 API 或資料契約內容。
- src/vision：eye、tongue、features registry、analyze、gemini、image-quality；src/questionnaire：templates、selection、answers；src/session：aggregate、storage；共用 src/validation。
- docs/contracts 搬至根目錄 contracts；Schema $id 保持不變，引用及文件連結已更新。
- tougue-analysis/knowledge_source 搬至 research/tongue/sources；photo-reference 搬至 research/tongue/photos；五個蒐集腳本集中 tools，修正資料路徑。歷史紀錄中的舊路徑不代表仍有該目錄。
- 原始研究附件保持位元內容；索引只更新目錄說明，來源與授權保留。沿用 sources/photos 只納入 index.md、附件與工具留本機的政策。
- 新程式不引用 legacy；移除前核對副本與 feature/eye-tcvm-analysis 的原始 commit 完全一致。來源與遷移說明在 docs/FOLDER-MIGRATION.md。
- 舊檔可由眼睛分支還原；沒有刪分支、commit 或 push。已執行的服務需從原 terminal 重啟，避免舊程式仍讀舊研究路徑。
