Write-Host "=== all .out files on all drives, newest first ==="
$found = @()
foreach ($d in @('E:\','D:\', $env:USERPROFILE)) {
    if (-not (Test-Path $d)) { continue }
    $found += Get-ChildItem $d -Filter '*.out' -Recurse -File -ErrorAction SilentlyContinue |
              Where-Object { $_.Length -lt 5000000 }
}
$found | Sort-Object LastWriteTime -Descending | Select-Object -First 20 | ForEach-Object {
    Write-Host ("  " + $_.FullName + "  " + $_.Length + "b  " + $_.LastWriteTime.ToString('HH:mm:ss'))
}
if (-not $found) { Write-Host "  none found" }

Write-Host ""
Write-Host "=== AutoLaser work/file dirs ==="
foreach ($d in @('C:\AutoLaser\work','C:\AutoLaser\file','E:\')) {
    if (Test-Path $d) {
        Write-Host ("  --- " + $d + " ---")
        Get-ChildItem $d -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending |
            Select-Object -First 8 | ForEach-Object {
                Write-Host ("    " + $_.Name + "  " + $_.Length + "b  " + $_.LastWriteTime.ToString('HH:mm:ss'))
            }
    }
}
