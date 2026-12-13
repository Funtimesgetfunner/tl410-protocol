"""Resolve IAT + callers of 0x0D handler; dump handler_B 0xb/c region."""
from __future__ import annotations

import struct
from pathlib import Path

from capstone import CS_ARCH_X86, CS_MODE_64, Cs

path = Path(r"E:\autolaser\rea-work\tl410-protocol\autolaser-files\AutoLaser.exe")
data = bytearray(path.read_bytes())


def u16(o: int) -> int:
    return struct.unpack_from("<H", data, o)[0]


def u32(o: int) -> int:
    return struct.unpack_from("<I", data, o)[0]


def u64(o: int) -> int:
    return struct.unpack_from("<Q", data, o)[0]


e = u32(0x3C)
opt = e + 24
ns = u16(e + 6)
osz = u16(e + 20)
ib = u64(opt + 24)
sections = []
so = e + 24 + osz
for i in range(ns):
    o = so + i * 40
    name = bytes(data[o : o + 8]).rstrip(b"\0").decode()
    vs, va, rs, rp = struct.unpack_from("<IIII", data, o + 8)
    sections.append((name, va, vs, rp, rs))


def rva_to_off(rva: int):
    for _n, va, vs, rp, rs in sections:
        if va <= rva < va + max(vs, rs):
            return rp + (rva - va)
    return None


def va_to_off(va: int) -> int:
    return rva_to_off(va - ib)  # type: ignore


import_rva = u32(opt + 120)
ioff = rva_to_off(import_rva)
iat = {}
while True:
    ilt, _td, _fwd, nr, iat_r = struct.unpack_from("<IIIII", data, ioff)
    if ilt == 0 and nr == 0:
        break
    dll = bytes(data[rva_to_off(nr) :]).split(b"\0", 1)[0].decode(errors="ignore")
    i = 0
    while True:
        ent = u64(rva_to_off(ilt) + i * 8)
        if ent == 0:
            break
        if not (ent & (1 << 63)):
            hoff = rva_to_off(ent & 0x7FFFFFFF)
            name = bytes(data[hoff + 2 :]).split(b"\0", 1)[0].decode(errors="ignore")
            iat[ib + iat_r + i * 8] = f"{dll}:{name}"
        i += 1
    ioff += 20

for va in [
    0x14059CCA0,
    0x14059CC98,
    0x14059CCE8,
    0x14059CC80,
    0x14059CC28,
    0x14059CBC8,
    0x14059C288,
]:
    print(hex(va), iat.get(va))

text = [s for s in sections if s[0] == ".text"][0]
_name, va, _vs, rp, rs = text


def find_callers(target: int):
    callers = []
    for i in range(rs - 5):
        if data[rp + i] == 0xE8:
            disp = struct.unpack_from("<i", data, rp + i + 1)[0]
            instr = ib + va + i
            if instr + 5 + disp == target:
                callers.append(instr)
    return callers


for t in [0x140134D90, 0x1401364C0, 0x14027E6E0, 0x14027A4D0, 0x14027A9C0]:
    # find containing for 27eb
    cs = find_callers(t)
    print(f"callers of {hex(t)}: n={len(cs)}", [hex(c) for c in cs[:15]])

# pdata for 0x27eb17
pdata = [s for s in sections if s[0] == ".pdata"][0]
_, _pva, _pvs, prp, prs = pdata
fn_b = None
for o in range(prp, prp + prs, 12):
    begin, end, _u = struct.unpack_from("<III", data, o)
    if begin == 0 and end == 0:
        break
    a, b = ib + begin, ib + end
    if a <= 0x14027EB17 < b:
        fn_b = (a, b)
        break
print("handler_B", None if not fn_b else (hex(fn_b[0]), hex(fn_b[1])))
if fn_b:
    print("callers of handler_B", [hex(c) for c in find_callers(fn_b[0])][:20])

md = Cs(CS_ARCH_X86, CS_MODE_64)
print("\n--- handler_C full ---")
a, b = 0x140134D90, 0x140134F0F
off = va_to_off(a)
for insn in md.disasm(bytes(data[off : off + (b - a)]), a):
    annot = ""
    if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
        disp = struct.unpack_from("<i", insn.bytes, 2)[0]
        annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
    print(f"{insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")

# Dump only OnlineOperate neighborhood in handler_B
if fn_b:
    print("\n--- handler_B around 0xb/c ---")
    a = 0x14027EAE0
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + 0x120]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        print(f"{insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")
