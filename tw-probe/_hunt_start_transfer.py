"""Hunt Start (0x404), TransFileOperate, +0x24 flag, post-transfer OnlineOperate."""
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

# IAT slots of interest
want = ("TransFile", "OnlineOperate", "WorkData", "SendData")
print("=== interesting IAT ===")
for va, name in sorted(iat.items()):
    if any(w in name for w in want):
        print(f"  {va:#x} {name}")

trans_iat = [va for va, n in iat.items() if "TransFile" in n]
online_iat = {va for va, n in iat.items() if "OnlineOperate" in n}
print("TransFile IAT:", [hex(v) for v in trans_iat])

# Find all FF 15 → TransFileOperate
text = next(s for s in sections if s[0] == ".text")
_, tva, tvs, trp, trs = text
trans_calls = []
for o in range(trp, trp + trs - 6):
    if data[o] == 0xFF and data[o + 1] == 0x15:
        disp = struct.unpack_from("<i", data, o + 2)[0]
        va = off_to_va(o)
        target = va + 6 + disp
        if target in iat and "TransFile" in iat[target]:
            trans_calls.append(va)
print(f"\n=== TransFile call sites ({len(trans_calls)}) ===")
for va in trans_calls:
    fn = containing(va)
    print(f"  call@{va:#x} fn={None if not fn else hex(fn[0])}")


def disasm_fn(va: int, label: str, limit: int = 0x200):
    fn = containing(va)
    if not fn:
        # maybe va is entry
        fn = containing(va + 1) or (va, va + limit)
    a, b = fn if isinstance(fn, tuple) else (va, va + limit)
    # if va is mid-function, start from containing begin
    if containing(va):
        a, b = containing(va)
    size = min(b - a, limit)
    print(f"\n======== {label} {a:#x}..{a+size:#x} ========")
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + size]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        keep = insn.mnemonic == "call" or (
            insn.mnemonic in ("mov", "lea", "xor", "cmp", "test", "je", "jne", "movzx")
            and any(
                x in insn.op_str
                for x in (
                    "edx",
                    "r8",
                    "r9",
                    "0x24",
                    "0x38",
                    "ecx",
                    "[rsp",
                    "byte ptr",
                )
            )
        )
        if "TransFile" in annot or "Online" in annot or "WorkData" in annot:
            keep = True
        if keep:
            print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")


for va in trans_calls[:8]:
    disasm_fn(va, f"trans_caller@{va:#x}", limit=0x280)

# Start button 0x404 maps
print("\n=== msgmap id 0x404 (start) / 0x408 (frame?) / 0x405 ===")
for name, va, vs, rp, rs in sections:
    for o in range(rp, rp + max(0, rs - 32), 8):
        nMessage, nCode, nID, nLast = struct.unpack_from("<IIII", data, o)
        if nMessage != 0x111 or nCode not in (0, 0xFFFFFFFF):
            continue
        if nID in (0x404, 0x405, 0x408, 0x433, 0x409):
            pfn = struct.unpack_from("<Q", data, o + 24)[0]
            if 0x140001000 < pfn < 0x140800000:
                print(f"  id={nID:#x} pfn={pfn:#x} map@{off_to_va(o):#x}")

# UTF-16 start-ish strings
print("\n=== strings ===")
for s in ["开始", "启动", "下载", "加工", "输出", "传送", "发送", "运行", "Start", "Download"]:
    needle = s.encode("utf-16le")
    hits = []
    start = 0
    while len(hits) < 5:
        i = data.find(needle, start)
        if i < 0:
            break
        hits.append(hex(i))
        start = i + 2
    print(f"  {s}: {hits}")
