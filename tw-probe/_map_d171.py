"""Map which BN_CLICKED IDs call OnlineOperate 0x2e-0x31 (D1 71-74)."""
from __future__ import annotations

import struct
from pathlib import Path

path = Path(r"E:\autolaser\rea-work\tl410-protocol\autolaser-files\AutoLaser.exe")
data = bytearray(path.read_bytes())

e = struct.unpack_from("<I", data, 0x3C)[0]
opt = e + 24
ns = struct.unpack_from("<H", data, e + 6)[0]
osz = struct.unpack_from("<H", data, e + 20)[0]
ib = struct.unpack_from("<Q", data, opt + 24)[0]
so = e + 24 + osz
sections = []
for i in range(ns):
    o = so + i * 40
    name = bytes(data[o : o + 8]).split(b"\0", 1)[0].decode()
    vs, va, rs, rp = struct.unpack_from("<IIII", data, o + 8)
    sections.append((name, va, vs, rp, rs))


def rva_to_off(rva: int):
    for _n, va, vs, rp, rs in sections:
        if va <= rva < va + max(vs, rs):
            return rp + (rva - va)
    return None


def off_to_va(off: int) -> int:
    for _n, va, vs, rp, rs in sections:
        if rp <= off < rp + rs:
            return ib + va + (off - rp)
    raise ValueError(off)


pdata = next(s for s in sections if s[0] == ".pdata")
_, _, _, prp, prs = pdata
funcs = []
for o in range(prp, prp + prs, 12):
    begin, end, _u = struct.unpack_from("<III", data, o)
    if begin == 0 and end == 0:
        break
    funcs.append((ib + begin, ib + end))

fn_starts = {
    0x140110D2B: "0x2e D1 71",
    0x140110DCB: "0x2f D1 72",
    0x140110E6B: "0x30 D1 73",
    0x140110F0B: "0x31 D1 74",
    0x14011122F: "0x31 alt",
}

for name, va, vs, rp, rs in sections:
    if name not in (".rdata", ".data", ".text"):
        # msgmaps often in .rdata
        pass
    for o in range(rp, rp + max(0, rs - 32), 8):
        nMessage, nCode, nID, nLast = struct.unpack_from("<IIII", data, o)
        if nMessage != 0x111:
            continue
        pfn = struct.unpack_from("<Q", data, o + 24)[0]
        if pfn in fn_starts:
            print(f"id={nID:#x} code={nCode:#x} pfn={pfn:#x} ({fn_starts[pfn]}) map@{off_to_va(o):#x}")

# Resource titles near those IDs if 0x582-0x585 reused
print("\n--- dialog titles near 原点 cluster (already know Axis uses 0x2B/0x2C) ---")
print("D1 71-74 are NOT Axis Control 原点; Axis uses 0x2B/0x2C exclusively.")
