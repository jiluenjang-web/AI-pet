# 模組測試教學

這份給組員用：一次只測一個模組，看它收到什麼、交出什麼、結果正不正常，不用開網站。網站怎麼用、流程在做什麼，請看 [README](../../README.md)。

對應分支 `feature/connect-intake-to-petrag`（`d111090`，2026-12-27）。文中的輸出都是在這一版實際執行的結果。

## 1. 環境準備

所有指令都在 repo 根目錄、用 Windows PowerShell 執行。需要 Node.js 22.13 以上、Python 3.11 以上。

### 第一次安裝

```powershell
npm.cmd ci
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

命令列最前面出現 `(.venv)` 就是進入虛擬環境了。之後每開一個新視窗，都要再執行一次 `Activate.ps1`。

### 離線模式和 Gemini 模式

| | 離線 | Gemini |
| --- | --- | --- |
| 要金鑰嗎 | 不用 | 要，放在 `.env` 的 `GEMINI_API_KEY=` |
| 兩次 LLM | 用簡單規則產生固定格式的內容 | 真的呼叫 Gemini |
| 適合測什麼 | 流程有沒有接對、格式對不對 | 分析和建議的品質 |
| 限制 | 內容不能拿來評斷品質 | 免費版每個模型每天 20 次，下午 4 點重算；一份報告至少用 2 次 |

檢索是另外選的：「關鍵字」比對字面，不用金鑰；「向量」比對意思，要金鑰，也要先建索引（見 P5）。

第一次用 Gemini 前，複製設定檔，再用記事本打開 `.env` 填金鑰。已經有 `.env` 或 `config.yaml` 就跳過那一個，免得蓋掉。模型在 `config.yaml` 改。金鑰不要放進 Git，也不要貼到聊天室。

```powershell
Copy-Item .env.example .env
Copy-Item config.example.yaml config.yaml
notepad .env
```

### 測試用的貓

全文用同一隻貓：7 歲、英國短毛貓、5.8 公斤，怕冷、食慾和精神減少、軟便，吃雞肉會抓癢，舌頭淡白、有白苔。

先執行一次「Node 開場」，它會把這隻貓的資料包存成 `data/test-package.json`，後面的 Python 模組都讀這個檔。這個檔不會進 Git。

### Node 開場（測 N1 到 N4 前貼上）

先輸入 `node` 進入互動模式，看到 `>` 再整段貼上。結束時輸入 `.exit`。

```powershell
node
```

```js
var { photo } = await import('./test/helpers.mjs')
var { validatePhoto } = await import('./src/session/images.mjs')
var { analyzeImage } = await import('./src/vision/analyze.mjs')
var { createSessionStore } = await import('./src/session/storage.mjs')
var { intakeQuestions, missing, intakeVersion } = await import('./src/questionnaire/intake.mjs')
var { acceptAnswers } = await import('./src/questionnaire/answers.mjs')
var { pendingQuestions } = await import('./src/questionnaire/selection.mjs')
var { adopt } = await import('./src/vision/jobs.mjs')
var { packageOf } = await import('./src/session/aggregate.mjs')
var fs = await import('node:fs'), os = await import('node:os'), path = await import('node:path')
var store = createSessionStore(fs.mkdtempSync(path.join(os.tmpdir(), 'ai-pet-')))
var s = await store.create({ pet_id: 'test-cat', species: 'cat', intake_version: intakeVersion })
var save = (part, values) => acceptAnswers(s, { pet_id: s.pet_id, session_id: s.session_id, questionnaire_id: part, questionnaire_version: part === 'general' ? intakeVersion : 'followup-v0.1', answers: Object.entries(values).map(([id, value]) => ({ question_id: id, question_instance_id: (part === 'general' ? intakeQuestions(s) : s.questions).find(q => q.question_id === id).question_instance_id, answer_state: value === null ? 'unknown' : 'answered', value, edited_at: Date.now() })) })
save('general', { age: '7y0m:exact', sex: 'male', neutered: 'yes', breed: '英國短毛貓', weight_kg: 5.8, purpose: 'change', concern: '最近比較怕冷', temperature_preference: 'warm', diet: ['dry'], appetite: 'less', water_intake: 'more', stool: ['soft'], urine_volume: null, vomiting_days: 0, energy: 'less', sleep: 'more', history: 'no', medications: ['none'], reactions: 'yes', reaction_notes: '吃雞肉會抓癢' })
var img = photo()
var tongue = await analyzeImage(img, { body: 'tongue', species: 'cat', descriptor: { image_id: 't1' }, mode: 'mock' })
tongue.observations.dark_pigmentation = { finding: 'not_observed', regions: [] }
tongue.observations.pale_tongue = { finding: 'observed', regions: ['body'] }
tongue.observations.white_coating = { finding: 'observed', regions: ['body'] }
s.image_inputs = [{ image_id: 't1', body_part: 'tongue', mode: 'mock' }]
s.photo_results = [{ image_id: 't1', result: tongue }]
adopt(s, 'tongue')
var asked = pendingQuestions(s).questions
save('followup', { tongue_color_change: 'usual', tongue_color_signs: ['none'] })
var pkg = packageOf(s)
fs.writeFileSync('data/test-package.json', JSON.stringify(pkg, null, 2))
```

示範模式不會真的看照片，所以上面直接把舌頭改成「淡白、白苔」。

### Python 開場（測 P1 到 P10 前貼上）

```powershell
.\.venv\Scripts\Activate.ps1
$env:PYTHONPATH="src;viewer"
python
```

看到 `>>>` 再整段貼上。它會用離線模式把整條流程跑一次，每一步的結果都留在變數裡，之後可以直接跳到想測的模組。結束時輸入 `exit()`。

```python
import json
from petrag.config import load_config
from petrag.sources import from_session_package, data_notes
from petrag.red_flags import red_flags, visit_soon, referral_result
from petrag.prompts import PromptBuilder
from petrag.planner import Planner, validate_plan
from petrag.retrieval import make_retriever
from petrag.product_filter import load_products, needs_score, life_stage, min_age_years, product_allergy_problems
from petrag.food_allergens import mask_chunks, find_foods
from petrag.generator import Generator
from petrag import output_guard
from petrag.handoff.report_text import report_text
from petrag.pipeline import Pipeline
from petrag.llm import make_llm
from demo_backend import OfflineLLM
show = lambda x: print(json.dumps(x, ensure_ascii=False, indent=2))
line = lambda c: f'{c["score"]:.4f} {c["chunk_id"]:<14} {"/".join(c.get("species", [])):<8} {c["section"]}'
cfg = load_config("config.example.yaml")
pkg = json.load(open("data/test-package.json", encoding="utf-8"))
profile = from_session_package(pkg)
llm, builder, fake, products = OfflineLLM(), PromptBuilder(), make_retriever(cfg), load_products()
pipe = Pipeline(llm, fake, products)
plan = Planner(llm, builder).plan(profile)
chunks = pipe._retrieve(profile, plan["queries"])
picked = pipe.product_filter.filter(profile, plan["needs"])
result = Generator(llm, builder).generate(profile, mask_chunks(chunks, ["家禽"]), picked)
```

| 變數 | 內容 | 哪一步產生 |
| --- | --- | --- |
| `pkg` | 夥伴送來的資料包 | N4 |
| `profile` | 寵物資料 PetProfile | P1 |
| `plan` | 證型方向、問句、需求標籤 | P4 |
| `chunks` | 檢索到的段落，最多 8 段 | P5 |
| `picked` | 候選商品，最多 8 個 | P6 |
| `result` | LLM 寫的報告，還沒檢查 | P8 |

要改用真的 Gemini，貼這一行，之後的 `llm` 就會用掉每天的次數。它會自己讀 `.env`：

```python
llm = make_llm(cfg["llm"])
```

## 2. 模組關係圖

箭頭上是傳過去的資料，編號對應第 3 節。

![模組關係圖](../images/module-testing-flow.png)

紅色是檢查點，黃色會呼叫模型，紫色是組 prompt，藍色是有存檔的地方。圖的原始碼是 [module-testing-flow.mmd](../images/module-testing-flow.mmd)。

## 3. 逐個模組測試

### N1 照片檢查

確認上傳的是能用的照片。

- **上一步 → 下一步**：飼主上傳 → N2 照片判讀
- **函式**：`validatePhoto(file)`，在 `src/session/images.mjs`
- **輸入**：一個圖片檔。只收 JPEG、PNG、WebP，最大 10 MB
- **輸出**：`{ buffer, mime, extension, digest }`，`digest` 是檔案指紋
- **要不要金鑰**：不用

```js
await validatePhoto(img)
await validatePhoto(new File(['hello'], 'a.txt', { type: 'image/png' }))
```

```text
{ buffer: <Buffer 89 50 4e 47 ...>, mime: 'image/png', extension: 'png', digest: '0e78e1e0...' }
Uncaught InputError: 請上傳 JPEG、PNG 或 WebP 照片。  code: 'unsupported_image_type', status: 415
```

**怎樣算正常**：第一行有回傳資料，第二行被擋下來。第二行是故意傳文字檔，紅字是對的。

### N2 照片判讀

看照片裡有哪些徵狀，只描述看到的，不下診斷。

- **上一步 → 下一步**：N1 → N3 照片追問、N4 資料包
- **函式**：`analyzeImage(photo, options)`，在 `src/vision/analyze.mjs`
- **輸入**：照片；`body` 是 `tongue` 或 `eye`；`species`；`mode` 是 `mock`（示範）或 `live`（Gemini）
- **輸出**：`status`、`image_quality`、`observations`（舌頭 19 項、眼睛 8 項）、`retake_instructions`、`error`
- **要不要金鑰**：`mock` 不用，`live` 要

```js
var opt = { body: 'tongue', species: 'cat', descriptor: { image_id: 't1' }, mode: 'mock' }
var r = await analyzeImage(img, opt)
r.status + ' ' + JSON.stringify(r.observations.dark_pigmentation)
for (const scenario of ['success', 'retake', 'unknown', 'failure']) console.log(scenario, (await analyzeImage(img, { ...opt, scenario })).status)
```

```text
'ok {"finding":"observed","regions":["body"]}'
success ok
retake retake_required
unknown unable_to_assess
failure processing_failed
```

**怎樣算正常**：四種情境各得到對應的狀態。每項徵狀的 `finding` 只會是 `observed`、`not_observed`、`unknown`。示範模式的舌頭固定回傳「深色色素」，不管照片是什麼。

用自己的照片測真的 Gemini（用掉視覺模型 1 次），把路徑換成你的檔案：

```js
process.loadEnvFile('.env')
var { app } = await (await import('./src/config.mjs')).loadSettings()
var mine = new File([fs.readFileSync('C:/photos/tongue.jpg')], 'tongue.jpg', { type: 'image/jpeg' })
await analyzeImage(mine, { ...opt, mode: 'live', apiKey: process.env.GEMINI_API_KEY, model: app.model })
```

我們用一張全黑的測試圖實測，2.4 秒回覆，它有正確要求重拍：

```text
status: 'retake_required'
issues: ['too_dark', 'low_resolution', 'no_tongue_visible']
retake_instructions: ['請移到均勻明亮的光線下重拍。', '請選取原始照片，短邊至少 200 像素。', '請讓舌部自然清楚入鏡。']
```

### N3 問卷與追問

保存回答、檢查必答題，並依照片結果多問幾題。

- **上一步 → 下一步**：飼主填問卷，加上 N2 的徵狀 → N4 資料包
- **函式**：`intakeQuestions(s)` 列題目，`acceptAnswers(s, 回答)` 保存，`missing(s)` 列沒答的必答題，`pendingQuestions(s)` 列照片追問。在 `src/questionnaire/`
- **輸入**：`s` 是這次檢查的紀錄；每個回答有題目 ID、狀態、答案、編輯時間
- **輸出**：`missing` 是題目文字的清單，空的代表填完了
- **要不要金鑰**：不用

```js
intakeQuestions(s).length
missing(s)
asked.map(q => q.text)
save('general', { stool: ['rainbow'] })
save('general', { vomiting_days: 9 })
```

```text
52
[]
[ '這張舌頭照片：看起來偏紫或偏白。請在自然光下再看一次舌頭，這個顏色是？', '這張舌頭照片：牠現在有沒有以下狀況？（可複選）' ]
Uncaught InputError: 回答包含未知選項。
Uncaught InputError: 回答不符合題目限制。
```

**怎樣算正常**：共 52 題，必答題都填了；舌頭淡白所以多了兩題追問；不存在的選項和超過 7 的天數被擋下來。

想看某一題有哪些選項，用題目 ID 查：

```js
intakeQuestions(s).find(q => q.question_id === 'stool').options.map(o => o.value + ' ' + o.label)
```

### N4 資料包

把照片結果和回答合成一包，這是交給我們的唯一資料。

- **上一步 → 下一步**：N2、N3 → P1
- **函式**：`packageOf(s)`，在 `src/session/aggregate.mjs`。照片結果要先用 `adopt(s, 'tongue')` 收進紀錄
- **輸入**：這次檢查的紀錄 `s`
- **輸出**：`session_package`，有 `pet_id`、`session_id`、`image_results`、`questionnaire_responses`
- **要不要金鑰**：不用

```js
Object.keys(packageOf(s))
packageOf(s).questionnaire_responses.map(r => [r.questionnaire_id, r.answers.length])
packageOf(s).questionnaire_responses[0].answers.find(a => a.question_id === 'stool')
```

```text
[ 'pet_id', 'session_id', 'image_results', 'questionnaire_responses' ]
[ [ 'general', 21 ], [ 'followup', 2 ] ]
{ question_id: 'stool', question_instance_id: 'general-...-stool', answer_state: 'answered', value: [ 'soft' ] }
```

**怎樣算正常**：一般問卷 21 個回答，追問 2 個。答案是代號（`soft`），下一步才轉成中文。

### P1 問卷轉寵物資料

把題目代號轉成 LLM 看得懂的中文，整理成 PetProfile。

- **上一步 → 下一步**：N4 → P2，之後每一步都會用到
- **函式**：`from_session_package(pkg)`，在 `src/petrag/sources/`；`data_notes(pkg, profile)` 產生報告裡「這份報告的限制」
- **輸入**：`session_package`
- **輸出**：PetProfile，主要欄位在下面
- **要不要金鑰**：不用

```python
show(profile)
print(*data_notes(pkg, profile), sep="\n")
```

```text
{
  "pet": { "species": "cat", "age_years": 7.0, "neutered": true, "breed": "英國短毛貓", "weight_kg": 5.8 },
  "owner_report": {
    "appetite": "減少", "stool": "偏軟", "water_intake": "增加",
    "activity": "精神與互動意願：減少", "current_food": "乾糧",
    "history": "...不良反應說明：吃雞肉會抓癢",
    "notes": "這次最想記錄：最近比較怕冷\n...常休息的地方：陽光下或溫暖處...",
    "allergies": ["家禽"]
  },
  "observations": { "tongue": "舌體偏淡白（舌中段）、白色覆蓋層（舌中段）" },
  "intake": { "appetite": "less", "stool": ["soft"], "vomiting_days": 0, "energy": "less", ... },
  "photo_signs": ["pale_tongue"]
}
照片觀察來自示範模式的固定資料，不是照片的真實內容。
過敏原是從飼主寫的不良反應說明找出來的：家禽，推薦商品時會排除，請再自行核對。
```

**怎樣算正常**：「吃雞肉會抓癢」變成 `allergies: ["家禽"]`；`intake` 保留代號給 P2 用。每一題對應到哪個欄位，見 [intake-mapping.md](../spec/intake-mapping.md)。

### P2 就醫攔截

有緊急狀況就停下來，只回就醫建議，後面都不跑。

問卷選項、數字和照片在這一步判斷。飼主寫的文字由 P3 那次 LLM 呼叫順便讀（`text_signs.py`），有急症就在檢索前停下。下面直接呼叫 `red_flags()` 測到的文字判斷是關鍵字備用規則，LLM 失敗時才會用到。

- **上一步 → 下一步**：P1 → 沒事就到 P3，有事直接到 P10
- **函式**：`red_flags(profile)` 是立刻就醫，`visit_soon(profile)` 是近期看診，在 `src/petrag/red_flags.py`
- **輸入**：PetProfile
- **輸出**：理由的清單，空的代表沒有
- **要不要金鑰**：不用

```python
say = lambda text: {**profile, "owner_report": {**profile["owner_report"], "notes": text}}
code = lambda **c: {**profile, "intake": {**profile["intake"], **c}}
red_flags(profile), visit_soon(profile)
red_flags(say("昨天吃了巧克力"))
red_flags(say("桌上有巧克力，但牠沒有吃到"))
red_flags(code(vomiting_days=2)), red_flags(code(vomiting_days=1))
red_flags(code(stool=["liquid"])), red_flags(code(stool=["liquid"], energy="same"))
```

```text
([], ['軟便'])
['可能吃到或舔到有毒的東西']
[]
(['過去 7 天有 2 天以上嘔吐'], [])
(['水樣便，而且精神變差'], [])
```

**怎樣算正常**：吃到巧克力要攔，「沒有吃到」不攔；嘔吐 2 天要攔，1 天不攔；水樣便加上精神變差才攔。`say` 可以換成任何你想測的飼主說法，`code` 可以換任何問卷代號。

### P3＋P4 第一次 prompt 與查詢規劃

請 LLM 決定要去知識庫查什麼。這一步還不寫建議。

- **上一步 → 下一步**：P2 → `queries` 給 P5，`needs` 給 P6
- **函式**：`builder.build("plan", profile=profile)` 組 prompt；`Planner(llm, builder).plan(profile)` 組好、呼叫、檢查一次做完；`validate_plan(...)` 只做檢查
- **輸入**：PetProfile
- **輸出**：`candidate_patterns` 1 到 3 個證型，`queries` 最多 6 句、A 和 B 都要有，`needs` 最多 3 個
- **要不要金鑰**：看 prompt 和離線規劃不用；真的規劃要，用 1 次

```python
prompt = builder.build("plan", profile=profile)
print(prompt.system)
print(prompt.messages[0]["content"])
show(Planner(llm, builder).plan(profile))
validate_plan({"candidate_patterns": ["火氣大"], "queries": [{"kb": "A", "q": "舌"}], "needs": ["護肝"]}, builder.patterns, builder.needs)
```

同一隻貓，離線和 Gemini 的規劃：

| | 離線 | Gemini（`gemini-3.6-flash`） |
| --- | --- | --- |
| 證型 | 脾虛濕盛、氣血兩虛 | 脾陽虛、脾氣虛、寒濕困脾 |
| 問句 A | 舌體偏淡白（舌中段）、白色覆蓋層（舌中段） 對應證型與臟腑 | 貓舌頭淡白有白苔、食慾減少、大便偏軟與怕冷之證型辨析 |
| 問句 A | 貓 脾虛濕盛 症狀 病機 | 貓精神減少、喜溫怕冷、便軟之脾陽虛與臟腑症狀 |
| 問句 B | 貓 脾虛濕盛 食療原則 宜忌食材 | 貓脾陽虛食療原則與溫中健脾宜忌食材 |
| 問句 B | 氣血兩虛 食療 食材 | 貓脾虛便軟且家禽過敏之飲食調理與食材選擇 |
| 需求標籤 | 腸胃敏感、皮膚毛髮、高齡 | 腸胃敏感、皮膚毛髮 |

最後一行故意給錯的規劃，會列出三個錯：

```text
['candidate_patterns 不在證型清單中：火氣大', 'queries 至少要有 1 句查 B', 'needs 不在需求標籤清單中：護肝']
```

**怎樣算正常**：證型和標籤都在清單內（39 個證型、9 個標籤），問句有提到這隻貓的主要狀況。檢查沒過時，程式會附上錯誤再問一次，還是不行就刪掉錯的部分。

### P5 檢索

拿問句去知識庫找段落。

- **上一步 → 下一步**：P4 → P7
- **函式**：`retriever.retrieve(queries, top_n)`；`pipe._retrieve(profile, queries)` 多做一步，去掉只適用另一個物種的段落。網站實際用的是後者
- **輸入**：`[{"kb": "A" 或 "B", "q": "問句"}]`。A 是中獸醫理論，B 是飲食與保健
- **輸出**：段落清單，每段有 `chunk_id`、`score`、`section`、`text`、`patterns`、`species`、`source`
- **要不要金鑰**：關鍵字不用，向量要

```python
ask = lambda r, kb, q, n=5: print(*[line(c) for c in r.retrieve([{"kb": kb, "q": q}], top_n=n)], sep="\n")
ask(fake, "B", "狗 太胖 怎麼減重")
print(*[line(c) for c in pipe._retrieve(profile, plan["queries"])], sep="\n")
```

第一個指令的結果：

```text
0.6923 B-applied-010  dog/cat  成長期 > 幼犬幼貓長得對不對、結紮後怎麼防胖
0.6923 B-applied-016  dog/cat  肥胖 > 減重要多久、減不下來和一直討吃怎麼辦
0.6154 B-applied-033  dog/cat  糖尿病 > 碳水是貓糖尿病的元兇嗎？以及確診後怎麼調整
0.6154 B-applied-034  dog/cat  高血脂 > 低脂飲食怎麼選、低脂零食，以及一直討吃的內分泌病
0.5385 B-applied-013  dog/cat  自製飲食 > 怎麼檢查一份自製食譜
```

改用向量檢索。索引只要建一次，免費版約 5 分鐘，在 PowerShell 執行：

```powershell
$env:PYTHONPATH="src;viewer"; python -m petrag.indexing.build_index --config config.example.yaml
```

再回到 Python，貼上開場和上面的 `ask`，然後：

```python
cfg["retrieval"]["impl"] = "chroma"; vec = make_retriever(cfg)
ask(vec, "B", "狗 太胖 怎麼減重")
```

```text
0.7673 B-case-022     dog/cat  肥胖 > 飼主習慣與運動
0.7653 B-applied2-006 dog/cat  肥胖 > 減重後很容易復胖，預防要從幼年開始
0.7513 B-case-020     dog/cat  肥胖 > 減重的目標與熱量
0.7495 B-case-021     dog/cat  肥胖 > 減重飲食的組成
0.7440 B-applied-016  dog/cat  肥胖 > 減重要多久、減不下來和一直討吃怎麼辦
```

**怎樣算正常**：看 `section` 和問句是不是同一件事，不要只看分數。上面的向量結果 5 段都在講肥胖，關鍵字只有 2 段和體重有關。兩種檢索的分數算法不同，不能互相比較。結果不好時，照第 5 節一步步找原因。

### P6 商品篩選

從 71 項法國皇家商品挑出候選，不用 LLM。

- **上一步 → 下一步**：P4 的 `needs`，加上 P1 的物種、年齡、體重、過敏原 → P7
- **函式**：`ProductFilter(products).filter(profile, needs, limit=8)`，在 `src/petrag/product_filter.py`
- **輸入**：PetProfile、需求標籤
- **輸出**：最多 8 個商品，依分數排序
- **要不要金鑰**：不用

```python
want = ["腸胃敏感", "高齡"]
print(*[f'{needs_score(p, set(want))} {p["product_id"]} {p["name"]}' for p in pipe.product_filter.filter(profile, want)], sep="\n")
```

```text
3 RC-C-1305 IN+7W 室內熟齡貓主食濕糧
2 RC-C-4076 S33W 腸胃保健貓主食濕糧
2 RC-C-1613 AIRLIFT 腸胃保健成貓主食罐
2 RC-C-4083 F+7W 理想體態貓7+歲主食濕糧
1 RC-C-4158 IH34W 有效化毛貓主食濕糧
0 RC-C-1606 AIRLIFT 體重控制成貓主食罐
0 RC-C-1607 AIRLIFT 貪嘴成貓主食罐
0 RC-C-4071 HS33W 亮毛貓主食濕糧
```

**怎樣算正常**：沒有狗糧、幼貓糧、11 歲以上的老貓糧，也沒有確定含家禽的商品。分數 0 的是補滿 8 個用的，最後會不會推薦由 P8 決定。某個商品為什麼沒出現，見第 5 節最後。

### P7＋P8 第二次 prompt 與寫報告

把寵物資料、段落、候選商品組在一起，請 LLM 寫報告。

- **上一步 → 下一步**：P5、P6 → P9
- **函式**：`mask_chunks(chunks, allergies)` 先遮住過敏食材；`builder.build("generate", ...)` 組 prompt；`Generator(llm, builder).generate(profile, chunks, products)` 組好並呼叫
- **輸入**：PetProfile、段落、候選商品
- **輸出**：`health_status`（摘要、證型）、`diet_advice`、`products`、`warnings`。每個證型和建議都要附上段落 ID
- **要不要金鑰**：看 prompt 不用；真的寫報告要，用 1 次

```python
shown = mask_chunks(chunks, profile["owner_report"]["allergies"])
prompt = builder.build("generate", profile=profile, chunks=shown, products=picked)
print(prompt.messages[0]["content"])
show(Generator(llm, builder).generate(profile, shown, picked))
poultry = next(c for c in fake.chunks if c["chunk_id"] == "B-wynn-010")
print(mask_chunks([poultry], ["家禽"])[0]["text"][:70])
```

prompt 依序是【寵物資料】、【參考段落】、【候選商品】。最後一行是遮住過敏食材後的段落：

```text
書中中醫食療表的（過敏原，已隱藏）與蛋（摘要）：
- （過敏原，已隱藏）：甘、溫，入脾胃；補氣血、補腎精，用於氣虛、虛弱消瘦、水腫、頻尿。實
```

Gemini 寫的報告（節錄）：

```text
"patterns": [{ "name": "脾陽虛", "confidence": "高",
  "evidence": ["糞便偏軟", "最近比較怕冷且常在陽光下或溫暖處休息", "舌體偏淡白"],
  "sources": ["A-wynn-032", "A-wynn-028"] }]
