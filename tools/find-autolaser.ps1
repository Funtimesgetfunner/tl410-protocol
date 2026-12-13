$ErrorActionPreference = 'Continue'

Write-Host "=== AUTOLASER PROCESS ==="
$procs = Get-Process | Where-Object { $_.ProcessName -match 'AutoLaser|Laser|TopWisdom|TopEmb' }
if ($procs) {
    $procs | ForEach-Object { Write-Host ("  " + $_.ProcessName + " pid=" + $_.Id + " path=" + $_.Path) }
} else {
    Write-Host "  not running"
}

Write-Host ""
Write-Host "=== AUTOLASER INSTALL DIR ==="
$found = @()
foreach ($root in @('C:\Program Files','C:\Program Files (x86)','D:\','D:\Program Files','D:\Program Files (x86)','C:\')) {
    if (-not (Test-Path $root)) { continue }
    Get-ChildItem $root -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match 'autolaser|topwisdom|topemb|topcut' } |
        ForEach-Object { $found += $_.FullName }
}
if ($found) {
    $found | Sort-Object -Unique | ForEach-Object { Write-Host ("  " + $_) }
} else {
    Write-Host "  searching for AutoLaser.exe ..."
    foreach ($root in @('C:\','D:\')) {
        Get-ChildItem $root -Filter 'AutoLaser*.exe' -Recurse -File -ErrorAction SilentlyContinue -Depth 4 |
            Select-Object -First 10 | ForEach-Object { Write-Host ("  " + $_.FullName) }
    }
}

Write-Host ""
Write-Host "=== CONFIG FILES (looking for COM/baud) ==="
$cfgRoots = @("$env:APPDATA", "$env:LOCALAPPDATA", "$env:ProgramData")
foreach ($r in $cfgRoots) {
    if (-not (Test-Path $r)) { continue }
    Get-ChildItem $r -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match 'autolaser|topwisdom|topemb' } |
        ForEach-Object {
            Write-Host ("  dir: " + $_.FullName)
            Get-ChildItem $_.FullName -Recurse -File -Include '*.ini','*.cfg','*.xml','*.json' -ErrorAction SilentlyContinue |
                Select-Object -First 20 | ForEach-Object {
                    Write-Host ("    " + $_.FullName + " (" + $_.Length + "b)")
                    $txt = Get-Content $_.FullName -Raw -ErrorAction SilentlyContinue
                    if ($txt) {
                        $hits = [regex]::Matches($txt, '(?i)(com\s*\d+|baud\s*[=:]\s*\d+|\d{4,7})') | Select-Object -First 8
                        if ($hits) { Write-Host ("      hints: " + (($hits | ForEach-Object { $_.Value }) -join ' | ')) }
                    }
                }
        }
}

Write-Host ""
Write-Host "=== COM3 OPENABLE? (is AutoLaser holding it) ==="
try {
    $sp = New-Object System.IO.Ports.SerialPort 'COM3'
    $sp.ReadTimeout = 200
    $sp.Open()
    Write-Host "  COM3 OPENED OK -> port is FREE"
    Write-Host ("  current baud: " + $sp.BaudRate)
    $sp.Close()
    $sp.Dispose()
} catch {
    Write-Host ("  COM3 open FAILED: " + $_.Exception.Message)
    Write-Host "  (likely AutoLaser or another program holds it)"
}

Write-Host ""
Write-Host "=== FTDI COM PORT SETTINGS FROM REGISTRY ==="
$ftdiKey = 'HKLM:\SYSTEM\CurrentControlSet\Enum\FTDIBUS'
if (Test-Path $ftdiKey) {
    Get-ChildItem $ftdiKey -Recurse -ErrorAction SilentlyContinue |
        ForEach-Object {
            $p = Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue
            if ($p.PortName -or $p.BaudRate) {
                Write-Host ("  " + $_.PSChildName + " Port=" + $p.PortName + " Baud=" + $p.BaudRate)
            }
        }
} else { Write-Host "  no FTDIBUS key" }
Write-Host "DONE"
