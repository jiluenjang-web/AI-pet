# Agent 工作指引

這個專案把貓狗照片和問卷整理成中獸醫療養建議。Node 負責網頁、照片和問卷，Python 負責產生建議。

## 開工前

1. 從最新的整合分支開新分支。還沒併進 `main` 之前，最新版在 `feature/tcm-report-page`；併進去之後就從 `main` 開。
2. 看開著的 PR 有沒有改到同一批檔案。
3. 讀 [核心守則](doc/core/principles.md) 和 [目前有效的決定](doc/core/decisions.md)。
4. 照下表讀要改的那一份規格。`doc/history/` 是歷史，不能當規格。

## 改哪裡，讀哪份

| 要改什麼 | 程式 | 規格 |
| --- | --- | --- |
| 問卷題目 | `integration/intake/`、`src/questionnaire/` | [questionnaire.md](doc/spec/questionnaire.md)、[intake-mapping.md](doc/spec/intake-mapping.md) |
| 就醫規則 | `src/petrag/red_flags.py`、`text_signs.py` | [vet-rules.md](doc/spec/vet-rules.md) |
| 照片辨識 | `src/vision/` | [photo-analysis.md](doc/spec/photo-analysis.md)、[features.md](doc/spec/features.md) |
| 建議、提示詞、商品 | `src/petrag/` | [suggestion-pipeline.md](doc/spec/suggestion-pipeline.md) |
| 知識庫、檢索 | `data/kb/`、`src/petrag/retrieval/` | [data/kb/README.md](data/kb/README.md)、[retrieval.md](doc/spec/retrieval.md) |
| 兩個程式之間的資料 | `contracts/`、`src/health-advice/`、`src/petrag/handoff/` | [contracts.md](doc/spec/contracts.md)、[health-advice.md](doc/spec/health-advice.md)、[api.md](doc/spec/api.md) |
| 網頁、報告頁 | `public/` | [workflow.md](doc/spec/workflow.md) |
| 資料庫、原圖 | `src/session/` | [storage.md](doc/spec/storage.md) |
| 設定、部署 | `config.example.yaml` | [development.md](doc/guide/development.md)、[deploy.md](doc/guide/deploy.md) |

整體流程看 [architecture.md](doc/spec/architecture.md)，其他文件的目錄在 [README](README.md#文件目錄)。

## 規則

1. 可以開分支、提交和開 PR。**合併由人決定。**
2. 不要覆蓋或還原別人還沒提交的修改。
3. 要推翻別人的決定，先問那個人，問到之前不合併。
4. 實作和規格不一致時指出來，不要把目前的程式當成已經同意的設計。
5. 提案和推測不能寫成已確認。我們自己的判斷要標「待確認」。
6. 改了規格，同一個 PR 更新對應文件和 [decisions.md](doc/core/decisions.md)；被取代的決定移到 [superseded.md](doc/history/decisions/superseded.md)。
7. 改契約時，Schema、範例、文件和測試一起改。
8. 題數只寫在 [questionnaire.md](doc/spec/questionnaire.md)，測試數量不寫進文件。
9. 新文件放 `doc/` 的對應分類，並加到 README 的文件目錄。
10. 金鑰只放 `.env`，不印出來、不進 git。研究原圖、照片、資料庫和實際問卷資料也不進 git。
11. 給使用者的 shell 指令要同時有 PowerShell 和 Git Bash 版本，並清楚標示；兩邊相同時註明相同。
12. 使用者桌面上的 `flow.md` 是 Excalidraw 圖，只放模組圖。不要加入決策筆記、改成純 Mermaid，或和 repo 的圖互相覆蓋。

## 測試

不會呼叫 Gemini，開 PR 前三組都要跑，細節見 [testing.md](doc/guide/testing.md)。PowerShell 和 Git Bash 相同：

```bash
npm test
npm run test:python
python -m pytest
```
