# AI-pet

幫飼主把貓狗的眼睛、舌頭照片和日常問卷，整理成一份看得懂的中獸醫療養建議。

**目錄**：[專案目的](#專案目的)｜[目前進度](#目前進度)｜[怎麼部署](#怎麼部署)｜[文件目錄](#文件目錄)

## 專案目的

飼主常常看得出寵物「怪怪的」，但說不清楚，也不知道平常可以怎麼調整飲食。這個專案把照片和日常觀察整理起來，依中獸醫的角度給療養和飲食建議。

- **輸入**：左眼、右眼、舌頭照片，加上一份問卷。
- **輸出**：可能的中獸醫證型、飲食建議，以及適合的法國皇家商品，每一項都附依據。
- **安全**：看得出緊急狀況時不給建議，直接請飼主帶去看獸醫。

> 本作品只供參考，不取代獸醫診斷。知識庫的內容還在等獸醫審核。

<img src="doc/images/report-example.png" alt="一份報告的範例：健康狀態、飲食建議、推薦商品、注意事項和看診提醒" width="560">

這是 2026-12-27 的範例，文字由 Gemini 產生，照片用固定的示範資料。之後的版本另外有中醫風格的報告頁。

## 目前進度

更新：2027-01-02

**已完成**

- 網頁可以從填問卷、拍照一路走到報告，包含自動儲存、離線續填和歷史版本。
- 照片辨識：眼睛 8 項、舌頭 19 項外觀，可以選 Gemini 或 Groq。
- 就醫提示分成「立刻就醫」和「近期看診」，並說明可能的問題和依據。
- 知識庫 376 段、商品 71 個，商品的過敏原已對照官網核對。
- 中醫風格的體質調養報告頁。

**進行中**

- 遠端部署：做法寫好了，程式還要先改一個地方才能用，見 [deploy.md](doc/guide/deploy.md)。

**等確認**

- 知識庫、部分就醫分級和證型的白話解釋，還沒經過獸醫審閱。
- 還沒有用真實的貓狗照片測過辨識準確率。

完整清單在[還沒決定、還沒做的事](doc/review/roadmap.md)。

## 怎麼部署

網站由兩個程式組成。Node 是飼主看到的網頁，負責照片和問卷；Python 在背後產生建議。要放到一台電腦給其他人連，看[遠端部署](doc/guide/deploy.md)。

### 1. 安裝

需要 Git、Node.js 22.13 以上、Python 3.11 以上。最新版目前在 `feature/tcm-report-page` 分支，還沒併進 `main`。

PowerShell 和 Git Bash 的指令相同：

```bash
git clone https://github.com/jiluenjang-web/ai-pet
cd ai-pet
git switch feature/tcm-report-page
npm ci
pip install -r requirements.txt
```

PowerShell 如果說 `npm.ps1` 無法載入，把 `npm` 改成 `npm.cmd`。

### 2. 設定金鑰

只想看流程可以跳過這一步，程式會用離線示範，建議由簡單規則產生，不是 AI 寫的。

1. 複製設定檔。已經有的檔案就跳過，免得蓋掉原本的設定。

   PowerShell：

   ```powershell
   Copy-Item .env.example .env
   Copy-Item config.example.yaml config.yaml
   ```

   Git Bash：

   ```bash
   cp .env.example .env
   cp config.example.yaml config.yaml
   ```

2. 在 [Google AI Studio](https://aistudio.google.com/apikey) 建立金鑰，填進 `.env` 的 `GEMINI_API_KEY=`。不要把金鑰放進 Git 或傳給別人。

`.env` 只放金鑰，模型和 port 等其他設定都在 `config.yaml`。

### 3. 啟動

開兩個 terminal，都在 repo 根目錄執行。PowerShell 和 Git Bash 的指令相同。

第一個 terminal：

```bash
python scripts/run_handoff.py
```

第二個 terminal：

```bash
npm start
```

用瀏覽器開 <http://127.0.0.1:8766/>。結束時在兩個 terminal 按 Ctrl+C。

第一個 terminal 會顯示 `LLM：gemini`。如果顯示「離線示範」，表示沒有讀到金鑰。網頁怎麼操作、遇到問題怎麼辦，看[網頁怎麼使用](doc/guide/usage.md)。

## 文件目錄

| 我想做什麼 | 看哪一份 |
| --- | --- |
| **先了解** | |
| 知道專案的核心想法 | [核心守則](doc/core/principles.md) |
| 查某件事決定了沒、誰決定的 | [目前有效的決定](doc/core/decisions.md) |
| 看整個流程和程式在哪裡 | [架構](doc/spec/architecture.md) |
| 看還沒決定、還沒做的事 | [待辦與待審](doc/review/roadmap.md) |
| **使用與部署** | |
| 在網頁上做一次檢查 | [網頁怎麼使用](doc/guide/usage.md) |
| 改設定、換模型、除錯 | [開發、設定與除錯](doc/guide/development.md) |
| 讓其他人連進來 | [遠端部署](doc/guide/deploy.md) |
| **改網頁、照片和問卷** | |
| 改畫面流程或報告頁 | [操作與狀態流程](doc/spec/workflow.md) |
| 改題目、必答或追問 | [問卷規格](doc/spec/questionnaire.md) |
| 改照片辨識 | [照片辨識與恢復](doc/spec/photo-analysis.md)、[觀察哪些特徵](doc/spec/features.md) |
| 查資料存在哪裡 | [SQLite 與原圖保存](doc/spec/storage.md) |
| **改建議** | |
| 改就醫提示 | [就醫規則](doc/spec/vet-rules.md) |
| 改問卷答案怎麼轉給建議流程 | [問卷對照](doc/spec/intake-mapping.md) |
| 改提示詞、商品篩選或輸出檢查 | [建議流程](doc/spec/suggestion-pipeline.md) |
| 改知識庫 | [知識庫說明](data/kb/README.md) |
| 改檢索方式 | [知識庫段落與檢索介面](doc/spec/retrieval.md) |
| **兩個程式之間** | |
| 改送出、重送或取消 | [Node 與 Python 的交接](doc/spec/health-advice.md) |
| 查 API | [API](doc/spec/api.md) |
| 查資料格式 | [資料契約](doc/spec/contracts.md) |
| **測試** | |
| 跑自動測試 | [測試](doc/guide/testing.md) |
| 手動驗收 | [驗收步驟](doc/guide/acceptance.md) |
| 單獨測某個模組 | [模組測試教學](doc/guide/module-testing.md) |
| 請獸醫審閱症狀依據 | [症狀與依據](doc/review/symptom-evidence.md) |
| **其他** | |
| 用 AI Agent 開發 | [Agent 工作指引](AGENTS.md) |
| 查照片特徵的研究來源 | [研究資料](research/README.md) |
| 查以前的計劃、設計和紀錄 | [歷史文件](doc/history/README.md) |
