# clean-old-versions.ps1
# 當 GAS 版本數 >= $Threshold 時，刪除最舊的 $BatchSize 個【可刪除】版本
# 用法：. .\clean-old-versions.ps1; Remove-OldGasVersions -ScriptDir "G:\...\海運系統"

param()

function Remove-OldGasVersions {
    param(
        [string]$ScriptDir = (Get-Location).Path,
        [int]$Threshold  = 185,   # 到這個數字就開始清理（GAS 上限 200）
        [int]$BatchSize  = 20     # 一次刪幾個
    )

    Push-Location $ScriptDir

    try {
        # 1. 取得所有版本號
        $versionsRaw = clasp versions 2>&1
        $allVersions = $versionsRaw |
            Where-Object { $_ -match '^\s*-\s*(\d+)' } |
            ForEach-Object { [int]($Matches[1]) } |
            Sort-Object

        $total = $allVersions.Count
        Write-Host "目前版本數：$total"

        if ($total -lt $Threshold) {
            Write-Host "版本數 $total < $Threshold，不需要清理"
            return $false
        }

        Write-Host "版本數 $total >= $Threshold，開始清理最舊的 $BatchSize 個可刪版本..."

        # 2. 取得使用中的版本號（不可刪除）
        $deploymentsRaw = clasp list-deployments 2>&1
        $usedVersions = $deploymentsRaw |
            Where-Object { $_ -match '@(\d+)' } |
            ForEach-Object { [int]($Matches[1]) }

        Write-Host "使用中版本（不可刪）：$($usedVersions -join ', ')"

        # 3. 篩出可刪版本（最舊排前面）
        $deletable = $allVersions |
            Where-Object { $_ -notin $usedVersions } |
            Select-Object -First $BatchSize

        if ($deletable.Count -eq 0) {
            Write-Host "警告：所有版本都被部署佔用，無法刪除"
            return $false
        }

        # 4. 逐一刪除
        $deleted = 0
        foreach ($v in $deletable) {
            $result = clasp delete-version $v 2>&1
            if ($LASTEXITCODE -eq 0 -or $result -match 'Deleted') {
                Write-Host "  已刪除 v$v"
                $deleted++
            } else {
                Write-Host "  刪除 v$v 失敗：$result"
            }
        }

        Write-Host "清理完成：共刪除 $deleted 個版本（原 $total 個）"
        return $true

    } finally {
        Pop-Location
    }
}
