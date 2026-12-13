import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode

b = decode(Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth\Tzoutput.out").read_bytes()).body
print("body length:", len(b))
print()
for off in range(0, len(b), 16):
    chunk = b[off:off + 16]
    hx = " ".join("%02x" % x for x in chunk)
    asc = "".join(chr(x) if 32 <= x < 127 else "." for x in chunk)
    print(f"  {off:04x}  {hx:<47}  {asc}")

print()
print("=== e3 sub-record survey ===")
i = 0
while i < len(b) - 1:
    if b[i] == 0xE3:
        sub = b[i + 1]
        print(f"  0x{i:04x}  e3 sub={sub:02x}  next bytes: " +
              " ".join("%02x" % x for x in b[i + 2:i + 12]))
    i += 1
