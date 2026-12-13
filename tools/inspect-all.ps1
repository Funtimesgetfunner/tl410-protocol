$ErrorActionPreference = 'Continue'

Write-Host "=== USBPcap.inf ==="
Get-Content 'C:\Program Files\USBPcap\USBPcap.inf' -ErrorAction SilentlyContinue | ForEach-Object { Write-Host $_ }

Write-Host ""
Write-Host "=== registry services matching usbpcap ==="
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services' -ErrorAction SilentlyContinue |
    Where-Object { $_.PSChildName -match 'usbpcap' } |
    ForEach-Object { Write-Host ("  " + $_.PSChildName) }

Write-Host ""
Write-Host "=== USB host controller class filters ==="
$usbClass = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{36fc9e60-c465-11cf-8056-444553540000}'
$p = Get-ItemProperty $usbClass -ErrorAction SilentlyContinue
Write-Host ("  UpperFilters: " + ($p.UpperFilters -join ','))
Write-Host ("  LowerFilters: " + ($p.LowerFilters -join ','))

Write-Host ""
Write-Host "=== AUTOLASER WORK/JOB FILES (static format, no capture needed) ==="
$roots = @('D:\', 'C:\', $env:USERPROFILE, (Join-Path $env:USERPROFILE 'Documents'), (Join-Path $env:USERPROFILE 'Desktop'))
$exts = @('*.out', '*.plt', '*.tfl', '*.twd', '*.ai')
foreach ($r in $roots) {
    if (-not (Test-Path $r)) { continue }
    foreach ($e in $exts) {
        Get-ChildItem $r -Filter $e -Recurse -File -ErrorAction SilentlyContinue -Depth 4 |
            Select-Object -First 25 |
            ForEach-Object { Write-Host ("  " + $_.FullName + "  " + $_.Length + " bytes  " + $_.LastWriteTime) }
    }
}

Write-Host ""
Write-Host "=== AUTOLASER INSTALL LOCATION ==="
Get-Process 'AutoLaser*' -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Host ("  pid " + $_.Id + " path: " + $_.Path)
}
$alc = Get-Process 'AutoLaser*' -ErrorAction SilentlyContinue | Select-Object -First 1
if ($alc -and $alc.Path) {
    $dir = Split-Path $alc.Path -Parent
    Write-Host ("  install dir: " + $dir)
    Write-Host "  --- files there ---"
    Get-ChildItem $dir -File -ErrorAction SilentlyContinue | Select-Object -First 30 |
        ForEach-Object { Write-Host ("    " + $_.Name + "  " + $_.Length) }
}
Write-Host "DONE"
