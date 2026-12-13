"""Compare X+/Y+ jog handlers vs 原点 handlers in Axis Control map."""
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


md = Cs(CS_ARCH_X86, CS_MODE_64)

# Parse map starting at known-good entry 0x1405cc8f0 (id 0x586)
# Walk backward/forward for contiguous 0x111 entries
print("=== map around 0x5cc8f0 ===")
base = 0x1405CC8F0
off = va_to_off(base - 0x40)
for i in range(0, 0x280, 32):
    nMessage, nCode, nID, nLast = struct.unpack_from("<IIII", data, off + i)
    pfn = struct.unpack_from("<Q", data, off + i + 24)[0]
    if nMessage == 0x111 and 0x580 <= nID <= 0x595:
        print(f"  {hex(off_to_va(off+i))} id={nID:#x} pfn={hex(pfn)}")

handlers = {
    0x582: None,
    0x583: None,
    0x584: 0x140109170,
    0x585: None,
    0x586: 0x140108C30,
    0x587: 0x1401095E0,
}


# fill from scan
off = va_to_off(0x1405CC8C0)
for i in range(0, 0x200, 32):
    nMessage, nCode, nID, nLast = struct.unpack_from("<IIII", data, off + i)
    pfn = struct.unpack_from("<Q", data, off + i + 24)[0]
    if nMessage == 0x111 and nID in handlers:
        handlers[nID] = pfn

print("handlers", {hex(k): hex(v) if v else None for k, v in handlers.items()})

for cid, pfn in handlers.items():
    if not pfn:
        continue
    lab = {0x582: "Y+", 0x583: "Y-", 0x584: "Y原点", 0x585: "X-", 0x586: "X+", 0x587: "X原点"}.get(
        cid, hex(cid)
    )
    fn = containing(pfn)
    print(f"\n--- {lab} {hex(pfn)} ---")
    if not fn:
        continue
    a, b = fn
    o = va_to_off(a)
    for insn in md.disasm(bytes(data[o : o + min(b - a, 0x100)]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        interesting = False
        if "OnlineOperate" in annot:
            interesting = True
        if insn.mnemonic in ("mov", "lea") and (
            "rsp + 0x40" in insn.op_str
            or "rsp + 0x48" in insn.op_str
            or insn.op_str.startswith("edx")
            or "r9d" in insn.op_str
        ):
            interesting = True
        if interesting:
            print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")
