$ErrorActionPreference = 'Continue'

Write-Host "=== C:\AutoLaser CONTENTS ==="
Get-ChildItem 'C:\AutoLaser' -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Host ("  " + $(if($_.PSIsContainer){"[DIR] "}else{"      "}) + $_.Name + $(if(-not $_.PSIsContainer){"  " + $_.Length}else{""}))
}

Write-Host ""
Write-Host "=== CONFIG/INI FILES ==="
Get-ChildItem 'C:\AutoLaser' -Recurse -File -Include '*.ini','*.cfg','*.xml','*.dat','*.json' -ErrorAction SilentlyContinue |
    Select-Object -First 40 | ForEach-Object { Write-Host ("  " + $_.FullName + "  (" + $_.Length + "b)") }

Write-Host ""
Write-Host "=== HUNT FOR BAUD/COM SETTINGS ==="
Get-ChildItem 'C:\AutoLaser' -Recurse -File -Include '*.ini','*.cfg','*.xml' -ErrorAction SilentlyContinue |
    Select-Object -First 40 | ForEach-Object {
        $t = Get-Content $_.FullName -Raw -ErrorAction SilentlyContinue
        if ($t -match '(?i)(baud|com\d|port|9600|19200|38400|57600|115200|921600|1000000|3000000)') {
            Write-Host ("  --- " + $_.Name + " ---")
            ($t -split "`r?`n") | Where-Object { $_ -match '(?i)(baud|com\d|port|9600|19200|38400|57600|115200|921600)' } |
                Select-Object -First 12 | ForEach-Object { Write-Host ("    " + $_.Trim()) }
        }
    }

Write-Host ""
Write-Host "=== EXE LIST ==="
Get-ChildItem 'C:\AutoLaser' -Recurse -File -Filter '*.exe' -ErrorAction SilentlyContinue |
    Select-Object -First 25 | ForEach-Object { Write-Host ("  " + $_.FullName + "  " + $_.Length) }

Write-Host ""
Write-Host "=== DLLs (protocol hints) ==="
Get-ChildItem 'C:\AutoLaser' -Recurse -File -Filter '*.dll' -ErrorAction SilentlyContinue |
    Select-Object -First 40 | ForEach-Object { Write-Host ("  " + $_.Name + "  " + $_.Length) }
Write-Host "DONE"
