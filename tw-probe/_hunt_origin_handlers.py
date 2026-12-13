"""Disasm 原点 handlers; decode OnlineOperate payloads for home candidates."""
from __future__ import annotations

import struct
from pathlib import Path

from capstone import CS_ARCH_X86, CS_MODE_64, Cs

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


def va_to_off(va: int) -> int:
    return rva_to_off(va - ib)  # type: ignore


pdata = next(s for s in sections if s[0] == ".pdata")
_, _pva, _pvs, prp, prs = pdata
funcs = []
for o in range(prp, prp + prs, 12):
    begin, end, _u = struct.unpack_from("<III", data, o)
    if begin == 0 and end == 0:
        break
    funcs.append((ib + begin, ib + end))


def containing(addr: int):
    for a, b in funcs:
        if a <= addr < b:
            return a, b
    return None


import_rva = struct.unpack_from("<I", data, opt + 120)[0]
ioff = rva_to_off(import_rva)
iat = {}
while True:
    ilt, _td, _fwd, nr, iat_r = struct.unpack_from("<IIIII", data, ioff)
    if ilt == 0 and nr == 0:
        break
    dll = bytes(data[rva_to_off(nr) :]).split(b"\0", 1)[0].decode(errors="ignore")
    i = 0
    while True:
        ent = struct.unpack_from("<Q", data, rva_to_off(ilt) + i * 8)[0]
        if ent == 0:
            break
        if not (ent & (1 << 63)):
            hoff = rva_to_off(ent & 0x7FFFFFFF)
            name = bytes(data[hoff + 2 :]).split(b"\0", 1)[0].decode(errors="ignore")
            iat[ib + iat_r + i * 8] = f"{dll}:{name}"
        i += 1
    ioff += 20

md = Cs(CS_ARCH_X86, CS_MODE_64)

# Candidate 原点 handlers from axis jog map cluster at 0x5cc8xx
handlers = [
    (0x140109170, "id584_原点_map_cc950"),
    (0x1401095E0, "id587_原点_map_cc9b0"),
    (0x140109A70, "id58a_原点_map_cca10"),
    (0x140109F00, "id58d_原点_map_cca70"),
    (0x140110E50, "id584_map_ce450_D173"),
    (0x1401062B0, "id584_map_cc380"),
    (0x1401063B0, "id587_map_cc3c0"),
]

for pfn, lab in handlers:
    fn = containing(pfn)
    print(f"\n======== {lab} {hex(pfn)} size={None if not fn else hex(fn[1]-fn[0])} ========")
    if not fn:
        continue
    a, b = fn
    off = va_to_off(a)
    size = min(b - a, 0x180)
    for insn in md.disasm(bytes(data[off : off + size]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        if (
            insn.mnemonic in ("call", "lea", "mov", "xor", "test", "je", "jne", "ret", "cmp")
            and (
                "edx" in insn.op_str
                or "Online" in annot
                or insn.mnemonic == "call"
                or insn.address < a + 0x60
            )
        ):
            print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")

# What is 机器原点 0x58b at 0x99bf44 - find its map when titled 机器原点
print("\n=== 机器原点 id from resource ===")
# already know 0x58b at 0x99bf44
# find maps for 0x58b that aren't U-
for pfn in [0x1401096F0, 0x14013A530, 0x14020FA50]:
    fn = containing(pfn)
    print(f"58b handler {hex(pfn)} fn={None if not fn else hex(fn[0])}")
