import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode

base = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth")


def d5s(x):
    v = 0
    for c in x[:5]:
        v = (v << 7) | (c & 0x7F)
    if v & (1 << 34):
        v -= 1 << 35
    return v


for name in ("Tzoutput69.out", "generated_100mm.out"):
    p = base / name
    if not p.exists():
        print(f"{name}: MISSING")
        continue
    f = decode(p.read_bytes())
    b = f.body
    print("=" * 60)
    print(f"{name}   body {len(b)} bytes")
    print("=" * 60)

    i = 0
    print("  e3 01 axis records:")
    while i <= len(b) - 9:
        if b[i] == 0xE3 and b[i + 1] == 0x01:
            axis = b[i + 2]
            lbl = {0: "X", 1: "Y"}.get(axis, f"?{axis}")
            raw = b[i + 4:i + 9]
            v = d5s(raw)
            print(f"    0x{i:04x} axis={lbl} id2={b[i+3]:02x} "
                  f"bytes={' '.join(f'{x:02x}' for x in raw)}  "
                  f"raw={v:>8}  mm={v/1000.0:>9.3f}")
            i += 9
            continue
        i += 1

    i = 0
    print("  a0 records:")
    while i <= len(b) - 6:
        if b[i] == 0xA0:
            v = d5s(b[i + 1:i + 6])
            print(f"    0x{i:04x} raw={v:>8}  mm={v/1000.0:>9.3f}")
            i += 6
            continue
        i += 1
    print()
