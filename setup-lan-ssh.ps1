# TL-410C capture host — LAN-only SSH setup
#
# Run this ON THE LASER MACHINE in an elevated PowerShell:
#
#     Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
#     .\setup-lan-ssh.ps1
#
# What it does, and why:
#   1. Installs/starts the OpenSSH server.
#   2. Opens TCP 22 ONLY to the local subnet (default 192.168.0.0/24).
#      Explicitly removes any broader existing sshd rule first, so a previous
#      "RemoteAddress Any" rule cannot silently widen the exposure.
#   3. Authorizes the capture key with a `from=` source restriction plus
#      no-port-forwarding / no-agent-forwarding / no-X11-forwarding, so the key
#      is unusable from any address outside the LAN and cannot be tunnelled.
#
# It deliberately does NOT forward port 22 on the router. Do not do that.

param(
    [string]$AllowedSubnet = '192.168.0.0/24',
    [string]$PublicKey     = 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIBhw9icD2bXPkqcRX8A5LiZSSFD/OByWFbX6jlvOgdAX tl410-capture'
)

$ErrorActionPreference = 'Stop'

function Assert-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $pr = New-Object Security.Principal.WindowsPrincipal($id)
    if (-not $pr.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Must run elevated (Run as Administrator).'
    }
}
Assert-Admin

Write-Host "== 1. OpenSSH server ==" -ForegroundColor Cyan
$cap = Get-WindowsCapability -Online -Name 'OpenSSH.Server*' | Select-Object -First 1
if ($cap.State -ne 'Installed') {
    Write-Host "  installing $($cap.Name) ..."
    Add-WindowsCapability -Online -Name $cap.Name | Out-Null
} else {
    Write-Host '  already installed'
}
Set-Service sshd -StartupType Automatic
if ((Get-Service sshd).Status -ne 'Running') { Start-Service sshd }
Write-Host "  sshd: $((Get-Service sshd).Status)"

Write-Host "== 2. Firewall (LAN only: $AllowedSubnet) ==" -ForegroundColor Cyan
# Remove any pre-existing sshd rules so a wider one cannot linger.
Get-NetFirewallRule -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -match 'OpenSSH|sshd' } |
    ForEach-Object {
        Write-Host "  removing existing rule: $($_.DisplayName)"
        Remove-NetFirewallRule -Name $_.Name
    }
New-NetFirewallRule `
    -Name 'sshd-lan-only' `
    -DisplayName "OpenSSH (LAN only: $AllowedSubnet)" `
    -Enabled True -Direction Inbound -Protocol TCP -Action Allow `
    -LocalPort 22 -RemoteAddress $AllowedSubnet -Profile Any | Out-Null
Write-Host "  rule created, RemoteAddress = $AllowedSubnet"

Write-Host '== 3. Authorized key (source-pinned, no forwarding) ==' -ForegroundColor Cyan
$restricted = "from=""$AllowedSubnet"",no-port-forwarding,no-agent-forwarding,no-X11-forwarding $PublicKey"

$user = $env:USERNAME
$adminGroup = (Get-LocalGroup -SID 'S-1-5-32-544').Name
$isMember = $false
try { $isMember = (Get-LocalGroupMember -Group $adminGroup -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -like "*\$user" }).Count -gt 0 } catch {}

if ($isMember) {
    Write-Host "  $user is in '$adminGroup' -> using administrators_authorized_keys"
    $akPath = Join-Path $env:ProgramData 'ssh\administrators_authorized_keys'
    New-Item -ItemType Directory -Force -Path (Split-Path $akPath) | Out-Null
    if (-not (Test-Path $akPath)) { New-Item -ItemType File -Path $akPath | Out-Null }

    $existing = @(Get-Content $akPath -ErrorAction SilentlyContinue | Where-Object { $_ -notmatch 'tl410-capture' })
    ($existing + $restricted) | Set-Content $akPath -Encoding ascii

    # sshd refuses to use this file unless only SYSTEM and Administrators can access it.
    icacls $akPath /inheritance:r | Out-Null
    icacls $akPath /grant "${adminGroup}:F" | Out-Null
    icacls $akPath /grant 'SYSTEM:F' | Out-Null
    Write-Host "  wrote $akPath"
} else {
    Write-Host "  standard user -> using per-user authorized_keys"
    $sshd = Join-Path $env:USERPROFILE '.ssh'
    New-Item -ItemType Directory -Force -Path $sshd | Out-Null
    $akPath = Join-Path $sshd 'authorized_keys'
    $existing = @(Get-Content $akPath -ErrorAction SilentlyContinue | Where-Object { $_ -notmatch 'tl410-capture' })
    ($existing + $restricted) | Set-Content $akPath -Encoding ascii
    icacls $akPath /inheritance:r | Out-Null
    icacls $akPath /grant "${env:USERNAME}:F" | Out-Null
    Write-Host "  wrote $akPath"
}

Write-Host '== 4. Report ==' -ForegroundColor Cyan
Restart-Service sshd
Write-Host "  sshd restarted"
Write-Host ''
Write-Host '  Listening addresses:'
Get-NetTCPConnection -LocalPort 22 -State Listen -ErrorAction SilentlyContinue |
    ForEach-Object { Write-Host "    $($_.LocalAddress):$($_.LocalPort)" }
Write-Host ''
Write-Host '  LAN IPv4 addresses (give one of these to the analysis machine):'
Get-NetIPAddress -AddressFamily IPv4 |
    Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } |
    ForEach-Object { Write-Host "    $($_.IPAddress)  [$($_.InterfaceAlias)]" }
Write-Host ''
Write-Host '  Username to report: ' -NoNewline; Write-Host $env:USERNAME -ForegroundColor Yellow
Write-Host ''
Write-Host '  Checks:'
Write-Host '   - Do NOT port-forward 22 on your router.'
Write-Host "   - If an address above is ZeroTier/Tailscale (e.g. 10.x), do NOT use it for this;"
Write-Host '     the key would be reachable from every device on that overlay network.'
Write-Host '   - Prefer the 192.168.x.x LAN address from the same subnet as the analysis machine.'