"diet_advice": [{ "advice": "可適量提供溫熱性食材如羊肉、鹿肉，或搭配白米、南瓜等溫和食材。",
  "sources": ["B-wynn-011", "B-xie-001"] }, ...]
"products": [{ "product_id": "RC-C-4076", "reason": "對應貓咪糞便偏軟的情況..." }, ...]
```

**怎樣算正常**：`evidence` 都找得到對應的飼主回答或照片徵狀；飲食建議沒有雞、鴨；商品都在 `picked` 裡。想知道建議有沒有根據，拿 `sources` 的 ID 回去看段落原文。

### P9 輸出檢查

用程式檢查 LLM 寫的報告，不靠 LLM 自己遵守。

- **上一步 → 下一步**：P8 → 通過就到 P10，不通過就回 P7 重寫一次
- **函式**：`validate` 列錯誤，`sanitize` 刪掉錯的部分，`finalize` 補上提醒、商品名稱和連結。在 `src/petrag/output_guard.py`
- **輸入**：報告、段落、候選商品、PetProfile
- **輸出**：`validate` 回傳錯誤清單，空的代表通過；另外兩個回傳報告
- **要不要金鑰**：不用

```python
output_guard.validate(result, chunks, picked, profile, builder.patterns)
bad = json.loads(json.dumps(result))
bad["diet_advice"][0]["advice"] = "可以吃雞胸肉"
bad["products"][0]["product_id"] = "RC-C-9999"
bad["health_status"]["patterns"][0]["sources"] = ["A-xxx-001"]
print(*output_guard.validate(bad, chunks, picked, profile, builder.patterns), sep="\n")
fixed = output_guard.sanitize(bad, chunks, picked, profile, builder.patterns)
len(fixed["health_status"]["patterns"]), len(fixed["diet_advice"]), len(fixed["products"])
show(output_guard.finalize(fixed, picked, profile)["warnings"])
```

```text
[]
證型「脾虛濕盛」 引用了不在參考段落中的 chunk_id：A-xxx-001
第 1 條飲食建議提到過敏食材（雞胸肉）：改用同一段落的其他食材，沒有就刪掉這一條。連「避開」也不要寫，系統會另外提醒飼主
product_id RC-C-9999 不在候選商品內
(1, 0, 1)
[
  "症狀持續或加重請就醫。",
  "飼主填寫對家禽過敏，請不要餵食這些或同類的食材。"
]
```

**怎樣算正常**：原本的報告沒有錯；故意改壞的三個地方都抓到；`sanitize` 後各刪掉一個。它只檢查格式、引用、商品和過敏食材，不會判斷建議寫得好不好，這要人看。

### P10 轉成純文字

把報告轉成夥伴網頁顯示的文字。

- **上一步 → 下一步**：P9，或 P2 的就醫建議 → 送回 Node，顯示在網頁
- **函式**：`report_text(report)`，在 `src/petrag/handoff/report_text.py`
- **輸入**：`{"result": 報告, "data_notes": 限制說明}`
- **輸出**：一段文字，最多 20000 字
- **要不要金鑰**：不用

```python
print(report_text({"result": pipe.run(profile), "data_notes": data_notes(pkg, profile)}))
print(report_text({"result": pipe.run(say("昨天吃了巧克力")), "data_notes": []}))
```

**怎樣算正常**：第一份依序有【健康狀態】【飲食建議】【推薦商品】【注意事項】【這份報告的限制】【建議近期安排看診】。第二份只有【建議盡快就醫】，沒有飲食建議和商品。`say` 在 P2，沒貼過要先貼。

## 4. 整條流程測試

### 只跑 Python，從資料包到報告

`Pipeline.run(profile)` 把 P2 到 P9 一次跑完，網站用的就是它。

```python
out = pipe.run(profile)
out["status"], out["debug"]["plan"]["needs"], out["debug"]["guard_errors"]
print(*[c["chunk_id"] + " " + c["section"] for c in out["sources"]], sep="\n")
```

| `status` | 意思 |
| --- | --- |
| `ok` | 有完整報告 |
| `referral` | 被 P2 攔下，只有就醫建議 |
| `error` | LLM 或檢索失敗，原因在 `message` |

`debug` 有規劃、候選商品和檢查結果，報告怪怪的時候先看這裡。用真的 Gemini 跑一次（至少用 2 次，這隻貓實測 140 秒）：

```python
real = Pipeline(make_llm(cfg["llm"]), fake, products).run(profile)
print(report_text({"result": real, "data_notes": data_notes(pkg, profile)}))
```

### 兩個服務一起跑，從網頁到報告

開兩個 PowerShell 視窗，各執行一個，都不要關：

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/run_handoff.py --offline
```

