$files = @(
    @{ Remote = 'C:\AutoLaser\SendData.dll';   Local = 'SendData.b64' },
    @{ Remote = 'C:\AutoLaser\TLSim.dll';      Local = 'TLSim.b64' },
    @{ Remote = 'C:\AutoLaser\tl_sim_param.json'; Local = 'tl_sim_param.b64' },
    @{ Remote = 'C:\AutoLaser\Tzgraphic.dll';  Local = 'Tzgraphic.b64' },
    @{ Remote = 'C:\AutoLaser\PathOptimize.dll'; Local = 'PathOptimize.b64' }
)
$outDir = 'E:\autolaser\rea-work\tl410-protocol\autolaser-files'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

foreach ($f in $files) {
    if (-not (Test-Path $f.Remote)) { Write-Host ("SKIP missing: " + $f.Remote); continue }
    $len = (Get-Item $f.Remote).Length
    Write-Host ("FETCH " + $f.Remote + "  (" + $len + " bytes)")
    $b64 = ssh msilaser ("powershell -NoProfile -Command [Convert]::ToBase64String([IO.File]::ReadAllBytes('" + $f.Remote + "'))") 2>$null
    if (-not $b64) { Write-Host "  FETCH FAILED"; continue }
    $clean = ($b64 -join '') -replace '[^A-Za-z0-9+/=]',''
    try {
        $bytes = [Convert]::FromBase64String($clean)
        $dest = Join-Path $outDir ($f.Local -replace '\.b64$','')
        [IO.File]::WriteAllBytes($dest, $bytes)
        Write-Host ("  saved " + $dest + "  " + $bytes.Length + " bytes  sha256=" + (Get-FileHash $dest -Algorithm SHA256).Hash.Substring(0,16))
    } catch {
        Write-Host ("  DECODE FAILED: " + $_.Exception.Message)
    }
}
Write-Host "DONE"
