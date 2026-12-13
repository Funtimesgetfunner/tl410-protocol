import base64
import hashlib
import subprocess
from pathlib import Path

src = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth\generated_100mm_all.out")
data = src.read_bytes()
b64 = base64.b64encode(data).decode()
sha = hashlib.sha256(data).hexdigest().upper()
print(f"pushing {src.name}: {len(data)} bytes, sha256 {sha}")

remote_cmd = (
    "$b64='" + b64 + "'; "
    "$p='E:\\KizamuBeam_100mm_v2.out'; "
    "[IO.File]::WriteAllBytes($p, [Convert]::FromBase64String($b64)); "
    "Write-Output ('WROTE:'+$p); "
    "Write-Output ('SIZE:'+(Get-Item $p).Length); "
    "Write-Output ('SHA:'+(Get-FileHash $p -Algorithm SHA256).Hash)"
)

r = subprocess.run(
    ["ssh", "msilaser", f'powershell -NoProfile -Command "{remote_cmd}"'],
    capture_output=True, text=True, timeout=120,
)
print("--- remote ---")
print(r.stdout.strip())
if r.stderr.strip():
    print("--- stderr ---")
    print(r.stderr.strip()[:500])