```powershell
npm.cmd start
```

打開 <http://127.0.0.1:8766/>，填問卷、拍照、送出。要填什麼、該看到什麼，照 [acceptance.md](acceptance.md) 的表格做。想用 Gemini 就拿掉 `--offline`。

送出一次後，兩邊依序做這些事：

| 順序 | 方向 | 內容 |
| --- | --- | --- |
| 1 | Node → Python | `POST /api/health-advice-requests`，只有請求 ID。Python 視窗出現 `202` |
| 2 | Python → Node | `GET /api/health-advice-requests/<ID>`，取回資料包 |
| 3 | Python | 跑 P1 到 P10 |
| 4 | Python → Node | `POST /api/health-advice-requests/<ID>/status`，送狀態和純文字報告 |

想看報告的原始 JSON（包含 `debug`），在貼過「Python 開場」的視窗讀最近一筆：

```python
import sqlite3
row = sqlite3.connect("data/petrag.sqlite").execute("SELECT id, status, report_json FROM advice_jobs ORDER BY created_at DESC LIMIT 1").fetchone()
row[0], row[1]
show(json.loads(row[2] or "{}"))
```

`row[0]` 是請求 ID，用瀏覽器開 `http://127.0.0.1:8767/api/health-advice-requests/<ID>/report` 也看得到同一份。要先從網頁送出過一次，不然 `row` 是空的。完整的接口說明在 [docs/HEALTH-ADVICE.md](../spec/health-advice.md)。

