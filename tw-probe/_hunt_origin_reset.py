"""Hunt 回原点 / reset button paths for OnlineOperate or motion cmds."""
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

md = Cs(CS_ARCH_X86, CS_MODE_64)

# Parse 回原点 dialog id
origin = "回原点".encode("utf-16le")
i = data.find(origin)
print("回原点 off", hex(i), "va", hex(off_to_va(i)))
if data[i - 4 : i - 2] == b"\xff\xff":
    oid = struct.unpack_from("<I", data, i - 8)[0]
    print("control id", hex(oid), oid)
else:
    oid = None
    print("no button class before string; nearby", data[i - 16 : i + 8].hex())

# All mov edx, 0x4ab (reset) sites — full fn check for OO / D2 cmd 2
reset_sites = []
imm = struct.pack("<I", 0x4AB)
for i in range(rs - 5):
    if data[rp + i] == 0xBA and data[rp + i + 1 : rp + i + 5] == imm:
        reset_sites.append(ib + va + i)

print("\nreset 0x4ab sites:")
for site in reset_sites:
    fn = containing(site)
    oo = [c for c in oo_calls if fn and fn[0] <= c < fn[1]] if fn else []
    print(hex(site), "fn", None if not fn else hex(fn[0]), "oo", [hex(c) for c in oo])
    if not fn:
        continue
    a, b = fn
    off = va_to_off(a)
    size = min(b - a, 0x300)
    for insn in md.disasm(bytes(data[off : off + size]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        if (
            insn.address == site
            or "OnlineOperate" in annot
            or (
                insn.mnemonic in ("mov", "lea")
                and "edx" in insn.op_str
                and any(x in insn.op_str for x in ("0xb", "0xc", "0xd", "0x2", "0x4ab", "0x9"))
            )
        ):
            mark = " <<" if insn.address == site else ""
            print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}{mark}")

# Search for string 'Origin' / 'Home' / 'GotoOrg' / 'GoHome' / 'ToOrigin' ascii
for s in [
    b"GoHome",
    b"GoOrg",
    b"ToOrigin",
    b"GotoOrigin",
    b"HomeAxis",
    b"AxisHome",
    b"m_home",
    b"m_Home",
    b"OnHome",
    b"OnBnClickedHome",
    b"OnBnClickedStop",
    b"OnBnClickedPause",
    b"OnStop",
    b"OnPause",
    b"Origin_Offset",
]:
    i = data.find(s)
    if i >= 0:
        print("str", s, hex(off_to_va(i)))

# RTTI / mangled
for s in [b"Home", b"Pause", b"Stop", b"Origin"]:
    # utf16 short names in code annotations
    pass

# Look at OnlineOperate cmd 2 sites that pass zeros (absolute home?) — track r8 args buffer
print("\nOnlineOperate cmd2 sites (possible jog/home):")
# reuse tracker lightly: edx==2
from collections import defaultdict

# quick: lea edx,[r9+2] or mov edx,2 before OO call
for c in oo_calls:
    start = c - 0x20
    off = va_to_off(start)
    blob = bytes(data[off : off + 0x20])
    for insn in md.disasm(blob, start):
        if insn.address >= c:
            break
        if insn.mnemonic in ("mov", "lea") and insn.op_str.startswith("edx"):
            if insn.op_str in ("edx, 2", "edx,2") or "+ 2]" in insn.op_str or "+2]" in insn.op_str:
                fn = containing(c)
                print(hex(c), insn.mnemonic, insn.op_str, "fn", None if not fn else hex(fn[0]))
