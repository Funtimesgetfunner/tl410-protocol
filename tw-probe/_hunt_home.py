"""Hunt home / e-stop: cmd 0x48 sites, Home string, reset handlers, remaining D1."""
from __future__ import annotations

import struct
from collections import defaultdict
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

text = next(s for s in sections if s[0] == ".text")
_n, va, _vs, rp, rs = text
oo_calls = []
for i in range(rs - 6):
    if data[rp + i] == 0xFF and data[rp + i + 1] == 0x15:
        disp = struct.unpack_from("<i", data, rp + i + 2)[0]
        instr = ib + va + i
        if instr + 6 + disp == oo_iat:
            oo_calls.append(instr)

md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True

# --- Home ASCII at 0x716065 ---
print("=== Home string context ===")
hoff = 0x716065
print(repr(data[hoff - 32 : hoff + 64]))
try:
    print("VA", hex(off_to_va(hoff)))
except Exception as ex:
    print("no va", ex)

# Find rip-lea to that string if in rdata
# --- cmd 0x48 sites (D1 06/07) ---
print("\n=== OnlineOperate cmd 0x48 / nearby 0x45-0x50 ===")


def track_edx(call_va: int, lookback: int = 0x100):
    fn = containing(call_va)
    start = call_va - lookback
    if fn:
        start = max(start, fn[0])
    off = va_to_off(start)
    blob = bytes(data[off : off + (call_va - start)])
    regs: dict[str, int | None] = {}
    for insn in md.disasm(blob, start):
        if insn.address >= call_va:
            break
        mnem, op = insn.mnemonic, insn.op_str
        if mnem == "mov" and op.startswith("edx,"):
            src = op.split(",", 1)[1].strip()
            if src.startswith("0x"):
                regs["edx"] = int(src, 16)
            elif src.isdigit():
                regs["edx"] = int(src)
            elif src in ("eax", "ecx", "r8d", "r9d", "esi", "edi", "r9d"):
                regs["edx"] = regs.get(src if src != "r9d" else "r9")
            else:
                # lea-style via mov from reg tracked below
                key = src
                if key in regs:
                    regs["edx"] = regs[key]
                else:
                    regs["edx"] = None
        elif mnem == "lea" and op.startswith("edx,"):
            # lea edx, [r9 + imm]
            if "+" in op:
                try:
                    base = op.split("[", 1)[1].split("+", 1)[0].strip()
                    imm_s = op.split("+", 1)[1].split("]", 1)[0].strip()
                    base_v = regs.get(base.replace("d", "") if False else base, 0)
                    # r9 often 0 after xor
                    if "r9" in op:
                        base_v = regs.get("r9", 0) or 0
                    imm = int(imm_s, 16) if imm_s.startswith("0x") else int(imm_s)
                    regs["edx"] = (base_v + imm) & 0xFFFFFFFF
                except Exception:
                    regs["edx"] = None
        elif mnem in ("xor", "sub") and op.replace(" ", "") == "edx,edx":
            regs["edx"] = 0
        elif mnem in ("xor", "sub") and op.replace(" ", "") == "r9d,r9d":
            regs["r9"] = 0
        elif mnem == "mov" and "," in op:
            dst, src = [x.strip() for x in op.split(",", 1)]
            if dst in ("eax", "ecx", "r8d", "r9d", "r9", "esi", "edi") and (
                src.startswith("0x") or src.isdigit()
            ):
                regs[dst.replace("r9d", "r9")] = (
                    int(src, 16) if src.startswith("0x") else int(src)
                )
    return regs.get("edx")


cmd_map = defaultdict(list)
for c in oo_calls:
    edx = track_edx(c)
    if edx is not None and 0 <= edx < 0x100:
        cmd_map[edx].append(c)

for k in sorted(cmd_map):
    if k in range(0x45, 0x55) or k in (0x10, 0x2D, 0x2E, 0x2F, 0x30, 0x31, 0x48, 0x0E, 0x0F):
        print(f"cmd {k:#x}: {len(cmd_map[k])} {[hex(x) for x in cmd_map[k][:6]]}")

# Disasm all 0x48 sites
print("\n=== cmd 0x48 windows ===")
for c in cmd_map.get(0x48, []):
    fn = containing(c)
    print(f"\nsite {hex(c)} fn {None if not fn else hex(fn[0])}")
    start = c - 0x40
    off = va_to_off(start)
    for insn in md.disasm(bytes(data[off : off + 0x80]), start):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        mark = "<<" if insn.address == c else "  "
        if (
            insn.address == c
            or "OnlineOperate" in annot
            or insn.mnemonic in ("mov", "lea", "test", "cmp", "je", "jne", "xor")
            and insn.address < c
        ):
            print(f"{mark}{insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")

# --- Who calls OnlineOperate with bool arg for 0x48? Check SendData case ---
# Also list cmds that appear ONLY once - possible home
print("\n=== singleton OnlineOperate cmds (possible rare actions) ===")
for k, sites in sorted(cmd_map.items()):
    if len(sites) == 1 and k not in (0x45, 0x46):
        print(f"  {k:#x} @ {hex(sites[0])} fn={hex(containing(sites[0])[0]) if containing(sites[0]) else None}")

# --- Reset 0x4ab: follow SendMessageW targets / callers that might be BN_CLICKED ---
print("\n=== reset id 0x4ab SendMessage / GetDlgItem neighborhood ===")
for site in [0x1400D8B55, 0x14010B9BC, 0x14012ED23, 0x140130774]:
    fn = containing(site)
    if not fn:
        continue
    a, b = fn
    print(f"\nfn {hex(a)} size={b-a:#x} site={hex(site)}")
    off = va_to_off(a)
    size = min(b - a, 0x200)
    for insn in md.disasm(bytes(data[off : off + size]), a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            annot = " ; " + iat.get(insn.address + insn.size + disp, "?")
        if (
            "0x4ab" in insn.op_str
            or "OnlineOperate" in annot
            or (insn.mnemonic == "call" and insn.op_str.startswith("0x"))
            or "GetDlgItem" in annot
            or "SendMessage" in annot
            or "EnableWindow" in annot
        ):
            print(f"  {insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}")
