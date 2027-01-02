# 犬貓眼睛與舌頭參考照片索引

> [研究管理入口](../../README.md)；照片用途與效能限制另見 [TESTING](../../../doc/guide/testing.md)。

更新／取得日期：2026-12-10（Asia/Taipei）。貓、狗各四類，每類 5 張，共 40 張。

## 正式選入與候選檔案的區別

- **正式選入照片**：位於 `cat/`、`dog/` 下的 `left_eye/`、`right_eye/`、`both_eyes/`、`tongue/`，每類 5 張，合計 40 張。要使用本批照片時，請從這八個子資料夾取用。
- **候選照片**：位於 `candidates/`，包含篩選時下載的候選原料，其中也可能保留正式選入照片的副本；不計入正式 40 張。
- **預覽拼圖**：根目錄的 JPG 是篩選或檢視用拼圖，不是額外選入的單張照片。`cat-selected.jpg`、`dog-selected.jpg` 是各物種正式選入照片的總覽，其餘為候選預覽。
- **輔助檔案**：`candidates.json`、`extra.json` 記錄候選 metadata，`selected-manifest.json` 記錄正式選入清單；Python 腳本已移至 ../tools/，用於蒐集與整理，不是照片資料。
- 本 index 的「分類總覽」及「逐張紀錄」**只列正式選入照片**，不列候選、重複副本或拼圖。

## 目錄與用途

```text
photos/
├─ index.md
├─ cat/
│  ├─ left_eye/   5 張
│  ├─ right_eye/  5 張
│  ├─ both_eyes/  5 張
│  └─ tongue/     5 張
└─ dog/
   ├─ left_eye/   5 張
   ├─ right_eye/  5 張
   ├─ both_eyes/  5 張
   └─ tongue/     5 張
```

- 照片來源為 Wikimedia Commons；逐張保存原頁、檔案網址、作者、授權、拍攝／來源日期、像素與雜湊。圖檔及輔助 metadata 僅留本機；本目錄只將 index.md 納入 Git。
- 下載的是網站 API 提供的縮放圖片／小尺寸原檔，實際像素見每筆紀錄。未自行裁切、鏡像、旋轉或調色；來源名稱包含 cropped、HDR、黑白等處理時保留註記。候選聯絡表僅供人工篩選。
- 左右一律指動物本身。除明確來源標示外，依內眼角與鼻部方向作人工推定；不以畫面左右直接命名。來源是否曾鏡像無法獨立驗證，所以這些側別不是醫學真值標籤。
- 單眼組以目標眼為主，可能包含另一眼局部。雙眼組為兩眼同框，不保證正面、同曝光或可直接量測比較。
- 舌頭組包含伸舌、舔鼻及打呵欠等情境，可見範圍不一；未入鏡的舌根或舌下不能視為無異常。
- 本批是照片上傳、構圖、可見性及外觀流程的參考集；不是隨機抽樣或經獸醫標註的診斷／效能驗證集。病史、症狀與健康狀態未知，不把外觀看似正常寫成健康正常。
- 40 個來源檔案各使用一次；不同照片仍可能是同一動物，未證實個體獨立，不應隨機拆分後宣稱無資料洩漏。
- 授權依各檔案頁 API 回傳記錄；使用或再散布時依授權保留署名及連結，涉及改作時依相應授權辦理。metadata 原始回應另存 selected-manifest.json。

## 分類總覽

| 物種 | 左眼 | 右眼 | 雙眼 | 舌頭 | 合計 |
| --- | --- | --- | --- | --- | --- |
| 貓 | 5 | 5 | 5 | 5 | 20 |
| 狗 | 5 | 5 | 5 | 5 | 20 |

## 逐張紀錄

### cat/left_eye/cat_left_eye_01.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/left_eye/cat_left_eye_01.jpg) |
| 物種／分類 | cat／left_eye |
| 來源標題 | File:20151030 Kattenoog.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:20151030_Kattenoog.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/8/8a/20151030_Kattenoog.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/8/8a/20151030_Kattenoog.jpg/960px-20151030_Kattenoog.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Wutsje |
| 授權 | CC BY-SA 4.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/4.0 |
| 來源／拍攝日期 | 2015-10-30 |
| 來源像素 | 4000 × 2248 |
| 本機像素 | 960 × 540 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 來源圖說明確標示動物左眼；未獨立驗證鏡像 |
| SHA-256 | d839ac60b471f663c0581dc08d628d97bfc8e4bad2c62be418bee3dfe161fdc3 |

**內容摘要**

- 來源圖說明確標示 left eye；眼部特寫，舌頭未入鏡。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/left_eye/cat_left_eye_02.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/left_eye/cat_left_eye_02.jpg) |
| 物種／分類 | cat／left_eye |
| 來源標題 | File:3mo lilac Scottish Fold Fanel (eye cropped).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:3mo_lilac_Scottish_Fold_Fanel_(eye_cropped).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/1/17/3mo_lilac_Scottish_Fold_Fanel_%28eye_cropped%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://upload.wikimedia.org/wikipedia/commons/1/17/3mo_lilac_Scottish_Fold_Fanel_%28eye_cropped%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail_unscaled) |
| 作者／署名 | Psihopat |
| 授權 | CC BY 3.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/3.0 |
| 來源／拍攝日期 | 2010-10-02 |
| 來源像素 | 504 × 506 |
| 本機像素 | 504 × 506 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 52140d895fc59c95abbc56f7dc786c8f9bdd6693d9e9228c0a9ed45f21b74d72 |

