# 測試

三組自動測試都不會呼叫 Gemini，也不用金鑰。PowerShell 和 Git Bash 的指令相同，在 repo 根目錄執行：

```bash
npm test
npm run test:python
python -m pytest
```

| 指令 | 測什麼 |
| --- | --- |
| `npm test` | Node：照片、問卷、保存、交接、報告頁資料（`test/*.test.mjs`） |
| `npm run test:python` | 下游測試工具 `tools/mock-health-advice.py`（`test/*_test.py`） |
| `python -m pytest` | Python 建議流程：就醫規則、轉換、檢索、商品、輸出檢查（`tests/`） |

PowerShell 如果說 `npm.ps1` 無法載入，把 `npm` 改成 `npm.cmd`。

repo 沒有設定自動測試，開 PR 前要自己跑一次，並把結果寫在 PR 說明。文件裡不寫測試數量，因為很快就會過時。

## 改了什麼，先跑哪一個

| 改的地方 | 先跑 |
| --- | --- |
| 就醫規則 | `python -m pytest tests/test_vet_rules.py tests/test_red_flags.py tests/test_text_signs.py` |
| 問卷題目或選項 | `python -m pytest tests/test_session_package.py`，再跑 `npm test` |
| `contracts/` 的 Schema 或範例 | `npm test` |
| 知識庫內容 | 先重新產生 `fixtures/chunks.jsonl`，再跑 `python -m pytest tests/test_retrieval.py tests/test_contracts.py` |
| 提示詞或換模型 | 自動測試測不出品質，見 [suggestion-pipeline.md](../spec/suggestion-pipeline.md#換模型或改提示詞之後) |
| `src/petrag/symptom_details.py` | 執行 `scripts/symptom_evidence.py` 重新產生 [待審閱的對照表](../review/symptom-evidence.md)，再跑 `python -m pytest tests/test_symptom_details.py` |

重新產生對照表：

PowerShell：

```powershell
$env:PYTHONPATH="src"; python scripts/symptom_evidence.py
```

Git Bash：

```bash
PYTHONPATH=src python scripts/symptom_evidence.py
```

## 手動測試

- 就醫提示和整個網頁流程：[acceptance.md](acceptance.md)
- 單獨測某個模組，或找出結果不好的原因：[module-testing.md](module-testing.md)
- 網頁的自動操作測試：另外安裝 Playwright 和瀏覽器後，執行 `node tools/intake-browser.mjs`。它用獨立的暫存資料庫，不讀正式資料。

## 契約檢查

測試會載入 `contracts/schemas` 的所有 Schema，再驗證 `contracts/examples`。Schema 檢查不到的關聯，例如寵物和檢查是否配對、答案是否符合原題，由程式另外檢查，見 [contracts.md](../spec/contracts.md)。

## 這些測試不能證明什麼

自動測試只回答「給定資料有沒有照規格處理」，不回答「AI 有沒有看對照片」或「建議對不對」。

- 照片辨識的準確率還沒有評估過。需要真實的犬貓照片、專業標註和代表性樣本。
- 就醫規則的測試只代表清單上的說法判斷正確，飼主換個說法仍可能漏掉。
- 知識庫還沒經過獸醫審核，所以中獸醫內容對不對，測試看不出來。

2026-12-10 到 2026-12-17 的驗證紀錄在 [history/records](../history/records/test-log-2026-12-10-to-2026-12-17.md)。
