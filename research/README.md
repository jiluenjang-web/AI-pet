# 研究資料管理

更新：2026-12-10。狀態：來源及參考照片管理規則；資料不是已標註的診斷訓練集。

| 位置 | 用途 | Git 政策 |
| --- | --- | --- |
| [vision/sources/index.md](vision/sources/index.md) | 文獻 metadata、摘要、研究候選與讀取範圍 | 只追蹤 index.md |
| [vision/photos/index.md](vision/photos/index.md) | 正式選入／候選照片、署名、授權與限制 | 只追蹤 index.md |
| vision/tools/ | 本機蒐集與整理腳本 | 留本機，不自動納入 Git |

原 HTML、圖片、manifest、拼圖、工具和研究問卷草案留本機；新 clone 不保證取得這些附件。索引內本機連結在只有 Git 內容的 checkout 可能無檔案，不能因此宣稱已下載或改填成功。

## 研究候選與採用特徵不同

來源 index 保留當時二十項研究候選；使用者後來移除 deep_red_tongue，目前正式輸出是十九項。當前採用清單與操作定義見 [FEATURES](../doc/spec/features.md)，不要改寫歷史研究來假裝二十項從未存在。

來源中的疾病或證候解讀不等於視覺輸出標籤。把資料整理成規格後才落實到提示詞、契約與測試，不在每次照片分析時重新搜尋文獻。

## 來源與照片

每筆來源保留穩定 ID、原網址、作者／機構、讀取範圍、摘要與限制。未取得全文或下載失敗必須如實記錄，公開可讀不等於可訓練或再散布。

照片 index 明確區分正式選入、候選與拼圖，保留原頁、作者、授權和是否經人工推定側別。左右推定不是醫學真值；不同來源照片也可能是同一動物，不保證個體獨立。沒有病史與專業標註，不給疾病、證型或健康正常的真值。

## 本機工具

collect-sources.py 與 build-source-entries.py 讀寫 sources；collect-photos.py、collect-extra-photos.py、finalize-photos.py 讀寫 photos。腳本名稱以 [目錄遷移](../doc/history/records/folder-migration-2026-12-10.md) 為準。重新執行可能下載或改寫索引，不能為了驗證文件而自動執行。

本機 questionnaire-v0.1.md 是研究草案；正式問卷設計已暫停，不直接載入產品題庫。歷史附件不因文件整理而刪改。
