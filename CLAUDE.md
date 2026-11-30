# CLAUDE.md

## 可攜與可重建原則

這個專案必須能在「另一台電腦 + 個人 Claude / GitHub / Cloudflare 帳號」上完整重建。每個 session（本機或雲端）都請遵守：

1. **成果一律進 GitHub**：程式碼、設定、文件都要 commit 並 push，不留只存在本機或雲端容器裡的成果。結束前提醒還沒 push 的變更。
2. **Secret 只記名稱、不記值**：絕不把 token、密碼寫進程式碼或 repo。新增或改用 secret 時，在 `SECRETS.md` 記下名稱、用途、存放位置（例如「1Password：XXX」）。
3. **基礎設施寫成檔案**：Cloudflare 資源（Workers、D1、KV、R2、路由、cron）用 `wrangler.toml` 或腳本定義並放進 repo，不要只在 Dashboard 手動設定。
4. **背景知識寫下來**：重要決策、架構、帳號與服務對應關係，寫進這個檔案或 `docs/`，讓新帳號的 Claude 讀完就能接手。
5. **從零可建置**：README 要有從乾淨電腦開始的安裝、建置、部署步驟；依賴版本要鎖定（lockfile）。
6. **不綁定特定電腦**：不寫死絕對路徑或本機使用者名稱；跨 Mac / Windows 都能執行。
7. **資料庫變更可重播**：D1 等資料庫的 schema 變更用 migration 檔案管理並 commit。
8. **新 GitHub repo 要加進備份**：每當建立新的 GitHub repo（或使用者提到建立了新 repo），主動提醒使用者到 https://github.com/settings/personal-access-tokens 編輯 `backup-readonly` token，把新 repo 加進 Repository access；否則備份 App 不會備份它。
