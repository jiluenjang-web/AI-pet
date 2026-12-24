# 知識庫 A、B（甲）

這裡是建索引用的原始內容，全部是**自行改寫的繁體中文摘要**，每段都註明出處。書籍或文章原文只放 `data/raw/`（不進 git），供人工對照。

- `A/`：中獸醫理論，例如證型的表現、舌象、脈象。
- `B/`：飲食與保健，例如各證型的飲食方向、食材屬性、鮮食組合。

## 改了內容之後

改完 `.md` 要重新產生 `fixtures/chunks.jsonl`，否則 `tests/test_retrieval.py` 會失敗。

PowerShell：

```powershell
$env:PYTHONPATH="src"; python -m petrag.indexing.build_index --dry-run --dump fixtures/chunks.jsonl
```

Git Bash：

```bash
PYTHONPATH=src python -m petrag.indexing.build_index --dry-run --dump fixtures/chunks.jsonl
```

建真正的向量索引（需要 `.env` 裡的 `GEMINI_API_KEY`），把上面的 `--dry-run --dump fixtures/chunks.jsonl` 拿掉即可。

## 檔案格式

```markdown
---
code: ccd                        # chunk_id 的章節代碼，只用小寫英文和數字
source: 作者 (年). 篇名. 期刊. doi（繁中摘要）
url: https://...
license: CC BY 4.0；本檔為自行改寫的摘要
species: [dog]                   # 這個檔案每段的預設 species
lang: zh-TW
---

## 犬認知功能障礙 > 心脾氣虛 > 表現與舌脈
<!-- id: 002 | topics: 臟腑, 舌診 | patterns: 心脾氣虛 -->
正文……
```

- 一個 `##` 標題就是一段 Chunk，標題就是 `section`，用「 > 」分隔層級。
- `id` 必填，三位數字，和 `code` 組成 `chunk_id`，例如 `A-ccd-002`。**寫好就不要改**，乙的測試會用到。
- `topics` 只能用共用列舉值；`patterns` 只能用 `src/petrag/vocab/patterns.txt` 裡的證型。
- 正文建議 300–500 字，硬上限 800 字。

## 撰寫規則

1. **只寫出處裡有的內容**。自己補充的中醫理論，要另外找來源，不能掛在這篇文章名下。
2. **食物黑名單優先**。出處建議、但列在食物安全黑名單（v0.1 的 B01–B15，依據 ASPCA）的食材不收錄；生肉、生蛋一律改成煮熟，並在段落裡註明改了什麼。
3. 不收錄中藥材、保健品的建議；針灸與中藥只寫「由獸醫師執行」。
4. 涉及疾病的段落，寫明需要獸醫師診斷。

## 目前內容（v0.4，2026-12-25）

共 93 段（A 36、B 57）。

| 檔案 | 出處 | 物種 | 段數 | 證據類型 |
| --- | --- | --- | --- | --- |
| `A/ccd.md`、`B/ccd.md` | Nokay 2023，犬認知功能障礙的整合營養治療，AJTCVM 18(1):35–48 | 狗 | A 10、B 12 | 期刊回顧 |
| `A/summer.md`、`B/summer.md` | Basko 2009，以食療減輕夏季氣候壓力，AJTCVM 4(1):77–84 | 狗 | A 5、B 7 | 期刊回顧 |
| `A/cancer.md`、`B/cancer.md` | Nokay 2025，犬腫瘤的整合營養治療，AJTCVM 20(1):41–56 | 狗 | A 4、B 6 | 期刊回顧 |
| `A/osa.md`、`B/osa.md` | Kanemitsu 2023，骨肉瘤病犬 7 例回顧，AJTCVM 18(2):25–35 | 狗 | A 3、B 3 | 病例系列 |
| `A/xie.md`、`B/xie.md` | Xie & Preast 2013，TCVM Fundamental Principles 第 2 版，第 1–2 章 | 狗、貓 | A 9、B 6 | 教科書 |
| `B/wsava.md` | WSAVA 全球營養委員會：營養評估指引、挑選飼料指引、生肉飲食風險、成犬成貓熱量表 | 狗、貓 | B 4 | 國際獸醫指引 |
| `B/nrc.md` | 美國國家研究委員會（NRC）依 2006 年營養需求報告寫的狗、貓飼主手冊 | 狗、貓 | B 5 | 國家級營養標準 |
| `B/fediaf.md` | 歐洲寵物食品業聯合會（FEDIAF）2024 年營養指引 | 狗、貓 | B 2 | 產業營養標準 |
| `B/cornell.md` | 康乃爾大學貓健康中心：餵食、肥胖、下泌尿道 | 貓 | B 4 | 獸醫學院衛教 |
| `A/wuxing.md`、`B/wuxing.md`、`B/foods.md` | 五行寵物照護知識庫 v0.1（網站彙整，出處見 `sources/wuxing-v0.1.md`） | 狗、貓 | A 5、B 8 | 網路彙整，證據最弱 |

