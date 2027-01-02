# 遠端部署：git 加 Tailscale

用一台一直開著的電腦跑兩個服務，用 git 更新，再由 Tailscale 給一個 `https://電腦名稱.tailnet名稱.ts.net` 網址，讓其他人連進來。

> **現在的程式還不能直接這樣用。** 從 Tailscale 網址開得了頁面，但不能建立檢查、填答或送出，會回 403。要先改下表的第一項。
> 這一份是計劃，還沒有真的部署過。用哪台電腦、給誰連，也還沒決定；步驟先以 Windows 寫。

只在自己的電腦使用，看 [README](../../README.md#怎麼部署) 就好。

## 先選 Serve 還是 Funnel

| | Serve | Funnel |
| --- | --- | --- |
| 誰能連 | 只有同一個 tailnet（Tailscale 的私人網路）的人 | 知道網址的任何人 |
| 對方要做什麼 | 加入 tailnet 並登入 Tailscale | 直接開網址 |
| 能不能知道是誰 | 可以，會附上登入者資訊 | 不行 |
| 要先開的設定 | MagicDNS、HTTPS 憑證 | 另外要開 Funnel 權限；對外只能用 443、8443、10000 |
| 適合 | 隊友測試 | 短時間展示給外人看 |

建議先用 Serve。要給外人看時才開 Funnel，展示完就關掉。

## 開放前要處理的事

這些都需要改程式，還沒有做。

| 問題 | 影響 | 處理方式 | Serve 前 | Funnel 前 |
| --- | --- | --- | --- | --- |
| Node 只接受 `http://` 的同站來源（`src/server.mjs` 檢查 `origin` 的那一行） | 從 Tailscale 網址不能建立檢查、填答或送出。已用模擬請求確認回 403 | 在 `config.yaml` 加一個允許的網址 | 必要 | 必要 |
| 「狀態回報只接受本機」靠連線位址判斷 | 經過 Tailscale 轉送後，外來請求也像是本機，可能有人偽造分析狀態。這是讀程式的判斷，還沒實測 | 兩個服務之間加一組密鑰，或拒絕轉送進來的回報 | 建議 | 必要 |
| 沒有登入 | 任何人都能建立檢查；拿到檢查 ID 就能看照片和答案 | 加一組共用通行碼 | 不用 | 必要 |
| Gemini 免費額度，`gemini-3.6-flash` 每天 20 次 | 一份報告的文字部分通常用 2 次，一天大約 10 份。外人用完，隊友就不能用 | 設每日上限，額滿時顯示說明 | 建議 | 必要 |
| 照片和問卷存在那台電腦，選 Gemini 或 Groq 時也會傳給該公司 | 使用者不一定知道 | 首頁說明存在哪裡、傳給誰、怎麼刪除 | 建議 | 必要 |
| 「手動修改判讀」測試功能人人可用 | 外人可以改照片結果 | 公開時關掉 | 不用 | 必要 |

只轉送 Node 的 8766。Python 的 8767 和 Demo 頁的 8501 都不要對外。`config.yaml` 的 `web.host` 保持 `127.0.0.1`。

## 第一次設定

1. 安裝 Git、Node.js 22.13 以上、Python 3.11 以上和 [Tailscale](https://tailscale.com/download)，並把電腦設成不休眠。
2. 下載 repo、安裝套件、建立 `.env` 和 `config.yaml`，步驟和 [README](../../README.md#怎麼部署) 相同。
3. 在 Tailscale 圖示的 Preferences 勾選 [Run unattended](https://tailscale.com/docs/how-to/run-unattended)，登出 Windows 後才不會斷線。
4. 啟動兩個服務，先在那台電腦開 <http://127.0.0.1:8766/> 確認正常。
5. 開網址。PowerShell 和 Git Bash 的指令相同：

   ```bash
   tailscale serve --bg 8766
   tailscale serve status
   ```

   第二個指令會顯示網址。第一次使用時，Tailscale 可能會請你到網頁上開啟 HTTPS。
6. 用另一台電腦或手機走完一次檢查，確認能上傳照片、送出並看到報告。

`--bg` 會讓轉送設定在重開機後自動恢復，但 Node 和 Python 不會自己啟動。要用 Windows 工作排程器設成開機時執行，或重開機後手動啟動。

### 短時間公開展示

上表「Funnel 前」標必要的都處理完才做。同一個 port 以最後執行的指令為準，所以執行後會從 Serve 變成公開：

```bash
tailscale funnel --bg 8766
```

展示完關掉，再改回只給隊友連：

```bash
tailscale funnel reset
tailscale serve --bg 8766
```

## 每次更新

1. 確認沒有分析正在跑，停掉 Node 和 Python。
2. 備份整個 `data/` 裡的資料庫和照片。它們不進 git，更新不會覆蓋，但新版可能會改資料庫。
3. 記下目前的版本編號，再更新。PowerShell 和 Git Bash 的指令相同：

   ```bash
   git rev-parse --short HEAD
   git pull --ff-only
   npm ci
   pip install -r requirements.txt
   ```

4. 比對 `config.example.yaml` 有沒有新設定，再啟動兩個服務。
5. 開網址，用示範模式走一次。

有問題就退回剛才記下的版本，再重裝套件並啟動：

```bash
git switch --detach <版本編號>
npm ci
pip install -r requirements.txt
```

退回後要再更新時，先執行 `git switch <原本的分支>`。

先用手動更新，穩定後再把這幾步寫成腳本。不建議一推上 git 就自動部署，因為目前沒有自動測試擋住壞掉的版本。

## 參考

- [Tailscale Serve](https://tailscale.com/docs/features/tailscale-serve)、[serve 指令](https://tailscale.com/kb/1242/tailscale-serve)
- [Tailscale Funnel](https://tailscale.com/kb/1223/funnel)、[funnel 指令](https://tailscale.com/docs/reference/tailscale-cli/funnel)
