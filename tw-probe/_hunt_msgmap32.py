"""Parse AFX_MSGMAP_ENTRY (32-byte UINT fields) for job/home controls."""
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

# Known dialog IDs
labels = {
    0x404: "start",
    0x406: "stop",
    0x407: "pause",
    0x408: "frame",
    0x409: "id_409",
    0x4AB: "reset",
    0x4EA: "laser_out",
    0x469: "blow",
    0x433: "start2",
    0x435: "pause2",
    0x582: "start3",
    0x584: "pause3",
    0x585: "stop3",
}


def parse_map(start_va: int, max_entries: int = 80):
    off = va_to_off(start_va)
    entries = []
    for i in range(max_entries):
        o = off + i * 32
        nMessage, nCode, nID, nLastID = struct.unpack_from("<IIII", data, o)
        nSig = struct.unpack_from("<Q", data, o + 16)[0]
        pfn = struct.unpack_from("<Q", data, o + 24)[0]
        if nMessage == 0 and nCode == 0 and nID == 0 and pfn == 0:
            break
        entries.append(
            {
                "va": off_to_va(o),
                "nMessage": nMessage,
                "nCode": nCode,
                "nID": nID,
                "nLastID": nLastID,
                "nSig": nSig,
                "pfn": pfn,
            }
        )
    return entries


# Walk backward from known stop entry to map start (find first non-0x111 or align)
stop_entry = 0x1405D2DD0  # WM_COMMAND for 0x406
# Find map base: scan back while looking like entries
base = stop_entry
while True:
    prev = base - 32
    try:
        off = va_to_off(prev)
    except Exception:
        break
    nMessage = struct.unpack_from("<I", data, off)[0]
    pfn = struct.unpack_from("<Q", data, off + 24)[0]
    if nMessage not in (0x111, 0x4E, 0x201, 0x202, 0x200, 0x20A, 0) and not (
        0x140001000 <= pfn <= 0x140600000
    ):
        # might still be valid other messages
        if nMessage > 0x400 or nMessage == 0:
            break
    if nMessage == 0 and pfn == 0:
        base = prev + 32
        break
    base = prev
    if stop_entry - base > 0x2000:
        break

print(f"map base guess {hex(base)}")
entries = parse_map(base, 120)
print(f"parsed {len(entries)} entries")

interesting = []
for e in entries:
    lab = labels.get(e["nID"], "")
    if e["nMessage"] == 0x111 and (lab or e["nID"] in range(0x400, 0x500) or e["nID"] in range(0x580, 0x5C0)):
        interesting.append(e)
        print(
            f"  WM_COMMAND id={e['nID']:#x}({lab or '?'}) code={e['nCode']:#x} "
            f"sig={e['nSig']:#x} handler={hex(e['pfn'])}"
        )

# For each interesting handler, find OnlineOperate cmds
print("\n=== handlers → OnlineOperate ===")
text = next(s for s in sections if s[0] == ".text")
_n, va, _vs, rp, rs = text
oo_calls = []
for i in range(rs - 6):
    if data[rp + i] == 0xFF and data[rp + i + 1] == 0x15:
        disp = struct.unpack_from("<i", data, rp + i + 2)[0]
        instr = ib + va + i
        if instr + 6 + disp == oo_iat:
            oo_calls.append(instr)


def oo_in_fn(pfn: int):
    fn = containing(pfn)
    if not fn:
        return []
    return [c for c in oo_calls if fn[0] <= c < fn[1]]


def track_cmd(call_va: int):
    start = call_va - 0x30
    off = va_to_off(start)
    edx = None
    for insn in md.disasm(bytes(data[off : off + 0x30]), start):
        if insn.address >= call_va:
            break
        if insn.mnemonic == "mov" and insn.op_str.startswith("edx, 0x"):
            edx = int(insn.op_str.split(",")[1].strip(), 16)
        elif insn.mnemonic == "lea" and "edx" in insn.op_str and "+" in insn.op_str:
            try:
                imm = insn.op_str.split("+", 1)[1].split("]")[0].strip()
                edx = int(imm, 16) if imm.startswith("0x") else int(imm)
            except Exception:
                pass
    return edx


seen_pfn = set()
for e in interesting:
    if e["pfn"] in seen_pfn:
        continue
    seen_pfn.add(e["pfn"])
    lab = labels.get(e["nID"], hex(e["nID"]))
    oo = oo_in_fn(e["pfn"])
    cmds = [(hex(c), track_cmd(c)) for c in oo]
    # also check direct callees one level
    fn = containing(e["pfn"])
    callees = []
    if fn:
        off = va_to_off(fn[0])
        for insn in md.disasm(bytes(data[off : off + min(fn[1] - fn[0], 0x400)]), fn[0]):
            if insn.mnemonic == "call" and insn.op_str.startswith("0x"):
                tgt = int(insn.op_str, 16)
                for c in oo_in_fn(tgt):
                    callees.append((hex(tgt), hex(c), track_cmd(c)))
    print(f"{lab} handler {hex(e['pfn'])}: oo_direct={cmds} oo_via_call={callees[:8]}")

# Parse the 0x74e5xx table (RVA32 pairs for 2e family)
print("\n=== table at 0x14074e5d8 (D1 71-74 family) ===")
targets_rva = {
    0x110D2B: "2e",
    0x110DCB: "2f",
    0x110E6B: "30",
    0x110F0B: "31",
    0x110FAB: "3b",
    0x11104B: "3c",
    0x11122F: "32",
    0x1112DF: "3d",
}
off = va_to_off(0x14074E5D0)
for i in range(0, 0x150, 4):
    val = struct.unpack_from("<I", data, off + i)[0]
    va_i = off_to_va(off + i)
    note = ""
    if val in targets_rva:
        note = f" -> {targets_rva[val]}"
    elif 0x1000 <= val <= 0x500000:
        note = " rva?"
    if note or (i % 16 == 0):
        print(hex(va_i), hex(val), note)