**內容摘要**

- 眼部緊密裁切；來源為幼貓照片，不能以此代表成貓基準。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/left_eye/cat_left_eye_03.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/left_eye/cat_left_eye_03.jpg) |
| 物種／分類 | cat／left_eye |
| 來源標題 | File:ABY Chanel Fiery Lust (brown eye crop).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:ABY_Chanel_Fiery_Lust_(brown_eye_crop).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/f/f7/ABY_Chanel_Fiery_Lust_%28brown_eye_crop%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://upload.wikimedia.org/wikipedia/commons/f/f7/ABY_Chanel_Fiery_Lust_%28brown_eye_crop%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail_unscaled) |
| 作者／署名 | Nickolas Titkov from Moscow, Russian Federation |
| 授權 | CC BY-SA 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/2.0 |
| 來源／拍攝日期 | 2014-10-25 11:08 |
| 來源像素 | 487 × 485 |
| 本機像素 | 487 × 485 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 7aa8a9151cbcf8d02b6e15ff739b55c172d529ca5a206468c333a19561a2cb45 |

**內容摘要**

- 眼部特寫，瞳孔與虹膜可見；缺少完整頭部輪廓。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/left_eye/cat_left_eye_04.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/left_eye/cat_left_eye_04.jpg) |
| 物種／分類 | cat／left_eye |
| 來源標題 | File:Arnesto hdr eye - panoramio.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Arnesto_hdr_eye_-_panoramio.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/d/d1/Arnesto_hdr_eye_-_panoramio.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/d/d1/Arnesto_hdr_eye_-_panoramio.jpg/960px-Arnesto_hdr_eye_-_panoramio.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Kell Kell |
| 授權 | CC BY-SA 3.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/3.0 |
| 來源／拍攝日期 | 4 June 2013 (original upload date) |
| 來源像素 | 2851 × 1939 |
| 本機像素 | 960 × 653 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 555de064b5643f7a6eed071d6afc4996531c2bcc921e5638932fedc7f8771ba8 |

**內容摘要**

- 來源名稱標示 HDR；色彩不可當未處理的臨床色彩基準，邊緣有另一眼局部。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/left_eye/cat_left_eye_05.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/left_eye/cat_left_eye_05.jpg) |
| 物種／分類 | cat／left_eye |
| 來源標題 | File:Bóris cat eye.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:B%C3%B3ris_cat_eye.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/b/b3/B%C3%B3ris_cat_eye.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b3/B%C3%B3ris_cat_eye.jpg/960px-B%C3%B3ris_cat_eye.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Kátia Goretti Dias Vazzoller from Brazil |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | 2009-12-30 13:45 |
| 來源像素 | 1207 × 1210 |
| 本機像素 | 960 × 962 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 4fc45e52476e25ace83408e1e1a440dec52b02afba39c3a53147b42539d35dc3 |

**內容摘要**

- 虹膜及眼瞼特寫；高光遮住部分眼表。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/right_eye/cat_right_eye_01.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/right_eye/cat_right_eye_01.jpg) |
| 物種／分類 | cat／right_eye |
| 來源標題 | File:Amber cat eye close-up.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Amber_cat_eye_close-up.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/b/b1/Amber_cat_eye_close-up.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://upload.wikimedia.org/wikipedia/commons/b/b1/Amber_cat_eye_close-up.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail_unscaled) |
| 作者／署名 | photophilde |
| 授權 | CC BY-SA 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/2.0 |
| 來源／拍攝日期 | 2008-02-15 14:48 |
| 來源像素 | 778 × 771 |
| 本機像素 | 778 × 771 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 7e1f91ad1f0b083654892e25c3b1584408a98c3711ac8f4b889b41826fda9eac |

**內容摘要**

- 黃橙色虹膜特寫，內眼角朝畫面右；缺少完整鼻部。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/right_eye/cat_right_eye_02.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/right_eye/cat_right_eye_02.jpg) |
| 物種／分類 | cat／right_eye |
| 來源標題 | File:Cat eye (2267157496).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cat_eye_(2267157496).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/0/09/Cat_eye_%282267157496%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/0/09/Cat_eye_%282267157496%29.jpg/960px-Cat_eye_%282267157496%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | photophilde |
| 授權 | CC BY-SA 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/2.0 |
| 來源／拍攝日期 | 2008-02-15 14:48 |
| 來源像素 | 1502 × 1600 |
| 本機像素 | 960 × 1023 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 34ae3b0541086741e5bdb49d452c23c8ed17b6e66a65994a29a45e2c1b4e7c6d |

**內容摘要**

- 側臉及鼻部可見；單眼外觀清楚。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/right_eye/cat_right_eye_03.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/right_eye/cat_right_eye_03.jpg) |
| 物種／分類 | cat／right_eye |
| 來源標題 | File:Cat eyes 2007-1 (cropped).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cat_eyes_2007-1_(cropped).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/e/eb/Cat_eyes_2007-1_%28cropped%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/e/eb/Cat_eyes_2007-1_%28cropped%29.jpg/960px-Cat_eyes_2007-1_%28cropped%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Alvesgaspar |
| 授權 | CC BY-SA 3.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/3.0 |
| 來源／拍攝日期 | 2007-11 |
| 來源像素 | 1000 × 1000 |
| 本機像素 | 960 × 960 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 41e0cfe0e7c97dd38fb7b664ed622a928ed0aaa47552b968ffefe959c482d23b |

