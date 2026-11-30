# 備份管理 App（Mac / Windows）

這個 App 會自動排程，把 Claude、GitHub、Cloudflare 的資料加密備份到外接硬碟。另外附一個本機管理介面，可以隨時手動執行備份或調整設定。

## 可攜與風險控管（重要）
- **硬碟請格式化為 exFAT**：Mac 和 Windows 都能讀寫。APFS 在 Windows 讀不到；NTFS 在 Mac 上無法寫入。
- 每次備份完成後，硬碟上會自動更新 `BackupApp/` 資料夾，內容包括：
  - App 本體
  - 設定（不含密碼）
  - Mac 和 Windows 的 restic 執行檔
  - 啟動腳本
- 換到任何一台電腦，插上硬碟，雙擊 `Start-Mac.command` 或 `Start-Windows.cmd` 就能裝好並帶入設定。
- 硬碟根目錄有 `START-HERE.md`，未來可以直接交給新帳號的 Claude，照著完成恢復。
- **第二份備份**：在「設定 → 風險控管」可以填另一顆硬碟，或 Google Drive 電腦版的同步資料夾，避免一顆硬碟壞掉就全沒了。
- **「token 一起加密備份」**（預設關閉）：
  - 開啟後，新電腦只要記得 restic 密碼就能全部恢復。
  - 代價是 restic 密碼外洩時，這些唯讀 token 也會一起外洩。
  - 無論開或不開，restic 密碼都必須存在密碼管理器，而且不能只存在這顆硬碟或這台電腦上。
- **所有 Claude Code session 都遵守可攜原則**：安裝時會把一段規則寫進 `~/.claude/CLAUDE.md`，內容包括：成果一定 push、secret 只記名稱、Cloudflare 設定寫進 repo 等。可以在「搬家還原」頁更新或移除。

## 安裝
- **Mac**：在 Finder 對 `install-mac.command` 按右鍵 →「打開」。如果被系統擋下，請在終端機執行 `bash install-mac.command`。
- **Windows**：在這個資料夾按右鍵，選「在終端機中開啟」，然後執行：
  ```powershell
  powershell -ExecutionPolicy Bypass -File .\install-windows.ps1
  ```

安裝程式會自動完成以下事情：
- 安裝 restic、rclone、wrangler、Python 等工具
- 把 App 放到 `~/.backupapp`
- 建立每週日 03:00 的排程
- 設定開機自動啟動
- 開啟管理介面

## 第一次使用
1. 在 **設定** 頁：
   - 填入硬碟路徑（Mac 例：`/Volumes/BackupDisk`，Windows 例：`E:\`）
   - 填入 GitHub 帳號和 organization
   - 填入 Cloudflare Account ID
   - 按「儲存設定」
2. 在 **密鑰** 頁輸入以下密鑰。所有 token 都只需要唯讀權限，權限清單見下方。
   - restic 密碼（**請另外存進密碼管理器**）
   - GitHub token
   - Cloudflare token
   - R2 key（沒用 R2 可以略過）
3. 在 **容量估算** 頁按「開始估算」，確認需要多大的硬碟。
4. 回到 **總覽** 頁，按「立即備份全部」。

## 日常使用
- 排程會自動執行，完成或失敗都會跳出系統通知。
- 系統匣（Windows 右下角）或選單列（Mac 右上角）會有圖示，可以用來開啟管理介面或立即備份。
- 每月一次：在 claude.ai 匯出對話，然後到「總覽」頁上傳。超過 30 天沒匯出，App 會提醒你。
  - Team 管理員可以匯出整個組織的對話。
- 每季一次：在「備份版本」頁做一次還原測試。

## Token 權限（全部唯讀）
- **GitHub fine-grained token**：Repository access 選 All，開啟以下權限：
  - Contents: Read
  - Issues: Read
  - Pull requests: Read
  - Metadata: Read
  - 要備份 organization 的 repo 時，Resource owner 要選該 org，或另外建立一個 token。
- **Cloudflare API token**：
  - Account 層級：D1 Read、Workers KV Storage Read、Workers Scripts Read、Cloudflare Pages Read、Workers R2 Storage Read、Account Settings Read
  - Zone 層級：DNS Read、Zone Read、Zone Settings Read（All zones）
- **R2**：在 R2 → Manage API Tokens，建立 Object Read only token。

## 檔案位置
| 內容 | 位置 |
|---|---|
| 設定、狀態、紀錄 | `~/.backupapp/`（Windows 是 `%USERPROFILE%\.backupapp\`） |
| 暫存區 | `~/backup-staging` |
| 硬碟內容 | `restic-repo/`（加密）、`README-RESTORE.md`（重建手冊，未加密） |

## 指令列（進階）
```
~/.backupapp/venv/bin/python ~/.backupapp/app/launch.py run [--source github]
~/.backupapp/venv/bin/python ~/.backupapp/app/launch.py estimate
```

## 安全性
- 管理介面只開在本機 `127.0.0.1:8765`，而且需要啟動時產生的隨機 token 才能存取。
- 密鑰存在 Mac 鑰匙圈或 Windows 認證管理員，不會寫進任何檔案。
- 備份資料用 restic 加密。
