"""Full disasm of Axis Control jog vs 原点 handlers + 机器原点 + D1 71-74 callers."""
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
md.detail = False

# Contiguous Axis Control BN_CLICKED map around known X+ entry
print("=== Axis Control BN_CLICKED map (0x111) ===")
map_start = va_to_off(0x1405CC8B0)
entries = {}
for i in range(0, 0x300, 32):
    nMessage, nCode, nID, nLast = struct.unpack_from("<IIII", data, map_start + i)
    pfn = struct.unpack_from("<Q", data, map_start + i + 24)[0]
    if nMessage != 0x111:
        continue
    if 0x580 <= nID <= 0x5A0:
        entries[nID] = pfn
        print(f"  id={nID:#x} pfn={pfn:#x}")

labels = {
    0x582: "Y+",
    0x583: "Y-",
    0x584: "Y/plane 原点?",
    0x585: "X-",
    0x586: "X+",
    0x587: "X 原点",
    0x588: "Z+",
    0x589: "Z-",
    0x58A: "Z 原点?",
    0x58B: "机器原点?",
    0x58C: "U+",
    0x58D: "U 原点?",
    0x58E: "U-",
}


def disasm_handler(pfn: int, lab: str, max_bytes: int = 0x200):
    fn = containing(pfn)
    print(f"\n======== {lab} pfn={pfn:#x} fn={None if not fn else hex(fn[0])}..{None if not fn else hex(fn[1])} ========")
    if not fn:
        return
    a, b = fn
    size = min(b - a, max_bytes)
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + size]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        elif insn.mnemonic == "call" and insn.op_str.startswith("0x"):
            annot = " ; local"
        # print all call + arg setup + key immediates
        keep = False
        if insn.mnemonic == "call":
            keep = True
        if insn.mnemonic in ("mov", "lea", "xor", "movzx", "movsxd") and any(
            x in insn.op_str
            for x in (
                "edx",
                "r8",
                "r9",
                "rsp + 0x40",
                "rsp + 0x48",
                "rsp + 0x50",
                "rsp + 0x58",
                "rsp + 0x60",
                "[rsp + 0x40]",
                "[rsp + 0x48]",
                "[rsp + 0x50]",
            )
        ):
            keep = True
        if insn.mnemonic in ("mov", "lea") and (
            "0x2b" in insn.op_str
            or "0x2c" in insn.op_str
            or "0x24" in insn.op_str
            or "0x4d" in insn.op_str
            or "0x2d" in insn.op_str
            or "0x2e" in insn.op_str
            or "0x2f" in insn.op_str
            or "0x30" in insn.op_str
            or "0x31" in insn.op_str
        ):
            keep = True
        if "OnlineOperate" in annot or "GetDlgItem" in annot or "GetWindowText" in insn.op_str:
            keep = True
        if keep:
            print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")


for cid in sorted(entries):
    disasm_handler(entries[cid], labels.get(cid, f"id{cid:#x}"))

# Search UTF-16 for 机器原点 and nearby dialog control IDs
print("\n=== UTF-16 string hits ===")
for s in ["机器原点", "原点", "回原点", "急停", "复位", "回零", "找原点", "归零"]:
    needle = s.encode("utf-16le")
    hits = []
    start = 0
    while True:
        i = data.find(needle, start)
        if i < 0:
            break
        hits.append(i)
        start = i + 2
        if len(hits) >= 8:
            break
    print(f"  {s}: {len(hits)}+ hits offs={[hex(h) for h in hits[:5]]}")


# Resource DLGITEMTEMPLATEEX near 机器原点: look back for control id WORD
def dump_around_utf16(s: str, back: int = 0x40):
    needle = s.encode("utf-16le")
    i = data.find(needle)
    if i < 0:
        print(f"  {s}: missing")
        return
    # walk back looking for plausible control id words near class/title
    chunk = data[max(0, i - back) : i + len(needle) + 8]
    print(f"\n--- context {s} @ {hex(i)} va={hex(off_to_va(i))} ---")
    print("  hex:", chunk.hex())
    # print nearby WORDs
    base = max(0, i - back)
    for o in range(0, len(chunk) - 1, 2):
        w = struct.unpack_from("<H", chunk, o)[0]
        if 0x500 <= w <= 0x700:
            print(f"  word@{hex(base+o)}={w:#x}")


dump_around_utf16("机器原点")
dump_around_utf16("回原点")

# Find ALL msgmap entries for OnlineOperate-using cmds 0x2b/0x2c/0x2d-0x31/0x4d
# by scanning for lea edx, [reg+imm] / mov edx, imm near IAT call
print("\n=== Scan code for OnlineOperate cmd immediates 0x2b-0x32, 0x4d ===")
text = next(s for s in sections if s[0] == ".text")
_, tva, tvs, trp, trs = text
online_iat_vas = [va for va, name in iat.items() if "OnlineOperate" in name]
print("  OnlineOperate IAT slots:", [hex(v) for v in online_iat_vas])

# Find all FF 15 rel32 that resolve to OnlineOperate, then look back 0x40 for edx imm
calls = []
for o in range(trp, trp + trs - 6):
    if data[o] == 0xFF and data[o + 1] == 0x15:
        disp = struct.unpack_from("<i", data, o + 2)[0]
        va = off_to_va(o)
        target = va + 6 + disp
        if target in iat and "OnlineOperate" in iat[target]:
            calls.append(va)

print(f"  OnlineOperate call sites: {len(calls)}")

# For each call, scan previous 0x30 bytes for mov edx, imm8/imm32 or lea edx
cmd_hits: dict[int, list] = {}
for va in calls:
    off = va_to_off(va)
    window = bytes(data[off - 0x40 : off])
    base_va = va - 0x40
    found_cmd = None
    for insn in md.disasm(window, base_va):
        if insn.address >= va:
            break
        if insn.mnemonic in ("mov", "lea") and insn.op_str.startswith("edx"):
            # extract immediate
            if ", 0x" in insn.op_str:
                imm_s = insn.op_str.split(", ")[1]
                try:
                    if imm_s.startswith("0x"):
                        imm = int(imm_s, 16)
                    else:
                        imm = int(imm_s)
                except ValueError:
                    continue
                if imm in (0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x32, 0x4D, 0x24, 0x0B, 0x0C, 0x0D):
                    found_cmd = imm
            elif "+" in insn.op_str and "0x" in insn.op_str:
                # lea edx, [reg + 0x2c]
                part = insn.op_str.split("+")[-1].strip().rstrip("]")
                try:
                    imm = int(part, 16) if part.startswith("0x") else int(part)
                except ValueError:
                    continue
                if imm in (0x2B, 0x2C, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x32, 0x4D, 0x24):
                    found_cmd = imm
    if found_cmd is not None:
        cmd_hits.setdefault(found_cmd, []).append(va)
        fn = containing(va)
        print(f"  cmd={found_cmd:#x} call@{va:#x} fn={None if not fn else hex(fn[0])}")

print("\n=== summary cmd → call count ===")
for c in sorted(cmd_hits):
    print(f"  {c:#x}: {len(cmd_hits[c])} sites")
