"""Full disasm of small stop/pause/frame helpers; find callers and OnlineOperate depth."""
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


md = Cs(CS_ARCH_X86, CS_MODE_64)

targets = [
    (0x1401DAD40, 0x1401DADE5, "stop_helper"),
    (0x1401E4930, 0x1401E4972, "pause_helper"),
    (0x1401DADF0, 0x1401DAE7D, "frame_helper"),
    (0x1401DC5A0, 0x1401DC5A0 + 0x80, "pre_0d_1dc5a0"),
    (0x1401DBE40, 0x1401DBE40 + 0x80, "post_0d_1dbe40"),
    (0x1401DB850, 0x1401DB850 + 0x80, "pre_0b_1db850"),
]

for a, b, lab in targets:
    print(f"\n======== {lab} {hex(a)} ========")
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + (b - a)]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")
    callers = find_callers(a)
    print(f"  callers({len(callers)}):", [hex(c) for c in callers[:20]])
