$p = Get-Process AutoLaser -ErrorAction SilentlyContinue
if ($p) {
    Write-Host ("AutoLaser RUNNING  pid=" + $p.Id + "  responding=" + $p.Responding)
    Write-Host ("  window title: '" + $p.MainWindowTitle + "'")
    Write-Host ("  sessionId   : " + $p.SessionId)
} else {
    Write-Host "AutoLaser NOT running"
}
Write-Host ("current sessionId: " + (Get-Process -Id $PID).SessionId)
Write-Host ""
Write-Host "=== .out files present ==="
$found = Get-ChildItem 'C:\AutoLaser' -Filter '*.out' -Recurse -File -ErrorAction SilentlyContinue
if ($found) { $found | ForEach-Object { Write-Host ("  " + $_.FullName + "  " + $_.Length + "b  " + $_.LastWriteTime) } }
else { Write-Host "  none yet" }
Write-Host ""
Write-Host "=== work dir ==="
Get-ChildItem 'C:\AutoLaser\work' -ErrorAction SilentlyContinue | Select-Object -First 10 |
    ForEach-Object { Write-Host ("  " + $_.Name + " " + $_.Length) }
