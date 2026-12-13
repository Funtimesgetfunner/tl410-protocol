import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode

base = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth")


def enc5(v):
    v &= 0xFFFFFFFFF
    return bytes(((v >> 28) & 0x7F, (v >> 21) & 0x7F, (v >> 14) & 0x7F, (v >> 7) & 0x7F, v & 0x7F))


def find_all(body, target):
    """Every offset where a 5-byte encoding appears."""
    return [i for i in range(len(body) - 5) if body[i:i + 5] == target]


sq = decode((base / "Tzoutput69.out").read_bytes()).body
gen = decode((base / "generated_100mm.out").read_bytes()).body

print("=" * 68)
print("Where does the 69 mm value live? (pattern 00 00 04 1b 08)")
print("=" * 68)
pos = find_all(sq, enc5(69000))
neg = find_all(sq, enc5(-69000))
print(f"  +69000 appears at {len(pos)} offsets: {[hex(i) for i in pos]}")
print(f"  -69000 appears at {len(neg)} offsets: {[hex(i) for i in neg]}")
print()

print("=" * 68)
print("Which of those did my generated file actually update?")
print("=" * 68)
still_69 = find_all(gen, enc5(69000))
now_100 = find_all(gen, enc5(100000))
print(f"  still 69000  at {len(still_69)} offsets: {[hex(i) for i in still_69]}")
print(f"  now 100000   at {len(now_100)} offsets: {[hex(i) for i in now_100]}")
print()

print("=" * 68)
print("Context around each stale 69000 copy")
print("=" * 68)
for off in still_69:
    lo = max(0, off - 6)
    hi = min(len(gen), off + 11)
    ctx = " ".join(f"{x:02x}" for x in gen[lo:hi])
    print(f"  0x{off:04x}  (context 0x{lo:04x}): {ctx}")
print()

print("=" * 68)
print("Same regions in the source square69, for comparison")
print("=" * 68)
for off in pos:
    lo = max(0, off - 6)
    hi = min(len(sq), off + 11)
    ctx = " ".join(f"{x:02x}" for x in sq[lo:hi])
    print(f"  0x{off:04x}  (context 0x{lo:04x}): {ctx}")
