# Install USBPcap and enumerate capture targets on the laser host.
# Read-only w.r.t. the laser: nothing here moves the gantry or talks to the controller.

$ErrorActionPreference = 'Continue'
Write-Host "=== DISKS ===" 
Get-CimInstance Win32_LogicalDisk | ForEach-Object {
    Write-Host ("  {0} type={1} free={2:N1}GB" -f $_.DeviceID, $_.DriveType, ($_.FreeSpace/1GB))
}

Write-Host ""
Write-Host "=== USBPcap presence ==="
$cmd = 'C:\Program Files\USBPcap\USBPcapCMD.exe'
if (Test-Path $cmd) {
    Write-Host "  already installed: $cmd"
} else {
    Write-Host "  not installed; looking for staged installer"
    $candidates = @(
        "$env:TEMP\USBPcapSetup-1.5.4.0.exe",
        (Join-Path $env:USERPROFILE 'USBPcapSetup-1.5.4.0.exe')
    )
    $inst = $candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $inst) {
        Write-Host "  INSTALLER NOT FOUND in: $($candidates -join ', ')"
        exit 2
    }
    Write-Host "  installing from $inst (silent)"
    $p = Start-Process -FilePath $inst -ArgumentList '/S' -Wait -PassThru -ErrorAction Stop
    Write-Host ("  installer exit code: " + $p.ExitCode)
    Start-Sleep -Seconds 3
}

Write-Host ""
Write-Host "=== USBPcapCMD check ==="
if (Test-Path $cmd) {
    $v = (Get-Item $cmd).VersionInfo
    Write-Host ("  OK  version " + $v.FileVersion)
} else {
    Write-Host "  STILL MISSING after install attempt"
    Get-ChildItem 'C:\Program Files','C:\Program Files (x86)' -Directory -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -match 'USBPcap|Wireshark' } |
        ForEach-Object { Write-Host ("  dir: " + $_.FullName) }
    exit 3
}

Write-Host ""
Write-Host "=== USBPcap interfaces (-A) ==="
& $cmd -A 2>&1 | ForEach-Object { Write-Host ("  " + $_) }

Write-Host ""
Write-Host "=== FTDI device tree position ==="
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match 'VID_0403&PID_6001' } | ForEach-Object {
    Write-Host ("  " + $_.FriendlyName + " | " + $_.InstanceId + " | " + $_.Status)
}

Write-Host ""
Write-Host "DONE"