`A/wuxing.md`、`B/wuxing.md`、`B/foods.md` 是從 v0.1 的 JSON 轉出來的，要改內容請改原本的 JSON 再重新轉換，不要直接改這三個檔案。

## 依黑名單排除的項目（給審核者）

| 出處 | 排除的內容 | 依據 |
| --- | --- | --- |
| Nokay 2023 | 胡桃、杏仁、核桃、開心果 | B08 堅果 |
| Nokay 2023 | 優格、山羊奶或綿羊奶 | B09 乳製品 |
| Nokay 2023 | 檸檬、陳皮 | B14 柑橘類 |
| Nokay 2023 | 椰子油（Table 3、Table 4） | B15 椰子 |
| Nokay 2023 | 人參、甘草，以及 SAMe、銀杏等保健品 | 不收錄中藥材與保健品 |
| Basko 2009 | 生肉、生蛋（改成煮熟） | B10 生肉與生蛋 |
| Basko 2009 | 茅屋起司、牛奶、起司 | B09 乳製品 |
| Basko 2009 | 柳橙、椰子汁、酪梨 | B13、B14、B15 |
| Basko 2009 | 用綠茶浸泡牛腎的步驟 | B03 含咖啡因 |
| Basko 2009 | 鮮食範例裡的雞肝 | 和作者自己的夏季減少清單衝突 |
| Nokay 2025 | 檸檬、柑橘皮、杏仁、核桃、甘草、人參、紅花、菊花、桑葉、荷葉、大黃、冬青、櫻桃、李子、含椰子油的黃金糊 | B08、B14、B15，中藥材，以及有毒或含果核的項目 |
| Kanemitsu 2023 | 人參、甘草、蜂王乳、當歸、花粉、酪梨、椰子類、骨髓、櫻桃、肉荳蔻、大蒜、柳橙 | 中藥材與保健品，B05、B11、B13、B14、B15，以及有毒的項目 |
| Xie 2013 | 柑橘類、大蒜、胡椒 | B05、B14，胡椒不確定是哪一種 |
| Eaton 2024（AJTCVM 121506） | 整篇未收錄 | 內容是馬的皮膚過敏，不適用貓狗 |

## 待審核

- [ ] 全部段落狀態是「待獸醫審核」。
- [ ] WSAVA、FEDIAF、NRC 的文件都有著作權：WSAVA 要求重製前先填申請表，FEDIAF 不可商業使用。我們只放改寫的重點並註明出處；比賽作品若要直接引用圖表，要先取得授權。
- [ ] `A-osa-001`、`A-osa-002`：原文只寫到「陰虛」「氣虛」這一層，我們用通用證型標註，並另外標上最接近的臟腑證型（例如氣虛也標脾氣虛），需要獸醫師確認對應是否合理。
- [ ] `A/xie.md`、`B/xie.md`：教科書有版權，這裡只放改寫的摘要；提案引用時寫書目，不要附原書內容。
- [ ] 腫瘤相關段落（`cancer`、`osa`）只能當證型和食材的參考，系統輸出不能出現任何與腫瘤治療有關的說法。
- [ ] `B-summer-002`、`B-summer-003`：原文 Table 1 的欄位在擷取時有重疊，食材的涼、平、滋潤分類要對照原文 PDF 再確認一次。
- [ ] Nokay 2023 的文章頁標示 CC BY 4.0，PDF 內頁卻寫 All Rights Reserved。我們只放改寫的摘要並註明出處，但提案引用前最好再確認一次授權。
