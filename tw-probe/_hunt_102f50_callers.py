"""All callers of 0x140102f50 and the stack flag they pass."""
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


md = Cs(CS_ARCH_X86, CS_MODE_64)
text = next(s for s in sections if s[0] == ".text")
_, _, _, trp, trs = text
TARGET = 0x140102F50
hits = []
for o in range(trp, trp + trs - 5):
    if data[o] == 0xE8:
        disp = struct.unpack_from("<i", data, o + 1)[0]
        va = off_to_va(o)
        if va + 5 + disp == TARGET:
            hits.append(va)
print("callers", [hex(h) for h in hits])
for h in hits:
    fn = containing(h)
    print(f"\n--- {h:#x} fn={None if not fn else hex(fn[0])} ---")
    start = h - 0x50
    if fn:
        start = max(start, fn[0])
    off = va_to_off(start)
    for insn in md.disasm(bytes(data[off : off + (h - start) + 5]), start):
        interesting = (
            "rsp + 0x20" in insn.op_str
            or insn.mnemonic == "call"
            or "r8" in insn.op_str
            or "r9" in insn.op_str
            or insn.op_str.startswith("edx")
        )
        if interesting:
            print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}")
