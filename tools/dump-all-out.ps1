$found = Get-ChildItem 'E:\' -Filter '*.out' -Recurse -File -ErrorAction SilentlyContinue |
         Sort-Object LastWriteTime
if (-not $found) { Write-Host "NONE"; exit 0 }
foreach ($f in $found) {
    $len = $f.Length
    $hash = (Get-FileHash $f.FullName -Algorithm SHA256).Hash
    Write-Output ("META:" + $f.FullName + ":" + $len + ":" + $hash + ":" + $f.LastWriteTime.ToString('HH:mm:ss'))
}
foreach ($f in $found) {
    $len = $f.Length
    $hash = (Get-FileHash $f.FullName -Algorithm SHA256).Hash
    Write-Output ("BEGIN:" + $f.FullName + ":" + $len + ":" + $hash)
    Write-Output ([Convert]::ToBase64String([IO.File]::ReadAllBytes($f.FullName)))
    Write-Output "END"
}
Write-Output "ALLDONE"
