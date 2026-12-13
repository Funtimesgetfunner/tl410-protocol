$ErrorActionPreference = 'Continue'
Write-Host "=== DISKS ==="
Get-CimInstance Win32_LogicalDisk | ForEach-Object {
    Write-Host ("  " + $_.DeviceID + " type=" + $_.DriveType + " free_gb=" + [math]::Round($_.FreeSpace/1GB,1))
}
Write-Host ""
Write-Host "=== NETWORK ==="
try {
    $r = Invoke-WebRequest -Uri 'https://github.com' -UseBasicParsing -TimeoutSec 20
    Write-Host ("  github reachable: " + $r.StatusCode)
} catch {
    Write-Host ("  github FAILED: " + $_.Exception.Message)
}
Write-Host ""
Write-Host "=== USBPcap ==="
if (Test-Path 'C:\Program Files\USBPcap\USBPcapCMD.exe') {
    Write-Host "  installed"
} else {
    Write-Host "  not installed"
}
Write-Host ""
Write-Host "=== ARCH ==="
Write-Host ("  " + $env:PROCESSOR_ARCHITECTURE)