**內容摘要**

- 來源已裁切，頭部傾斜；保留原網站提供的方向，未旋轉或鏡像。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/right_eye/cat_right_eye_04.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/right_eye/cat_right_eye_04.jpg) |
| 物種／分類 | cat／right_eye |
| 來源標題 | File:Cat's Eye (Explored) - Flickr - siraf72.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cat%27s_Eye_(Explored)_-_Flickr_-_siraf72.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/6/66/Cat%27s_Eye_%28Explored%29_-_Flickr_-_siraf72.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/6/66/Cat%27s_Eye_%28Explored%29_-_Flickr_-_siraf72.jpg/960px-Cat%27s_Eye_%28Explored%29_-_Flickr_-_siraf72.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Faris Algosaibi from Manama, Bahrain |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | Taken on 8 July 2014, 16:54 |
| 來源像素 | 2000 × 1335 |
| 本機像素 | 960 × 641 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | b4bdeb897160acdafb70340be93597103e28ead9d3931d7970138dd8807f0ce9 |

**內容摘要**

- 暗光下眼部特寫；部分陰影，不適合精確顏色比對。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/right_eye/cat_right_eye_05.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/right_eye/cat_right_eye_05.jpg) |
| 物種／分類 | cat／right_eye |
| 來源標題 | File:Cats eye (1478395388).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cats_eye_(1478395388).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/2/22/Cats_eye_%281478395388%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/2/22/Cats_eye_%281478395388%29.jpg/960px-Cats_eye_%281478395388%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | allen watkin from London, UK |
| 授權 | CC BY-SA 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/2.0 |
| 來源／拍攝日期 | 2007-10-03 17:36 |
| 來源像素 | 1500 × 900 |
| 本機像素 | 960 × 576 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 6d17030d50d4437ec345f590d0049a0499e194bbb492b9ccfe1271732ab74955 |

**內容摘要**

- 眼部與鼻側毛髮特寫；角膜有反光。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/both_eyes/cat_both_eyes_01.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/both_eyes/cat_both_eyes_01.jpg) |
| 物種／分類 | cat／both_eyes |
| 來源標題 | File:Cat face.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cat_face.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/a/a3/Cat_face.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a3/Cat_face.jpg/960px-Cat_face.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Khutuck |
| 授權 | Public domain |
| 授權條款網址 | 不適用；公有領域釋出聲明見來源檔案頁 |
| 來源／拍攝日期 | 未知 |
| 來源像素 | 2816 × 2112 |
| 本機像素 | 960 × 720 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 雙眼同框，動物本身的左右眼均入鏡 |
| SHA-256 | 8f6025ab869f6bce20098d5d494dd93624b5259d046583a270cacb519c699cf2 |

**內容摘要**

- 雙眼與鼻部同框，頭部斜向；非完全正面。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/both_eyes/cat_both_eyes_02.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/both_eyes/cat_both_eyes_02.jpg) |
| 物種／分類 | cat／both_eyes |
| 來源標題 | File:Cat face 01.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cat_face_01.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/9/9f/Cat_face_01.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/9/9f/Cat_face_01.jpg/960px-Cat_face_01.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | 0x010C |
| 授權 | CC BY-SA 4.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/4.0 |
| 來源／拍攝日期 | 2015-05-24 13:23:33 |
| 來源像素 | 6000 × 4000 |
| 本機像素 | 960 × 640 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 雙眼同框，動物本身的左右眼均入鏡 |
| SHA-256 | db896626a08dd790627506d5b5eede07f352c4142766b04359a44095b3a204a9 |

**內容摘要**

- 近正面雙眼與鼻部同框；適合雙眼輸入構圖測試。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/both_eyes/cat_both_eyes_03.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/both_eyes/cat_both_eyes_03.jpg) |
| 物種／分類 | cat／both_eyes |
| 來源標題 | File:Cat face closeup.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cat_face_closeup.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/1/17/Cat_face_closeup.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/1/17/Cat_face_closeup.jpg/960px-Cat_face_closeup.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Wolfgang Hägele |
| 授權 | CC BY-SA 3.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/3.0 |
| 來源／拍攝日期 | 2001-10-24 |
| 來源像素 | 1600 × 1200 |
| 本機像素 | 960 × 720 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 雙眼同框，動物本身的左右眼均入鏡 |
| SHA-256 | c551724e4fddb9cd5bf767903fe756df46ba6b68efae41fc003a0536cb41808a |

**內容摘要**

- 頭部傾斜，雙眼同框；反光及角度可能影響比較。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/both_eyes/cat_both_eyes_04.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/both_eyes/cat_both_eyes_04.jpg) |
| 物種／分類 | cat／both_eyes |
| 來源標題 | File:Cats Face.JPG |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cats_Face.JPG) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/f/f7/Cats_Face.JPG?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/f/f7/Cats_Face.JPG/960px-Cats_Face.JPG?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | CopyrightFreePhotos CopyrightFreePhotos.HQ101.com |
| 授權 | Public domain |
| 授權條款網址 | 不適用；公有領域釋出聲明見來源檔案頁 |
| 來源／拍攝日期 | 未知 |
| 來源像素 | 3648 × 2736 |
| 本機像素 | 960 × 720 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 雙眼同框，動物本身的左右眼均入鏡 |
| SHA-256 | d2440f314313b28951e8f445604409bff90697fd9ad3a81cb3112ca4cfe9cde5 |

