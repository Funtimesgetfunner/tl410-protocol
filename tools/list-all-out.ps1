$found = Get-ChildItem 'E:\' -Filter '*.out' -Recurse -File -ErrorAction SilentlyContinue |
         Sort-Object LastWriteTime -Descending
Write-Host ("OUT files: " + $found.Count)
foreach ($f in $found) {
    $h = (Get-FileHash $f.FullName -Algorithm SHA256).Hash
    Write-Host ("FILE:" + $f.FullName + "|" + $f.Length + "|" + $h + "|" + $f.LastWriteTime.ToString('HH:mm:ss'))
}
