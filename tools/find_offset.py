import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode

base = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth")
sq = decode((base / "Tzoutput69.out").read_bytes()).body
rc = decode((base / "Tzoutput.out").read_bytes()).body

print("Looking for the 20 mm placement offset (20000 units) in the 69 mm square file.")
print()

# The offset is 20mm = 20000 units. Search for that as a 5x7 field and 2x7 field.
def enc5(v):
    return [((v >> 28) & 0x7F), ((v >> 21) & 0x7F), ((v >> 14) & 0x7F), ((v >> 7) & 0x7F), v & 0x7F]

def enc2(v):
    return [((v >> 7) & 0x7F), v & 0x7F]

for target in (20000, -20000, 20000000, 0):
    t5 = enc5(target & 0xFFFFFFFFF)
    t2 = enc2(target & 0x3FFF)
    hits5 = [i for i in range(len(sq) - 5) if list(sq[i:i+5]) == t5]
    hits2 = [i for i in range(len(sq) - 2) if list(sq[i:i+2]) == t2]
    lbl = {20000: "+20mm", -20000: "-20mm", 20000000: "+20mm*1000?", 0: "zero"}[target]
    print(f"  {lbl:12} 5x7 {[hex(h) for h in hits5]}")
    print(f"  {lbl:12} 2x7 {[hex(h) for h in hits2][:12]}")
    print()

print("=== e0 parameter records: 69 vs rectangle ===")
def e0_records(b):
    out = []
    i = 0
    while i <= len(b) - 3:
        if b[i] == 0xE0:
            out.append((i, b[i+1], b[i+2]))
            i += 3
            continue
        i += 1
    return out

a = e0_records(sq)
c = e0_records(rc)
print(f"  69mm file: {len(a)} e0 records")
print(f"  rect file: {len(c)} e0 records")
print()
print("  offset   id   sq_val  rc_val   same?")
for (oa, ia, va), (oc, ic, vc) in zip(a, c):
    same = "same" if (ia == ic and va == vc) else "DIFF"
    print(f"  0x{oa:04x}  0x{ia:02x}  0x{va:02x}    0x{vc:02x}     {same}")

print()
print("=== full 8-byte context around each e0 (to spot a following value) ===")
for off, pid, val in a[:12]:
    ctx = sq[off:off+8]
    print(f"  0x{off:04x}: " + " ".join(f"{x:02x}" for x in ctx))
