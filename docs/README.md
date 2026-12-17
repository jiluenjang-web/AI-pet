# 文件導航

更新：2026-12-13。狀態：目前文件入口。各文件只維護自己的主題，避免重複規格。

## 我想做什麼？

| 目的 | 閱讀順序 |
| --- | --- |
| 先把 App 跑起來 | [快速開始](../README.md) → [設定與除錯](DEVELOPMENT.md) |
| 知道我接在哪裡 | [架構與模組圖](ARCHITECTURE.md) → [資料契約](../contracts/README.md) |
| 理解操作、重拍與追問 | [流程](WORKFLOW.md) → [照片辨識與恢復](PHOTO-ANALYSIS.md) |
| 了解 SQLite 與原圖保存實作 | [保存實作](STORAGE.md) |
| 啟動或串接健康建議服務 | [交接實作](HEALTH-ADVICE.md) → [設計決策](HEALTH-ADVICE-HANDOFF.md) |
| 串接前後端 | [API](API.md) → 對應 Schema 與範例 |
| 設計題目或串接問卷 UI | [問卷介面與題庫交接](QUESTIONNAIRE-INTERFACE.md) |
| 修改影像觀察 | [特徵定義](FEATURES.md) → [測試](TESTING.md) |
| 看目前缺什麼 | [後續工作](ROADMAP.md) |
| 查參考資料與授權 | [研究資料管理](../research/README.md) |
| Agent 接手 | [AGENTS](../AGENTS.md) → [當前決策](../agent-shared/DECISIONS.md) |

## 文件狀態

- **已確認規格**：使用者確認的責任、欄位及語意；格式在 [contracts](../contracts/README.md)，特徵在 [FEATURES](FEATURES.md)。
- **目前實作**：[ARCHITECTURE](ARCHITECTURE.md)、[API](API.md)、[DEVELOPMENT](DEVELOPMENT.md) 描述可執行的程式，並標記暫行部分。
- **研究草案**：來源索引的研究候選與本機問卷草案，並非全部已採用或經驗證。
- **待決／未實作**：集中在 [ROADMAP](ROADMAP.md)，不冒充已完成。
- **歷史**：[目錄遷移](history/FOLDER-MIGRATION-2026-12-10.md)、[整理前決策快照](history/DECISIONS-BEFORE-DOCUMENTATION-2026-12-10.md)。

## 維護原則

API 文件連到契約，不複製整份 JSON；Schema 與完整範例只在 contracts 維護。已確認決策變更時同步共用決策、對應文件、Schema／範例及相關測試。實作和規格有差異時明確記錄，不默默以任一方覆蓋。

[文件規劃與責任表](DOCUMENTATION-PLAN.md) 記錄本次整理的範圍。原 [FLOW-PROTOTYPE](FLOW-PROTOTYPE.md) 與 [FOLDER-MIGRATION](FOLDER-MIGRATION.md) 路徑保留作導航。
