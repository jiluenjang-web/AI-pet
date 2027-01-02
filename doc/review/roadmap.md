# 還沒決定、還沒做的事

只放未完成的項目。做完或決定後，從這裡拿掉，並更新對應的規格和 [decisions.md](../core/decisions.md)。

## 等專業審閱

| 項目 | 在哪裡 |
| --- | --- |
| 知識庫全部段落 | `data/kb/`，見 [說明](../../data/kb/README.md) |
| 就醫規則中「我們的判斷」，以及可能的問題對照表 | [vet-rules.md](../spec/vet-rules.md#待獸醫系確認) |
| 症狀與依據對照表 | [symptom-evidence.md](symptom-evidence.md) |
| 證型的白話解釋 | `src/health-advice/pattern-notes.mjs` |
| 問卷題目、選項和追問的觸發條件 | [questionnaire.md](../spec/questionnaire.md) |
| 眼睛、舌頭特徵的定義 | [features.md](../spec/features.md) |

## 要人決定

| 問題 | 說明 |
| --- | --- |
| 遠端部署用哪台電腦、給誰連 | 決定要用 Serve 還是 Funnel，見 [deploy.md](../guide/deploy.md) |
| 純文字報告的近期看診提醒要不要也移到最上面 | 報告頁已經在最上面，純文字版（`report_text.py`）還在最後 |
| 舌頭照片看到出血，要不要直接提示立刻就醫 | 目前只交給 LLM 判斷，要先問獸醫系 |
| 排尿題要不要加「反覆進出貓砂盆但尿量少」 | 獸醫系列為立刻就醫，目前只能從飼主文字看出來 |

## 還沒做

- **照片辨識效果評估**：還沒有用有標註的真實犬貓照片測過準確率。需要標註照片、顏色基準、天然色素與犬貓差異，以及標註者一致性。
- **照片提示詞**：除了舌體偏紅，還沒有逐項放入 [features.md](../spec/features.md) 的全部定義和排除條件。
- **左右眼的追問分不出來**：資料包裡只有題目代碼，兩眼都有問時不知道是哪一眼。
- **遠端部署需要的程式修改**：見 [deploy.md](../guide/deploy.md#開放前要處理的事)。
- **自動測試**：repo 沒有設定 GitHub Actions，要靠開 PR 的人自己跑。
- **帳號、跨裝置同步和自動備份**：目前都沒有。
