"""Find mov-imm / cmp of job-control dialog IDs in .text."""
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

text = next(s for s in sections if s[0] == ".text")
_name, va, _vs, rp, rs = text

ids = {
    0x404: "start",
    0x406: "stop",
    0x407: "pause",
    0x408: "frame",
    0x435: "pause2",
    0x433: "start2",
    0x584: "pause3",
    0x585: "stop3",
    0x4AB: "reset",
    0x52F: "stop2",
    0x588: "frame2",
    0x582: "start3",
}

regs = {0xB8: "eax", 0xB9: "ecx", 0xBA: "edx", 0xBB: "ebx", 0xBF: "edi", 0xBE: "esi"}

for cid, lab in ids.items():
    imm = struct.pack("<I", cid)
    hits = []
    for i in range(rs - 6):
        b = data[rp + i]
        if b in regs and data[rp + i + 1 : rp + i + 5] == imm:
            hits.append((ib + va + i, regs[b], "mov"))
        if data[rp + i] == 0x41 and data[rp + i + 1] in (0xB8, 0xB9, 0xBA, 0xBB):
            if data[rp + i + 2 : rp + i + 6] == imm:
                hits.append((ib + va + i, "r8d+", "mov"))
        # cmp eax, imm
        if data[rp + i] == 0x3D and data[rp + i + 1 : rp + i + 5] == imm:
            hits.append((ib + va + i, "eax", "cmp"))
        # cmp r/m, imm32 with 81 /7
        if data[rp + i] == 0x81 and (data[rp + i + 1] & 0xF8) == 0xF8:
            if data[rp + i + 2 : rp + i + 6] == imm:
                hits.append((ib + va + i, f"modrm={data[rp+i+1]:#x}", "cmp"))
    print(f"{lab:7} {cid:#x}: {len(hits)} hits")
    for h in hits[:15]:
        print(f"  {hex(h[0])} {h[2]} {h[1]}")
