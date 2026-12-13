"""Find message-map handlers for 原点 / 机器原点 button IDs."""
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
text = next(s for s in sections if s[0] == ".text")
_n, va, _vs, rp, rs = text
oo_calls = []
for i in range(rs - 6):
    if data[rp + i] == 0xFF and data[rp + i + 1] == 0x15:
        disp = struct.unpack_from("<i", data, rp + i + 2)[0]
        instr = ib + va + i
        if instr + 6 + disp == oo_iat:
            oo_calls.append(instr)


def track_cmd(call_va: int):
    start = call_va - 0x40
    off = va_to_off(start)
    edx = None
    for insn in md.disasm(bytes(data[off : off + 0x40]), start):
        if insn.address >= call_va:
            break
        if insn.mnemonic == "mov" and insn.op_str.startswith("edx, 0x"):
            edx = int(insn.op_str.split(",")[1].strip(), 16)
        elif insn.mnemonic == "lea" and insn.op_str.startswith("edx,"):
            if "+" in insn.op_str:
                imm = insn.op_str.split("+", 1)[1].split("]")[0].strip()
                try:
                    edx = int(imm, 16) if imm.startswith("0x") else int(imm)
                except Exception:
                    pass
        elif insn.mnemonic == "mov" and insn.op_str.startswith("edx, r9"):
            # often cmd from r9
            pass
    return edx


want_ids = [0x584, 0x586, 0x587, 0x588, 0x589, 0x58A, 0x58B, 0x58C, 0x58D, 0x592, 0x735]

# Scan .rdata + .data for AFX entries
print("=== WM_COMMAND maps for origin-related IDs ===")
for sec_name in (".rdata", ".data"):
    sec = next(s for s in sections if s[0] == sec_name)
    _n, _va, _vs, srp, srs = sec
    for i in range(srp, srp + srs - 32, 8):
        nMessage = struct.unpack_from("<I", data, i)[0]
        if nMessage != 0x111:
            continue
        nCode, nID, nLastID = struct.unpack_from("<III", data, i + 4)
        if nID not in want_ids:
            continue
        nSig = struct.unpack_from("<Q", data, i + 16)[0]
        pfn = struct.unpack_from("<Q", data, i + 24)[0]
        if not (0x140001000 <= pfn <= 0x140600000):
            continue
        fn = containing(pfn)
        oo = [c for c in oo_calls if fn and fn[0] <= c < fn[1]] if fn else []
        # one-level callees
        via = []
        if fn:
            off = va_to_off(fn[0])
            for insn in md.disasm(bytes(data[off : off + min(fn[1] - fn[0], 0x300)]), fn[0]):
                if insn.mnemonic == "call" and insn.op_str.startswith("0x"):
                    tgt = int(insn.op_str, 16)
                    tfn = containing(tgt)
                    if tfn:
                        for c in oo_calls:
                            if tfn[0] <= c < tfn[1]:
                                via.append((hex(tgt), hex(c), track_cmd(c)))
        cmds = [(hex(c), track_cmd(c)) for c in oo]
        print(
            f"{sec_name} @{hex(off_to_va(i))} id={nID:#x} handler={hex(pfn)} "
            f"oo={cmds} via={via[:6]}"
        )

# Dump jog-panel dialog around 0x9a7880: list nearby button ids+titles
print("\n=== jog panel neighborhood @0x9a7800 ===")
region = data[0x9A7800:0x9A7C00]
pos = 0
while True:
    j = region.find(b"\xff\xff\x80\x00", pos)
    if j < 0:
        break
    if j >= 4:
        cid = struct.unpack_from("<I", region, j - 4)[0]
        title = region[j + 4 : j + 40]
        try:
            t = title.decode("utf-16le").split("\0")[0]
        except Exception:
            t = "?"
        print(hex(0x9A7800 + j - 4), hex(cid), repr(t))
    pos = j + 1
