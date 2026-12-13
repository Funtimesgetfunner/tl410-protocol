$ErrorActionPreference = 'Continue'

Write-Host "=== LAUNCH AutoLaser ==="
$exe = 'C:\AutoLaser\AutoLaser.exe'
if (-not (Test-Path $exe)) { Write-Host "  exe missing"; exit 2 }

$before = @(Get-Process AutoLaser -ErrorAction SilentlyContinue).Count
if ($before -eq 0) {
    Start-Process -FilePath $exe -WorkingDirectory 'C:\AutoLaser'
    Write-Host "  launched, waiting 25s for main window..."
} else {
    Write-Host "  already running"
}
Start-Sleep -Seconds 25

$p = Get-Process AutoLaser -ErrorAction SilentlyContinue
if (-not $p) { Write-Host "  process did not start"; exit 3 }
$p | ForEach-Object { Write-Host ("  pid=" + $_.Id + " responding=" + $_.Responding + " title='" + $_.MainWindowTitle + "' hwnd=" + $_.MainWindowHandle) }

Write-Host ""
Write-Host "=== SESSION INFO (is a GUI session attached?) ==="
$sess = (Get-Process -Id $p[0].Id).SessionId
Write-Host ("  AutoLaser sessionId = " + $sess)
Write-Host ("  current sessionId   = " + (Get-Process -Id $PID).SessionId)
Write-Host "  (if these differ, GUI automation from SSH may not work)"

Write-Host ""
Write-Host "=== ENUM TOP-LEVEL WINDOWS ==="
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root = [System.Windows.Automation.AutomationElement]::RootElement
$all = $root.FindAll([System.Windows.Automation.TreeScope]::Children, [System.Windows.Automation.Condition]::TrueCondition)
Write-Host ("  top-level windows visible: " + $all.Count)
foreach ($e in $all) {
    $nm = $e.Current.Name
    if ($nm) { Write-Host ("    '" + $nm + "' class=" + $e.Current.ClassName + " pid=" + $e.Current.ProcessId) }
}
Write-Host "DONE"
