import base64
import hashlib
import subprocess
import sys
from pathlib import Path

src = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth\generated_100mm.out")
if not src.exists():
    print(f"error: missing {src}")
    raise SystemExit(2)

data = src.read_bytes()
b64 = base64.b64encode(data).decode()
sha = hashlib.sha256(data).hexdigest().upper()
print(f"pushing {src.name}: {len(data)} bytes, sha256 {sha}")

# Write via base64 on the remote, then verify the hash there.
remote_cmd = (
    "$b64='" + b64 + "'; "
    "$p='E:\\KizamuBeam_100mm.out'; "
    "[IO.File]::WriteAllBytes($p, [Convert]::FromBase64String($b64)); "
    "$h=(Get-FileHash $p -Algorithm SHA256).Hash; "
    "Write-Output ('WROTE:'+$p); "
    "Write-Output ('SIZE:'+(Get-Item $p).Length); "
    "Write-Output ('SHA:'+$h)"
)

r = subprocess.run(
    ["ssh", "msilaser", f'powershell -NoProfile -Command "{remote_cmd}"'],
    capture_output=True, text=True, timeout=120,
)
print("--- remote ---")
print(r.stdout.strip())
if r.stderr.strip():
    print("--- stderr ---")
    print(r.stderr.strip()[:800])
