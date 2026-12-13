"""Disasm sites that load stop/pause IDs; find OnlineOperate in same function."""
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
oo_iat = None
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
            va_i = ib + iat_r + i * 8
            iat[va_i] = f"{dll}:{name}"
            if name == "TZ_OnlineOperate":
                oo_iat = va_i
        i += 1
    ioff += 20

text = next(s for s in sections if s[0] == ".text")
_n, va, _vs, rp, rs = text
oo_calls = []
for i in range(rs - 6):
    if data[rp + i] == 0xFF and data[rp + i + 1] == 0x15:
        disp = struct.unpack_from("<i", data, rp + i + 2)[0]
        instr = ib + va + i
        if instr + 6 + disp == oo_iat:
            oo_calls.append(instr)

# Sites of interest from prior scan
sites = [
    (0x1401DAD9E, "stop_406"),
    (0x1400E62DD, "stop_406_b"),
    (0x1402B45C3, "stop_406_c"),
    (0x1401E4952, "pause_407"),
    (0x140014035, "pause_407_b"),
    (0x1401DAE19, "frame_408"),
    (0x14012EBA7, "cluster_enable"),
    (0x1401308AA, "cluster_enable2"),
]

md = Cs(CS_ARCH_X86, CS_MODE_64)

for site, lab in sites:
    fn = containing(site)
    print(f"\n======== {lab} @ {hex(site)} fn={None if not fn else (hex(fn[0]), hex(fn[1]-fn[0]))} ========")
    if not fn:
        continue
    a, b = fn
    oo = [c for c in oo_calls if a <= c < b]
    print("OnlineOperate in fn:", [hex(c) for c in oo])
    # also scan for edx cmd loads
    off = va_to_off(a)
    size = min(b - a, 0x600)
    for insn in md.disasm(bytes(data[off : off + size]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        show = False
        if "OnlineOperate" in annot or "TransFile" in annot:
            show = True
        if insn.mnemonic in ("mov", "lea") and (
            "0x406" in insn.op_str
            or "0x407" in insn.op_str
            or "0x404" in insn.op_str
            or "0x408" in insn.op_str
            or "0xb" in insn.op_str
            or "0xc" in insn.op_str
            or "0xd" in insn.op_str
        ):
            show = True
        if insn.address == site:
            show = True
            annot += " <<SITE>>"
        if show:
            print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")

# Cross: functions that both contain a stop/pause ID immediate AND OnlineOperate
print("\n======== fns with stop/pause ID + OnlineOperate ========")
id_imm_sites = []
for cid, lab in [(0x406, "stop"), (0x407, "pause"), (0x404, "start"), (0x408, "frame"), (0x4AB, "reset")]:
    imm = struct.pack("<I", cid)
    for i in range(rs - 5):
        if data[rp + i] in (0xB8, 0xB9, 0xBA, 0xBB, 0xBE, 0xBF) and data[rp + i + 1 : rp + i + 5] == imm:
            id_imm_sites.append((ib + va + i, lab, cid))

from collections import defaultdict

fn_labs = defaultdict(set)
fn_oo = {}
for addr, lab, cid in id_imm_sites:
    fn = containing(addr)
    if not fn:
        continue
    fn_labs[fn[0]].add(lab)
    if fn[0] not in fn_oo:
        fn_oo[fn[0]] = [c for c in oo_calls if fn[0] <= c < fn[1]]

for fna, labs in sorted(fn_labs.items()):
    oo = fn_oo.get(fna, [])
    if not oo:
        continue
    if not (labs & {"stop", "pause", "reset"}):
        continue
    fn = containing(fna)
    print(f"fn {hex(fna)} size={fn[1]-fn[0]:#x} labs={sorted(labs)} oo={[hex(c) for c in oo[:8]]}")