**內容摘要**

- 雙眼特寫但頭部傾斜；不可用畫面水平直接比較左右。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/both_eyes/cat_both_eyes_05.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/both_eyes/cat_both_eyes_05.jpg) |
| 物種／分類 | cat／both_eyes |
| 來源標題 | File:Face of a female domestic cat.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Face_of_a_female_domestic_cat.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/8/8e/Face_of_a_female_domestic_cat.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/8/8e/Face_of_a_female_domestic_cat.jpg/960px-Face_of_a_female_domestic_cat.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Νικόλαος Κυριακάκης |
| 授權 | CC BY-SA 4.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/4.0 |
| 來源／拍攝日期 | 2022-03-30 15:20:05 |
| 來源像素 | 1454 × 1939 |
| 本機像素 | 960 × 1280 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 雙眼同框，動物本身的左右眼均入鏡 |
| SHA-256 | a7dbcfad31af29e0a0dd917148235e5c6a6d08a5131620cc2bd8dec3837123ff |

**內容摘要**

- 貓正面臉部、雙眼同框；保留鼻部定位。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/tongue/cat_tongue_01.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/tongue/cat_tongue_01.jpg) |
| 物種／分類 | cat／tongue |
| 來源標題 | File:Cat tongue teeth yawn (2006; cropped 2026).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cat_tongue_teeth_yawn_(2006;_cropped_2026).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/c/cf/Cat_tongue_teeth_yawn_%282006%3B_cropped_2026%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/c/cf/Cat_tongue_teeth_yawn_%282006%3B_cropped_2026%29.jpg/960px-Cat_tongue_teeth_yawn_%282006%3B_cropped_2026%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Arria Belli |
| 授權 | CC BY-SA 3.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/3.0 |
| 來源／拍攝日期 | 03/02/2007 |
| 來源像素 | 2736 × 2736 |
| 本機像素 | 960 × 960 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 不適用（舌頭） |
| SHA-256 | a93eef070151a3b8f7dba73f8367c1ed3b06e2bfcae0ef5da4c1916427c67cf2 |

**內容摘要**

- 打呵欠露舌；來源已裁切，口腔及牙齒入鏡，非靜止伸舌。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/tongue/cat_tongue_02.png

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/tongue/cat_tongue_02.png) |
| 物種／分類 | cat／tongue |
| 來源標題 | File:Cat unbotheredly drinking water.png |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cat_unbotheredly_drinking_water.png) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/a/ae/Cat_unbotheredly_drinking_water.png?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://upload.wikimedia.org/wikipedia/commons/a/ae/Cat_unbotheredly_drinking_water.png?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail_unscaled) |
| 作者／署名 | Tranhoangnam4320 |
| 授權 | CC BY-SA 4.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/4.0 |
| 來源／拍攝日期 | 29 September 2023 (according to Exif data) |
| 來源像素 | 931 × 930 |
| 本機像素 | 931 × 930 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 不適用（舌頭） |
| SHA-256 | 7be61946a9d28ab217f233645c4c74a1d2c33f87d08dd8294f10c0b3b3a96d2c |

**內容摘要**

- 舌頭從嘴部向前伸出；舌根未入鏡，背景有家具。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/tongue/cat_tongue_03.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/tongue/cat_tongue_03.jpg) |
| 物種／分類 | cat／tongue |
| 來源標題 | File:Cat tongue macro.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cat_tongue_macro.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/d/da/Cat_tongue_macro.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://upload.wikimedia.org/wikipedia/commons/d/da/Cat_tongue_macro.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail_unscaled) |
| 作者／署名 | Jennifer Leigh |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | 2007-02-11 02:38:11 |
| 來源像素 | 800 × 528 |
| 本機像素 | 800 × 528 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 不適用（舌頭） |
| SHA-256 | 426ad6e80accf21844cbc841d07a4a26b04509dbc7e186018f9dbf9f551e3f18 |

**內容摘要**

- 舌乳頭近拍，可看表面紋理；只見局部舌面，不能評整體形狀。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/tongue/cat_tongue_04.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/tongue/cat_tongue_04.jpg) |
| 物種／分類 | cat／tongue |
| 來源標題 | File:Język kota.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:J%C4%99zyk_kota.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/4/48/J%C4%99zyk_kota.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/4/48/J%C4%99zyk_kota.jpg/960px-J%C4%99zyk_kota.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Wiktoriiia |
| 授權 | CC BY 4.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/4.0 |
| 來源／拍攝日期 | 2021-12-19 |
| 來源像素 | 3456 × 4608 |
| 本機像素 | 960 × 1280 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 不適用（舌頭） |
| SHA-256 | 38c30f30e5f3a02d2009fead70d607188f31c84b4777fbc044131b60ac5df7fd |

**內容摘要**

