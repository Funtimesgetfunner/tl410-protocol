$ErrorActionPreference = 'SilentlyContinue'
Write-Output "=== HOST ==="
Write-Output ("Computer: " + $env:COMPUTERNAME)
Write-Output ("Elevated: " + ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))

Write-Output ""
Write-Output "=== FTDI / LASER DEVICE (VID_0403&PID_6001) ==="
$ftdi = Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match 'VID_0403&PID_6001' }
if ($ftdi) {
    $ftdi | ForEach-Object {
        Write-Output ("  Name   : " + $_.FriendlyName)
        Write-Output ("  Status : " + $_.Status)
        Write-Output ("  Problem: " + $_.Problem)
        Write-Output ("  Instance: " + $_.InstanceId)
    }
} else {
    Write-Output "  NOT FOUND"
    Write-Output "  --- any FTDI/0403 device ---"
    Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -match 'VID_0403' } | ForEach-Object {
        Write-Output ("    " + $_.FriendlyName + " | " + $_.InstanceId)
    }
}

Write-Output ""
Write-Output "=== SERIAL PORTS ==="
$ports = Get-CimInstance Win32_SerialPort
if ($ports) { $ports | ForEach-Object { Write-Output ("  " + $_.DeviceID + "  " + $_.Description) } }
else { Write-Output "  none via Win32_SerialPort" }
Write-Output "  --- registry COM list ---"
Get-ItemProperty 'HKLM:\HARDWARE\DEVICEMAP\SERIALCOMM' | Select-Object -Property * -Exclude PS* | Format-List | Out-String | Write-Output

Write-Output ""
Write-Output "=== USBPcap ==="
$usbpcap = "C:\Program Files\USBPcap\USBPcapCMD.exe"
if (Test-Path $usbpcap) {
    Write-Output ("  installed: " + $usbpcap)
    $v = (Get-Item $usbpcap).VersionInfo
    Write-Output ("  version  : " + $v.FileVersion)
} else {
    Write-Output "  NOT INSTALLED"
    Get-ChildItem "C:\Program Files","C:\Program Files (x86)" -Directory | Where-Object { $_.Name -match 'USBPcap|Wireshark' } | ForEach-Object { Write-Output ("  dir: " + $_.FullName) }
}

Write-Output ""
Write-Output "=== AUTOLASER / TOPWISDOM SOFTWARE ==="
$found = @()
foreach ($root in @('C:\Program Files','C:\Program Files (x86)')) {
    Get-ChildItem $root -Directory | Where-Object { $_.Name -match 'autolaser|topwisdom|laser|topcut|topemb' } | ForEach-Object { $found += $_.FullName }
}
if ($found) { $found | ForEach-Object { Write-Output ("  " + $_) } } else { Write-Output "  none in Program Files" }
Write-Output "  --- running processes ---"
Get-Process | Where-Object { $_.Name -match 'autolaser|laser|topwisdom|topemb' } | ForEach-Object { Write-Output ("    " + $_.Name + " (pid " + $_.Id + ")") }

Write-Output ""
Write-Output "=== USB CONTROLLERS / HUBS (for USBPcap target) ==="
Get-PnpDevice -PresentOnly -Class USB | Where-Object { $_.FriendlyName -match 'Host Controller|Root Hub' } | ForEach-Object {
    Write-Output ("  " + $_.FriendlyName + " | " + $_.InstanceId)
}
