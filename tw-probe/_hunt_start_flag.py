"""Trace Start→download path; find who sets object+0x98629 (E1-04 gate)."""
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

# Find all instructions referencing displacement 0x98629
print("=== code refs to +0x98629 ===")
# encode: 89 86 29  or 8a 86 29 / c6 86 29 00 01 etc. — scan for imm32 0x98629
imm = struct.pack("<I", 0x98629)
for o in range(trp, trp + trs - 4):
    if data[o : o + 4] == imm:
        # back up a few bytes for insn start (rough)
        va = off_to_va(o)
        fn = containing(va)
        # disasm from fn or va-8
        start = max(va - 0x10, fn[0] if fn else va - 0x10)
        off = va_to_off(start)
        for insn in md.disasm(bytes(data[off : off + 0x30]), start):
            if "0x98629" in insn.op_str:
                print(f"  {insn.address:#x}: {insn.mnemonic} {insn.op_str}  fn={None if not fn else hex(fn[0])}")

# Disasm parent download fn 0x140103080 around call + look for OnlineOperate after transfer
print("\n=== download parent 0x140103080 — IAT/local highlights ===")
fn = containing(0x140103080)
a, b = fn
off = va_to_off(a)
for insn in md.disasm(bytes(data[off : off + min(b - a, 0xC00)]), a):
    annot = ""
    if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
        disp = struct.unpack_from("<i", insn.bytes, 2)[0]
        annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        if any(x in annot for x in ("TransFile", "Online", "WorkData", "GetMsg")):
            print(f"  {insn.address:#x}: call {annot}")
    elif insn.mnemonic == "call" and insn.op_str.startswith("0x"):
        dest = int(insn.op_str, 16)
        if dest in (0x1401DC020, 0x140134850, 0x140102F50):
            print(f"  {insn.address:#x}: call {dest:#x}")
    if "0x98629" in insn.op_str or (
        insn.mnemonic in ("mov", "lea") and "edx" in insn.op_str and any(
            x in insn.op_str for x in ("0xa", "0xb", "0xc", "0xd", "0x10")
        )
    ):
        print(f"  {insn.address:#x}: {insn.mnemonic} {insn.op_str}")

# BFS depth 4 from Start for TransFile wrap
print("\n=== BFS depth<=4 Start → wrap ===")
WRAP = 0x1401DC020
PARENT = 0x140103080
start_fn = containing(0x140134850)
off = va_to_off(start_fn[0])
queue = []
for insn in md.disasm(bytes(data[off : off + (start_fn[1] - start_fn[0])]), start_fn[0]):
    if insn.mnemonic == "call" and insn.op_str.startswith("0x"):
        queue.append(int(insn.op_str, 16))
seen = set()
for depth in range(5):
    nxt = []
    for va in queue:
        if va in seen:
            continue
        seen.add(va)
        if va == WRAP:
            print(f"  HIT wrap at depth {depth}")
        if va == PARENT:
            print(f"  HIT download-parent at depth {depth} via path ending {va:#x}")
        fn = containing(va)
        if not fn or fn[1] - fn[0] > 0x2000:
            continue
        o = va_to_off(fn[0])
        for insn in md.disasm(bytes(data[o : o + (fn[1] - fn[0])]), fn[0]):
            if insn.mnemonic == "call" and insn.op_str.startswith("0x"):
                nxt.append(int(insn.op_str, 16))
            if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
                disp = struct.unpack_from("<i", insn.bytes, 2)[0]
                name = iat.get(insn.address + insn.size + disp, "")
                if "TransFile" in name:
                    print(f"  HIT TransFile IAT depth={depth} from {va:#x}")
    queue = nxt

# 1dbe40 from Start's 102e10 — near wrap
print("\n=== helper 0x1401dbe40 ===")
fn = containing(0x1401DBE40)
if fn:
    a, b = fn
    o = va_to_off(a)
    for insn in md.disasm(bytes(data[o : o + min(b - a, 0x200)]), a):
        if insn.mnemonic == "call":
            annot = ""
            if insn.bytes[:2] == b"\xff\x15":
                disp = struct.unpack_from("<i", insn.bytes, 2)[0]
                annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
            print(f"  {insn.address:#x}: {insn.mnemonic} {insn.op_str}{annot}")
