$ErrorActionPreference = 'Continue'

Write-Host "=== KILL STUCK INSTALLER ==="
Get-Process | Where-Object { $_.Name -match 'USBPcapSetup|USBPcap' } | ForEach-Object {
    Write-Host ("  killing " + $_.Name + " pid=" + $_.Id)
    Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 2

Write-Host ""
Write-Host "=== INSTALLER FILE ==="
$dst = 'D:\USBPcapSetup-1.5.4.0.exe'
if (Test-Path $dst) {
    Write-Host ("  present: " + (Get-Item $dst).Length + " bytes")
} else {
    Write-Host "  missing - download did not complete"
}

Write-Host ""
Write-Host "=== ALREADY INSTALLED? ==="
$cmd = 'C:\Program Files\USBPcap\USBPcapCMD.exe'
if (Test-Path $cmd) {
    Write-Host ("  YES " + (Get-Item $cmd).VersionInfo.FileVersion)
} else {
    Write-Host "  no"
}

Write-Host ""
Write-Host "=== USBPcap DRIVER SERVICE ==="
$svc = Get-Service -Name USBPcap -ErrorAction SilentlyContinue
if ($svc) { Write-Host ("  " + $svc.Status) } else { Write-Host "  service not registered" }

Write-Host ""
Write-Host "=== INSTALLER TYPE (is it NSIS?) ==="
if (Test-Path $dst) {
    $bytes = [System.IO.File]::ReadAllBytes($dst)
    $text = [System.Text.Encoding]::ASCII.GetString($bytes[0..([Math]::Min(200000, $bytes.Length-1))])
    if ($text -match 'Nullsoft') { Write-Host "  NSIS installer -> /S should work" }
    elseif ($text -match 'Inno Setup') { Write-Host "  Inno Setup -> use /VERYSILENT /SUPPRESSMSGBOXES" }
    else { Write-Host "  installer type unknown" }
}

Write-Host ""
Write-Host "=== MSI PACKAGES matching usbpcap ==="
Get-CimInstance Win32_Product -ErrorAction SilentlyContinue | Where-Object { $_.Name -match 'USBPcap' } | ForEach-Object { Write-Host ("  " + $_.Name + " " + $_.Version) }
Write-Host "  (Win32_Product query can be slow; done)"