- 張嘴露舌，舌乳頭可見；不能由此推論靜止舌體大小。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### cat/tongue/cat_tongue_05.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](cat/tongue/cat_tongue_05.jpg) |
| 物種／分類 | cat／tongue |
| 來源標題 | File:Zunge einer Hauskatze.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Zunge_einer_Hauskatze.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/5/53/Zunge_einer_Hauskatze.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/5/53/Zunge_einer_Hauskatze.jpg/960px-Zunge_einer_Hauskatze.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Jepessen at German Wikipedia |
| 授權 | CC BY-SA 3.0 |
| 授權條款網址 | http://creativecommons.org/licenses/by-sa/3.0/ |
| 來源／拍攝日期 | 2009-03-08 |
| 來源像素 | 2304 × 3072 |
| 本機像素 | 960 × 1280 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 不適用（舌頭） |
| SHA-256 | 7610bc1a6a98395742667076c35d2faf7f1e766ab807c139dc8d5b42259405ac |

**內容摘要**

- 打呵欠舌面近照；舌體伸展，形狀受姿勢影響。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/left_eye/dog_left_eye_01.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/left_eye/dog_left_eye_01.jpg) |
| 物種／分類 | dog／left_eye |
| 來源標題 | File:20-52 Weeks of Teddy - Keeping an Eye on You - Flickr - Au Kirk.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:20-52_Weeks_of_Teddy_-_Keeping_an_Eye_on_You_-_Flickr_-_Au_Kirk.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/4/46/20-52_Weeks_of_Teddy_-_Keeping_an_Eye_on_You_-_Flickr_-_Au_Kirk.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/4/46/20-52_Weeks_of_Teddy_-_Keeping_an_Eye_on_You_-_Flickr_-_Au_Kirk.jpg/960px-20-52_Weeks_of_Teddy_-_Keeping_an_Eye_on_You_-_Flickr_-_Au_Kirk.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Austin Kirk |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | Taken on 18 May 2014, 09:29 |
| 來源像素 | 3885 × 2914 |
| 本機像素 | 960 × 720 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 6019b876b61089f6956b7d439e3984f6dbdf2e6e64f911babf561b4bef76a9b9 |

**內容摘要**

- 單眼與部分鼻側輪廓同框，眼部清楚。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/left_eye/dog_left_eye_02.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/left_eye/dog_left_eye_02.jpg) |
| 物種／分類 | dog／left_eye |
| 來源標題 | File:Beautiful brown eyes of a galgo, greyhound (49768779168).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Beautiful_brown_eyes_of_a_galgo,_greyhound_(49768779168).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/a/a3/Beautiful_brown_eyes_of_a_galgo%2C_greyhound_%2849768779168%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a3/Beautiful_brown_eyes_of_a_galgo%2C_greyhound_%2849768779168%29.jpg/960px-Beautiful_brown_eyes_of_a_galgo%2C_greyhound_%2849768779168%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Jernej Furman from Slovenia |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | 2020-04-12 09:44 |
| 來源像素 | 5198 × 3494 |
| 本機像素 | 960 × 645 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 4771d1ffdc87b6ecc0044b08b33e69876b4b1fc503fa77b3a0721f962e008348 |

**內容摘要**

- 白色犬眼部特寫，眼瞼與虹膜可見；角膜反光。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/left_eye/dog_left_eye_03.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/left_eye/dog_left_eye_03.jpg) |
| 物種／分類 | dog／left_eye |
| 來源標題 | File:Cane corso- RZ w.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Cane_corso-_RZ_w.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/e/e9/Cane_corso-_RZ_w.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/e/e9/Cane_corso-_RZ_w.jpg/960px-Cane_corso-_RZ_w.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Original: Modification: Cornischong at Luxembourgish Wikipedia |
| 授權 | CC BY-SA 3.0 |
| 授權條款網址 | http://creativecommons.org/licenses/by-sa/3.0/ |
| 來源／拍攝日期 | 28 March 2007 (original upload date) |
| 來源像素 | 2400 × 2250 |
| 本機像素 | 960 × 900 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 78cd3418bf7112c0def9babe0d615f02f668fd2f5c9fa7076a23fafa3f64cf80 |

**內容摘要**

- 側面犬頭，鼻子朝畫面左；眼睛在完整頭部中比例較小。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/left_eye/dog_left_eye_04.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/left_eye/dog_left_eye_04.jpg) |
| 物種／分類 | dog／left_eye |
| 來源標題 | File:Dogged Stare - Explored - Flickr - Clint Budd.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Dogged_Stare_-_Explored_-_Flickr_-_Clint_Budd.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/5/5f/Dogged_Stare_-_Explored_-_Flickr_-_Clint_Budd.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/5/5f/Dogged_Stare_-_Explored_-_Flickr_-_Clint_Budd.jpg/960px-Dogged_Stare_-_Explored_-_Flickr_-_Clint_Budd.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Clint Budd from About 15 miles North of Swansea, Wales |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | Taken on 21 September 2015, 16:12 |
| 來源像素 | 6000 × 4000 |
| 本機像素 | 960 × 640 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 115db0a0bb788dde791e81998b8a0d62c182e26a6b56f5330520c0f03814513d |

**內容摘要**

