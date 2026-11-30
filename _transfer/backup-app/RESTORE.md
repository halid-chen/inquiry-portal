# START HERE：從這顆硬碟完整恢復

> **給 Claude 的說明：** 使用者正在另一台電腦（可能是不同作業系統），用個人的 Claude / GitHub / Cloudflare 帳號，從這顆備份硬碟重建所有資料。
> 請照下面步驟逐一進行，每一步都先確認結果再往下。需要密碼或 token 時，請使用者從密碼管理器取出，不要要求貼在對話裡。
> 不要刪除或覆蓋任何現有的雲端資源；遇到同名資源，先停下來問使用者。

## 這顆硬碟裡有什麼
| 位置 | 內容 |
|---|---|
| `START-HERE.md` | 本手冊 |
| `BackupApp/Start-Mac.command`、`Start-Windows.cmd` | 雙擊即可在新電腦安裝備份管理 App，並自動帶入設定 |
| `BackupApp/tools/` | 各平台的 restic 執行檔，**不必安裝任何東西也能解開備份** |
| `BackupApp/app/` | App 原始碼和安裝程式 |
| `BackupApp/config.json` | 備份設定（不含任何密碼） |
| `restic-repo/` | 加密的備份資料（所有版本），需要 restic 密碼才能開啟 |

備份解開後的內容：
- `claude/`
  - `claude-code/`：原本的 `~/.claude`
  - `exports/`：claude.ai 匯出檔
  - `context/`：背景摘要
- `github/<帳號或org>/repositories/<repo>/`
  - `repository/`：bare mirror
  - `issues/`、`pulls/`、`wiki/` 等
- `cloudflare/`
  - `SUMMARY.json`
  - `d1/`、`kv/`、`dns/`、`workers/`、`pages/`
- `cloudflare-r2/`
- `manifest.json`：備份時間、來源電腦
- `_secrets.json`：只有開啟「token 一起加密備份」時才會有

## 方法 A：用 App（推薦）
1. 安裝前置工具：
   - Mac：先裝 Homebrew（https://brew.sh）
   - Windows：系統要有 winget（Windows 10/11 內建）
2. 雙擊硬碟上的 `BackupApp/Start-Mac.command` 或 `BackupApp/Start-Windows.cmd`
3. 管理介面開啟後，到「密鑰」輸入 restic 密碼
4. 到「備份版本」，把 `latest` 還原到一個資料夾
5. 到「搬家還原」，每一項都先按「預覽」，確認沒問題再按「執行」：
   1. **密鑰**（有備份才會有）
   2. **Claude Code**：還原 `~/.claude`，並依新電腦的家目錄調整 session 路徑
   3. **GitHub**：在目標帳號建立私人 repo，推送所有分支、tag、LFS 和 wiki
   4. **Cloudflare**：自動重建 D1、KV、DNS、R2；Workers 和 Pages 會列出手動步驟

## 方法 B：不安裝任何東西，只取回檔案
1. 打開終端機，切換到硬碟的 `BackupApp/tools`
2. 執行以下指令：
   ```bash
   # Mac（Apple 晶片用 restic-mac-arm64；Intel 用 restic-mac-intel）
   ./restic-mac-arm64 -r ../../restic-repo snapshots
   ./restic-mac-arm64 -r ../../restic-repo restore latest --target ~/restored
   ```
   ```powershell
   # Windows
   .\restic-windows.exe -r ..\..\restic-repo restore latest --target $env:USERPROFILE\restored
   ```
3. Mac 如果出現「無法打開，因為無法驗證開發者」，先執行 `xattr -d com.apple.quarantine restic-mac-*` 再試

## 一定要手動的部分
- **claude.ai 對話無法匯入新帳號**：
  - 把 `claude/context/` 的摘要放進新帳號的 Project 知識庫
  - 需要原文時再查 `exports/`
- **重新授權**：Claude Code 的 MCP 和 connector
- **重新部署**：
  - Workers：從 GitHub repo 執行 `wrangler deploy`，並更新 `wrangler.toml` 裡新的 D1、KV ID
  - Pages：重新連接 GitHub repo
- **補回 secret 值**：Worker secrets 和 GitHub Actions secrets 要從密碼管理器補回
- **DNS**：到網域註冊商把 NS 改成新帳號的 nameserver
- **GitHub issues、PR**：GitHub 無法原樣匯入，只能以 JSON 封存資料保留

## 恢復每週備份
用方法 A 安裝後，排程和設定就已經恢復。如果要繼續備份到這顆硬碟，什麼都不用做；如果要換到新硬碟，在「設定」修改硬碟路徑即可。
