# 犬貓舌象資料來源與 tag 研究索引

> 目前採用十九項特徵，見 [FEATURES](../../../doc/spec/features.md)；下方二十項為當時研究候選，原始紀錄保留。管理規則見 [研究入口](../../README.md)。

更新：2026-12-09（Asia/Taipei）。研究版 v0.1；供後續 agent 評估採用，尚非正式 schema 或經驗證的模型標籤。

本機衍生設計：[對應問卷 v0.1](questionnaire-v0.1.md)（12 題核心、8 題條件追問、6 題選填；依使用者既有規則不納入 Git）。這是設計提案，不是已驗證量表。

## 本輪範圍與停止條件

- 目標：犬貓共用 20 個可見外觀 tag，另傳 `species: dog | cat`，兼顧西醫獸醫與中獸醫（TCVM）觀察需求。
- 使用者補充停止條件為兩小時。本輪將其解讀為執行上限，達成資料整理目標可提前停止；補充後記錄時間約 14:55，上限保守設為當日 16:55（Asia/Taipei）。
- 流程：搜尋 → 閱讀 → 下載 → 索引 → 提取候選 → 定義／去重 → 補查 → 檢查 20 個 tag 與來源對照。停止時保留下載失敗與研究缺口。
- 此輪僅蒐集與提出標註規格，不修改 API、模型 prompt、正式 schema、辨證或就醫分流。

## 共用標註規則（研究提案）

- 每項使用 `observed | not_observed | unknown`。`not_observed` 僅表示本次充分可見區域未見；不能代表整條舌或寵物正常。
- 品質不足、相關表面未入鏡、被色素／食物／反光遮擋時用 `unknown`，另記原因；不把無法判讀當不存在。不適用原因另記，不增加第四種觀察值。
- 各 tag 附 `visible_region`、`evidence_note`、`source_ids`；區域以寵物本身為準，建議記舌尖／舌體／舌根及背／腹／側面。這是紀錄建議，尚未變更契約。
- 顏色只評估可見、未被天然色素覆蓋的組織；記錄光線、色偏、食物染色、喘氣、拍攝角度及是否有個體基準照。無校色或基準時不得假設有數值化顏色門檻。
- 犬貓共用 tag 不等於共用正常值；貓舌乳頭不可直接當厚苔或腫塊，天然深色色素不可直接當發紺或壞死。
- 定義為本專案操作性提案；來源支持特徵的臨床描述，不代表已驗證照片分類的準確率、犬貓共同門檻或疾病預測能力。
- 影像 agent 只描述外觀。貧血、缺氧、脫水、腫瘤、陰虛、氣滯等不得當照片直接輸出的診斷 tag。

## 20 個共用 tag

證據類別：**V**＝獸醫臨床描述；**M**＝一般口腔黏膜描述，外推舌部須保留限制；**T**＝TCVM 描述性來源，疾病／證候效度未據此成立。所有 tag 仍須獸醫審閱及標註者一致性驗證。

