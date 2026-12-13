import base64, hashlib, os
from pathlib import Path

dump = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth\dump.txt")
outdir = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth")
lines = dump.read_text(encoding="ascii", errors="replace").splitlines()

i = 0
while i < len(lines):
    if lines[i].startswith("BEGIN:"):
        parts = lines[i].split(":")
        sha, length = parts[-1], int(parts[-2])
        remote = ":".join(parts[1:-2])
        name = os.path.basename(remote)
        i += 1
        b64 = []
        while i < len(lines) and lines[i].strip() != "END":
            b64.append(lines[i].strip()); i += 1
        data = base64.b64decode("".join(b64))
        digest = hashlib.sha256(data).hexdigest().upper()
        dest = outdir / name
        dest.write_bytes(data)
        print(f"size {len(data)} (want {length})  {'OK' if len(data)==length else 'LEN MISMATCH'}")
        print(f"sha  {digest}")
        print(f"want {sha}  {'OK' if digest==sha.upper() else 'HASH MISMATCH'}")
        print(f"saved {dest}")
    i += 1
