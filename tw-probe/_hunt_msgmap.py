"""Find MFC message-map entries for job control button IDs; resolve handlers."""
from __future__ import annotations

import struct
from pathlib import Path

from capstone import CS_ARCH_X86, CS_MODE_64, Cs

path = Path(r"E:\autolaser\rea-work\tl410-protocol\autolaser-files\AutoLaser.exe")
data = bytearray(path.read_bytes())


def u16(o: int) -> int:
    return struct.unpack_from("<H", data, o)[0]


def u32(o: int) -> int:
    return struct.unpack_from("<I", data, o)[0]


def u64(o: int) -> int:
    return struct.unpack_from("<Q", data, o)[0]


e = u32(0x3C)
opt = e + 24
ns = u16(e + 6)
osz = u16(e + 20)
ib = u64(opt + 24)
sections = []
so = e + 24 + osz
for i in range(ns):
    o = so + i * 40
    name = bytes(data[o : o + 8]).rstrip(b"\0").decode()
    vs, va, rs, rp = struct.unpack_from("<IIII", data, o + 8)
    sections.append((name, va, vs, rp, rs))


def rva_to_off(rva: int):
    for _n, va, vs, rp, rs in sections:
        if va <= rva < va + max(vs, rs):
            return rp + (rva - va)
    return None


def off_to_va(off: int) -> int:
    for _n, va, vs, rp, rs in sections:
        if rp <= off < rp + rs:
            return ib + va + (off - rp)
    raise ValueError(off)


def va_to_off(va: int) -> int:
    return rva_to_off(va - ib)  # type: ignore


# AFX_MSGMAP_ENTRY is typically 24 bytes on x64:
# WORD nMessage; WORD nCode; WORD nID; WORD nLastID; UINT_PTR nSig; AFX_PMSG pfn;
# sizeof = 2+2+2+2+8+8 = 24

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
}

# Scan .rdata for entries with nMessage=0x0111 and nID in set
rdata = [s for s in sections if s[0] == ".rdata"][0]
_n, va, vs, rp, rs = rdata
print("scanning .rdata", hex(rs))
entries = []
for i in range(rp, rp + rs - 24, 2):  # align 2
    nMessage = u16(i)
    if nMessage != 0x0111:
        continue
    nCode = u16(i + 2)
    nID = u16(i + 4)
    nLastID = u16(i + 6)
    if nID not in ids:
        continue
    nSig = u64(i + 8)
    pfn = u64(i + 16)
    # pfn should look like code VA
    if not (0x140001000 <= pfn <= 0x140500000):
        continue
    entries.append(
        {
            "off": i,
            "va": off_to_va(i),
            "nCode": nCode,
            "nID": nID,
            "nLastID": nLastID,
            "nSig": nSig,
            "pfn": pfn,
            "lab": ids[nID],
        }
    )

print(f"msgmap hits: {len(entries)}")
for e in entries:
    print(
        f"  {e['lab']:7} id={e['nID']:#x} code={e['nCode']:#x} sig={e['nSig']:#x} "
        f"handler={hex(e['pfn'])} entry={hex(e['va'])}"
    )

# Dedup handlers and disasm each looking for OnlineOperate
import_rva = u32(opt + 120)
ioff = rva_to_off(import_rva)
oo_iat = None
iat = {}
while True:
    ilt, _td, _fwd, nr, iat_r = struct.unpack_from("<IIIII", data, ioff)
    if ilt == 0 and nr == 0:
        break
    dll = bytes(data[rva_to_off(nr) :]).split(b"\0", 1)[0].decode(errors="ignore")
    i = 0
    while True:
        ent = u64(rva_to_off(ilt) + i * 8)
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

pdata = [s for s in sections if s[0] == ".pdata"][0]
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

handlers = {}
for e in entries:
    handlers.setdefault(e["pfn"], []).append(e["lab"])

print("\n=== handlers ===")
for pfn, labs in sorted(handlers.items()):
    fn = containing(pfn)
    print(f"\n{hex(pfn)} labs={labs} fn={None if not fn else (hex(fn[0]), hex(fn[1]-fn[0]))}")
    if not fn:
        # disasm 0x100 from pfn anyway
        a, b = pfn, pfn + 0x120
    else:
        a, b = fn
        if b - a > 0x800:
            b = a + 0x400  # truncate huge
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + (b - a)]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        interesting = False
        if "OnlineOperate" in annot or "TransFile" in annot:
            interesting = True
        if insn.mnemonic in ("mov", "lea") and "edx" in insn.op_str:
            if any(x in insn.op_str for x in ("0xb", "0xc", "0xd", "0x0b", "0x0c", "0x0d", "+ 0xb", "+ 0xc", "+ 0xd")):
                interesting = True
                annot += " **CMD**"
        if insn.mnemonic == "call" and insn.op_str.startswith("0x"):
            interesting = True
        if interesting or (insn.address < pfn + 0x80 and insn.mnemonic in ("mov", "lea", "call", "jmp", "je", "jne", "test", "cmp", "ret")):
            # print first 0x80 always lightly + interesting always
            if interesting or insn.address < pfn + 0xA0:
                print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")
