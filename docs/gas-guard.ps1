<#
  Claude Code PreToolUse hook：攔截 `clasp push`。
  - 只允許從 G:\我的雲端硬碟\Claude\0X_… 主資料夾推送
  - 推送前跑 gas-check.ps1，線上 HEAD 與 git 不一致就擋下（結束碼 2 = 阻擋並把原因回傳給 Claude）
  - 使用者明確同意的緊急修復，可在指令裡加上註解 `# gas-guard-override` 放行
#>
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$root = 'G:\我的雲端硬碟\Claude'

try {
  # hook 的 stdin 是 UTF-8;[Console]::In 會用主控台字碼頁(cp950)解碼,中文路徑變亂碼後
  # 找不到 .clasp.json,就會誤報「無法判斷是哪個系統」。所以直接讀位元組自己用 UTF-8 解。
  $ms = New-Object IO.MemoryStream
  [Console]::OpenStandardInput().CopyTo($ms)
  $raw = [Text.Encoding]::UTF8.GetString($ms.ToArray()).TrimStart([char]0xFEFF)
  $evt = $raw | ConvertFrom-Json
  $cmd = [string]$evt.tool_input.command
} catch { exit 0 }

# 只認「clasp 當指令」：行首或 ; & | ( 之後；commit 訊息、echo 字串裡提到 clasp push 不算
if ($cmd -notmatch '(?m)(^|[;&|(])\s*(npx\s+)?(&\s*)?["'']?clasp(\.ps1|\.cmd)?["'']?\s+push\b') { exit 0 }
if ($cmd -match 'gas-guard-override') {
  [Console]::Error.WriteLine('gas-guard：指令帶有 override，略過推送前比對（需使用者明確同意）。')
  exit 0
}

# 找出推送的資料夾：hook 的 cwd，加上指令裡 cd / Set-Location / Push-Location 的目標
$dirs = @()
if ($evt.cwd) { $dirs += [string]$evt.cwd }
foreach ($m in [regex]::Matches($cmd, '(?:\bcd|Set-Location|Push-Location|sl|pushd)\s+(?:-Path\s+|-LiteralPath\s+)?(?:"([^"]+)"|''([^'']+)''|(\S+))')) {
  $p = ($m.Groups[1].Value + $m.Groups[2].Value + $m.Groups[3].Value).Trim().TrimEnd(';')
  $p = $p -replace '^\$env:TEMP', $env:TEMP -replace '^~', $env:USERPROFILE
  if ($p -match '^/([a-zA-Z])/(.*)') { $p = "$($Matches[1]):\$($Matches[2])" }
  $dirs += ($p -replace '/', '\')
}

# 主資料夾各系統的 scriptId
$systems = @{}
Get-ChildItem $root -Directory | Where-Object Name -match '^0\d_' | ForEach-Object {
  $cj = Join-Path $_.FullName '.clasp.json'
  if (Test-Path $cj) { $systems[(Get-Content $cj -Raw | ConvertFrom-Json).scriptId] = $_.Name }
}

$target = $null; $targetDir = $null
foreach ($d in ($dirs | Select-Object -Unique)) {
  $cj = Join-Path $d '.clasp.json'
  if (Test-Path -LiteralPath $cj) {
    $sid = (Get-Content -LiteralPath $cj -Raw | ConvertFrom-Json).scriptId
    if ($systems.ContainsKey($sid)) { $target = $systems[$sid]; $targetDir = $d }
  }
}

function Block($msg) { [Console]::Error.WriteLine($msg); exit 2 }

if (-not $target) {
  Block "gas-guard：無法判斷這次 clasp push 推的是哪個系統。請在 $root\0X_…（含 .clasp.json）資料夾內執行，並先跑 90_工具\gas-check.ps1。"
}
$expected = Join-Path $root $target
if ((Resolve-Path -LiteralPath $targetDir).Path.TrimEnd('\') -ne $expected) {
  Block "gas-guard：$target 只能從主資料夾 $expected 推送，不能從 $targetDir 推。暫存資料夾中轉的修改請先複製回主資料夾並 commit。"
}

$out = & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root '90_工具\gas-check.ps1') $target 2>&1 | Out-String
if ($LASTEXITCODE -ne 0) {
  Block ("gas-guard：線上版本與 git 最後一次 commit 不一致，已阻擋推送，避免蓋掉線上版本。`n" + $out +
         "請先把線上版本同步回本機並 commit（見 .claude\skills\gas-deploy\SKILL.md），再推送。")
}
exit 0