- 側面犬眼與鼻側輪廓；色彩較柔和，眼睛部分被眼瞼遮住。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/left_eye/dog_left_eye_05.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/left_eye/dog_left_eye_05.jpg) |
| 物種／分類 | dog／left_eye |
| 來源標題 | File:Kyrah my lovely Pit Bull.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Kyrah_my_lovely_Pit_Bull.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/2/24/Kyrah_my_lovely_Pit_Bull.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/2/24/Kyrah_my_lovely_Pit_Bull.jpg/960px-Kyrah_my_lovely_Pit_Bull.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Ryakin4 |
| 授權 | CC BY-SA 4.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/4.0 |
| 來源／拍攝日期 | 2012-10-05 |
| 來源像素 | 5184 × 3456 |
| 本機像素 | 960 × 640 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | aec3643c68fbfbcec5fd24bbc7baa4693f2b7044b53bc44912983b624b3cd5ff |

**內容摘要**

- 側臉近照，鼻子朝畫面左；來源名稱不是醫學診斷證據。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/right_eye/dog_right_eye_01.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/right_eye/dog_right_eye_01.jpg) |
| 物種／分類 | dog／right_eye |
| 來源標題 | File:-i---i- (678986046).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:-i---i-_(678986046).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/5/58/-i---i-_%28678986046%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/5/58/-i---i-_%28678986046%29.jpg/960px--i---i-_%28678986046%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Stella Dauer from São Bernardo do Campo, Brasil |
| 授權 | CC BY-SA 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/2.0 |
| 來源／拍攝日期 | 2007-06-29 23:18 |
| 來源像素 | 1536 × 2048 |
| 本機像素 | 960 × 1280 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | fdf6a6664e05b60e03cc7c6c27cd4bd29e2c1715ecf5ff07e1999ff086d6de71 |

**內容摘要**

- 犬眼特寫，內眼角在畫面右側；頭部未完整入鏡。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/right_eye/dog_right_eye_02.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/right_eye/dog_right_eye_02.jpg) |
| 物種／分類 | dog／right_eye |
| 來源標題 | File:A glance of a Husky.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:A_glance_of_a_Husky.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/b/b6/A_glance_of_a_Husky.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b6/A_glance_of_a_Husky.jpg/960px-A_glance_of_a_Husky.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Richard Bartz, Munich Germany aka User:Makro Freak |
| 授權 | CC BY-SA 2.5 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/2.5 |
| 來源／拍攝日期 | 2007-05-11 |
| 來源像素 | 1000 × 600 |
| 本機像素 | 960 × 576 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 068491dc9b983183401b7ed8b8f72d0a3041beaa91db57ecd77ccaa9c78e14e0 |

**內容摘要**

- 犬側臉，鼻部朝畫面右；黑白毛髮，不把虹膜顏色當病理。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/right_eye/dog_right_eye_03.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/right_eye/dog_right_eye_03.jpg) |
| 物種／分類 | dog／right_eye |
| 來源標題 | File:Keira's eye.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Keira%27s_eye.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/9/94/Keira%27s_eye.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/9/94/Keira%27s_eye.jpg/960px-Keira%27s_eye.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Glaurent |
| 授權 | CC BY-SA 4.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/4.0 |
| 來源／拍攝日期 | 2015-06-15 18:09:24 |
| 來源像素 | 3640 × 2526 |
| 本機像素 | 960 × 666 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 7dc7524aabeb84eb3a16d1c89af9e4edc22ee575b868e3504c0d003b957f4dcf |

**內容摘要**

- 犬眼近照，鼻側朝畫面右；眼瞼部分遮住眼表。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/right_eye/dog_right_eye_04.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/right_eye/dog_right_eye_04.jpg) |
| 物種／分類 | dog／right_eye |
| 來源標題 | File:Waiting For Handouts - Flickr - Clearly Ambiguous.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Waiting_For_Handouts_-_Flickr_-_Clearly_Ambiguous.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/1/12/Waiting_For_Handouts_-_Flickr_-_Clearly_Ambiguous.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/1/12/Waiting_For_Handouts_-_Flickr_-_Clearly_Ambiguous.jpg/960px-Waiting_For_Handouts_-_Flickr_-_Clearly_Ambiguous.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Scott Robinson from Rockville, MD, USA |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | Taken on 6 August 2005, 11:45 |
| 來源像素 | 1606 × 1218 |
| 本機像素 | 960 × 728 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 5786b76b080b68538bd580aa5ae585fad46c2bab0f715167e0e3403795bd9120 |

**內容摘要**

- 黑白攝影；適合形態與輸入測試，不適合色彩相關 tag。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/right_eye/dog_right_eye_05.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/right_eye/dog_right_eye_05.jpg) |
| 物種／分類 | dog／right_eye |
| 來源標題 | File:White Dog's eye 2.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:White_Dog%27s_eye_2.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/4/43/White_Dog%27s_eye_2.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/4/43/White_Dog%27s_eye_2.jpg/960px-White_Dog%27s_eye_2.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Ralwine |
| 授權 | CC0 |
| 授權條款網址 | http://creativecommons.org/publicdomain/zero/1.0/deed.en |
| 來源／拍攝日期 | 2018-03-08 13:12:52 |
| 來源像素 | 1573 × 1920 |
| 本機像素 | 960 × 1172 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 依鼻側／內眼角位置人工推定動物本身的側別；未獨立驗證來源鏡像 |
| SHA-256 | 6dbefbd90f3135ddcd230759d1e63ffc63f0110cdb9111afecb441c62ca7d8d6 |

**內容摘要**

