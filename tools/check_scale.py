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


def extents(name):
    b = decode((base / name).read_bytes()).body
    xs, ys = [], []
    i = 0
    while i <= len(b) - 9:
        if b[i] == 0xE3 and b[i + 1] == 0x01:
            v = d5s(b[i + 4:i + 9])
            (xs if b[i + 2] == 0 else ys).append(v)
            i += 9
            continue
        i += 1
    return xs, ys


print("Scale calibration from the known 69 mm square")
print("=" * 58)
xs, ys = extents("Tzoutput69.out")
print(f"  X records: {xs}")
print(f"  Y records: {ys}")
print(f"  X span = {max(xs) - min(xs)} units")
print()
print("  Square is known to be 69 mm.")
print(f"    if span/2000 -> {(max(xs)-min(xs))/2000:.3f} mm   <-- matches")
print(f"    if span/1000 -> {(max(xs)-min(xs))/1000:.3f} mm")
print(f"    if span/500  -> {(max(xs)-min(xs))/500:.3f} mm")
print()

print("Cross-check against the v1 file AutoLaser reported as W=100, H=69")
print("=" * 58)
xs2, ys2 = extents("generated_100mm.out")
print(f"  X records: {xs2}  span {max(xs2)-min(xs2)} -> /2000 = {(max(xs2)-min(xs2))/2000:.3f} mm")
print(f"  Y records: {ys2}  span {max(ys2)-min(ys2)} -> /2000 = {(max(ys2)-min(ys2))/2000:.3f} mm")
print()
print("  AutoLaser showed W=100.00, H=69.00 for that file.")
print(f"  Reading e3-01 X as width  -> {(max(xs2)-min(xs2))/2000:.1f} mm  (matches W)")
print(f"  Reading e3-01 Y as height -> {(max(ys2)-min(ys2))/2000:.1f} mm  (does NOT match H=69)")
print()
print("  But the e3-01 Y records WERE fully rewritten to +-100000.")
print("  So H is not read from the e3-01 block - it comes from another copy.")
print()

print("Corrected physical sizes")
print("=" * 58)
for name in ("Tzoutput69.out", "Tzoutput.out"):
    xs3, ys3 = extents(name)
    w = (max(xs3) - min(xs3)) / 2000
    h = (max(ys3) - min(ys3)) / 2000
    print(f"  {name:18} {w:>9.3f} x {h:>9.3f} mm")
