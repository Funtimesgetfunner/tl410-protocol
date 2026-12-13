"""Resolve button titles for axis-control IDs 0x582-0x61a; check 0x2D callers."""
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


def titles_for_id(cid: int):
    out = []
    for cls in (0x80, 0x82, 0x85):  # BUTTON, STATIC, COMBOBOX-ish
        needle = struct.pack("<I", cid) + b"\xff\xff" + bytes([cls, 0])
        start = 0
        while True:
            i = data.find(needle, start)
            if i < 0:
                break
            title = data[i + 8 : i + 96]
            try:
                t = title.decode("utf-16le").split("\0")[0]
            except Exception:
                t = title[:24].hex()
            out.append((hex(i), f"cls={cls:#x}", t))
            start = i + 1
    return out


ids = [0x582, 0x583, 0x584, 0x585, 0x586, 0x587, 0x588, 0x589, 0x618, 0x619, 0x61A, 0x61B]
print("=== control titles ===")
for cid in ids:
    ts = titles_for_id(cid)
    print(hex(cid), ts[:3] if ts else "NO TITLE")

# Broader: any id near 原点 with button class in same dialog region 0x99b000-0x9ad000
print("\n=== buttons in main resource band with 原/零/复/回 ===")
band = data[0x99B000:0x9AD000]
# find all BUTTON items
start = 0
while True:
    i = band.find(b"\xff\xff\x80\x00", start)
    if i < 0:
        break
    # id is 4 bytes before
    if i >= 4:
        cid = struct.unpack_from("<I", band, i - 4)[0]
        title = band[i + 4 : i + 64]
        try:
            t = title.decode("utf-16le").split("\0")[0]
        except Exception:
            t = ""
        if any(k in t for k in ("原", "零", "复", "回", "Home", "停", "暂", "开", "轴")):
            print(hex(0x99B000 + i - 4), hex(cid), repr(t))
    start = i + 1

# Map 0x582 family message map entry neighborhood for dialog name strings
print("\n=== msgmap around 0x1405ce410 ===")
off = va_to_off(0x1405CE3E0)
for i in range(0, 0x200, 32):
    nMessage, nCode, nID, nLastID = struct.unpack_from("<IIII", data, off + i)
    nSig = struct.unpack_from("<Q", data, off + i + 16)[0]
    pfn = struct.unpack_from("<Q", data, off + i + 24)[0]
    if nMessage == 0 and pfn == 0:
        print("end at", hex(off_to_va(off + i)))
        break
    print(
        f"{hex(off_to_va(off+i))}: msg={nMessage:#x} id={nID:#x} pfn={hex(pfn) if pfn else 0}"
    )

# Disasm prologue 0x110d10 to confirm it falls into 0x110d2b
md = Cs(CS_ARCH_X86, CS_MODE_64)
print("\n=== prologue 0x110d10 → 2e ===")
o = va_to_off(0x140110D10)
for insn in md.disasm(bytes(data[o : o + 0x40]), 0x140110D10):
    print(f"  {insn.address:#x}: {insn.mnemonic} {insn.op_str}")
    if insn.address >= 0x140110D91:
        break
