"""Trace Start→helpers for TransFile / OnlineOperate / WorkData."""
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

TARGETS = {
    0x1401028C0,
    0x140102F50,
    0x140102E10,
    0x1401EA760,
    0x14000DBE0,
    0x1401DC020,  # TransFile wrapper
}


def summarize(va: int, label: str, limit: int = 0x500):
    fn = containing(va)
    if not fn:
        print(f"\nNO FN {label}")
        return
    a, b = fn
    size = min(b - a, limit)
    print(f"\n======== {label} {a:#x} size={b-a:#x} ========")
    off = va_to_off(a)
    iat_hits = []
    local_calls = []
    imm_edx = []
    for insn in md.disasm(bytes(data[off : off + size]), a):
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            name = iat.get(insn.address + insn.size + disp, "?")
            iat_hits.append((insn.address, name))
            print(f"  IAT {insn.address:#x}: {name}")
        elif insn.mnemonic == "call" and insn.op_str.startswith("0x"):
            dest = int(insn.op_str, 16)
            local_calls.append((insn.address, dest))
            tag = ""
            if dest in TARGETS:
                tag = " **KNOWN**"
            if dest == 0x1401DC020:
                tag = " **TRANSFILE**"
            print(f"  local {insn.address:#x} -> {dest:#x}{tag}")
        elif insn.mnemonic in ("mov", "lea") and "edx" in insn.op_str and (
            "0x" in insn.op_str or insn.op_str.endswith(", eax")
        ):
            if any(x in insn.op_str for x in ("0xb", "0xc", "0xd", "0xa", "0x10", "0x45")):
                imm_edx.append((insn.address, insn.op_str))
                print(f"  edx {insn.address:#x}: {insn.mnemonic} {insn.op_str}")
        # +0x24 byte stores
        if "0x24]" in insn.op_str and insn.mnemonic == "mov" and "byte" in insn.op_str:
            print(f"  +24 {insn.address:#x}: {insn.mnemonic} {insn.op_str}")
        if insn.op_str.startswith("byte ptr [") and "+ 0x24]" in insn.op_str:
            print(f"  +24b {insn.address:#x}: {insn.mnemonic} {insn.op_str}")
    print(f"  summary: {len(iat_hits)} iat, {len(local_calls)} local calls")


for va, lab in [
    (0x140134850, "Start"),
    (0x140102F50, "helper_102f50"),
    (0x140102E10, "helper_102e10"),
    (0x1401028C0, "helper_1028c0"),
    (0x1401EA760, "helper_1ea760"),
    (0x1401DC020, "TransFile_wrap"),
]:
    summarize(va, lab)

# Does Start's call tree reach TransFile? BFS one level from Start locals
print("\n=== BFS from Start local calls for TransFile ===")
start_fn = containing(0x140134850)
assert start_fn
off = va_to_off(start_fn[0])
size = start_fn[1] - start_fn[0]
queue = []
for insn in md.disasm(bytes(data[off : off + size]), start_fn[0]):
    if insn.mnemonic == "call" and insn.op_str.startswith("0x"):
        queue.append(int(insn.op_str, 16))

seen = set()
found = False
for depth in range(3):
    nxt = []
    for va in queue:
        if va in seen:
            continue
        seen.add(va)
        fn = containing(va)
        if not fn:
            continue
        a, b = fn
        o = va_to_off(a)
        for insn in md.disasm(bytes(data[o : o + min(b - a, 0x800)]), a):
            if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
                disp = struct.unpack_from("<i", insn.bytes, 2)[0]
                name = iat.get(insn.address + insn.size + disp, "")
                if "TransFile" in name or "WorkData" in name or "OnlineOperate" in name:
                    print(f"  depth={depth} via {va:#x} @{insn.address:#x} -> {name}")
                    found = True
            elif insn.mnemonic == "call" and insn.op_str.startswith("0x"):
                dest = int(insn.op_str, 16)
                if dest == 0x1401DC020:
                    print(f"  depth={depth} via {va:#x} -> TransFile wrapper")
                    found = True
                nxt.append(dest)
    queue = nxt
print("found" if found else "NOT found TransFile/WorkData/Online in Start BFS depth<=2")

# Who sets byte at TransFile context +0x24? Scan mov byte [reg+0x24], 1 near 1dc020 callers
print("\n=== TransFile wrap: dump args around call site 0x1401dc38f ===")
off = va_to_off(0x1401DC300)
for insn in md.disasm(bytes(data[off : off + 0x120]), 0x1401DC300):
    annot = ""
    if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
        disp = struct.unpack_from("<i", insn.bytes, 2)[0]
        annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
    print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")