### 一次跑多隻寵物

```powershell
python scripts/eval_llm.py --offline
python scripts/eval_retrieval.py --impl fake
```

第一個跑 `data/pets/` 的每一隻，拿掉 `--offline` 就用 Gemini（兩隻正常的寵物約用 4 次）。第二個跑 8 組固定問句，輸出 `results.csv`，`relevant` 欄留給人工填 1 或 0。結果都在 `eval_runs/`，不會進 Git。

### 自動測試

改完程式先跑對應的那一個，要合併前再跑全部。都不用金鑰。

| 模組 | 指令 | 目前結果 |
| --- | --- | --- |
| N1、N2 | `node --test test/images.test.mjs test/vision.test.mjs` | 10 個通過 |
| N3 | `node --test test/intake.test.mjs test/questionnaire.test.mjs` | 11 個通過 |
| N4、送出 | `node --test test/health-advice-flow.test.mjs` | 17 個通過 |
| P1 | `pytest -q tests/test_session_package.py` | 46 個通過 |
| P2 | `pytest -q tests/test_red_flags.py` | 201 個通過 |
| P3、P4 | `pytest -q tests/test_prompt_builder.py tests/test_planner.py` | 26 個通過，1 個略過 |
| P5 | `pytest -q tests/test_retrieval.py` | 17 個通過 |
| P6 | `pytest -q tests/test_product_filter.py` | 51 個通過 |
| P7、P9 | `pytest -q tests/test_food_allergens.py tests/test_output_guard.py` | 41 個通過 |
| 整條、交接 | `pytest -q tests/test_pipeline.py tests/test_handoff.py` | 37 個通過 |
| 全部 Python | `pytest -q` | 492 個通過，1 個略過 |
| 全部 Node | `npm.cmd test` | 109 個通過 |

