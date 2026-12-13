import base64
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode

dump = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth\dump2.txt")
raw = dump.read_text(encoding="ascii", errors="replace")
lines = raw.splitlines()

files = {}
i = 0
while i < len(lines):
    ln = lines[i].strip()
    if ln.startswith("BEGIN:"):
        parts = ln.split(":")
        sha = parts[-1]
        length = int(parts[-2])
        remote = ":".join(parts[1:-2])
        name = os.path.basename(remote)
        i += 1
        b64 = []
        while i < len(lines) and lines[i].strip() != "END":
            b64.append(lines[i].strip())
            i += 1
        data = base64.b64decode("".join(b64))
        digest = hashlib.sha256(data).hexdigest().upper()
        ok = digest == sha.upper() and len(data) == length
        print(f"  {'OK ' if ok else 'BAD'} {name}  {len(data)} bytes")
        files[name] = data
    i += 1


def d5s(x):
    v = 0
    for c in x[:5]:
        v = (v << 7) | (c & 0x7F)
    if v & (1 << 34):
        v -= (1 << 35)
    return v


print()
for name, data in files.items():
    f = decode(data)
    print("=" * 62)
    print(f"{name}: body {len(f.body)} bytes")
    print("=" * 62)

    # axis extents
    b = f.body
    i = 0
    print("  e3 01 axis records:")
    while i <= len(b) - 9:
        if b[i] == 0xE3 and b[i + 1] == 0x01:
            axis = b[i + 2]
            v = d5s(b[i + 4:i + 9])
            lbl = "X" if axis == 0 else ("Y" if axis == 1 else f"?{axis}")
            print(f"    0x{i:04x}  axis={lbl}  raw={v:>10}  /1000={v/1000.0:>11.3f}  /2000={v/2000.0:>11.3f}")
            i += 9
            continue
        i += 1

    # a0 offsets
    i = 0
    print("  a0 records:")
    while i <= len(b) - 6:
        if b[i] == 0xA0:
            v = d5s(b[i + 1:i + 6])
            print(f"    0x{i:04x}  raw={v:>10}  /1000={v/1000.0:>11.3f}")
            i += 6
            continue
        i += 1

    # c5 feeds
    i = 0
    print("  c5 records:")
    while i <= len(b) - 7:
        if b[i] == 0xC5:
            sub = b[i + 1]
            v = d5s(b[i + 2:i + 7])
            print(f"    0x{i:04x}  sub={sub}  raw={v:>10}  /1000={v/1000.0:>11.3f}")
            i += 7
            continue
        i += 1
    print()

# diff the two bodies
if len(files) == 2:
    names = list(files)
    b1 = decode(files[names[0]]).body
    b2 = decode(files[names[1]]).body
    print("=" * 62)
    print(f"DIFF {names[0]} vs {names[1]}")
    print("=" * 62)
    diffs = [(i, b1[i], b2[i]) for i in range(min(len(b1), len(b2))) if b1[i] != b2[i]]
    print(f"  {len(diffs)} differing bytes of {len(b1)}")
    for off, a, c in diffs[:40]:
        print(f"    0x{off:04x}: {a:02x} -> {c:02x}")
    if len(diffs) > 40:
        print(f"    ... and {len(diffs)-40} more")

    # save decoded copies
    outdir = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth")
    for name, data in files.items():
        (outdir / name).write_bytes(data)
    print()
    print(f"  saved both files to {outdir}")
