$targets = @('E:\Tzoutput69.out', 'E:\Tzoutput.out')
foreach ($t in $targets) {
    if (-not (Test-Path $t)) { Write-Host ("SKIP:" + $t); continue }
    $len = (Get-Item $t).Length
    $hash = (Get-FileHash $t -Algorithm SHA256).Hash
    Write-Output ("BEGIN:" + $t + ":" + $len + ":" + $hash)
    Write-Output ([Convert]::ToBase64String([IO.File]::ReadAllBytes($t)))
    Write-Output "END"
}
Write-Output "ALLDONE"