| # | tag／中文 | observed 的操作性定義 | 判讀條件與主要排除 | 用途與依據 |
| --- | --- | --- | --- | --- |
| 1 | `pale_tongue`／舌體偏淡白 | 非色素區的舌體組織呈明顯淡白、缺少粉紅色外觀 | 排除過曝、反光及白色覆蓋物；無可靠顏色資訊則 unknown | 西醫黏膜顏色、TCVM 舌色；KS-0002、0003；M/T |
| 2 | `red_tongue`／舌體偏紅 | 非色素舌體呈明顯紅色，或局部紅色區域異於鄰近組織 | 排除食物染色、暖色光；記局部／廣泛；正常粉紅不自動算紅 | 西醫局部外觀、TCVM 舌色；KS-0001、0003；V/T |
| 3 | `deep_red_tongue`／舌體深紅 | 可判讀組織呈深紅／暗紅外觀 | 為 red_tongue 的子特徵，同區 observed 時兩者可並存；紅與深紅無把握時本項 unknown；不把陰影當暗紅 | TCVM 顏色細分，探索性保留；KS-0003；T |
| 4 | `blue_purple_tongue`／舌體藍紫 | 可判讀、非天然色素覆蓋的組織呈藍或紫色調 | 無法區分色偏／天然色素時 unknown；不直接命名 cyanosis | 西醫黏膜與 TCVM 舌色；KS-0002、0003；M/T |
| 5 | `dark_pigmentation`／深色色素樣區 | 舌面存在棕、黑或深色斑／片，外觀似色素區 | 記範圍；只描述外觀，不判定先天、良性或壞死；不能分辨血痂等時 unknown | 顏色判讀遮罩、物種／品種基準；KS-0003、0007；V/T |
| 6 | `swollen_appearance`／腫大樣外觀 | 可見局部鼓起或舌體顯著增厚的外觀 | 需足夠輪廓或多角度；單純伸舌、近距離透視不算；照片不能證實水腫 | 西醫形態、TCVM 舌形；KS-0001、0003、0005；V/T |
| 7 | `thin_appearance`／瘦薄樣外觀 | 舌體在足夠輪廓資訊下呈明顯薄窄外觀 | 無基準、多角度不足、舌體拉伸時 unknown；不可宣稱萎縮或先天小舌 | TCVM 舌形，需建立犬貓參考圖；KS-0003、0005；T/V |
| 8 | `scalloped_edge`／齒痕樣舌緣 | 可見舌側緣有連續、圓弧狀凹痕 | 不把單一傷口或鋸齒狀乳頭當齒痕；只記形狀，不斷言牙齒壓迫原因 | TCVM 舌形，探索性；KS-0003；T |
| 9 | `fissures`／舌面裂溝 | 舌背可見明顯線狀或分支狀深溝 | 區分正常中線、乳頭間隙及潰瘍；記位置及走向，不診斷病因 | 西醫表面紋理、TCVM 裂紋；KS-0001、0003；V/T |
| 10 | `notched_tip`／舌尖缺刻 | 舌尖輪廓可見中央凹口或分叉／W 樣缺刻 | 必須完整看見舌尖；暫時捲曲、遮擋不算；不推論舌繫帶或心臟疾病 | 西醫形態、TCVM 區域紀錄；KS-0005、0004；V |
| 11 | `dry_appearance`／偏乾樣外觀 | 可見舌面呈乾霧面、少液膜的外觀 | 缺少反光本身不足；曝光、喘氣、拍攝時機會干擾，無把握 unknown；不等於脫水 | TCVM 濕潤度；KS-0003、0008；T |
| 12 | `saliva_pooling`／可見唾液聚集 | 舌面或舌緣有明確液滴、液池或牽絲唾液 | 單一高光不算；不以單張判斷分泌量或流涎持續程度；可與局部偏乾並存 | 西醫可見分泌物、TCVM 濕潤度；KS-0001、0003；V/T |
| 13 | `white_coating`／白色覆蓋層 | 舌背存在可區分於組織本色的白色覆蓋物 | 不把貓乳頭、閃光、食物當舌苔；不確定材質仍只描述覆蓋物 | TCVM 苔色；KS-0003、0006；T |
| 14 | `yellow_coating`／黃色覆蓋層 | 舌背存在可區分於舌體的黃色覆蓋層 | 舌體本色偏黃、食物染色與黃光須排除；不診斷黃疸或感染 | TCVM 苔色；KS-0003；T |
| 15 | `thick_coating`／厚覆蓋層樣外觀 | 覆蓋物有明顯堆積感，遮蔽下方舌面紋理 | 需清晰近照，無法區分乳頭／食物／反光時 unknown；沒有毫米門檻 | TCVM 苔厚；KS-0003、0006；T |
| 16 | `ulcer_like_defect`／潰瘍樣缺損 | 舌面可見局部組織表面中斷、凹陷或糜爛樣區 | 不把正常裂溝、陰影或覆蓋物當缺損；單張不能確認組織學潰瘍 | 西醫病灶外觀；KS-0001；V |
| 17 | `focal_mass`／局部腫塊樣隆起 | 可見有界限的結節或不規則局部突出 | 排除貓正常乳頭、舌體整體厚薄和透視；不得由照片分良惡性 | 西醫病灶形態；KS-0007、0006；V |
| 18 | `petechiae_like_spots`／點狀出血樣斑 | 舌組織上可見細小、離散的紅紫色點狀斑 | 不將乳頭、食物或色素算入；無法確認為出血，tag 保留 like | 一般黏膜局部變化，舌部探索性；KS-0002、0006；M |
| 19 | `visible_blood`／可見血液樣物 | 舌面有鮮紅血液樣液體或血染唾液 | 不推論血源在舌頭，亦不由單張確認持續出血；區分食物及本色 | 西醫病灶／分泌物紀錄；KS-0001；V |
| 20 | `visible_foreign_material`／可見異物 | 舌面、舌緣或可見舌下有毛、線、植物或其他異物樣材料 | 區分唾液絲；背面沒看見不能排除舌下／深部異物；不從照片判定嵌入深度 | 西醫異物線索；KS-0001；V |

