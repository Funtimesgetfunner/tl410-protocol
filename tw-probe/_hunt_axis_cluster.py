"""Disasm AutoLaser cluster 0x110d2b.. that issues OnlineOperate 0x2E-0x31 / 0x3B-0x3D."""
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
text = next(s for s in sections if s[0] == ".text")
_n, va, _vs, rp, rs = text


def find_callers(target: int):
    out = []
    for i in range(rs - 5):
        if data[rp + i] == 0xE8:
            disp = struct.unpack_from("<i", data, rp + i + 1)[0]
            instr = ib + va + i
            if instr + 5 + disp == target:
                out.append(instr)
    return out


# Each tiny fn around 0x2e-0x31
sites = [
    0x140110D91,
    0x140110E31,
    0x140110ED1,
    0x140110F71,
    0x140111011,
    0x1401110B1,
    0x140111298,
    0x140111348,
]

for site in sites:
    fn = containing(site)
    print(f"\n======== {hex(site)} fn={None if not fn else (hex(fn[0]), hex(fn[1]-fn[0]))} ========")
    if not fn:
        continue
    a, b = fn
    print("callers", [hex(c) for c in find_callers(a)][:12])
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + (b - a)]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")

# Parent that calls several of these?
print("\n=== shared callers of 0x2e/0x2f helpers ===")
c2e = set(find_callers(containing(0x140110D91)[0]))
c2f = set(find_callers(containing(0x140110E31)[0]))
print("intersection", [hex(x) for x in sorted(c2e & c2f)][:20])
print("union sample", [hex(x) for x in sorted(c2e | c2f)][:30])

# If one parent calls all, dump it
parents = sorted(c2e | c2f)
if parents:
    p = containing(parents[0])
    if p and (p[1] - p[0]) < 0x800:
        print(f"\n=== parent fn {hex(p[0])} ===")
        off = va_to_off(p[0])
        for insn in md.disasm(bytes(data[off : off + (p[1] - p[0])]), p[0]):
            annot = ""
            if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
                disp = struct.unpack_from("<i", insn.bytes, 2)[0]
                annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
            if insn.mnemonic in ("call", "cmp", "je", "jne", "jmp", "mov", "lea", "ret", "test"):
                print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")
