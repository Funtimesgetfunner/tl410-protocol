Write-Host "==== COM3 ===="
Get-PnpDevice -Class Ports -ErrorAction SilentlyContinue |
  Where-Object { $_.FriendlyName -match 'COM3' } |
  Format-List Status, FriendlyName
Write-Host "==== AutoLaser ===="
Get-Process AutoLaser -ErrorAction SilentlyContinue |
  Format-List Id, ProcessName
if (-not (Get-Process AutoLaser -ErrorAction SilentlyContinue)) {
  Write-Host "AutoLaser: not running (good)"
}
Write-Host "==== serial owners (COM3) ===="
# Best-effort: list processes with open handles is heavy; just note open attempt later.
Write-Host DONE