### 尚未採用的候選與缺口

- 動作異常需影片或連續觀察，不納入此次靜態照片 20 項。
- 膩苔、剝苔：本輪已讀犬貓來源不足以建立穩定、可重現的照片定義，先不採用。
- 黑色舌面不直接等同壞死；偏乾不直接等同脫水；腫塊不直接等同腫瘤。
- 目前尚無此組 20 tag 的犬貓標註資料集、校色門檻、標註者一致性或模型準確率。下一輪應由獸醫審閱，再用犬貓代表照片測試混淆情況。
- 重要限制：KS-0004 為 2009 年校方研究新聞，不能代表截至 2026 年所有研究的系統性結論；僅用來防止把舌尖外觀直接等同內科疾病。

## 檔案與 metadata 規則

- 每份來源一筆 `KS-XXXX`，ID 不重用。下載網頁保存為同 ID 的 HTML；不自動下載網頁中的照片、影片或付費附件。
- 下面每筆提供原始網址、作者／機構、日期、類型、語言、物種、讀取範圍、授權與 3 點摘要。未知資訊不猜測。
- HTML 快照可包含外部資源連結，並非可離線重現的完整網站。下載成功只表示取得 HTML；不表示取得圖片或課程。
- 原始檔案、下載 manifest 與輔助腳本僅留本機；本目錄只有 index.md 納入 Git。
- 下載失敗必須保留狀態，不把線上可讀說成已下載。SHA-256 及 bytes 用於後續檔案核對。

## 來源紀錄

以下 metadata 與摘要接續於後；所有來源的取得日期為 2026-12-09。

### KS-0001 — Oral Inflammatory and Ulcerative Disease in Small Animals

