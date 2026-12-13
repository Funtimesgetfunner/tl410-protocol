$t = 'E:\Tzoutput.out'
if (-not (Test-Path $t)) { Write-Host "MISSING"; exit 2 }
$len = (Get-Item $t).Length
$hash = (Get-FileHash $t -Algorithm SHA256).Hash
Write-Output ("BEGIN:" + $t + ":" + $len + ":" + $hash)
Write-Output ([Convert]::ToBase64String([IO.File]::ReadAllBytes($t)))
Write-Output "END"
Write-Output "ALLDONE"
