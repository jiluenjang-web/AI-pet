# Demo 頁面

```bash
pip install -r requirements.txt
streamlit run viewer/app.py
```

- 左側選寵物資料來源：本地 `data/pets/*.json`，或組員的本地 server（網址、路徑可改）
- 有 `GEMINI_API_KEY`（放 `.env`）就呼叫 Gemini；沒有就自動用「離線示範模式」，結果是規則產生的，只用來看畫面
- 檢索：甲的模組還沒交之前，用 `demo_backend.KeywordRetriever` 讀 `fixtures/chunks.jsonl`（沒有就讀 `tests/data` 的測試段落）