## 5. 補充：結果不好時，怎麼找原因

### 分數怎麼算

| | 關鍵字 | 向量 |
| --- | --- | --- |
| 算法 | 問句拆成單字和相鄰兩字，看幾成出現在段落裡 | 問句和段落各轉成 768 個數字，比方向有多接近 |
| 加分 | 問句裡直接寫出該段標註的證型，加 0.3，最高 1.0 | 沒有 |
| 看得懂同義詞嗎 | 不行，「太胖」對不到「肥胖」 | 可以 |
| 常見毛病 | 單字碰巧相同就得分；證型加分把無關的段落推上去 | 分數都很接近，差 0.01 也會換名次 |

兩種都一樣的後半段：每句問句各取前 5 段，合併後去掉重複（留最高分），去掉別的物種，再取前 8 段。A 和 B 各保留至少 2 段。

### 五個步驟

用上面 Gemini 的真實問句當例子。先貼「Python 開場」、P5 的 `ask`，再貼這段：

```python
from petrag.embedding.hashing import tokens
qs = [{"kb": "A", "q": "貓舌頭淡白有白苔、食慾減少、大便偏軟與怕冷之證型辨析"}, {"kb": "A", "q": "貓精神減少、喜溫怕冷、便軟之脾陽虛與臟腑症狀"}, {"kb": "B", "q": "貓脾陽虛食療原則與溫中健脾宜忌食材"}, {"kb": "B", "q": "貓脾虛便軟且家禽過敏之飲食調理與食材選擇"}]
chunk = lambda cid: next(c for c in fake.chunks if c["chunk_id"] == cid)
bag = lambda c: set(tokens(c["section"] + " " + c["text"] + " " + " ".join(c.get("patterns", []))))
why = lambda q, cid: print(f'{len(set(tokens(q)) & bag(chunk(cid)))}/{len(set(tokens(q)))}', "加分：", [p for p in chunk(cid).get("patterns", []) if p in q], "\n命中：", *sorted(set(tokens(q)) & bag(chunk(cid))), "\n沒中：", *sorted(set(tokens(q)) - bag(chunk(cid))))
```

