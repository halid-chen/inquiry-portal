# Windows 安裝：在此資料夾按右鍵「在終端機中開啟」，執行
#   powershell -ExecutionPolicy Bypass -File .\install-windows.ps1
param([string]$ImportFrom = "")
$ErrorActionPreference = "Stop"
$SRC  = $PSScriptRoot
$HOMEDIR = "$env:USERPROFILE\.backupapp"
$APP  = "$HOMEDIR\app"

Write-Host "== 1/4 安裝必要工具（winget）==" -ForegroundColor Cyan
foreach ($id in "Python.Python.3.12","restic.restic","Rclone.Rclone","OpenJS.NodeJS.LTS","Git.Git","GitHub.GitLFS") {
  winget install --id $id -e --accept-source-agreements --accept-package-agreements --silent
}
$env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User")
npm install -g wrangler

Write-Host "== 2/4 安裝 App ==" -ForegroundColor Cyan
New-Item -ItemType Directory -Force $HOMEDIR | Out-Null
if (Test-Path $APP) { Remove-Item -Recurse -Force $APP }
New-Item -ItemType Directory -Force $APP | Out-Null
Copy-Item -Recurse "$SRC\backupapp", "$SRC\launch.py", "$SRC\RESTORE.md", "$SRC\requirements.txt", "$SRC\install-mac.command", "$SRC\install-windows.ps1", "$SRC\README.md" $APP
if (-not (Test-Path "$HOMEDIR\venv\Scripts\python.exe")) { py -3.12 -m venv "$HOMEDIR\venv" }
& "$HOMEDIR\venv\Scripts\python.exe" -m pip install -q --upgrade pip
& "$HOMEDIR\venv\Scripts\python.exe" -m pip install -q -r "$APP\requirements.txt"

Write-Host "== 3/4 建立排程與開機自動啟動 ==" -ForegroundColor Cyan
if ($ImportFrom) { & "$HOMEDIR\venv\Scripts\python.exe" "$APP\launch.py" setup "--import-from=$ImportFrom" }
else { & "$HOMEDIR\venv\Scripts\python.exe" "$APP\launch.py" setup }

Write-Host "== 4/4 啟動 ==" -ForegroundColor Cyan
Start-Process "$HOMEDIR\venv\Scripts\pythonw.exe" -ArgumentList "`"$APP\launch.py`" tray"
Start-Sleep 3
Start-Process "http://127.0.0.1:8765/#t=$(Get-Content "$HOMEDIR\ui-token")"
Write-Host "`n完成！右下角系統匣會出現備份圖示。" -ForegroundColor Green
Write-Host "第一次使用：在管理介面的「設定」填帳號、「密鑰」填 token，然後按「立即備份全部」。"
