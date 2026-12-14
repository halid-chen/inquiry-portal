<#
  推送前比對：確認線上（Apps Script HEAD）和 git 最後一次 commit 的版本一致。
  不一致代表有人推上線卻沒 commit（或本機舊版還沒同步），這時不要 push，
  先用線上版本更新本機並 commit，再改程式。

  用法（在 Claude 主資料夾執行）：
    powershell -ExecutionPolicy Bypass -File 90_工具\gas-check.ps1 02_海運系統
    powershell -ExecutionPolicy Bypass -File 90_工具\gas-check.ps1 all
  結束碼：0 = 一致可以推送；1 = 不一致，禁止推送；2 = 執行錯誤
#>
param([Parameter(Mandatory = $true)][string]$System)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8   # git show 的中文內容才不會變亂碼
$root = Split-Path $PSScriptRoot -Parent
$systems = @('00_入口網站', '01_詢報價系統', '02_海運系統', '03_外務系統', '04_物流知識庫', '05_OP月報表', '06_訂單報表分析', '07_AI治理平台', '08_物流戰略地圖')
if ($System -ne 'all') { $systems = @($System.TrimEnd('\', '/')) }

# 本機一律用 .gs；線上拉下來是 .js。外務主檔在線上叫「程式碼」。
function Stem($name) {
  $ext = [IO.Path]::GetExtension($name)
  $base = [IO.Path]::GetFileNameWithoutExtension($name)
  if ($ext -in '.gs', '.js') { return "$base.<code>" }
  return $name
}
function Norm([string]$s) { ($s -replace "`r`n", "`n").TrimStart([char]0xFEFF) }

$utf8 = New-Object Text.UTF8Encoding $false
$bad = 0
foreach ($sys in $systems) {
  $dir = Join-Path $root $sys
  $clasp = [IO.File]::ReadAllText((Join-Path $dir '.clasp.json'), [Text.Encoding]::UTF8) | ConvertFrom-Json
  # .clasp.json 有 rootDir 時（例如 06_訂單報表分析 的程式在 系統/），只比對那個子資料夾
  $srcDir = if ($clasp.rootDir) { "$sys/$($clasp.rootDir)/" } else { "$sys/" }
  $tmp = Join-Path $env:TEMP ("gascheck_" + [guid]::NewGuid().ToString('N').Substring(0, 8))
  New-Item -ItemType Directory $tmp | Out-Null
  [IO.File]::WriteAllText((Join-Path $tmp '.clasp.json'), "{`"scriptId`":`"$($clasp.scriptId)`",`"rootDir`":`"`"}", $utf8)
  Push-Location $tmp
  try { clasp pull 2>&1 | Out-Null } finally { Pop-Location }

  # 線上檔案
  $live = @{}
  Get-ChildItem $tmp -File | Where-Object Name -ne '.clasp.json' | ForEach-Object {
    $live[(Stem $_.Name)] = Norm ([IO.File]::ReadAllText($_.FullName, [Text.Encoding]::UTF8))
  }
  if ($live.Count -eq 0) { Write-Host "[$sys] 無法拉取線上版本（clasp 登入？）" -ForegroundColor Red; exit 2 }

  # 某個 commit 的檔案（只看會被推上線的程式檔）跟線上比，回傳差異清單
  function DiffAt($ref) {
    Push-Location $root
    try { $tracked = git -c core.quotepath=off ls-tree --name-only $ref $srcDir 2>$null } finally { Pop-Location }
    $committed = @{}
    foreach ($path in $tracked) {
      $name = Split-Path $path -Leaf
      if (-not ($live.ContainsKey((Stem $name)))) {
        # 本機程式檔一律 .gs；根目錄的 .js 是 Node 測試，被 .claspignore 排除，不會上線
        if ([IO.Path]::GetExtension($name) -eq '.gs') { $committed[(Stem $name)] = $null }
        continue
      }
      Push-Location $root
      try { $content = (git -c core.quotepath=off show "${ref}:$path" | Out-String) } finally { Pop-Location }
      $committed[(Stem $name)] = Norm $content
    }
    $d = @()
    foreach ($k in $live.Keys) {
      if (-not $committed.ContainsKey($k)) { $d += "線上有、git 沒有：$k" }
      elseif ((Norm $committed[$k]).TrimEnd() -ne $live[$k].TrimEnd()) { $d += "內容不同：$k" }
    }
    foreach ($k in $committed.Keys) { if (-not $live.ContainsKey($k)) { $d += "git 有、線上沒有：$k" } }
    return ,$d
  }

  $diffs = DiffAt 'HEAD'
  # 2026/11/2:本機先 commit 好幾批、還沒推時,線上等於較早的某個 commit——那是正常的「待推送」,不是有人偷推。
  # 只要線上等於這個系統 git 歷史裡的某一版就放行;在歷史裡找不到才擋(那才代表有人推上線卻沒 commit)。
  $matchedAt = $null
  if ($diffs.Count) {
    Push-Location $root
    try { $hist = git log --format=%h -n 40 -- "$sys/" 2>$null } finally { Pop-Location }
    foreach ($c in $hist) { if ((DiffAt $c).Count -eq 0) { $matchedAt = $c; break } }
  }
  Remove-Item $tmp -Recurse -Force

  if (-not $diffs.Count) {
    Write-Host "[$sys] 線上 HEAD 與 git 一致，可以推送" -ForegroundColor Green
  } elseif ($matchedAt) {
    Write-Host "[$sys] 線上等於較早的 commit $matchedAt（本機有尚未推送的 commit），可以推送" -ForegroundColor Green
  } else {
    $bad++
    Write-Host "[$sys] 不一致，禁止推送（線上版本不在 git 歷史中）：" -ForegroundColor Red
    $diffs | Sort-Object | ForEach-Object { Write-Host "   $_" }
  }
}
if ($bad) { exit 1 } else { exit 0 }