**第 1 步：看最後 8 段，圈出不相關的。**

```python
print(*[line(c) for c in pipe._retrieve(profile, qs)], sep="\n")
```

```text
0.7516 B-wynn-011     dog/cat  食材性味 > 紅肉與內臟
0.7103 A-wynn-032     dog/cat  消化 > 小腸性腹瀉的中醫類型
0.6846 A-wynn-043     dog/cat  肝臟 > 腹水、肝性腦病與貓脂肪肝的中醫觀點
0.6333 A-wynn-028     dog/cat  問診 > 食慾、口渴、冷熱、睡眠與情緒
0.6333 A-wynn-033     dog/cat  消化 > 嘔吐的中醫類型
0.5581 B-xie-001      dog/cat  陰陽 > 偏陽與偏陰動物的環境與飲食
0.4211 B-case-007     dog/cat  皮膚營養 > 排除飲食的選擇與長期管理
0.4130 A-wynn-073     dog/cat  生殖 > 陰道分泌物（帶下）的中醫類型
```

這隻貓是怕冷、軟便、舌淡白。`A-wynn-043`（腹水、肝性腦病）和 `A-wynn-073`（陰道分泌物）不相關，接著查它們怎麼進來的。

**第 2 步：一句一句查，找出是哪一句帶進來的。**

