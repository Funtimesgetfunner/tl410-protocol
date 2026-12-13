"""
Generate a .out file with resized geometry, by editing a known-good AutoLaser export.

This is the closed-loop test that needs no live protocol: if AutoLaser opens our
generated file and reports the new dimensions, the model is correct.

Method: take the 69 mm square export and rewrite the axis-extent records to a
target size, then repair the container checksum.

Records updated:
  `e3 01 axis 02 value[5]`  - the four axis extents (X+, Y+, X-, Y-)
  `a0 value[5]`             - the two non-zero offset records that mirror X

Everything else is preserved byte-for-byte, so any difference in behaviour is
attributable to what we changed.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode, OutFile, encode_u28_7bit, checksum, xor_buf, XOR_KEY, HEADER_SIZE

BASE = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth")
SRC = BASE / "Tzoutput69.out"
DST = BASE / "generated_100mm.out"


def enc5(v: int) -> bytes:
    v &= 0xFFFFFFFFF
    return bytes(((v >> 28) & 0x7F, (v >> 21) & 0x7F, (v >> 14) & 0x7F, (v >> 7) & 0x7F, v & 0x7F))


def dec5(b: bytes) -> int:
    v = 0
    for c in b[:5]:
        v = (v << 7) | (c & 0x7F)
    if v & (1 << 34):
        v -= 1 << 35
    return v


def find_extent_records(body: bytes):
    """Yield (offset, axis, signed_value) for every e3 01 record."""
    i = 0
    while i <= len(body) - 9:
        if body[i] == 0xE3 and body[i + 1] == 0x01:
            yield i, body[i + 2], dec5(body[i + 4:i + 9])
            i += 9
            continue
        i += 1


def find_a0_records(body: bytes):
    """Yield (offset, signed_value) for every a0 record."""
    i = 0
    while i <= len(body) - 6:
        if body[i] == 0xA0:
            yield i, dec5(body[i + 1:i + 6])
            i += 6
            continue
        i += 1


def main() -> int:
    if not SRC.exists():
        print(f"error: source fixture missing: {SRC}")
        return 2

    target_mm = 100.0
    target_units = int(target_mm * 1000)

    data = SRC.read_bytes()
    f = decode(data)
    body = bytearray(f.body)

    print(f"source      : {SRC.name}  ({len(data)} bytes)")
    print(f"target size : {target_mm} x {target_mm} mm  ({target_units} units)")
    print()

    print("before:")
    for off, axis, val in find_extent_records(body):
        axis_lbl = "X" if axis == 0 else "Y"
        print(f"  e3 01 0x{off:04x}  axis={axis_lbl}  {val/1000:>10.3f} mm")
    for off, val in find_a0_records(body):
        print(f"  a0    0x{off:04x}           {val/1000:>10.3f} mm")
    print()

    # Rewrite extents: preserve sign, set magnitude to the target.
    changed = 0
    for off, axis, val in list(find_extent_records(body)):
        new_val = target_units if val >= 0 else -target_units
        body[off + 4:off + 9] = enc5(new_val)
        changed += 1

    # The two non-zero a0 values mirror the X extent; keep them consistent.
    a0 = list(find_a0_records(body))
    non_zero = [v for _, v in a0 if v != 0]
    if non_zero:
        for off, val in a0:
            if val != 0:
                body[off + 1:off + 6] = enc5(target_units)
                changed += 1

    print(f"rewrote {changed} records")
    print()
    print("after:")
    for off, axis, val in find_extent_records(body):
        axis_lbl = "X" if axis == 0 else "Y"
        print(f"  e3 01 0x{off:04x}  axis={axis_lbl}  {val/1000:>10.3f} mm")
    for off, val in find_a0_records(body):
        print(f"  a0    0x{off:04x}           {val/1000:>10.3f} mm")
    print()

    # Rebuild the container with a repaired checksum.
    out = OutFile(raw_header=f.raw_header, body=bytes(body))
    rebuilt = out.to_bytes()

    # Self-check: our own decoder must accept it.
    verify = decode(rebuilt)
    print(f"container rebuilt: {len(rebuilt)} bytes (source was {len(data)})")
    print(f"checksum valid   : yes")
    print(f"filename         : {verify.filename!r}")

    # Confirm the round trip of our own output.
    if verify.to_bytes() != rebuilt:
        print("error: generated file is not stable under re-encode")
        return 1

    DST.write_bytes(rebuilt)
    print()
    print(f"wrote {DST}")
    print(f"size  {len(rebuilt)} bytes")
    import hashlib
    print(f"sha256 {hashlib.sha256(rebuilt).hexdigest()}")
    print()
    print("NEXT: load this file in AutoLaser and report what dimensions it shows.")
    print("  - shows 100 x 100 mm  -> the extent-record model is correct")
    print("  - shows 69 x 69 mm    -> e3 01 is not the geometry after all")
    print("  - refuses to open     -> another field also needs updating")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
