# 目錄遷移紀錄

> 這是歷史，不是現行規格。現在看 [architecture.md](../../spec/architecture.md)。

日期：2026-12-10。分支：feat/vision-questionnaire。使用者核准依模組整理與移除 legacy。

## 程式與契約

| 舊位置 | 新位置 |
| --- | --- |
| src/features.mjs | src/vision/eye.mjs、tongue.mjs、features.mjs、image-quality.mjs |
| src/vision.mjs | src/vision/analyze.mjs、gemini.mjs |
| src/image-info.mjs | src/vision/image-quality.mjs |
| src/contracts.mjs | src/validation.mjs、src/questionnaire/answers.mjs |
| src/sessions.mjs | src/session/aggregate.mjs、storage.mjs 及 src/questionnaire/templates.mjs、selection.mjs、answers.mjs |
| docs/contracts/ | contracts/ |
| test/flow.test.mjs 的影像／回答單元案例 | test/vision.test.mjs、questionnaire.test.mjs；整合案例仍在 flow.test.mjs |

API、session JSON、資料儲存路徑及 Schema ID 保持不變。public 與根目錄啟動入口保持原樣。先前已啟動的服務需從原 terminal 重新啟動。

## 研究資料

| 舊位置 | 新位置 |
| --- | --- |
| tougue-analysis/knowledge_source/ | research/tongue/sources/ |
| tougue-analysis/photo-reference/ | research/tongue/photos/ |
| knowledge_source/collect.py | research/tongue/tools/collect-sources.py |
| knowledge_source/build_source_entries.py | research/tongue/tools/build-source-entries.py |
| photo-reference/collect.py | research/tongue/tools/collect-photos.py |
| photo-reference/extra.py | research/tongue/tools/collect-extra-photos.py |
| photo-reference/finalize.py | research/tongue/tools/finalize-photos.py |

搬移時核對 188 個檔案：原始附件與資料內容保持一致；腳本只調整資料路徑，照片 index 的目錄說明隨後同步。來源 index、圖檔相對連結與 metadata 仍保留。未重新執行下載腳本。

沿用既有 Git 政策：sources/photos 只納入 index.md，其他原始與衍生資料、tools 腳本留本機。移動之前的 generated 程式、測試與工具快照，以及前後雜湊清單留在 data/migrations/folder-2026-12-10/，不進 Git。

## legacy 去留

原眼睛系統來源：feature/eye-tcvm-analysis，commit 3b02d219e9e5ecc7febabbbbedf73abe35fad9fc。

新程式已無執行時引用，舊版辨證／分流不屬於目前範圍。移除前應核對全部 24 份檔案與該 commit 相同，且沒有額外本機檔案；舊版 37 項測試在先前驗證通過。它們是舊系統測試，不宣稱新系統也有這些功能。

不保留工作目錄副本。需要回查時從 Git 讀取原始版本，不必切換目前分支：

### PowerShell

```powershell
git show feature/eye-tcvm-analysis:eye-vision.mjs
```

### Git Bash

```bash
git show feature/eye-tcvm-analysis:eye-vision.mjs
```

本輪沒有刪除原分支、提交或推送。