```python
_ = [(print("##", q["kb"], q["q"]), ask(fake, q["kb"], q["q"])) for q in qs]
```

`A-wynn-073` 來自第 1 句，0.4130，和第一名同分。`A-wynn-043` 來自第 2 句，0.6846，排第二。如果每一句帶回來的都不對，先懷疑問句：回 P3＋P4 看問句有沒有寫到重點。

**第 3 步：看分數是怎麼來的。**

```python
why(qs[0]["q"], "A-wynn-073")
why(qs[1]["q"], "A-wynn-043")
```

```text
19/46 加分： []
命中： 便 偏 冷 型 大 少 怕 怕冷 慾 有 淡 白 舌 苔 證 貓 軟 食 食慾
沒中： 之 之證 便偏 偏軟 冷之 型辨 大便 少大 慾減 有白 析 淡白 減 減少 白有 白苔 與 與怕 舌頭 苔食 證型 貓舌 軟與 辨 辨析 頭 頭淡
15/39 加分： ['脾陽虛']
命中： 之 冷 喜 怕 怕冷 神 脾 脾陽 臟 與 虛 貓 軟 陽 陽虛
沒中： 之脾 便 便軟 冷便 喜溫 少 少喜 減 減少 溫 溫怕 狀 症 症狀 神減 精 精神 腑 腑症 臟腑 與臟 虛與 貓精 軟之
```

- `A-wynn-073` 沒有加分，但中的多半是「冷、淡、白、便」這類單字，不是同一件事。
- `A-wynn-043` 字面只中 39 分之 15（0.3846），因為問句寫了「脾陽虛」，加 0.3 才到 0.6846。

問句越長，沒中的字越多，正確段落的分數也會被拉低。這是關鍵字檢索的限制，改問句幫助有限。

**第 4 步：該出現的段落沒出現時，看它在哪裡被丟掉。**

```python
raw = fake.retrieve(qs, top_n=24)
kept = [c["chunk_id"] for c in pipe._retrieve(profile, qs)]
print(len(raw), *[line(c) + ("" if c["chunk_id"] in kept else "  ← 丟掉") for c in raw], sep="\n")
```

```text
19
0.7516 B-wynn-011     dog/cat  食材性味 > 紅肉與內臟
0.7103 A-wynn-032     dog/cat  消化 > 小腸性腹瀉的中醫類型
0.6846 A-wynn-043     dog/cat  肝臟 > 腹水、肝性腦病與貓脂肪肝的中醫觀點
0.6590 A-osa-001      dog      證型與舌脈對照 > 虛證（陰虛、氣虛、陽虛）  ← 丟掉
0.6333 A-wynn-028     dog/cat  問診 > 食慾、口渴、冷熱、睡眠與情緒
0.6333 A-wynn-033     dog/cat  消化 > 嘔吐的中醫類型
0.5903 B-osa-002      dog      依作用分類的食材 > 滋陰、溫陽  ← 丟掉
0.5581 B-xie-001      dog/cat  陰陽 > 偏陽與偏陰動物的環境與飲食
0.4211 B-case-007     dog/cat  皮膚營養 > 排除飲食的選擇與長期管理
0.4130 A-wynn-073     dog/cat  生殖 > 陰道分泌物（帶下）的中醫類型
0.3913 A-wynn-037     dog/cat  內分泌 > 糖尿病：陰虛說與濕熱說  ← 丟掉
...（後面 8 段也都丟掉）
```

在 `raw` 裡但被丟掉，看物種欄：只有 `dog` 是物種不符，其他是名次在 8 名以外。連 `raw` 都沒有，代表它在每一句都排不進前 5。

**第 5 步：換向量檢索比一次，並看想要的段落排第幾。** 先照 P5 建好索引和 `vec`：

```python
print(*[line(c) for c in Pipeline(llm, vec, products)._retrieve(profile, qs)], sep="\n")
rank = lambda kb, q, cid: next((i, round(score, 4)) for i, (c, score) in enumerate(vec.store.search(vec.embedder.embed([q], "query")[0], k=376, where={"kb": kb}), 1) if c["chunk_id"] == cid)
rank("A", qs[0]["q"], "A-wynn-073"), rank("A", qs[1]["q"], "A-wynn-043")
```

```text
0.7971 A-wynn-022     dog/cat  病理總論 > 脾虛的各種表現
0.7899 B-xie-004      dog/cat  五行體質 > 土型的飲食
0.7753 A-xie-007      cat      五行體質 > 土型貓的案例
0.7645 B-wynn-001     dog/cat  皮膚病食療 > 濕熱型的飲食方向
0.7638 B-wynn-007     dog/cat  自製飲食 > 低敏飲食的食材類型
0.7573 A-wynn-011     cat      泌尿 > 慢性腎病：腎火與脾胃的比喻
0.7571 A-wynn-043     dog/cat  肝臟 > 腹水、肝性腦病與貓脂肪肝的中醫觀點
0.7523 A-wynn-014     dog/cat  總論 > 狗多血虛，貓多脾虛生濕
((28, 0.6975), (4, 0.7571))
```

