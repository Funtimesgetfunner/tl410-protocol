"""Disasm pause (0x407) and reset (0x4ab) handlers; resolve OnlineOperate 0x4D payload."""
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


def dump_fn(pfn: int, lab: str):
    fn = containing(pfn)
    print(f"\n======== {lab} {hex(pfn)} fn={None if not fn else (hex(fn[0]), hex(fn[1]-fn[0]))} ========")
    if not fn:
        a, b = pfn, pfn + 0x200
    else:
        a, b = fn
        if b - a > 0x500:
            b = a + 0x500
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + (b - a)]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        show = (
            insn.mnemonic
            in (
                "call",
                "jmp",
                "je",
                "jne",
                "je",
                "test",
                "cmp",
                "ret",
                "mov",
                "lea",
                "xor",
            )
            or "Online" in annot
        )
        if show:
            print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")


dump_fn(0x140134C00, "pause_0x407")
dump_fn(0x1401373A0, "reset_0x4ab")
dump_fn(0x140134850, "start_0x404")
dump_fn(0x140131050, "id_409")

# Identify dialog title for 0x409
print("\n=== find control id 0x409 in resources ===")
# scan for BUTTON class + id 0x409
# DLGITEM: id dword then ffff 80
needle = struct.pack("<I", 0x409) + b"\xff\xff\x80\x00"
start = 0
while True:
    i = data.find(needle, start)
    if i < 0:
        break
    # title follows
    title = data[i + 8 : i + 80]
    try:
        t = title.decode("utf-16le").split("\0")[0]
    except Exception:
        t = title[:40].hex()
    print(hex(i), repr(t))
    start = i + 1

# Also search all msgmaps for handlers that call OnlineOperate 0x2e-0x31
print("\n=== scan all WM_COMMAND maps for handlers in 0x110dxx range ===")
rdata = next(s for s in sections if s[0] == ".rdata")
_n, va, vs, rp, rs = rdata
count = 0
for i in range(rp, rp + rs - 32, 8):
    nMessage = struct.unpack_from("<I", data, i)[0]
    if nMessage != 0x111:
        continue
    nCode, nID, nLastID = struct.unpack_from("<III", data, i + 4)
    nSig = struct.unpack_from("<Q", data, i + 16)[0]
    pfn = struct.unpack_from("<Q", data, i + 24)[0]
    if not (0x140110000 <= pfn <= 0x140112000):
        continue
    print(
        f"  entry@{hex(off_to_va(i))} id={nID:#x} handler={hex(pfn)}"
    )
    count += 1
print("hits", count)

# What is OnlineOperate 0x4D?
print("\n=== SendData case 0x4d from decompile if present ===")
p = Path(r"E:\autolaser\rea-work\tl410-protocol\decompiled-ntfs\0x180002770.c")
if not p.is_file():
    print("skip: vendor decompile not published (decompiled-ntfs/ scrubbed)")
else:
    t = p.read_text(errors="ignore")
    idx = t.find("case 0x4d")
    print(t[idx : idx + 400] if idx >= 0 else "not found")
    idx = t.find("case 0x4D")
    print(t[idx : idx + 400] if idx >= 0 else "no 0x4D")
