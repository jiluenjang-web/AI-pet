# Demo 頁面

```bash
pip install -r requirements.txt
streamlit run viewer/app.py
```

左側「顯示內容」有兩種：

**夥伴頁面送出的報告**：讀 `scripts/run_handoff.py` 存在 `data/petrag.sqlite` 的報告，每 3 秒更新，有新的會自動跳過去。問卷和照片觀察是向夥伴的服務（`npm start`）讀的，沒開也看得到報告，只是少了上半部的資料。

**範例寵物**：當場分析。

- 左側選寵物資料來源：本地 `data/pets/*.json`，或組員的本地 server（網址、路徑可改）
- 有 `GEMINI_API_KEY`（放 `.env`）就呼叫 Gemini；沒有就自動用「離線示範模式」，結果是規則產生的，只用來看畫面
- 檢索：用甲的 `petrag.retrieval`，由 `config.yaml` 的 `retrieval.impl` 決定
  - `fake`（預設）：離線字面比對 `fixtures/chunks.jsonl`，不用金鑰
  - `chroma`：向量檢索。要先建索引（需要 `GEMINI_API_KEY`，免費版約 5 分鐘），輸出在 `chroma/`，不進 git
    - PowerShell：`$env:PYTHONPATH="src"; python -m petrag.indexing.build_index`
    - Git Bash：`PYTHONPATH=src python -m petrag.indexing.build_index`