陰道分泌物掉到第 28 名，不會再進來；前面換成「脾虛的各種表現」和「土型的飲食」。但腹水那段在第 2 句仍排第 4，所以向量也不是全對，還是要人看。

### 看到的狀況和該改的地方

| 狀況 | 可能的原因 | 先看哪裡 |
| --- | --- | --- |
| 每一句都查歪 | 問句沒寫到重點，或證型方向就錯了 | P3＋P4 的 `plan`，再往前看 P1 的 `profile` 有沒有漏資料 |
| 問句對，關鍵字查歪，向量正常 | 用字不同 | 正式使用改向量檢索 |
| 問句對，兩種都查不到 | 知識庫沒有這個主題，或那一段寫太長、混了好幾件事 | 用下面的指令搜原文 |
| 段落對，但只適用另一個物種 | 段落的 `species` 標記 | `data/kb/` 的來源檔 |
| 8 段都對，報告還是怪 | 問題在 LLM，不在檢索 | P7 的 prompt、P9 的 `guard_errors` |

搜知識庫有沒有某個詞：

```python
print(*[c["chunk_id"] + " " + c["section"] for c in fake.chunks if "怕冷" in c["text"]], sep="\n")
```

### 某個商品為什麼沒出現

先看它在哪一關被排除，再看分數。主打需求中一個 2 分，附帶需求中一個 1 分。

```python
pet, allergies = profile["pet"], profile["owner_report"].get("allergies", [])
stage = life_stage(pet["species"], pet.get("age_years"), pet.get("weight_kg"))
why_out = lambda p: [text for bad, text in [(p["species"] != pet["species"], "物種不符"), (stage and stage not in p["life_stage"], "年齡層不符"), ((min_age_years(p) or 0) > pet.get("age_years", 99), "還沒到商品標示的歲數"), (product_allergy_problems(p, allergies), "、".join(product_allergy_problems(p, allergies)))] if bad] or ["通過"]
print(*[(pid, pipe.product_filter.by_id[pid]["name"], why_out(pipe.product_filter.by_id[pid]), needs_score(pipe.product_filter.by_id[pid], set(plan["needs"]))) for pid in ["RC-C-2521", "RC-C-4082", "RC-C-4157"]], sep="\n")
```

```text
('RC-C-2521', 'S33 腸胃敏感成貓專用乾糧', ['含有家禽'], 2)
('RC-C-4082', 'FHNW 11歲老貓主食濕糧A30+11W', ['還沒到商品標示的歲數'], 4)
('RC-C-4157', 'UC33W 泌尿道保健貓主食濕糧', ['通過'], 0)
```

「通過」但沒進候選，是因為分數不夠，排在 8 名以外。這個小工具沒有檢查狗的體型和年齡上限，測狗時要另外看 `size` 和 `max_age_years`。

常見的情況是需求標籤挑錯。離線規劃只看關鍵字，這隻貓因為「抓癢」「短毛貓」被標成「皮膚毛髮」。

## 6. 常見錯誤

| 看到的訊息或狀況 | 原因 | 怎麼做 |
| --- | --- | --- |
| `Activate.ps1`「已停用指令碼執行」或 `running scripts is disabled` | PowerShell 預設不准執行腳本 | 先執行 `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`，只影響這個視窗 |
| `Activate.ps1`「無法辨識」或 `is not recognized` | 不在 repo 根目錄，或還沒建 `.venv` | `cd` 到 repo，或先執行 `python -m venv .venv`。前面的 `.\` 不能省 |
| `npm.ps1` 無法載入 | 同樣是腳本限制 | 改用 `npm.cmd` |
| 打開 8767 只看到「找不到指定的健康建議請求。」 | 8767 是 Python 服務，沒有網頁 | 改開 <http://127.0.0.1:8766/> |
| 網頁顯示送不到健康建議服務 | Python 服務沒開 | 執行 `python scripts/run_handoff.py --offline` |
| `EADDRINUSE` 或 `Address already in use` | 同一個服務已經開著 | 到舊視窗按 Ctrl+C，再重開 |
| `No module named 'petrag'` 或 `'demo_backend'` | 沒設 `PYTHONPATH` | 先 `exit()`，執行 `$env:PYTHONPATH="src;viewer"` 再進 `python` |
| `No module named 'yaml'` | 沒進虛擬環境 | 執行 `Activate.ps1`，確認前面有 `(.venv)` |
| 找不到 `data/test-package.json` | 還沒做測試用的貓，或不在 repo 根目錄 | 跑一次「Node 開場」 |
| `SyntaxError` | 把 PowerShell 指令貼進 `>>>`，或反過來 | 看提示符號：`PS` 是 PowerShell，`>>>` 是 Python，`>` 是 Node |
| `NameError: name 'ask' is not defined` | 重開 Python 後變數都不見了 | 重貼「Python 開場」，再貼該模組的指令 |
| `ProfileError: 缺少物種` | 資料包是舊版問卷，例如 `contracts/examples/session-package.json` | 用 `data/test-package.json` |
| `RetrievalError: 找不到索引` | 還沒建向量索引，或換過 embedding 模型 | 照 P5 建索引 |
| `LLMError: 找不到 GEMINI_API_KEY` | `.env` 沒有填金鑰 | 填好後重開 Python |
| 改了 `.env` 的模型卻沒有變 | 模型改在 `config.yaml` 設定，`.env` 只放金鑰 | 調養分析改 `llm.model`，照片改 `vision.gemini_model`，再重新啟動 |
| 429 | 免費版次數用完，或一分鐘內送太多 | 每日額度等下午 4 點；建索引會自己等 |
| 503、504 | Gemini 忙碌 | 程式會自己重試，還是失敗就晚點再試 |
