# Claude Code settings.json 備份

檔案位置：`%USERPROFILE%\.claude\settings.json`

## 目前設定內容

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|PowerShell",
        "hooks": [
          {
            "type": "command",
            "command": "powershell -NoProfile -ExecutionPolicy Bypass -File \"G:\\我的雲端硬碟\\Claude\\90_工具\\gas-guard.ps1\""
          }
        ]
      }
    ]
  },
  "agentPushNotifEnabled": true,
  "inputNeededNotifEnabled": true
}
```

## 說明

| 設定 | 說明 |
|------|------|
| `PreToolUse` | 每次執行 Bash 或 PowerShell 指令前，先跑 gas-guard.ps1 安全檢查 |
| `agentPushNotifEnabled` | 啟用 Agent 推播通知 |
| `inputNeededNotifEnabled` | 啟用需要輸入時的通知 |

## 注意事項

- `gas-guard.ps1` 路徑寫死在 `G:\我的雲端硬碟\Claude\90_工具\`，換電腦需更新此路徑
- gas-guard.ps1 本體請確保已備份至 Google Drive 或其他地方
- SessionStart hook（提示 /grill-me）原先也曾設定，目前版本已移除
