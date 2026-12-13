# TL-410C baud-rate / handshake probe.
#
# SAFETY: this script sends exactly ONE payload - the documented connect handshake
# "ccEccU" (ASCII 63 63 45 63 63 55) - and only listens otherwise. It never sends
# motion, power, job, or configuration commands.
#
# Method per baud rate:
#   1. open COM3 8N1, no flow control, DTR/RTS left deasserted
#   2. passively listen 1.2 s (some controllers announce on connect)
#   3. send the handshake once
#   4. listen 1.8 s, capture the reply
#   5. close, small gap, next rate

$ErrorActionPreference = 'Continue'
$portName = 'COM3'
$handshake = [System.Text.Encoding]::ASCII.GetBytes('ccEccU')

# 3000000 first (forum reports ~3 Mbps), then conventional ladder downward.
$rates = @(3000000, 921600, 460800, 230400, 115200, 57600, 38400, 19200, 9600)

function Format-HexDump {
    param([byte[]]$Data)
    if (-not $Data -or $Data.Length -eq 0) { return '      (nothing)' }
    $sb = New-Object System.Text.StringBuilder
    for ($i = 0; $i -lt $Data.Length; $i += 16) {
        $n = [Math]::Min(16, $Data.Length - $i)
        $hex = ($Data[$i..($i+$n-1)] | ForEach-Object { $_.ToString('x2') }) -join ' '
        $asc = -join ($Data[$i..($i+$n-1)] | ForEach-Object {
            if ($_ -ge 32 -and $_ -lt 127) { [char]$_ } else { '.' }
        })
        [void]$sb.AppendLine(('      {0:x4}  {1,-48}  {2}' -f $i, $hex, $asc))
    }
    return $sb.ToString().TrimEnd()
}

Write-Host "=== TL-410C PROBE ==="
Write-Host ("  port      : " + $portName)
Write-Host ("  handshake : ccEccU  (" + (($handshake | ForEach-Object { $_.ToString('x2') }) -join ' ') + ")")
Write-Host ("  rates     : " + ($rates -join ', '))
Write-Host ""

$results = @()

foreach ($rate in $rates) {
    Write-Host ("--- " + $rate + " baud ---")
    $sp = $null
    try {
        $sp = New-Object System.IO.Ports.SerialPort $portName, $rate, 'None', 8, 'One'
        $sp.ReadTimeout = 300
        $sp.WriteTimeout = 1000
        $sp.DtrEnable = $false
        $sp.RtsEnable = $false
        $sp.Handshake = 'None'
        $sp.Open()
        Write-Host "    opened"
    } catch {
        Write-Host ("    OPEN FAILED: " + $_.Exception.Message)
        if ($sp) { try { $sp.Dispose() } catch {} }
        $results += [pscustomobject]@{ Baud = $rate; Status = 'open-failed'; Reply = '' }
        continue
    }

    # Phase 1: passive listen
    $passive = New-Object System.Collections.Generic.List[byte]
    $deadline = (Get-Date).AddMilliseconds(1200)
    while ((Get-Date) -lt $deadline) {
        try {
            $b = $sp.ReadByte()
            if ($b -ge 0) { $passive.Add([byte]$b) }
        } catch { }
    }

    # Phase 2: send handshake, then listen
    $reply = New-Object System.Collections.Generic.List[byte]
    $sent = $false
    try {
        $sp.DiscardInBuffer()
        $sp.Write($handshake, 0, $handshake.Length)
        $sp.BaseStream.Flush()
        $sent = $true
    } catch {
        Write-Host ("    WRITE FAILED: " + $_.Exception.Message)
    }

    if ($sent) {
        $deadline = (Get-Date).AddMilliseconds(1800)
        while ((Get-Date) -lt $deadline) {
            try {
                $b = $sp.ReadByte()
                if ($b -ge 0) { $reply.Add([byte]$b) }
            } catch { }
        }
    }

    try { $sp.Close() } catch {}
    try { $sp.Dispose() } catch {}
    Start-Sleep -Milliseconds 400

    $pBytes = $passive.ToArray()
    $rBytes = $reply.ToArray()

    if ($pBytes.Length -gt 0) {
        Write-Host ("    PASSIVE " + $pBytes.Length + " bytes:")
        Write-Host (Format-HexDump $pBytes)
    }
    if ($rBytes.Length -gt 0) {
        Write-Host ("    REPLY " + $rBytes.Length + " bytes:")
        Write-Host (Format-HexDump $rBytes)
        $rt = -join ($rBytes | ForEach-Object { if ($_ -ge 32 -and $_ -lt 127) { [char]$_ } else { '.' } })
        Write-Host ("    ascii: " + $rt)
    }
    if ($pBytes.Length -eq 0 -and $rBytes.Length -eq 0) {
        Write-Host "    (silence - no valid framing at this rate)"
    }

    $status = if ($rBytes.Length -gt 0) { 'replied' } elseif ($pBytes.Length -gt 0) { 'passive-only' } else { 'silent' }
    $ascii = -join ($rBytes | ForEach-Object { if ($_ -ge 32 -and $_ -lt 127) { [char]$_ } else { '.' } })
    $results += [pscustomobject]@{ Baud = $rate; Status = $status; Reply = $ascii; Bytes = $rBytes.Length }
    Write-Host ""
}

Write-Host "=== SUMMARY ==="
$results | Format-Table -AutoSize | Out-String | Write-Host
Write-Host "DONE"
