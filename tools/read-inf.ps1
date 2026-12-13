Write-Host "=== USBPcap.inf ==="
Get-Content 'C:\Program Files\USBPcap\USBPcap.inf' -ErrorAction SilentlyContinue | ForEach-Object { Write-Host $_ }

Write-Host ""
Write-Host "=== oem179.inf present? ==="
if (Test-Path 'C:\Windows\INF\oem179.inf') { Write-Host "  yes" } else { Write-Host "  no" }

Write-Host ""
Write-Host "=== any usbpcap entries in registry services ==="
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Services' -ErrorAction SilentlyContinue |
    Where-Object { $_.PSChildName -match 'usbpcap' } |
    ForEach-Object { Write-Host ("  " + $_.PSChildName) }

Write-Host ""
Write-Host "=== upper filters on USB controllers ==="
Get-ChildItem 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{36fc9e60-c465-11cf-8056-444553540000}' -ErrorAction SilentlyContinue |
    ForEach-Object { Write-Host ("  " + $_.PSChildName) }
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{36fc9e60-c465-11cf-8056-444553540000}' -ErrorAction SilentlyContinue |
    Select-Object UpperFilters, LowerFilters | Format-List | Out-String | Write-Host
