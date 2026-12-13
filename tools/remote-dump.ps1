# Runs ON THE REMOTE host. Emits base64 blocks with markers so the caller can split them.
$targets = @(
    'C:\AutoLaser\SendData.dll',
    'C:\AutoLaser\TLSim.dll',
    'C:\AutoLaser\tl_sim_param.json',
    'C:\AutoLaser\Tzgraphic.dll',
    'C:\AutoLaser\PathOptimize.dll',
    'C:\AutoLaser\ReadText.dll'
)
foreach ($t in $targets) {
    if (-not (Test-Path $t)) {
        Write-Output ("SKIP:" + $t)
        continue
    }
    $len = (Get-Item $t).Length
    $hash = (Get-FileHash $t -Algorithm SHA256).Hash
    Write-Output ("BEGIN:" + $t + ":" + $len + ":" + $hash)
    $b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes($t))
    Write-Output $b64
    Write-Output "END"
}
Write-Output "ALLDONE"
