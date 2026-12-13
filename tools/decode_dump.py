import base64
import hashlib
import os
from pathlib import Path

dump = Path(r"E:\autolaser\rea-work\tl410-protocol\autolaser-files\dump.txt")
outdir = Path(r"E:\autolaser\rea-work\tl410-protocol\autolaser-files")
raw = dump.read_text(encoding="ascii", errors="replace")

lines = raw.splitlines()
i = 0
written = []
while i < len(lines):
    ln = lines[i].strip()
    if ln.startswith("BEGIN:"):
        parts = ln.split(":")
        # BEGIN:C:\path:length:sha256  -> note drive letter contains a colon
        sha = parts[-1]
        length = int(parts[-2])
        remote = ":".join(parts[1:-2])
        name = os.path.basename(remote)
        # collect base64 until END
        b64_parts = []
        i += 1
        while i < len(lines) and lines[i].strip() != "END":
            b64_parts.append(lines[i].strip())
            i += 1
        b64 = "".join(b64_parts)
        try:
            data = base64.b64decode(b64, validate=False)
        except Exception as e:
            print(f"  DECODE FAIL {name}: {e}")
            i += 1
            continue
        digest = hashlib.sha256(data).hexdigest().upper()
        ok_len = len(data) == length
        ok_hash = digest == sha.upper()
        dest = outdir / name
        dest.write_bytes(data)
        status = "OK" if (ok_len and ok_hash) else "MISMATCH"
        print(f"  {status:9} {name:22} {len(data):>8} bytes (want {length:>8})  {digest[:16]}")
        if not ok_hash:
            print(f"            expected {sha[:16]}...")
        written.append((name, dest, len(data), ok_hash))
    i += 1

print()
print(f"decoded {len(written)} files into {outdir}")
