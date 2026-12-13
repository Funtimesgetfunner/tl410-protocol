import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode

b = decode(Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth\Tzoutput.out").read_bytes()).body


def d5s(x):
    """Five 7-bit digits as a signed 35-bit value."""
    v = 0
    for c in x[:5]:
        v = (v << 7) | (c & 0x7F)
    if v & (1 << 34):
        v -= (1 << 35)
    return v


print("=== e3 sub=01 records: 9 bytes = op sub id1 id2 value[5] ===")
i = 0
found = []
while i < len(b) - 8:
    if b[i] == 0xE3 and b[i + 1] == 0x01:
        sub, id1, id2 = b[i + 1], b[i + 2], b[i + 3]
        v = d5s(b[i + 4:i + 9])
        found.append((i, id1, id2, v))
        print(f"  0x{i:04x}  sub={sub:02x} id1={id1:02x} id2={id2:02x}  "
              f"raw={v:>12}  mm={v/1000.0:>12.3f}")
        i += 9
        continue
    i += 1

print()
print("=== grouping by id1 ===")
groups = {}
for off, id1, id2, v in found:
    groups.setdefault(id1, []).append(v)
for k in sorted(groups):
    vals = groups[k]
    print(f"  id1={k:02x}: {[f'{v/1000:.3f}' for v in vals]}")
    if len(vals) == 2:
        lo, hi = min(vals), max(vals)
        print(f"          range {lo/1000:.3f} .. {hi/1000:.3f}   extent {(hi-lo)/1000:.3f} mm")

print()
print("=== does 212789 appear in the a0 records too? ===")
i = 0
while i < len(b) - 5:
    if b[i] == 0xA0:
        v = d5s(b[i + 1:i + 6])
        print(f"  0x{i:04x}  a0  raw={v:>12}  mm={v/1000.0:>12.3f}")
        i += 6
        continue
    i += 1

print()
print("=== 0x7f7f... sign check ===")
for cand in ([0x7F, 0x7F, 0x73, 0x01, 0x4B], [0x7F, 0x7F, 0x78, 0x54, 0x09]):
    raw = 0
    for c in cand:
        raw = (raw << 7) | c
    print(f"  {' '.join('%02x' % c for c in cand)}: unsigned={raw}  "
          f"signed={raw - (1<<35) if raw & (1<<34) else raw}")
