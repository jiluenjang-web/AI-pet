# 知識庫段落與檢索介面

知識庫的段落長什麼樣、建議流程怎麼跟檢索拿資料，都照這一份。程式裡的定義在 `src/petrag/contracts.py`，兩邊都 import 這個檔案，不各自複製。

- 知識庫怎麼寫、怎麼重新產生段落：[data/kb/README.md](../../data/kb/README.md)
- 檢索結果怎麼用：[suggestion-pipeline.md](suggestion-pipeline.md)

```
Planner ──queries──▶ Retriever.retrieve() ──list[RetrievedChunk]──▶ PromptBuilder、OutputGuard
```

知識庫與檢索、建議流程之間只有這一個交接點。沒寫在這裡的是各自模組的內部做法，自己決定即可。

## 共用列舉值

寫法差一個字就對不上，一律照下表。

| 名稱 | 允許的值 | 用在哪裡 |
| --- | --- | --- |
| `kb` | `"A"`（中獸醫基礎理論）、`"B"`（飲食與保健） | Chunk、RetrievalQuery |
| `species` | `"dog"`、`"cat"` | Chunk、PetProfile、Product。不要寫成「貓」或 `"feline"` |
| `lang` | `"zh-TW"`、`"en"` | Chunk，標示 `text` 用的語言 |
| `topics` | `五行`、`陰陽`、`舌診`、`望診`、`八綱`、`臟腑`、`食療原則`、`營養需求`、`食材`、`禁忌` | Chunk |
| `patterns`（證型） | 見下方[證型名稱](#證型名稱) | Chunk、QueryPlan.candidate_patterns、Result |

### 證型名稱

- **一律用繁體中文、不加空格**，例如 `脾虛濕盛`、`氣血兩虛`。
- 完整清單放在 `src/petrag/vocab/patterns.txt`，一行一個，從書中整理。
- 書中的英文名稱（例如 Spleen Qi Deficiency）另外整理成對照表 `vocab/patterns_en.tsv`，切塊標 metadata 時用來轉換。
- Planner 的 prompt 會讀這份清單，限制 LLM 只能從清單裡選。清單有增減，要照[變更規則](#變更規則)通知。

## 資料格式

### Chunk：知識庫 A、B 的一段（知識庫產生）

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
| `chunk_id` | str | ✅ | 格式 `{kb}-{章節代碼}-{三位序號}`。**同一段內容重新切塊後要維持同一個 id**，不要用隨機 UUID，因為測試案例會寫死 id |
| `kb` | `"A"` \| `"B"` | ✅ | |
| `source` | str | ✅ | 書名或文件名稱，加上章節。Result 會引用它來顯示出處 |
| `section` | str | ✅ | 標題路徑，用 ` > ` 分隔 |
| `lang` | `"zh-TW"` \| `"en"` | ✅ | |
| `text` | str | ✅ | 正文。中文 300–500 字，英文約 200–350 words；**硬上限中文 800 字或英文 550 words**，這關係到 prompt 長度 |
| `topics` | list[str] | 選填 | 從[共用列舉值](#共用列舉值)的 topics 選，可以是空 list |
| `patterns` | list[str] | 選填 | 從證型清單選；B 的食療段落盡量要標 |
| `species` | list[str] | 選填 | 沒標就當作貓狗都適用 |

必填欄位**不可以改名或刪除**。選填欄位可以先不填，之後補上也不用事先通知。

### RetrievalQuery：一句搜尋問句（Planner 產生）

```json
{"kb": "B", "q": "貓 脾虛濕盛 食療原則 宜忌食材"}
```

| 欄位 | 型別 | 說明 |
| --- | --- | --- |
| `kb` | `"A"` \| `"B"` | 要查哪個知識庫 |
| `q` | str | 問句，繁體中文，50 字以內 |

一次查詢最多送 **6 句**，A、B 各至多 3 句。

### RetrievedChunk：檢索結果的一段（檢索回傳）

就是 Chunk 加上一個 `score` 欄位：

```json
{ "...Chunk 的所有欄位...": "", "score": 0.82 }
```

- `score` 是相似度，**越大越相關**，範圍 0–1。如果 Chroma 回傳的是 distance，要先換算成相似度。
- 回傳的 list 依 `score` 由高到低排序，裡面沒有重複的 `chunk_id`。

### QueryPlan（只有 `queries` 是共用約定）

其他欄位屬於建議流程的內部格式，放在這裡只是說明問句從哪裡來。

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

## 介面：`contracts.py`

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

兩個實作，用 `config.yaml` 的 `retrieval.impl` 切換，pipeline 只認 `Retriever` 這個介面：

| `impl` | 實作 | 說明 |
| --- | --- | --- |
| `fake`（預設） | `retrieval.FakeRetriever` | 從 `fixtures/chunks.jsonl` 讀資料，比對字面，不呼叫 API。名稱叫 fake，但內容是正式的知識庫段落 |
| `chroma` | `retrieval.ChromaRetriever` | 向量搜尋，要先建索引 |

## 索引

- 索引不進 git，要用向量搜尋時自己建一份，指令見 [data/kb/README.md](../../data/kb/README.md)。
- 建好的索引旁邊有一份 `chroma/index_meta.json`，記錄 `embedding_model`、`dim`、`chunk_count`、`built_at`。
- `ChromaRetriever` 啟動時會比對這份紀錄和設定，不一致就 raise `RetrievalError`，提示要重建索引。

## 變更規則

判斷方式：**別人 `git pull` 之後，不改自己的程式和設定，還能不能照常跑？** 不能，就是破壞性變更。

| 類型 | 例子 | 怎麼做 |
| --- | --- | --- |
| 破壞性 | 改 `retrieve` 的參數或錯誤行為；必填欄位改名或刪除；列舉值或證型名稱改寫法；`chunk_id` 格式改變；設定名稱改名；換 embedding 模型或維度（大家都要重建索引） | 先在群組講，開 PR，用到的人同意才合併，合併後寫清楚別人要做什麼 |
| 相容 | 新增選填欄位；證型清單新增項目；調整 `top_n` 預設值；新增套件 | 開 PR，說明寫清楚，合併後說一聲 |
| 內部 | 切段方式、提示詞措辭、商品排序細節 | 開 PR 即可 |

`tests/test_contracts.py` 會檢查 `fixtures/chunks.jsonl` 和 `fixtures/query_plans.json` 符合格式。目前沒有自動測試，合併前要自己跑，見 [testing.md](../guide/testing.md)。
