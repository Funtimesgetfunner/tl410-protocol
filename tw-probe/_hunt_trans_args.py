"""Find TransFile wrapper callers and the byte that becomes DLL context+0x24 (= EXE rdi+0x3c)."""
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
_, _, _, trp, trs = text

WRAP = 0x1401DC020
hits = []
for o in range(trp, trp + trs - 5):
    if data[o] == 0xE8:
        disp = struct.unpack_from("<i", data, o + 1)[0]
        va = off_to_va(o)
        if va + 5 + disp == WRAP:
            hits.append(va)
print(f"E8 callers of wrap: {len(hits)}")
for h in hits:
    fn = containing(h)
    print(f"\n=== caller {h:#x} fn={None if not fn else hex(fn[0])} ===")
    # dump 0x60 bytes before call for stack args
    start = h - 0x50
    if fn:
        start = max(start, fn[0])
    off = va_to_off(start)
    for insn in md.disasm(bytes(data[off : off + (h - start) + 8]), start):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")

# Also: who calls via register / other? Scan for lea/mov of wrap address
print("\n=== absolute refs to wrap VA in .text/.rdata ===")
pat = struct.pack("<Q", WRAP)
start = 0
n = 0
while n < 20:
    i = data.find(pat, start)
    if i < 0:
        break
    print(f"  ptr @{hex(i)} va={hex(off_to_va(i))}")
    start = i + 1
    n += 1

# Confirm mapping: wrap stores [rsp+0xc0] -> [rdi+0x3c]; TransFile gets rdi+0x18
# so DLL+0x24 = EXE context+0x3c. Disasm wrap prologue for arg layout.
print("\n=== wrap prologue (args) ===")
fn = containing(WRAP)
off = va_to_off(WRAP)
for insn in md.disasm(bytes(data[off : off + 0xA0]), WRAP):
    print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}")