| Metadata | 內容 |
| --- | --- |
| 作者／機構 | Brenda L. Mulherin；審閱 Joyce Carnevale／Merck Veterinary Manual |
| 發布／修訂日期 | 2024-11 |
| 類型 | 獸醫專業手冊 |
| 原始網址 | [來源頁](https://www.merckvetmanual.com/digestive-system/diseases-of-the-mouth-in-small-animals/oral-inflammatory-and-ulcerative-disease-in-small-animals) |
| DOI／識別碼 | 不適用（網頁） |
| 語言 | 英文 |
| 適用物種 | 犬、貓 |
| 下載日期 | 2026-12-09 |
| 本機檔案／狀態 | [HTML 快照](KS-0001.html) |
| 閱讀範圍 | 已讀 Glossitis 與相關口腔病變段落；非整篇逐段審閱 |
| 出處定位 | Glossitis in Small Animals；Clinical Signs |
| 版本 | 2026-12-09 取得的頁面；非固定版本出版品 |
| 授權／使用條件 | 保留版權；未確認可用於模型訓練或再散布 |
| 研究設計／樣本 | 不適用（非原始研究全文）；KS-0004 僅轉述研究 |
| 主題 | 犬貓舌象、可見特徵與判讀限制 |
| 檔案大小（bytes） | 821164 |
| SHA-256 | 1c1aabbcb033d1369211051fea347b93437d316be37de20070f558649626373e |

**摘要**

- 舌炎外觀可涉及裂溝、腫大與表面缺損。
- 可見毛髮或線狀材料值得獨立記錄。
- 舌下與深部病灶可能無法由舌背照片看見。

變更：2026-12-09 首次收錄。

### KS-0002 — Parameters to Evaluate During Triage

| Metadata | 內容 |
| --- | --- |
| 作者／機構 | Merck Veterinary Manual；表格作者未知 |
| 發布／修訂日期 | 未知 |
| 類型 | 獸醫臨床參考表 |
| 原始網址 | [來源頁](https://www.merckvetmanual.com/multimedia/table/parameters-to-evaluate-during-triage) |
| DOI／識別碼 | 不適用（網頁） |
| 語言 | 英文 |
| 適用物種 | 犬、貓 |
| 下載日期 | 2026-12-09 |
| 本機檔案／狀態 | [HTML 快照](KS-0002.html) |
| 閱讀範圍 | 表格全文已讀 |
| 出處定位 | Mucous membrane color；Local or systemic disease |
| 版本 | 2026-12-09 取得的頁面；非固定版本出版品 |
| 授權／使用條件 | 保留版權；未確認可用於模型訓練或再散布 |
| 研究設計／樣本 | 不適用（非原始研究全文）；KS-0004 僅轉述研究 |
| 主題 | 犬貓舌象、可見特徵與判讀限制 |
| 檔案大小（bytes） | 269787 |
| SHA-256 | 42549dcb86134a3554800845b0d9a47e66ff4b3663284274b1afa366d4902ddd |

**摘要**

- 黏膜顏色及局部外觀屬臨床觀察項目。
- 列出蒼白、藍紫及局部點狀斑等現象。
- 來源不是舌照分類研究，不能據此制定影像門檻。

變更：2026-12-09 首次收錄。

### KS-0003 — Tongues, pulses, and points: TCVM diagnostics for the beginner

| Metadata | 內容 |
| --- | --- |
| 作者／機構 | Jody Bearman／IVC Journal |
| 發布／修訂日期 | 2021-02-12 |
| 類型 | TCVM 專業教育文章 |
| 原始網址 | [來源頁](https://ivcjournal.com/tcvm-diagnostics/) |
| DOI／識別碼 | 不適用（網頁） |
| 語言 | 英文 |
| 適用物種 | 含犬、貓，亦談其他物種 |
| 下載日期 | 2026-12-09 |
| 本機檔案／狀態 | [HTML 快照](KS-0003.html) |
| 閱讀範圍 | Tongue diagnosis 段落已讀；非全文評估 |
| 出處定位 | Tongue diagnosis |
| 版本 | 2026-12-09 取得的頁面；非固定版本出版品 |
| 授權／使用條件 | 未知；公開可讀不等同開放授權或可訓練 |
| 研究設計／樣本 | 不適用（非原始研究全文）；KS-0004 僅轉述研究 |
| 主題 | 犬貓舌象、可見特徵與判讀限制 |
| 檔案大小（bytes） | 329177 |
| SHA-256 | 2902a941d2d2a69c1556e542c5eaaa141e02dcd9cbfca05b4bd8b494c6741c84 |

**摘要**

- 提供舌色、形態、濕潤度與覆蓋層的觀察分類。
- 提醒品種色素、食物與檢查方式可能干擾觀察。
- 屬 TCVM 理論介紹，不是犬貓照片診斷效度驗證。

變更：2026-12-09 首次收錄。

### KS-0004 — Open Up and Say Arf: Colorado State University Researches Reliability of Chinese Medicine’s Technique of Looking at Tongues to Diagnose Illnesses in Dogs

| Metadata | 內容 |
| --- | --- |
| 作者／機構 | Colorado State University News & Media Relations |
| 發布／修訂日期 | 2009-03-30 |
| 類型 | 大學研究新聞稿 |
| 原始網址 | [來源頁](https://newsmediarelations.colostate.edu/2009/03/30/open-up-and-say-arf-colorado-state-university-researches-reliability-of-chinese-medicines-technique-of-looking-at-tongues-to-diagnose-illnesses-in-dogs/) |
| DOI／識別碼 | 不適用（網頁） |
| 語言 | 英文 |
| 適用物種 | 犬；不得直接外推貓 |
| 下載日期 | 2026-12-09 |
| 本機檔案／狀態 | 未下載：HTTP Error 403: Forbidden；仍可由網頁工具線上閱讀 |
| 閱讀範圍 | 新聞正文已線上閱讀；原始論文未取得 |
| 出處定位 | 研究說明與 Robinson 對結果的限制說明 |
| 版本 | 2026-12-09 取得的頁面；非固定版本出版品 |
| 授權／使用條件 | 未知；公開可讀不等同開放授權或可訓練 |
| 研究設計／樣本 | 不適用（非原始研究全文）；KS-0004 僅轉述研究 |
| 主題 | 犬貓舌象、可見特徵與判讀限制 |

**摘要**

- 校方介紹犬隻舌象與疾病關聯的早期研究。
- 新聞分別提到 100 隻及 99 隻犬的觀察。
- 作者提醒不能僅憑舌尖形狀判定心臟疾病；新聞不能替代原論文。

變更：2026-12-09 首次收錄。

### KS-0005 — Congenital and Inherited Anomalies of the Mouth in Animals

| Metadata | 內容 |
| --- | --- |
| 作者／機構 | Jennifer N. Roberts／Merck Veterinary Manual |
| 發布／修訂日期 | 2024-09 更新；2022-11 審閱 |
| 類型 | 獸醫專業手冊 |
| 原始網址 | [來源頁](https://www.merckvetmanual.com/digestive-system/congenital-and-inherited-anomalies-involving-the-digestive-system/congenital-and-inherited-anomalies-of-the-mouth-in-animals) |
| DOI／識別碼 | 不適用（網頁） |
| 語言 | 英文 |
| 適用物種 | 本輪使用犬舌異常段落；全篇含其他動物 |
| 下載日期 | 2026-12-09 |
| 本機檔案／狀態 | [HTML 快照](KS-0005.html) |
| 閱讀範圍 | Tongue Anomalies in Animals 段落已讀 |
| 出處定位 | Tongue Anomalies in Animals |
| 版本 | 2026-12-09 取得的頁面；非固定版本出版品 |
| 授權／使用條件 | 保留版權；未確認可用於模型訓練或再散布 |
| 研究設計／樣本 | 不適用（非原始研究全文）；KS-0004 僅轉述研究 |
| 主題 | 犬貓舌象、可見特徵與判讀限制 |
| 檔案大小（bytes） | 325733 |
| SHA-256 | d07a0f59aaabbcdf0a3f06e698984248844587f482f0f8155172b15c0a72d9b7 |

**摘要**

- 介紹舌尖缺刻與舌繫帶等形態相關問題。
- 舌體大小異常也有先天結構上的可能原因。
- 照片描述不等於確診；犬特定病例不能當貓的已驗證門檻。

變更：2026-12-09 首次收錄。

### KS-0006 — Lab 22 – Image 6: Cat tongue papillae

| Metadata | 內容 |
| --- | --- |
| 作者／機構 | University of Minnesota／Veterinary Anatomy；個別作者未知 |
| 發布／修訂日期 | 未知 |
| 類型 | 大學獸醫解剖教學頁 |
| 原始網址 | [來源頁](https://vanat.ahc.umn.edu/carnLabs/Lab22/Img22-6.html) |
| DOI／識別碼 | 不適用（網頁） |
| 語言 | 英文 |
| 適用物種 | 貓 |
| 下載日期 | 2026-12-09 |
| 本機檔案／狀態 | [HTML 快照](KS-0006.html) |
| 閱讀範圍 | 文字圖說全文已讀；未另下載解剖圖片 |
| 出處定位 | Lab 22 - Image 6 圖說 |
| 版本 | 2026-12-09 取得的頁面；非固定版本出版品 |
| 授權／使用條件 | 未知；公開可讀不等同開放授權或可訓練 |
| 研究設計／樣本 | 不適用（非原始研究全文）；KS-0004 僅轉述研究 |
| 主題 | 犬貓舌象、可見特徵與判讀限制 |
| 檔案大小（bytes） | 3142 |
| SHA-256 | 8774c8133ddde5b696d3bff66cd4a9fb085f3a2277ab9d53deae8076a38157ab |

**摘要**

- 說明貓舌背多類乳頭的正常解剖。
- 部分角化突起為貓的重要結構特徵。
- 建立腫塊與厚覆蓋物標籤時需要排除正常乳頭。

變更：2026-12-09 首次收錄。

### KS-0007 — Oral Tumors in Small Animals

| Metadata | 內容 |
| --- | --- |
| 作者／機構 | Brenda L. Mulherin；審閱 Joyce Carnevale／Merck Veterinary Manual |
| 發布／修訂日期 | 2024-11 |
| 類型 | 獸醫專業手冊 |
| 原始網址 | [來源頁](https://www.merckvetmanual.com/digestive-system/diseases-of-the-mouth-in-small-animals/oral-tumors-in-small-animals) |
| DOI／識別碼 | 不適用（網頁） |
| 語言 | 英文 |
| 適用物種 | 犬、貓 |
| 下載日期 | 2026-12-09 |
| 本機檔案／狀態 | [HTML 快照](KS-0007.html) |
| 閱讀範圍 | 已讀搜尋可見的病灶與確診摘要；全文待讀 |
| 出處定位 | Malignant melanoma；Diagnosis |
| 版本 | 2026-12-09 取得的頁面；非固定版本出版品 |
| 授權／使用條件 | 保留版權；未確認可用於模型訓練或再散布 |
| 研究設計／樣本 | 不適用（非原始研究全文）；KS-0004 僅轉述研究 |
| 主題 | 犬貓舌象、可見特徵與判讀限制 |
| 檔案大小（bytes） | 419251 |
| SHA-256 | 693d13242ed27c23c8ed964215d39084341cf099a1ad58dcf5db29f34a417ac8 |

**摘要**

- 口腔病灶可能呈色素性或無色素性隆起。
- 舌部亦可能是腫塊出現的位置。
- 僅記外觀，確定腫瘤性質需組織學等檢查。

變更：2026-12-09 首次收錄。

### KS-0008 — Tongue Diagnosis — Webinar Presented by Dr Kate Millhouse

| Metadata | 內容 |
| --- | --- |
| 作者／機構 | Kate Millhouse／College of Integrative Veterinary Therapies（CIVT） |
| 發布／修訂日期 | 未知 |
| 類型 | 課程介紹頁；非課程全文 |
| 原始網址 | [來源頁](https://civtedu.org/webinars/tongue-diagnosis) |
| DOI／識別碼 | 不適用（網頁） |
| 語言 | 英文 |
| 適用物種 | 犬、貓 |
| 下載日期 | 2026-12-09 |
| 本機檔案／狀態 | [HTML 快照](KS-0008.html) |
| 閱讀範圍 | 僅課程公開介紹頁已讀；未取得影片、講義或投影片 |
| 出處定位 | About the Webinar；Inclusions |
| 版本 | 2026-12-09 取得的頁面；非固定版本出版品 |
| 授權／使用條件 | 未知；公開可讀不等同開放授權或可訓練 |
| 研究設計／樣本 | 不適用（非原始研究全文）；KS-0004 僅轉述研究 |
| 主題 | 犬貓舌象、可見特徵與判讀限制 |
| 檔案大小（bytes） | 111027 |
| SHA-256 | 1ab0418ea4049b31f00dce9a7f10ce0476d03339ad08d63db7a25230e5b6fc9f |

**摘要**

- 公開介紹列出色彩、舌形、活動、覆蓋物及濕潤度。
- 可作為 TCVM 觀察面向的交叉核對。
- 課程內容需另取得存取權，本輪未購買，不能引用未讀講義。

變更：2026-12-09 首次收錄。
