import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode

f = decode(Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth\Tzoutput.out").read_bytes())
b = f.body


def d5(x):
    v = 0
    for c in x[:5]:
        v = (v << 7) | (c & 0x7F)
    if v & (1 << 34):
        v -= (1 << 35)
    return v


def d2(x):
    v = ((x[0] & 0x7F) << 7) | (x[1] & 0x7F)
    if v & 0x2000:
        v -= 0x4000
    return v


# Hypothesis: c0/c1/c2/c3 are 4-byte "parameter id = 14-bit value" records.
print("=== record structure hypothesis test ===")
i = 0
records = []
unknown = []
while i < len(b):
    op = b[i]
    if op == 0xC0 and i + 4 <= len(b):
        records.append(("c0", b[i+1], d2(b[i+2:i+4]), i))
        i += 4
        continue
    if op in (0xC1, 0xC2, 0xC3) and i + 4 <= len(b):
        records.append((f"{op:02x}", b[i+1], d2(b[i+2:i+4]), i))
        i += 4
        continue
    if op == 0xC5 and i + 7 <= len(b):
        records.append(("c5", b[i+1], d5(b[i+2:i+7]), i))
        i += 7
        continue
    if op == 0xE0 and i + 3 <= len(b):
        records.append(("e0", b[i+1], d2(b[i+1:i+3]), i))
        i += 3
        continue
    if op == 0xE3 and i + 2 <= len(b):
        records.append(("e3", b[i+1], None, i))
        i += 2
        continue
    if op == 0xA0 and i + 6 <= len(b):
        records.append(("a0", None, d5(b[i+1:i+6]), i))
        i += 6
        continue
    if op == 0xE2 and i + 2 <= len(b):
        records.append(("e2", b[i+1], None, i))
        i += 2
        continue
    unknown.append((i, op))
    i += 1

print(f"  parsed {len(records)} records, {len(unknown)} unknown bytes")
print()
print("=== c0/c1/c2/c3 PARAMETER RECORDS ===")
for name, pid, val, off in records:
    if name in ("c0", "c1", "c2", "c3"):
        print(f"  0x{off:04x}  {name} param=0x{pid:02x} ({pid:3d})  value={val:>8}  /1000={val/1000:>10.3f}")
print()
print("=== c5 FEED/SPEED RECORDS ===")
for name, sub, val, off in records:
    if name == "c5":
        print(f"  0x{off:04x}  c5 sub={sub:02x}  value={val:>10}  /1000={val/1000:>10.3f}")
print()
print("=== a0 RECORDS (5x7 values) ===")
for name, _, val, off in records:
    if name == "a0":
        print(f"  0x{off:04x}  a0  value={val:>12}  /1000={val/1000:>12.3f}")
print()
if unknown:
    print("=== UNKNOWN BYTES ===")
    print("  " + ", ".join(f"0x{o:04x}:{v:02x}" for o, v in unknown[:40]))
    print(f"  ({len(unknown)} total)")

print()
print("=== distinct c0 param ids and their values ===")
seen = {}
for name, pid, val, off in records:
    if name == "c0":
        seen.setdefault(pid, []).append(val)
for pid in sorted(seen):
    print(f"  param 0x{pid:02x} ({pid:3d}): {seen[pid]}")
