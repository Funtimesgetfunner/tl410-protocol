# TL-410C probe, phase 2: port-setup variants.
#
# SAFETY: identical payload to phase 1 - only the connect handshake "ccEccU",
# plus passive listening. No motion, power, job or config commands.
#
# Purpose: phase 1 was silent at every baud rate. The usual causes are
#   (a) DTR/RTS left deasserted (FTDI boards commonly gate the MCU UART on these)
#   (b) hardware flow control required (RTS/CTS), so the FTDI refuses to send
#   (c) the controller emits an unsolicited banner only after DTR toggles
# This script varies those while keeping the byte payload constant.

$ErrorActionPreference = 'Continue'
$portName = 'COM3'
$handshake = [System.Text.Encoding]::ASCII.GetBytes('ccEccU')

function Dump {
    param([byte[]]$Data)
    if (-not $Data -or $Data.Length -eq 0) { return '      (nothing)' }
    $sb = New-Object System.Text.StringBuilder
    for ($i = 0; $i -lt $Data.Length; $i += 16) {
        $n = [Math]::Min(16, $Data.Length - $i)
        $hex = ($Data[$i..($i+$n-1)] | ForEach-Object { $_.ToString('x2') }) -join ' '
        $asc = -join ($Data[$i..($i+$n-1)] | ForEach-Object { if ($_ -ge 32 -and $_ -lt 127) { [char]$_ } else { '.' } })
        [void]$sb.AppendLine(('      {0:x4}  {1,-48}  {2}' -f $i, $hex, $asc))
    }
    return $sb.ToString().TrimEnd()
}

function Try-Probe {
    param([int]$Baud, [bool]$Dtr, [bool]$Rts, [string]$Hs)

    $label = "$Baud dtr=$Dtr rts=$Rts hs=$Hs"
    Write-Host ("--- " + $label + " ---")

    $sp = $null
    try {
        $sp = New-Object System.IO.Ports.SerialPort $portName, $Baud, 'None', 8, 'One'
        $sp.ReadTimeout = 300
        $sp.WriteTimeout = 2000
        $sp.Handshake = $Hs
        $sp.Open()
        $sp.DtrEnable = $Dtr
        $sp.RtsEnable = $Rts
        Start-Sleep -Milliseconds 250
    } catch {
        Write-Host ("    OPEN FAILED: " + $_.Exception.Message)
        if ($sp) { try { $sp.Dispose() } catch {} }
        return $null
    }

    # passive listen 1.5 s (catch an unsolicited banner)
    $passive = New-Object System.Collections.Generic.List[byte]
    $dl = (Get-Date).AddMilliseconds(1500)
    while ((Get-Date) -lt $dl) {
        try { $b = $sp.ReadByte(); if ($b -ge 0) { $passive.Add([byte]$b) } } catch {}
    }

    # send handshake, listen 2 s
    $reply = New-Object System.Collections.Generic.List[byte]
    $writeErr = $null
    try {
        $sp.DiscardInBuffer()
        $sp.Write($handshake, 0, $handshake.Length)
        $sp.BaseStream.Flush()
    } catch {
        $writeErr = $_.Exception.Message
        Write-Host ("    WRITE FAILED: " + $writeErr)
    }
    if (-not $writeErr) {
        $dl = (Get-Date).AddMilliseconds(2000)
        while ((Get-Date) -lt $dl) {
            try { $b = $sp.ReadByte(); if ($b -ge 0) { $reply.Add([byte]$b) } } catch {}
        }
    }

    try { $sp.Close() } catch {}
    try { $sp.Dispose() } catch {}
    Start-Sleep -Milliseconds 350

    $p = $passive.ToArray(); $r = $reply.ToArray()
    if ($p.Length -gt 0) { Write-Host ("    PASSIVE " + $p.Length + ":"); Write-Host (Dump $p) }
    if ($r.Length -gt 0) {
        Write-Host ("    REPLY " + $r.Length + ":")
        Write-Host (Dump $r)
        Write-Host ("    ascii: " + (-join ($r | ForEach-Object { if ($_ -ge 32 -and $_ -lt 127) { [char]$_ } else { '.' } })))
    }
    if ($p.Length -eq 0 -and $r.Length -eq 0 -and -not $writeErr) { Write-Host "    (silence)" }

    $ascii = -join ($r | ForEach-Object { if ($_ -ge 32 -and $_ -lt 127) { [char]$_ } else { '.' } })
    return [pscustomobject]@{
        Setup = $label; Written = [int](-not [bool]$writeErr)
        Passive = $p.Length; Reply = $r.Length; Ascii = $ascii
    }
}

Write-Host "=== TL-410C PROBE PHASE 2 (port setup variants) ==="
Write-Host ""

$all = @()

# The two most likely rates per the forum report, across DTR/RTS/flow-control combos.
foreach ($baud in @(921600, 115200)) {
    foreach ($combo in @(
        @{ d = $true;  r = $true;  h = 'None' },
        @{ d = $true;  r = $true;  h = 'RequestToSend' },
        @{ d = $true;  r = $false; h = 'None' },
        @{ d = $false; r = $true;  h = 'None' }
    )) {
        $res = Try-Probe -Baud $baud -Dtr $combo.d -Rts $combo.r -Hs $combo.h
        if ($res) { $all += $res }
    }
}

# One attempt with XOnXOff at each of the two fast rates, in case it is software flow control.
foreach ($baud in @(921600, 115200)) {
    $res = Try-Probe -Baud $baud -Dtr $true -Rts $true -Hs 'XOnXOff'
    if ($res) { $all += $res }
}

Write-Host ""
Write-Host "=== SUMMARY ==="
$all | Format-Table -AutoSize | Out-String | Write-Host

Write-Host "=== INTERPRETATION HINTS ==="
$anyReply = ($all | Where-Object { $_.Reply -gt 0 }).Count -gt 0
$anyPassive = ($all | Where-Object { $_.Passive -gt 0 }).Count -gt 0
if ($anyReply) {
    Write-Host "  A setup produced a reply - see the dump above for framing."
} elseif ($anyPassive) {
    Write-Host "  Only passive bytes - controller may send a banner but ignores ccEccU."
} else {
    Write-Host "  Still silent everywhere. Most likely the controller is not speaking"
    Write-Host "  simple ASCII ccEccU on a VCP port at all. AutoLaser ships libusbK.dll"
    Write-Host "  and a UsbDk upper filter is installed, so it probably drives the FTDI"
    Write-Host "  chip directly (D2XX/libusbK) with its own framing and an encrypted or"
    Write-Host "  binary connect sequence. Static analysis of SendData.dll / AutoLaser.exe"
    Write-Host "  is then the right next step, not blind serial probing."
}
Write-Host "DONE"
