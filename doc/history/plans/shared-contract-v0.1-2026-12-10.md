# 共用資料格式與協作約定（v0.1 草案）

> 這是歷史。現行的格式與介面看 [retrieval.md](../../spec/retrieval.md)。文中的 CODEOWNERS、GitHub Actions 和分支保護當時只是規劃，沒有建立。

版本 **v0.1（草案）** · 2026-12-10

這份文件是甲（知識庫與檢索）和乙（推理與輸出）之間的約定。兩人的程式只透過這裡定義的格式和介面溝通。這裡沒寫到的東西屬於各自模組的內部實作，自己決定即可。

第一週開會時逐項確認，確認後把版本改成 v1.0。之後要改這份文件，照最後一節〈變更規則〉處理。

- 甲的工作內容：[role-a-retrieval.md](role-a-retrieval.md)
- 乙的工作內容：[role-b-reasoning.md](role-b-reasoning.md)
- 模組設計的來龍去脈：[RAG 模組互動規格](https://claude.ai/artifact/PaEuoMX3GmZwk673Ttpth5)

## 1. 交接點總覽

```
乙：Planner ──QueryPlan.queries──▶ 甲：Retriever.retrieve() ──list[RetrievedChunk]──▶ 乙：PromptBuilder / OutputGuard
```

兩人之間只有這一個交接點。程式碼層級的約定全部寫在 `src/petrag/contracts.py`，**兩人都 import 這個檔案，不各自複製**。

## 2. 共用列舉值

寫法差一個字就對不上，一律照下表。

| 名稱 | 允許的值 | 用在哪裡 |
| --- | --- | --- |
| `kb` | `"A"`（中獸醫基礎理論）、`"B"`（飲食與保健） | Chunk、RetrievalQuery |
| `species` | `"dog"`、`"cat"` | Chunk、PetProfile、Product。不要寫成「貓」或 `"feline"` |
| `lang` | `"zh-TW"`、`"en"` | Chunk，標示 `text` 用的語言 |
| `topics` | `五行`、`陰陽`、`舌診`、`望診`、`八綱`、`臟腑`、`食療原則`、`營養需求`、`食材`、`禁忌` | Chunk |
| `patterns`（證型） | 見下方〈證型名稱〉 | Chunk、QueryPlan.candidate_patterns、Result |

### 證型名稱

- **一律用繁體中文、不加空格**，例如 `脾虛濕盛`、`氣血兩虛`。
- 完整清單放在 `src/petrag/vocab/patterns.txt`，一行一個，由甲從書中整理（第 1 週先列初版）。
- 書中的英文名稱（例如 Spleen Qi Deficiency）另外整理成對照表 `vocab/patterns_en.tsv`，切塊標 metadata 時用來轉換。
- 乙的 Planner prompt 會讀這份清單，限制 LLM 只能從清單裡選。所以清單有增減，要照〈變更規則〉通知。

## 3. 資料格式

### 3.1 Chunk：知識庫 A、B 的一段（甲產生）

```json
{
  "chunk_id": "A-tongue-003",
  "kb": "A",
  "source": "Fundamental Principles of Chinese Veterinary Medicine, Ch.5",
  "section": "舌診 > 舌色",
  "lang": "zh-TW",
  "text": "淡白舌多見於氣血兩虛……",
  "topics": ["舌診"],
  "patterns": ["氣血兩虛"],
  "species": ["dog", "cat"]
}
```

| 欄位 | 型別 | 必填 | 說明 |
| --- | --- | --- | --- |
| `chunk_id` | str | ✅ | 格式 `{kb}-{章節代碼}-{三位序號}`。**同一段內容重新切塊後要維持同一個 id**，不要用隨機 UUID，因為乙的測試案例會寫死 id |
| `kb` | `"A"` \| `"B"` | ✅ | |
| `source` | str | ✅ | 書名或文件名稱，加上章節。Result 會引用它來顯示出處 |
| `section` | str | ✅ | 標題路徑，用 ` > ` 分隔 |
| `lang` | `"zh-TW"` \| `"en"` | ✅ | |
| `text` | str | ✅ | 正文。中文 300–500 字，英文約 200–350 words；**硬上限中文 800 字或英文 550 words**，這關係到乙的 prompt 長度 |
| `topics` | list[str] | 選填 | 從〈共用列舉值〉的 topics 選，可以是空 list |
| `patterns` | list[str] | 選填 | 從證型清單選；B 的食療段落盡量要標 |
| `species` | list[str] | 選填 | 沒標就當作貓狗都適用 |

必填欄位**不可以改名或刪除**。選填欄位可以先不填，之後補上也不用事先通知。

### 3.2 RetrievalQuery：一句搜尋問句（乙產生）

```json
{"kb": "B", "q": "貓 脾虛濕盛 食療原則 宜忌食材"}
```

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `kb` | `"A"` \| `"B"` | 要查哪個知識庫 |
| `q` | str | 問句，繁體中文，50 字以內 |

一次查詢最多送 **6 句**，A、B 各至多 3 句。

### 3.3 RetrievedChunk：檢索結果的一段（甲回傳）

就是 Chunk 加上一個 `score` 欄位：

```json
{ "...Chunk 的所有欄位...": "", "score": 0.82 }
```

- `score` 是相似度，**越大越相關**，範圍 0–1。如果 Chroma 回傳的是 distance，由甲換算成相似度。
- 回傳的 list 依 `score` 由高到低排序，裡面沒有重複的 `chunk_id`。

### 3.4 QueryPlan（只有 `queries` 是共用約定）

QueryPlan 由乙產生，其他欄位屬於乙的內部格式。放在這裡只是讓甲知道問句從哪裡來。

```json
{
  "candidate_patterns": ["脾虛濕盛", "氣血兩虛"],
  "queries": [
    {"kb": "A", "q": "淡白舌 白膩苔 對應證型與臟腑"},
    {"kb": "B", "q": "貓 脾虛濕盛 食療原則 宜忌食材"}
  ],
  "needs": ["腸胃敏感", "體重控制"]
}
```

## 4. 介面：`contracts.py`

```python
from typing import Literal, Protocol, TypedDict, NotRequired

KB = Literal["A", "B"]
Species = Literal["dog", "cat"]
Lang = Literal["zh-TW", "en"]

class Chunk(TypedDict):
    chunk_id: str
    kb: KB
    source: str
    section: str
    lang: Lang
    text: str
    topics: NotRequired[list[str]]
    patterns: NotRequired[list[str]]
    species: NotRequired[list[Species]]

class RetrievedChunk(Chunk):
    score: float

class RetrievalQuery(TypedDict):
    kb: KB
    q: str

class RetrievalError(Exception):
    """檢索失敗，例如 embedding API 錯誤或索引不存在。查不到結果不算錯誤。"""

class Retriever(Protocol):
    def retrieve(self, queries: list[RetrievalQuery],
                 top_n: int = 8) -> list[RetrievedChunk]:
        """
        對每句 query 到對應的 kb 搜尋，合併、依 chunk_id 去重，
        依 score 由高到低回傳最多 top_n 段。
        - 查不到任何結果：回傳 []
        - API 失敗、索引不存在、索引與 embedding 模型不符：raise RetrievalError
        """
        ...
```

甲提供兩個實作：

- `retrieval.ChromaRetriever`：真正的實作。
- `retrieval.FakeRetriever`：從 `fixtures/chunks.jsonl` 讀資料，用關鍵字比對回傳結果，不呼叫任何 API。乙開發和跑測試時都用這個。

乙的 pipeline 只認 `Retriever` 這個 Protocol，用設定決定用哪一個實作。

## 5. 工程約定

### 5.1 Repo 結構

```
src/petrag/
  contracts.py            # 共用（改它要照變更規則）
  config.py               # 共用：讀 config.yaml 與 .env
  vocab/                  # 共用：patterns.txt、patterns_en.tsv
  indexing/               # 甲：loader.py、chunker.py、build_index.py
  embedding/              # 甲：base.py、gemini.py
  store/                  # 甲：chroma_store.py
  retrieval/              # 甲：chroma_retriever.py、fake.py
  llm/                    # 乙：base.py、gemini.py
  prompts/                # 乙：builder.py、templates/
  planner.py  generator.py  product_filter.py  output_guard.py  pipeline.py   # 乙
  app/                    # 乙：問卷與 demo 介面
data/
  raw/                    # 原始書籍與筆記，不進 git
  products/products.json  # 乙
fixtures/                 # 共用：chunks.jsonl、query_plans.json
tests/
  test_contracts.py       # 共用
config.example.yaml       # 共用
.env.example              # 共用
```

### 5.2 環境

- Python **3.11**，套件寫在 `requirements.txt`。新增套件屬於「相容的變更」，PR 裡寫清楚即可。
- API key 放在 `.env`，**不進 git**：`GEMINI_API_KEY`，之後加 `OPENAI_API_KEY`。
- `.gitignore` 至少要有：`.env`、`config.yaml`、`chroma/`、`data/raw/`、`*.pdf`。

### 5.3 設定檔 `config.example.yaml`

```yaml
llm:
  provider: gemini          # gemini | openai
  model: TBD                # 乙決定
embedding:
  provider: gemini
  model: TBD                # 甲決定，例如 gemini-embedding-001 或 gemini-embedding-2
  dim: 768
chroma:
  path: ./chroma
  collection: tcvm_kb
retrieval:
  impl: fake                # fake | chroma
  per_query_k: 5
  top_n: 8
```

上面是最早的約定。目前的完整內容以 repo 裡的 `config.example.yaml` 為準：Node 和 Python 共用，另外有 `vision`、`web`、`source`、`handoff` 區塊，`.env` 只放金鑰。

每個人複製一份成 `config.yaml` 自己改。**key 的名稱是共用約定**，值可以各自調。

### 5.4 索引

- 索引不進 git。乙要用真索引時，自己跑 `python -m petrag.indexing.build_index` 建一份。
- 建好的索引旁邊會有一份 `chroma/index_meta.json`，記錄 `embedding_model`、`dim`、`chunk_count`、`built_at`。
- `ChromaRetriever` 啟動時會比對 `index_meta.json` 和 config 裡的 embedding 設定，不一致就 raise `RetrievalError`，提示要重建索引。

### 5.5 假資料（第 1 週互相交付）

| 檔案 | 誰提供 | 內容 |
| --- | --- | --- |
| `fixtures/chunks.jsonl` | 甲 | 15–20 段符合 3.1 格式的 Chunk，A、B 都要有，至少 3 段標了 `patterns` |
| `fixtures/query_plans.json` | 乙 | 5–10 個 QueryPlan，涵蓋貓、狗和不同證型 |

`tests/test_contracts.py` 會檢查兩份 fixtures 都符合 `contracts.py` 的格式，GitHub Actions 每次 push 都會跑。

## 6. 變更規則

判斷方式：**對方 `git pull` 之後，不改自己的程式、也不改設定，還能不能照常跑？** 不能，就是破壞性變更。

| 類型 | 例子 | 流程 |
| --- | --- | --- |
| 破壞性 | 改 `retrieve` 的簽名或錯誤行為；必填欄位改名或刪除；列舉值或證型名稱改寫法；`chunk_id` 格式改變；config key 改名；換 embedding 模型或 dim（對方要重建索引） | 先在群組講 → 開 PR → **對方 approve 才 merge** → merge 後在群組貼連結，寫清楚對方要做什麼 |
| 相容的 | 新增選填欄位；證型清單新增項目；調整 `top_n` 預設值或 `text` 長度（未超過上限）；新增套件 | 開 PR，描述寫清楚，merge 後在群組說一聲，不用等對方同意 |
| 內部的 | 切塊演算法、prompt 措辭、商品排序細節等 | 自己 commit 即可 |

### 用工具擋，不靠記性

- `CODEOWNERS` 把 `src/petrag/contracts.py`、`src/petrag/config.py`、`src/petrag/vocab/`、`fixtures/`、`config.example.yaml`、`doc/spec/retrieval.md` 設成兩人都是 owner。
- `main` 開 branch protection：PR 必須經過 code owner review，CI 必須通過。
- 改了契約卻沒更新 fixtures 時，`test_contracts.py` 會讓 CI 失敗。

### 通知管道

- **群組（LINE 或 Discord）**：破壞性變更一定要貼 PR 連結，加一句「你需要做：……」。期末考期間不要只靠 GitHub 通知。
- **本文件的變更紀錄**：每次改契約，在下方加一行，並更新最上面的版本號。
- **RAG 模組互動規格**：開發期間以這份文件和 `contracts.py` 為準；最後一週再把定案的格式同步回規格文件，寫提案書時引用。

## 7. 待第一週確認

- [ ] **Chunk 的 `text` 用中文還是英文**：建議改寫成**繁體中文摘要**並註明出處，可以同時解決版權疑慮，以及「中文問句查英文原文」的跨語言檢索問題。保留英文原文也可以，契約已經用 `lang` 欄位預留了這個選項。
- [ ] 證型清單初版（甲）
- [ ] `retrieve` 一次最多 6 句、回傳 8 段是否合適
- [ ] 誰當甲、誰當乙

## 變更紀錄

| 版本 | 日期 | 變更 | 對方要做的事 |
| --- | --- | --- | --- |
| v0.1 | 2026-12-10 | 初版草案 | 第一週開會確認 |
