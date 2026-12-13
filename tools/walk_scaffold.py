#!/usr/bin/env python3
"""Sequential walk of AutoLaser rect/square scaffold bodies.

Delimit e3/e0/c0/c5/a0 so FORMAT-out can name remaining config ids.
Both on-disk AutoLaser jobs share this skeleton (only ±extent blobs differ).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode

# Total size including the 0xE0 opcode. Empirical from Tzoutput.out / Tzoutput69.out.
E0_LEN = {
    0x00: 3,  # trailer e0 00 d0 (after e2 02; not checksummed)
    0x04: 16,  # flags + two 5-byte extents
    0x05: 12,
    0x06: 7,
    0x07: 7,  # often +X extent
    0x08: 7,
    0x09: 7,  # often +Y extent
    0x0A: 3,
    0x0B: 3,
    0x0C: 7,
    0x0E: 3,
    0x11: 10,  # e0 11 + 8 zeros, then c3
    0x12: 5,  # appears inside the e3 03 blob, not walked separately
    0x16: 23,  # flag + two (5-byte + 5-byte) groups
}


def walk(body: bytes) -> tuple[list[tuple[int, str, bytes]], int]:
    recs: list[tuple[int, str, bytes]] = []
    i = 0
    n = len(body)

    def take(k: int, kind: str) -> None:
        nonlocal i
        if i + k > n:
            raise ValueError(f"short {kind} at 0x{i:04x} need {k} have {n - i}")
        recs.append((i, kind, bytes(body[i : i + k])))
        i += k

    for _ in range(4):
        if body[i : i + 2] != bytes([0xE3, 0x01]):
            raise ValueError(f"expected e3 01 at 0x{i:04x}")
        take(9, "e3_01")
    if body[i : i + 9] != bytes(9):
        raise ValueError(f"expected 9-byte pad at 0x{i:04x}")
    take(9, "pad9")
    if body[i : i + 2] != bytes([0xE3, 0x03]):
        raise ValueError(f"expected e3 03 at 0x{i:04x}")
    # e3 03 blob runs until `dd` (inner e0 12 + sparse non-zeros; not 3-byte e0).
    dd = body.find(bytes([0xDD, 0x00, 0x00]), i)
    if dd < 0:
        raise ValueError("e3 03: no dd 00 00 terminator")
    take(dd - i, "e3_03")

    def eat_e0() -> bool:
        nonlocal i
        if i >= n or body[i] != 0xE0:
            return False
        eid = body[i + 1]
        ln = E0_LEN.get(eid)
        if ln is None:
            raise ValueError(f"unknown e0 id 0x{eid:02x} at 0x{i:04x}")
        take(ln, f"e0_{eid:02x}")
        return True

    while i < n and body[i] in (0xDD, 0xD1):
        if body[i] == 0xDD:
            take(3, "dd")
        else:
            take(2, "d1")
    while eat_e0():
        if recs[-1][1].startswith("e0_") and recs[-1][1] == "e0_0b":
            break
    while i + 8 <= n and body[i : i + 2] == bytes([0xE3, 0x05]):
        take(8, "e3_05")
    if i < n and body[i] == 0xCD:
        take(3, "cd")
    while eat_e0():
        pass
    if i < n and body[i] == 0xC3:
        take(3, "c3")
    while i + 7 <= n and body[i] == 0xC5:
        take(7, "c5")
    while i + 4 <= n and body[i] == 0xC0:
        take(4, "c0")
    if i + 11 <= n and body[i] == 0x80:
        take(11, "move80")
    if i + 3 <= n and body[i] == 0x82:
        take(3, "move82")
    while i + 11 <= n and body[i] == 0xA0:
        take(11, "a0_pair")
    if i + 2 <= n and body[i : i + 2] == bytes([0xE2, 0x02]):
        take(2, "e2_02")
    eat_e0()  # e0 00 d0
    return recs, i


def main() -> None:
    root = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth")
    kinds_ref = None
    for fn in ("Tzoutput.out", "Tzoutput69.out", "generated_100mm_all.out"):
        body = decode((root / fn).read_bytes()).body
        recs, i = walk(body)
        kinds = [k for _, k, _ in recs]
        covered = sum(len(p) for _, _, p in recs)
        print(f"=== {fn} body={len(body)} covered={covered} end=0x{i:04x} recs={len(recs)} ===")
        for off, k, p in recs:
            print(f"  {off:04x}  {k:12}  n={len(p):2}  {p[:18].hex()}")
        if i != len(body):
            print(f"  FAIL leftover 0x{i:04x}: {body[i:i+16].hex()}")
            sys.exit(1)
        if kinds_ref is None:
            kinds_ref = kinds
        else:
            assert kinds == kinds_ref, "scaffold skeleton mismatch"
            print("skeleton matches Tzoutput.out")
    print("OK full sequential coverage")


if __name__ == "__main__":
    main()
