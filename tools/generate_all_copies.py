"""
Generate a resized .out by updating EVERY copy of the extent value.

The previous attempt only rewrote the four `e3 01` records, and AutoLaser showed
W = 100 but H = 69 - so the height is read from one of the duplicate copies
elsewhere in the body. This version rewrites all of them and leaves the rest of
the file untouched, so any behaviour change is attributable to the values.

Scale note: the extent records are two corners, not one span. For the known
69 mm square the records run -69000 .. +69000, and 138000 / 2000 = 69 mm.
So 1 unit = 0.5 um.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode, OutFile

BASE = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth")
SRC = BASE / "Tzoutput69.out"

# Source geometry: 69 x 69 mm, encoded as +/-69000 units.
OLD_POS = 69_000
OLD_NEG = -69_000

# Target: 100 x 100 mm -> +/-100000 units at the same 0.5 um scale.
NEW_POS = 100_000
NEW_NEG = -100_000


def enc5(v: int) -> bytes:
    v &= 0xFFFFFFFFF
    return bytes(((v >> 28) & 0x7F, (v >> 21) & 0x7F, (v >> 14) & 0x7F, (v >> 7) & 0x7F, v & 0x7F))


def replace_all(buf: bytearray, old: bytes, new: bytes) -> list[int]:
    """Replace every non-overlapping occurrence; return the offsets changed."""
    changed = []
    i = 0
    while i <= len(buf) - len(old):
        if buf[i:i + len(old)] == old:
            buf[i:i + len(new)] = new
            changed.append(i)
            i += len(old)
            continue
        i += 1
    return changed


def main() -> int:
    if not SRC.exists():
        print(f"error: missing {SRC}")
        return 2

    data = SRC.read_bytes()
    f = decode(data)
    body = bytearray(f.body)

    old_p = enc5(OLD_POS)
    old_n = enc5(OLD_NEG)
    new_p = enc5(NEW_POS)
    new_n = enc5(NEW_NEG)

    pos_hits = [i for i in range(len(body) - 5) if body[i:i + 5] == old_p]
    neg_hits = [i for i in range(len(body) - 5) if body[i:i + 5] == old_n]
    print(f"before: {len(pos_hits)} copies of +69000, {len(neg_hits)} copies of -69000")

    changed_p = replace_all(body, old_p, new_p)
    changed_n = replace_all(body, old_n, new_n)
    print(f"rewrote {len(changed_p)} positive and {len(changed_n)} negative values")
    print(f"  positive offsets: {[hex(o) for o in changed_p]}")
    print(f"  negative offsets: {[hex(o) for o in changed_n]}")

    # Verify nothing stale remains.
    left_p = [i for i in range(len(body) - 5) if body[i:i + 5] == old_p]
    left_n = [i for i in range(len(body) - 5) if body[i:i + 5] == old_n]
    print(f"after: {len(left_p)} stale positive, {len(left_n)} stale negative")
    if left_p or left_n:
        print("  WARNING: stale copies remain")
        return 1

    out = OutFile(raw_header=f.raw_header, body=bytes(body))
    rebuilt = out.to_bytes()

    verify = decode(rebuilt)
    if verify.to_bytes() != rebuilt:
        print("error: output not stable under re-encode")
        return 1

    dest = BASE / "generated_100mm_all.out"
    dest.write_bytes(rebuilt)
    print()
    print(f"wrote {dest}")
    print(f"  size   {len(rebuilt)} bytes (source {len(data)})")
    print(f"  sha256 {hashlib.sha256(rebuilt).hexdigest()}")
    print()
    print("Expected if the model is right: AutoLaser reports 100 x 100 mm.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
