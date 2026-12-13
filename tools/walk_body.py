import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode, OutFile

p = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth\Tzoutput.out")
f = decode(p.read_bytes())
body = f.body

print(f"body {len(body)} bytes")
print()


def d5(b):
    v = 0
    for x in b[:5]:
        v = (v << 7) | (x & 0x7F)
    # sign extend from bit 34
    if v & (1 << 34):
        v -= (1 << 35)
    return v


def d2(b):
    v = ((b[0] & 0x7F) << 7) | (b[1] & 0x7F)
    if v & 0x2000:
        v -= 0x4000
    return v


print("=== WALK THE BODY ===")
i = 0
moves = []
ops = {}
while i < len(body):
    op = body[i]
    base = op & 0x3F  # low 6 bits select form for move opcodes

    # Move family: high nibble 8/a/c, low bits are a form selector
    if op & 0x80 and (op & 0x3F) in (0, 1, 2, 3):
        form = op & 3
        name = f"move[{op:02x}]"
        ops[name] = ops.get(name, 0) + 1
        if form == 0:
            # full: two 35-bit fields
            if i + 11 <= len(body):
                x, y = d5(body[i+1:i+6]), d5(body[i+6:i+11])
                moves.append((op, x / 1000.0, y / 1000.0))
                print(f"  {i:04x}  {op:02x}  FULL    x={x/1000:12.3f} y={y/1000:12.3f}")
                i += 11
                continue
        elif form == 1:
            if i + 5 <= len(body):
                x, y = d2(body[i+1:i+3]), d2(body[i+3:i+5])
                moves.append((op, x / 1000.0, y / 1000.0))
                print(f"  {i:04x}  {op:02x}  XY14    x={x/1000:12.3f} y={y/1000:12.3f}")
                i += 5
                continue
        elif form == 2:
            if i + 3 <= len(body):
                x = d2(body[i+1:i+3])
                moves.append((op, x / 1000.0, None))
                print(f"  {i:04x}  {op:02x}  X14     x={x/1000:12.3f}")
                i += 3
                continue
        elif form == 3:
            if i + 3 <= len(body):
                y = d2(body[i+1:i+3])
                moves.append((op, None, y / 1000.0))
                print(f"  {i:04x}  {op:02x}  Y14           y={y/1000:12.3f}")
                i += 3
                continue

    # Known fixed-length opcodes
    if op == 0xE3 and i + 2 <= len(body):
        sub = body[i+1]
        if sub == 8 and i + 22 <= len(body):
            x0, y0, x1, y1 = (d5(body[i+2:i+7]), d5(body[i+7:i+12]),
                              d5(body[i+12:i+17]), d5(body[i+17:i+22]))
            print(f"  {i:04x}  e3 08  BBOX   ({x0/1000:9.3f},{y0/1000:9.3f}) .. ({x1/1000:9.3f},{y1/1000:9.3f})")
            ops["bbox"] = ops.get("bbox", 0) + 1
            i += 22
            continue
    if op == 0xC5 and i + 6 <= len(body):
        v = d5(body[i+1:i+6])
        print(f"  {i:04x}  c5     SPEED  {v}  ({v/1000:.3f})")
        ops["speed"] = ops.get("speed", 0) + 1
        i += 6
        continue
    if op == 0xC1 and i + 3 <= len(body):
        v = d2(body[i+1:i+3])
        print(f"  {i:04x}  c1     POWER  {v}  ({v*100/0x3FFF:.1f}%)")
        ops["power"] = ops.get("power", 0) + 1
        i += 3
        continue
    if op == 0xC2 and i + 3 <= len(body):
        v = d2(body[i+1:i+3])
        print(f"  {i:04x}  c2     POWER2 {v}")
        ops["power2"] = ops.get("power2", 0) + 1
        i += 3
        continue
    if op == 0xE0 and i + 3 <= len(body):
        print(f"  {i:04x}  e0 {body[i+1]:02x}  PARAM  val={body[i+2]:02x} ({d2(bytes([body[i+1],body[i+2]]))})")
        ops["param"] = ops.get("param", 0) + 1
        i += 3
        continue
    if op == 0xE2 and i + 2 <= len(body):
        print(f"  {i:04x}  e2 {body[i+1]:02x}  MARKER")
        ops["marker"] = ops.get("marker", 0) + 1
        i += 2
        continue

    print(f"  {i:04x}  {op:02x}     ?       (unclassified, skipping 1)")
    ops["unknown"] = ops.get("unknown", 0) + 1
    i += 1

print()
print("=== OPCODE COUNTS ===")
for k, v in sorted(ops.items(), key=lambda kv: -kv[1]):
    print(f"  {k:12} {v}")

print()
print("=== MOVES FOUND ===")
if moves:
    xs = [m[1] for m in moves if m[1] is not None]
    ys = [m[2] for m in moves if m[2] is not None]
    for op, x, y in moves:
        print(f"  {op:02x}  x={('' if x is None else f'{x:10.3f}')}  y={('' if y is None else f'{y:10.3f}')}")
    print()
    if xs:
        print(f"  X range: {min(xs):.3f} .. {max(xs):.3f}  (width {max(xs)-min(xs):.3f} mm)")
    if ys:
        print(f"  Y range: {min(ys):.3f} .. {max(ys):.3f}  (height {max(ys)-min(ys):.3f} mm)")
else:
    print("  none decoded")
