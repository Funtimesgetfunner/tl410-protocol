$ErrorActionPreference = 'Continue'

Write-Host "=== INSTALL DRIVER VIA PNPUTIL ==="
$inf = 'C:\Program Files\USBPcap\USBPcap.inf'
if (-not (Test-Path $inf)) { Write-Host "  INF missing"; exit 2 }

$out = & pnputil.exe /add-driver $inf /install 2>&1
$out | ForEach-Object { Write-Host ("  " + $_) }
Write-Host ("  pnputil exit: " + $LASTEXITCODE)

Write-Host ""
Write-Host "=== SERVICE STATE ==="
$svc = Get-Service -Name USBPcap -ErrorAction SilentlyContinue
if ($svc) { Write-Host ("  " + $svc.Name + " = " + $svc.Status) } else { Write-Host "  still no USBPcap service" }

Write-Host ""
Write-Host "=== DRIVER FILE NOW PRESENT? ==="
Get-ChildItem 'C:\Windows\System32\drivers' -Filter '*usbpcap*' -ErrorAction SilentlyContinue |
    ForEach-Object { Write-Host ("  " + $_.Name + " " + $_.Length) }

Write-Host ""
Write-Host "=== TRY STARTING SERVICE ==="
if ($svc) {
    try { Start-Service USBPcap -ErrorAction Stop; Write-Host "  started" } catch { Write-Host ("  start failed: " + $_.Exception.Message) }
    (Get-Service USBPcap).Status | ForEach-Object { Write-Host ("  now: " + $_) }
}

Write-Host ""
Write-Host "=== LIST INTERFACES (stdin fed, 20s cap) ==="
$cmd = 'C:\Program Files\USBPcap\USBPcapCMD.exe'
$outFile = 'D:\_usb_list.txt'
if (Test-Path $outFile) { Remove-Item $outFile -Force }
$p = Start-Process -FilePath $cmd -ArgumentList '-A' -RedirectStandardOutput $outFile -RedirectStandardError "$outFile.err" -PassThru -WindowStyle Hidden -ErrorAction SilentlyContinue
if ($p) {
    if (-not $p.WaitForExit(20000)) {
        Write-Host "  timed out; killing"
        Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue
    } else { Write-Host ("  exited " + $p.ExitCode) }
}
if (Test-Path $outFile) {
    $c = Get-Content $outFile -ErrorAction SilentlyContinue
    if ($c) { Write-Host "  --- interfaces ---"; $c | Select-Object -First 30 | ForEach-Object { Write-Host ("  " + $_) } }
    else { Write-Host "  (no output)" }
}
if (Test-Path "$outFile.err") {
    $e = Get-Content "$outFile.err" -ErrorAction SilentlyContinue
    if ($e) { Write-Host "  --- stderr ---"; $e | Select-Object -First 15 | ForEach-Object { Write-Host ("  " + $_) } }
}
Write-Host "DONE"