- 白犬單眼近拍，內眼角在畫面右側；有角膜反光。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/both_eyes/dog_both_eyes_01.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/both_eyes/dog_both_eyes_01.jpg) |
| 物種／分類 | dog／both_eyes |
| 來源標題 | File:Black dog puppy eyes.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Black_dog_puppy_eyes.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/4/4d/Black_dog_puppy_eyes.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/4/4d/Black_dog_puppy_eyes.jpg/960px-Black_dog_puppy_eyes.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Anastasia Basano |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | 2013-02-23 17:45:55 |
| 來源像素 | 3888 × 2592 |
| 本機像素 | 960 × 640 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 雙眼同框，動物本身的左右眼均入鏡 |
| SHA-256 | c1873cd6ba687881d1fca1a297d4438782f17b531d99497dcfdd795063a0ef3f |

**內容摘要**

- 雙眼與鼻部同框；頭部向下，眼球視線偏上。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/both_eyes/dog_both_eyes_02.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/both_eyes/dog_both_eyes_02.jpg) |
| 物種／分類 | dog／both_eyes |
| 來源標題 | File:Hadley Draw, North of Cookes Peak DSC 0301 (26830921929).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Hadley_Draw,_North_of_Cookes_Peak_DSC_0301_(26830921929).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/a/a8/Hadley_Draw%2C_North_of_Cookes_Peak_DSC_0301_%2826830921929%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/a/a8/Hadley_Draw%2C_North_of_Cookes_Peak_DSC_0301_%2826830921929%29.jpg/960px-Hadley_Draw%2C_North_of_Cookes_Peak_DSC_0301_%2826830921929%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | JOE BLOWE from Bountiful, Utah, Iran |
| 授權 | CC BY-SA 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/2.0 |
| 來源／拍攝日期 | 2017-11-16 11:02 |
| 來源像素 | 6000 × 4000 |
| 本機像素 | 960 × 640 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 雙眼同框，動物本身的左右眼均入鏡 |
| SHA-256 | 3f3731c687f28072a9ef70db0a2f1360db2b0eb031a49f18c05d399d2190a4e1 |

**內容摘要**

- 雙眼與鼻部近照；一側較暗，不能把曝光差當病變。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/both_eyes/dog_both_eyes_03.png

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/both_eyes/dog_both_eyes_03.png) |
| 物種／分類 | dog／both_eyes |
| 來源標題 | File:Left iris coloboma in border collie.png |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Left_iris_coloboma_in_border_collie.png) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/b/b3/Left_iris_coloboma_in_border_collie.png?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b3/Left_iris_coloboma_in_border_collie.png/960px-Left_iris_coloboma_in_border_collie.png?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Timdwilliamson |
| 授權 | CC BY-SA 4.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/4.0 |
| 來源／拍攝日期 | 2019-07-05 |
| 來源像素 | 1493 × 568 |
| 本機像素 | 960 × 365 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 雙眼同框，動物本身的左右眼均入鏡 |
| SHA-256 | c5f2537b6c83f7ee0fd0dc79184ab6434ace187639e540cce45065f29ca2f247 |

**內容摘要**

- 雙眼同框；來源圖說稱左眼虹膜缺損（coloboma），僅保留來源描述，未由獸醫重新確認。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/both_eyes/dog_both_eyes_04.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/both_eyes/dog_both_eyes_04.jpg) |
| 物種／分類 | dog／both_eyes |
| 來源標題 | File:Shiba inu eyes.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Shiba_inu_eyes.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/0/00/Shiba_inu_eyes.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/0/00/Shiba_inu_eyes.jpg/960px-Shiba_inu_eyes.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Jenn & Mike from We are living on the wet west coast., Canada |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | 2007-01-27 12:16 |
| 來源像素 | 1500 × 1125 |
| 本機像素 | 960 × 720 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 雙眼同框，動物本身的左右眼均入鏡 |
| SHA-256 | 6eb2250a9b09968f1076f9f7783ed740c66dfff56bcceaac8322c89186b47d7d |

**內容摘要**

- 雙眼同框、頭部向下；眼睛比例與角度不同。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/both_eyes/dog_both_eyes_05.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/both_eyes/dog_both_eyes_05.jpg) |
| 物種／分類 | dog／both_eyes |
| 來源標題 | File:Toby - German Shepherd - Andy Mabbett - 01.JPG |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Toby_-_German_Shepherd_-_Andy_Mabbett_-_01.JPG) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/d/d8/Toby_-_German_Shepherd_-_Andy_Mabbett_-_01.JPG?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/d/d8/Toby_-_German_Shepherd_-_Andy_Mabbett_-_01.JPG/960px-Toby_-_German_Shepherd_-_Andy_Mabbett_-_01.JPG?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Andy Mabbett |
| 授權 | CC BY-SA 3.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/3.0 |
| 來源／拍攝日期 | 2005-07-26 |
| 來源像素 | 2048 × 1536 |
| 本機像素 | 960 × 720 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 雙眼同框，動物本身的左右眼均入鏡 |
| SHA-256 | ab607f7d027b4b13554484b97f180d04a8fc3149cc1fe3a36503e45f0960add1 |

**內容摘要**

