$ErrorActionPreference = 'Continue'
Write-Host "=== FILE ==="
$dst = 'D:\USBPcapSetup-1.5.4.0.exe'
if (Test-Path $dst) { Write-Host ("  " + (Get-Item $dst).Length + " bytes") } else { Write-Host "  missing" }

Write-Host ""
Write-Host "=== SETUP PROCESSES ==="
Get-Process | Where-Object { $_.Name -match 'USBPcap|setup|msiexec' } | ForEach-Object {
    Write-Host ("  " + $_.Name + " pid=" + $_.Id + " started=" + $_.StartTime.ToString('HH:mm:ss') + " responding=" + $_.Responding)
}

Write-Host ""
Write-Host "=== INSTALLED? ==="
if (Test-Path 'C:\Program Files\USBPcap\USBPcapCMD.exe') { Write-Host "  USBPcapCMD present" } else { Write-Host "  not present" }

Write-Host ""
Write-Host "=== DRIVER SERVICE ==="
Get-Service -Name USBPcap -ErrorAction SilentlyContinue | ForEach-Object { Write-Host ("  " + $_.Name + " " + $_.Status) }

Write-Host ""
Write-Host "=== WINDOWS/PROCESS LIST (top by CPU) ==="
Get-Process | Sort-Object CPU -Descending | Select-Object -First 8 | ForEach-Object {
    Write-Host ("  " + $_.Name + " cpu=" + [math]::Round($_.CPU,1))
}
