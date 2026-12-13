"""Disasm 机器原点 (0x58b), Z/U 原点, helper 0x1401dc5a0, and 0x2C/0x2E-0x31 sites."""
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
    o = rva_to_off(va - ib)
    if o is None:
        raise ValueError(hex(va))
    return o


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


def full_disasm(va: int, label: str, limit: int | None = None):
    fn = containing(va)
    if not fn:
        print(f"\n======== {label} {va:#x} NO FN ========")
        return
    a, b = fn
    size = (b - a) if limit is None else min(b - a, limit)
    print(f"\n======== {label} {a:#x}..{b:#x} ({size:#x} bytes) ========")
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + size]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")


# 机器原点
full_disasm(0x1401096F0, "机器原点 id=0x58b")
# Z 原点 candidate 0x58a
full_disasm(0x140109A70, "Z原点? id=0x58a")
# helper that fills args before OnlineOperate
full_disasm(0x1401DC5A0, "arg_filler 0x1dc5a0", limit=0x120)

# Other 0x2C site (not Axis Control 原点)
full_disasm(0x14027A9C0, "alt_0x2C_site fn")

# D1 71-74 family handlers (0x2e-0x31)
for va, lab in [
    (0x140110D2B, "cmd_0x2e"),
    (0x140110DCB, "cmd_0x2f"),
    (0x140110E6B, "cmd_0x30"),
    (0x140110F0B, "cmd_0x31"),
    (0x14011122F, "cmd_0x31_alt"),
    (0x1400CE240, "cmd_0x32"),
]:
    full_disasm(va, lab, limit=0x80)

# Pause button 0x407 — confirm CE vs D1
print("\n=== hunt pause btn 0x407 in msgmaps ===")
# scan for nID=0x407 nMessage=0x111
text_hits = 0
rdata = next(s for s in sections if s[0] in (".rdata", ".data") or True)
# brute all sections for 32-byte map entries
for name, va, vs, rp, rs in sections:
    if rs < 32:
        continue
    for o in range(rp, rp + rs - 32, 4):
        nMessage, nCode, nID, nLast = struct.unpack_from("<IIII", data, o)
        if nMessage == 0x111 and nID == 0x407 and nCode == 0:
            pfn = struct.unpack_from("<Q", data, o + 24)[0]
            if 0x140000000 < pfn < 0x141000000:
                print(f"  map@{hex(ib+va+(o-rp))} id=0x407 pfn={pfn:#x}")
                text_hits += 1
                if text_hits >= 5:
                    break
    if text_hits >= 5:
        break

# Stop 0x406
print("\n=== hunt stop btn 0x406 ===")
hits = 0
for name, va, vs, rp, rs in sections:
    for o in range(rp, rp + rs - 32, 4):
        nMessage, nCode, nID, nLast = struct.unpack_from("<IIII", data, o)
        if nMessage == 0x111 and nID == 0x406 and nCode == 0:
            pfn = struct.unpack_from("<Q", data, o + 24)[0]
            if 0x140000000 < pfn < 0x141000000:
                print(f"  map@{hex(ib+va+(o-rp))} id=0x406 pfn={pfn:#x}")
                hits += 1
                if hits >= 5:
                    break
    if hits >= 5:
        break

# Read SendData builders for 0x2d-0x32
print("\n=== SendData D1 builders 0x2d-0x32 ===")
sd = Path(r"E:\autolaser\rea-work\tl410-protocol\autolaser-files\SendData.dll").read_bytes()
decomp = Path(r"E:\autolaser\rea-work\tl410-protocol\decompiled-ntfs")
if not decomp.is_dir():
    print("skip: vendor decompile not published (decompiled-ntfs/ scrubbed)")
else:
    # Just print the tiny decompiled files
    for p in sorted(decomp.glob("0x18000ac*.c")):
        t = p.read_text(encoding="utf-8", errors="ignore")
        # extract the actual code body after pseudocode header
        if "undefined8" in t:
            body = t[t.index("undefined8") :]
            print(f"\n--- {p.name} ---")
            print(body[:500])
