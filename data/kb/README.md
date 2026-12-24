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

## 目前內容（v0.1，2026-12-25）

| 檔案 | 出處 | 段數 |
| --- | --- | --- |
| `A/ccd.md`、`B/ccd.md` | Nokay 2023，犬認知功能障礙的整合營養治療，AJTCVM 18(1):35–48 | A 10、B 12 |
| `A/summer.md`、`B/summer.md` | Basko 2009，以食療減輕夏季氣候壓力，AJTCVM 4(1):77–84 | A 5、B 7 |

兩篇都只談狗，所以目前**沒有貓的段落**。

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

## 待審核

- [ ] 全部段落狀態是「待獸醫審核」。
- [ ] `B-summer-002`、`B-summer-003`：原文 Table 1 的欄位在擷取時有重疊，食材的涼、平、滋潤分類要對照原文 PDF 再確認一次。
- [ ] Nokay 2023 的文章頁標示 CC BY 4.0，PDF 內頁卻寫 All Rights Reserved。我們只放改寫的摘要並註明出處，但提案引用前最好再確認一次授權。
