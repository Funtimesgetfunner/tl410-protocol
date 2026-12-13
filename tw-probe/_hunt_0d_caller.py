"""Context for sole caller of OnlineOperate 0x0D helper; flag helper 0x195e70."""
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


pdata = [s for s in sections if s[0] == ".pdata"][0]
_, _pva, _pvs, prp, prs = pdata
funcs = []
for o in range(prp, prp + prs, 12):
    begin, end, _u = struct.unpack_from("<III", data, o)
    if begin == 0 and end == 0:
        break
    funcs.append((ib + begin, ib + end))


def containing(va: int):
    for a, b in funcs:
        if a <= va < b:
            return a, b
    return None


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

md = Cs(CS_ARCH_X86, CS_MODE_64)

# Function containing caller 0x1401381e0
fn = containing(0x1401381E0)
print("caller fn", None if not fn else (hex(fn[0]), hex(fn[1]), fn[1] - fn[0]))
if fn:
    a, b = fn
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + (b - a)]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        elif insn.mnemonic == "call" and insn.op_str.startswith("0x"):
            tgt = int(insn.op_str, 16)
            if tgt in (0x140134D90, 0x14027A4D0, 0x14027A9C0, 0x1401DC5A0, 0x1401DBE40):
                annot = f" ; INTERESTING {hex(tgt)}"
        print(f"{insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")

# Find pdata for 0x195e70
fn = containing(0x140195E70)
print("\nflag helper pdata", None if not fn else (hex(fn[0]), hex(fn[1])))
# maybe not in pdata if tiny - scan for function prologue near it
# read bytes at 0x195e70
off = va_to_off(0x140195E70)
print("bytes at 195e70", data[off : off + 16].hex())
print("\n--- disasm 0x195e70 +0x200 ---")
for insn in md.disasm(bytes(data[off : off + 0x200]), 0x140195E70):
    print(f"{insn.address:#x}: {insn.mnemonic:8} {insn.op_str}")
    if insn.mnemonic == "ret" and insn.address > 0x140195E80:
        # continue a bit more in case multiple
        if insn.address > 0x140195F80:
            break

# Also search who calls OnlineOperate with 0x0D from other paths - already know 2 sites
# Search WM_COMMAND / button IDs near 停止 in rsrc - parse dialog items
print("\n--- search .rsrc for UTF-16 停止 near control IDs ---")
stop = "停止".encode("utf-16le")
rsrc = [s for s in sections if s[0] == ".rsrc"][0]
_, rva, vs, rp, rs = rsrc
# For each stop string in file, dump 32 bytes before (dialog item template often has x,y,cx,cy,id before title)
for start in range(len(data)):
    i = data.find(stop, start)
    if i < 0:
        break
    # DLGITEMTEMPLATEEX: helpID, exStyle, style, x,y,cx,cy, id ...
    # Often id is u32 before the title string with padding
    window = data[max(0, i - 32) : i + 16]
    print(hex(i), window.hex())
    start = i + 2
    if start > i + 2 and i > 0xA00000:  # limit
        if i > 0xA80000:
            break
