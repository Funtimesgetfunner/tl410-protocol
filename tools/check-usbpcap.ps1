$ErrorActionPreference = 'Continue'
$cmd = 'C:\Program Files\USBPcap\USBPcapCMD.exe'

Write-Host "=== FILES INSTALLED ==="
Get-ChildItem 'C:\Program Files\USBPcap' -Recurse -File -ErrorAction SilentlyContinue |
    ForEach-Object { Write-Host ("  " + $_.Name + "  " + $_.Length) }

Write-Host ""
Write-Host "=== DRIVER FILES (system32\drivers) ==="
Get-ChildItem 'C:\Windows\System32\drivers' -Filter '*usbpcap*' -ErrorAction SilentlyContinue |
    ForEach-Object { Write-Host ("  " + $_.Name + " " + $_.Length + " " + $_.LastWriteTime) }

Write-Host ""
Write-Host "=== SERVICE via sc ==="
$out = & sc.exe query USBPcap 2>&1
$out | ForEach-Object { Write-Host ("  " + $_) }

Write-Host ""
Write-Host "=== USBPcapCMD exit behaviour test ==="
# Run with a bogus interface and capture output non-interactively.
$ErrorActionPreference = 'Continue'
$outFile = 'D:\_usbpcap_probe.txt'
if (Test-Path $outFile) { Remove-Item $outFile -Force }
$p = Start-Process -FilePath $cmd -ArgumentList '-A' -RedirectStandardOutput $outFile -RedirectStandardError "$outFile.err" -PassThru -WindowStyle Hidden -ErrorAction SilentlyContinue
if ($p) {
    if (-not $p.WaitForExit(15000)) {
        Write-Host "  -A did not exit in 15s -> killing (interactive)"
        Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    } else {
        Write-Host ("  -A exited with " + $p.ExitCode)
    }
}
if (Test-Path $outFile) {
    Write-Host "  --- stdout ---"
    Get-Content $outFile | Select-Object -First 40 | ForEach-Object { Write-Host ("  " + $_) }
}
if (Test-Path "$outFile.err") {
    $e = Get-Content "$outFile.err" -ErrorAction SilentlyContinue
    if ($e) { Write-Host "  --- stderr ---"; $e | Select-Object -First 20 | ForEach-Object { Write-Host ("  " + $_) } }
}

Write-Host ""
Write-Host "=== DRIVER STORE ENTRIES ==="
& pnputil.exe /enum-drivers 2>&1 | Select-String -Pattern 'usbpcap' -Context 2,2 | ForEach-Object { Write-Host ("  " + $_) }
Write-Host "DONE"
