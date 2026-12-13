"""Build smoke-like .out and compare to square69 fixture scaffold."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

KEY = 0x63
ROOT = Path(r"E:\autolaser\rea-work")
FIX = ROOT / "kizamubeam-src" / "src-tauri" / "core" / "tests" / "fixtures" / "topwisdom"


def decode(raw: bytes) -> bytes:
    return bytes(b ^ KEY for b in raw)


def dump(name: str, plain: bytes) -> None:
    print(f"\n=== {name} len={len(plain)} ===")
    print("hdr", plain[:32].hex())
    body = plain[32:]
    print("body first 64", body[:64].hex())
    # find opcodes of interest
    for op, lab in [
        (0xE3, "e3"),
        (0xE0, "e0"),
        (0xC5, "c5"),
        (0xC0, "c0"),
        (0xA0, "a0"),
        (0x80, "80"),
        (0x81, "81"),
        (0x82, "82"),
        (0x83, "83"),
        (0xE2, "e2"),
    ]:
        n = body.count(bytes([op]))
        if n:
            print(f"  count {lab}=0x{op:02x}: {n}")


sq = decode((FIX / "square69.out").read_bytes())
dump("square69", sq)

# Reconstruct what smoke_shared dry_out would look like via a tiny rust isn't handy;
# approximate from known builders: e308 bbox + 2xe301 + moves
# Instead: print body structure walk of square69 for scaffold offsets
print("\n--- square69 body walk (known record starts) ---")
body = sq[32:]
i = 0
while i < min(len(body), 0x120):
    b = body[i]
    if b == 0xE3 and i + 1 < len(body):
        sub = body[i + 1]
        if sub == 1 and i + 9 <= len(body):
            print(f"  @{i:04x} e3 01 axis={body[i+2]:02x} id2={body[i+3]:02x} val={body[i+4:i+9].hex()}")
            i += 9
            continue
        print(f"  @{i:04x} e3 {sub:02x} ...")
        i += 2
        continue
    if b == 0xE0 and i + 2 < len(body):
        print(f"  @{i:04x} e0 {body[i+1]:02x} {body[i+2]:02x}")
        i += 3
        continue
    if b == 0xC5 and i + 7 <= len(body):
        print(f"  @{i:04x} c5 {body[i+1]:02x} {body[i+2:i+7].hex()}")
        i += 7
        continue
    if b == 0xC0 and i + 4 <= len(body):
        print(f"  @{i:04x} c0 {body[i+1]:02x} {body[i+2]:02x}{body[i+3]:02x}")
        i += 4
        continue
    if b == 0xA0 and i + 6 <= len(body):
        print(f"  @{i:04x} a0 {body[i+1:i+6].hex()}")
        i += 6
        continue
    if b == 0x00:
        # skip zero run
        j = i
        while j < len(body) and body[j] == 0:
            j += 1
        print(f"  @{i:04x} zeros x{j-i}")
        i = j
        continue
    print(f"  @{i:04x} byte {b:02x}")
    i += 1

print("\nDIAGNOSIS:")
print("- AutoLaser .out geometry = e3 01 ±extents + e0/e3 config scaffold + c5/c0/a0")
print("- No 0x80-0x83 path moves in reference drawings")
print("- SMOKE used e3 08 + one-sided e3 01 + 0x81 moves → panel preview blank")
print("- Panel 0,0 at top-right = configured work origin (expected after 0x2C)")
