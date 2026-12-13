$ErrorActionPreference = 'Continue'
$url = 'https://github.com/desowin/usbpcap/releases/download/1.5.4.0/USBPcapSetup-1.5.4.0.exe'
$dst = 'D:\USBPcapSetup-1.5.4.0.exe'

Write-Host "=== DOWNLOAD ==="
try {
    $ProgressPreference = 'SilentlyContinue'
    Invoke-WebRequest -Uri $url -OutFile $dst -TimeoutSec 120
    $f = Get-Item $dst
    Write-Host ("  saved " + $f.FullName + " (" + $f.Length + " bytes)")
    $h = (Get-FileHash $dst -Algorithm SHA256).Hash
    Write-Host ("  sha256 " + $h)
    if ($h -ne '87A7EDF9BBBCF07B5F4373D9A192A6770D2FF3ADD7AA1E276E82E38582CCB622') {
        Write-Host "  WARNING: hash does not match the copy downloaded on the analysis machine"
    } else {
        Write-Host "  hash matches analysis machine copy"
    }
} catch {
    Write-Host ("  DOWNLOAD FAILED: " + $_.Exception.Message)
    exit 2
}

Write-Host ""
Write-Host "=== INSTALL (silent) ==="
try {
    $p = Start-Process -FilePath $dst -ArgumentList '/S' -Wait -PassThru -ErrorAction Stop
    Write-Host ("  installer exit: " + $p.ExitCode)
} catch {
    Write-Host ("  INSTALL FAILED: " + $_.Exception.Message)
    exit 3
}

Start-Sleep -Seconds 4

Write-Host ""
Write-Host "=== VERIFY ==="
$cmd = 'C:\Program Files\USBPcap\USBPcapCMD.exe'
if (Test-Path $cmd) {
    Write-Host ("  OK " + (Get-Item $cmd).VersionInfo.FileVersion)
    Write-Host ""
    Write-Host "=== INTERFACES ==="
    & $cmd -A 2>&1 | ForEach-Object { Write-Host ("  " + $_) }
} else {
    Write-Host "  NOT FOUND at $cmd"
    Get-ChildItem 'C:\Program Files','C:\Program Files (x86)' -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match 'USBPcap|Wireshark' } | ForEach-Object { Write-Host ("  dir: " + $_.FullName) }
    Write-Host "  --- driver services ---"
    Get-Service | Where-Object { $_.Name -match 'USBPcap' } | ForEach-Object { Write-Host ("  svc " + $_.Name + " " + $_.Status) }
    exit 4
}
Write-Host ""
Write-Host "DONE"