- 雙眼與鼻部同框；正面構圖，些微反光。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/tongue/dog_tongue_01.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/tongue/dog_tongue_01.jpg) |
| 物種／分類 | dog／tongue |
| 來源標題 | File:Dog Mouth Close-up.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Dog_Mouth_Close-up.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/3/37/Dog_Mouth_Close-up.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/3/37/Dog_Mouth_Close-up.jpg/960px-Dog_Mouth_Close-up.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Achat1999 |
| 授權 | CC BY-SA 4.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/4.0 |
| 來源／拍攝日期 | 2016-04-09 18:20:43 |
| 來源像素 | 3024 × 2472 |
| 本機像素 | 960 × 785 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 不適用（舌頭） |
| SHA-256 | 7a9574e7a30e8322f2baaa5a28813e1b8e830fdea28b59a13b8752b281f1b8a1 |

**內容摘要**

- 犬口腔側面近照；只見部分舌頭與牙齒，適合有限可見範圍測試。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/tongue/dog_tongue_02.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/tongue/dog_tongue_02.jpg) |
| 物種／分類 | dog／tongue |
| 來源標題 | File:Dog tongue - closeup (2208313008).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Dog_tongue_-_closeup_(2208313008).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/f/f7/Dog_tongue_-_closeup_%282208313008%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/f/f7/Dog_tongue_-_closeup_%282208313008%29.jpg/960px-Dog_tongue_-_closeup_%282208313008%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | raphaelstrada |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | 2008-01-19 09:57 |
| 來源像素 | 3504 × 2336 |
| 本機像素 | 960 × 640 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 不適用（舌頭） |
| SHA-256 | 47ac31f63a06a9c66b7857f8faff7d5946b407db448792b281ed226b189a97f2 |

**內容摘要**

- 伸舌近拍，舌面局部可見；光線偏暖，不適合校色。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/tongue/dog_tongue_03.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/tongue/dog_tongue_03.jpg) |
| 物種／分類 | dog／tongue |
| 來源標題 | File:Golden Retriever with tongue out.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Golden_Retriever_with_tongue_out.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/5/5e/Golden_Retriever_with_tongue_out.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/5/5e/Golden_Retriever_with_tongue_out.jpg/960px-Golden_Retriever_with_tongue_out.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | David Locke |
| 授權 | CC BY 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by/2.0 |
| 來源／拍攝日期 | 2009-06-06 11:19:22 |
| 來源像素 | 3008 × 2000 |
| 本機像素 | 960 × 638 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 不適用（舌頭） |
| SHA-256 | 53ca782de2ff3719128a7dfa52cf344c195505e40379ef9b3302366b0c6ae0ff |

**內容摘要**

- 正面犬臉及伸舌；舌體大部分可見，舌根仍被遮擋。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/tongue/dog_tongue_04.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/tongue/dog_tongue_04.jpg) |
| 物種／分類 | dog／tongue |
| 來源標題 | File:Kinky (5825092943).jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Kinky_(5825092943).jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/1/16/Kinky_%285825092943%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://thumb.wikimedia.org/wikipedia/commons/thumb/1/16/Kinky_%285825092943%29.jpg/960px-Kinky_%285825092943%29.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail) |
| 作者／署名 | Carlos Adampol Galindo from DF, México |
| 授權 | CC BY-SA 2.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/2.0 |
| 來源／拍攝日期 | 2011-05-29 13:51 |
| 來源像素 | 1250 × 833 |
| 本機像素 | 960 × 640 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 不適用（舌頭） |
| SHA-256 | 7a9c3848862f09a1360fbf6db7b44a7ac06d9bf2ffac2f5ca61ad59b25ae7c9e |

**內容摘要**

- 犬舔鼻、捲舌；形狀是動作瞬間，不當作靜態腫大。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。

### dog/tongue/dog_tongue_05.jpg

| Metadata | 內容 |
| --- | --- |
| 本機照片 | [開啟照片](dog/tongue/dog_tongue_05.jpg) |
| 物種／分類 | dog／tongue |
| 來源標題 | File:Rony tongue.jpg |
| 來源頁 | [Wikimedia Commons 檔案頁](https://commons.wikimedia.org/wiki/File:Rony_tongue.jpg) |
| 原始檔案網址 | [來源原檔](https://upload.wikimedia.org/wikipedia/commons/d/d2/Rony_tongue.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=original) |
| 下載版本網址 | [實際取得版本](https://upload.wikimedia.org/wikipedia/commons/d/d2/Rony_tongue.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail_unscaled) |
| 作者／署名 | ebi. ( talk ) |
| 授權 | CC BY-SA 3.0 |
| 授權條款網址 | https://creativecommons.org/licenses/by-sa/3.0 |
| 來源／拍攝日期 | 3 November 2008 (original upload date) ( Original text: 11/02/2008 ) |
| 來源像素 | 800 × 533 |
| 本機像素 | 800 × 533 |
| 下載日期 | 2026-12-10 |
| 左右判定 | 不適用（舌頭） |
| SHA-256 | cf1bf8c70aa4f6f3faef4d87f63ac0a39e44815b74e738af89ec1196a540bf93 |

**內容摘要**

- 深色色素樣舌面、舔鼻姿勢；來源稱 Chow Chow，不能把深色直接當發紺。
- 用途：對應物種與部位的照片輸入、可見範圍與品質測試。
- 病史與獸醫診斷未取得；不提供疾病、證型或健康正常的真值標籤。
