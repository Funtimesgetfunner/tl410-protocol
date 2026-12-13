$ErrorActionPreference = 'Continue'
foreach ($d in @('Model','work','file','res','Language','Shx','calibrate','cabimage','ImageLib')) {
    $p = Join-Path 'C:\AutoLaser' $d
    Write-Host ("=== " + $d + " ===")
    if (-not (Test-Path $p)) { Write-Host "  missing"; Write-Host ""; continue }
    $files = Get-ChildItem $p -Recurse -File -ErrorAction SilentlyContinue
    Write-Host ("  files: " + $files.Count + "  total: " + ([math]::Round(($files | Measure-Object Length -Sum).Sum/1MB,2)) + " MB")
    $files | Sort-Object Length -Descending | Select-Object -First 15 | ForEach-Object {
        $rel = $_.FullName.Replace('C:\AutoLaser\','')
        Write-Host ("    " + $rel + "  " + $_.Length + "b")
    }
    Write-Host ""
}

Write-Host "=== workPath.txt ==="
Get-Content 'C:\AutoLaser\workPath.txt' -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ("  " + $_) }

Write-Host ""
Write-Host "=== any .out / .plt / .tl job files on D: or C:\AutoLaser ==="
foreach ($root in @('C:\AutoLaser')) {
    Get-ChildItem $root -Recurse -File -Include '*.out','*.plt','*.tl','*.twd' -ErrorAction SilentlyContinue |
        Select-Object -First 20 | ForEach-Object { Write-Host ("  " + $_.FullName + "  " + $_.Length + "b") }
}

Write-Host ""
Write-Host "=== Model dir contents (device profiles?) ==="
Get-ChildItem 'C:\AutoLaser\Model' -Recurse -ErrorAction SilentlyContinue | Select-Object -First 40 |
    ForEach-Object { Write-Host ("  " + $(if($_.PSIsContainer){"[D] "}else{"    "}) + $_.Name + $(if(-not $_.PSIsContainer){"  " + $_.Length}else{""})) }
Write-Host "DONE"
