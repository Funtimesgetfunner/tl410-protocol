$found = Get-ChildItem 'E:\' -Filter '*.out' -Recurse -File -ErrorAction SilentlyContinue
if (-not $found) {
    Write-Host "NO .out FOUND ON E:\"
    Write-Host "--- E:\ top level ---"
    Get-ChildItem 'E:\' -ErrorAction SilentlyContinue | Select-Object -First 25 |
        ForEach-Object { Write-Host ("  " + $(if($_.PSIsContainer){"[D] "}else{"    "}) + $_.Name + $(if(-not $_.PSIsContainer){"  " + $_.Length}else{""})) }
} else {
    foreach ($f in $found) {
        $h = (Get-FileHash $f.FullName -Algorithm SHA256).Hash
        Write-Host ("FOUND:" + $f.FullName + ":" + $f.Length + ":" + $h)
    }
}
