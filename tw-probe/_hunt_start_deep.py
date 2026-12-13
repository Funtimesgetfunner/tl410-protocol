"""Deep disasm Start 0x404, TransFile wrapper args, WorkData2File, +0x24 writes."""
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


def full(va: int, label: str, limit: int | None = None):
    fn = containing(va)
    if not fn:
        print(f"NO FN {label} {va:#x}")
        return
    a, b = fn
    size = (b - a) if limit is None else min(b - a, limit)
    print(f"\n======== {label} {a:#x}..{b:#x} dump {size:#x} ========")
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + size]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        # filter noise slightly for large fns
        if size > 0x300 and insn.mnemonic not in (
            "call",
            "ret",
            "jmp",
            "je",
            "jne",
            "mov",
            "lea",
            "xor",
            "cmp",
            "test",
            "movzx",
            "sete",
            "setne",
        ):
            continue
        if size > 0x300 and insn.mnemonic in ("mov", "lea", "xor", "cmp", "test", "movzx"):
            # keep if interesting
            if not any(
                x in insn.op_str
                for x in (
                    "edx",
                    "r8",
                    "r9",
                    "0x24",
                    "0x38",
                    "0x3c",
                    "ecx",
                    "[rsp + 0x20]",
                    "[rsp + 0x28]",
                    "[rsp + 0x30]",
                    "[rsp + 0x40]",
                )
            ) and "byte ptr" not in insn.op_str:
                continue
        print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")


full(0x140134850, "Start_0x404", limit=0x400)
full(0x140133AB0, "Frame_0x408", limit=0x200)
full(0x140131050, "id_0x409", limit=0x150)

# Full TransFile wrapper — dump from call-32 backward through end of interesting setup
fn = containing(0x1401DC38F)
print(f"\nTransFile fn bounds {fn}")
full(0x1401DC020, "TransFile_wrapper", limit=0x450)

# WorkData2File call sites
text = next(s for s in sections if s[0] == ".text")
_, _, _, trp, trs = text
wd_calls = []
for o in range(trp, trp + trs - 6):
    if data[o] == 0xFF and data[o + 1] == 0x15:
        disp = struct.unpack_from("<i", data, o + 2)[0]
        va = off_to_va(o)
        target = va + 6 + disp
        if target in iat and "WorkData" in iat[target]:
            wd_calls.append(va)
print(f"\n=== WorkData2File calls ({len(wd_calls)}) ===")
for va in wd_calls:
    print(f"  {va:#x} fn={containing(va)}")
    full(va, f"WorkData@{va:#x}", limit=0x180)

# Scan for mov byte/dword [reg+0x24], imm near TransFile or in start path
print("\n=== refs to +0x24 in Start and TransFile wrappers ===")
for base in (0x140134850, 0x1401DC020):
    fn = containing(base)
    if not fn:
        continue
    a, b = fn
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + (b - a)]), a):
        if "0x24" in insn.op_str and insn.mnemonic in ("mov", "movzx", "cmp", "test"):
            print(f"  {insn.address:#x}: {insn.mnemonic} {insn.op_str}")

# Who calls Start helper / TransFile wrapper?
print("\n=== xrefs to TransFile wrapper 0x1401dc020 (call E8) ===")
target = 0x1401DC020
hits = []
for o in range(trp, trp + trs - 5):
    if data[o] == 0xE8:
        disp = struct.unpack_from("<i", data, o + 1)[0]
        va = off_to_va(o)
        if va + 5 + disp == target:
            hits.append(va)
print(f"  {len(hits)} direct calls:", [hex(h) for h in hits[:20]])
for h in hits[:6]:
    fn = containing(h)
    print(f"  caller {h:#x} in {None if not fn else hex(fn[0])}")
    # look back 0x40 for OnlineOperate / interesting
    off = va_to_off(h - 0x30)
    for insn in md.disasm(bytes(data[off : off + 0x50]), h - 0x30):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        if insn.mnemonic == "call" or "0x24" in insn.op_str:
            print(f"    {insn.address:#x}: {insn.mnemonic} {insn.op_str}{annot}")
