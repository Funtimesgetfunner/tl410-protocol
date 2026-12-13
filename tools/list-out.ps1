$found = Get-ChildItem 'E:\' -Filter '*.out' -Recurse -File -ErrorAction SilentlyContinue
if (-not $found) { Write-Host "none" }
foreach ($f in $found) {
    $h = (Get-FileHash $f.FullName -Algorithm SHA256).Hash
    Write-Host ("OUT:" + $f.FullName + ":" + $f.Length + ":" + $h + ":" + $f.LastWriteTime)
}
