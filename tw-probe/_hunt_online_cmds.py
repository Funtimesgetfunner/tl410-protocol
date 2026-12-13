"""Map AutoLaser TZ_OnlineOperate call sites to cmd immediates via Capstone."""
from __future__ import annotations

import struct
from collections import defaultdict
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


e_lfanew = u32(0x3C)
opt = e_lfanew + 24
num_sections = u16(e_lfanew + 6)
opt_size = u16(e_lfanew + 20)
image_base = u64(opt + 24)
sections: list[tuple[str, int, int, int, int]] = []
sec_off = e_lfanew + 24 + opt_size
for i in range(num_sections):
    o = sec_off + i * 40
    name = bytes(data[o : o + 8]).rstrip(b"\0").decode()
    vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
    sections.append((name, va, vsize, rawptr, rawsize))


def rva_to_off(rva: int) -> int | None:
    for _name, va, vsize, rawptr, rawsize in sections:
        if va <= rva < va + max(vsize, rawsize):
            return rawptr + (rva - va)
    return None


def va_to_off(va: int) -> int:
    off = rva_to_off(va - image_base)
    if off is None:
        raise ValueError(hex(va))
    return off


import_rva = u32(opt + 120)
ioff = rva_to_off(import_rva)
assert ioff is not None
target = None
while True:
    ilt, _td, _fwd, name_rva, iat = struct.unpack_from("<IIIII", data, ioff)
    if ilt == 0 and name_rva == 0:
        break
    dll = bytes(data[rva_to_off(name_rva) :]).split(b"\0", 1)[0].decode(errors="ignore")
    if "SendData" in dll:
        i = 0
        while True:
            entry = u64(rva_to_off(ilt) + i * 8)
            if entry == 0:
                break
            if not (entry & (1 << 63)):
                hoff = rva_to_off(entry & 0x7FFFFFFF)
                name = bytes(data[hoff + 2 :]).split(b"\0", 1)[0].decode(errors="ignore")
                if name == "TZ_OnlineOperate":
                    target = image_base + iat + i * 8
            i += 1
    ioff += 20

print("IAT", hex(target))
text = [s for s in sections if s[0] == ".text"][0]
va0, _vsize, rawptr, rawsize = text[1], text[2], text[3], text[4]
calls: list[int] = []
for i in range(rawsize - 6):
    if data[rawptr + i] == 0xFF and data[rawptr + i + 1] == 0x15:
        disp = struct.unpack_from("<i", data, rawptr + i + 2)[0]
        instr_va = image_base + va0 + i
        if instr_va + 6 + disp == target:
            calls.append(instr_va)
print("calls", len(calls))

md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True


def track_edx(call_va: int, lookback: int = 0xC0):
    start = call_va - lookback
    off = va_to_off(start)
    blob = bytes(data[off : off + lookback])
    edx = None
    edx_src = None
    regs: dict[str, int] = {}
    for insn in md.disasm(blob, start):
        if insn.address >= call_va:
            break
        op = insn.op_str
        mnem = insn.mnemonic
        if mnem == "mov" and op.startswith("edx,"):
            src = op.split(",", 1)[1].strip()
            if src.startswith("0x"):
                edx = int(src, 16)
                edx_src = f"{mnem} {op} @ {hex(insn.address)}"
                regs["edx"] = edx
            elif src.isdigit():
                edx = int(src)
                edx_src = f"{mnem} {op} @ {hex(insn.address)}"
                regs["edx"] = edx
            elif src in regs:
                edx = regs[src]
                edx_src = f"mov edx,{src}(={edx}) @ {hex(insn.address)}"
                regs["edx"] = edx
            else:
                edx = None
                edx_src = f"lost {mnem} {op} @ {hex(insn.address)}"
                regs.pop("edx", None)
        elif mnem in ("xor", "sub") and op.replace(" ", "") == "edx,edx":
            edx = 0
            edx_src = f"{mnem} {op} @ {hex(insn.address)}"
            regs["edx"] = 0
        elif mnem == "lea" and op.startswith("edx,"):
            edx = None
            edx_src = f"lost {mnem} {op}"
            regs.pop("edx", None)
        if mnem == "mov" and "," in op:
            dst, src = [x.strip() for x in op.split(",", 1)]
            if dst in ("eax", "ecx", "r8d", "r9d", "edx", "r10d", "r11d", "esi", "edi"):
                if src.startswith("0x"):
                    try:
                        regs[dst] = int(src, 16)
                    except ValueError:
                        pass
                elif src.isdigit():
                    regs[dst] = int(src)
                elif src in regs:
                    regs[dst] = regs[src]
        if mnem in ("xor", "sub"):
            compact = op.replace(" ", "")
            for r in ("eax,eax", "ecx,ecx", "r8d,r8d", "r9d,r9d", "esi,esi", "edi,edi"):
                if compact == r:
                    regs[r.split(",")[0]] = 0
    return edx, edx_src, regs


cmd_map: dict[int, list[tuple[int, str]]] = defaultdict(list)
unknown = []
for c in calls:
    edx, src, regs = track_edx(c)
    if edx is not None and edx < 0x200:
        cmd_map[edx].append((c, src or "?"))
    else:
        unknown.append((c, src, regs.get("edx")))

print("Resolved cmds:")
for k in sorted(cmd_map):
    print(f"  cmd {k:#x} ({k}): {len(cmd_map[k])} sites")
print("unknown", len(unknown))

for k in sorted(cmd_map):
    if k <= 0x15 or k in (0x21, 0x24, 0x2D, 0x32, 0x3D, 0x45, 0x46, 0x48, 0x4C):
        print(f"\n=== cmd {k:#x} ===")
        for c, src in cmd_map[k][:12]:
            print(hex(c), src)

print("\n--- window around cmd 0xb ---")
for c, src in cmd_map.get(0xB, []):
    start = c - 0x80
    off = va_to_off(start)
    for insn in md.disasm(bytes(data[off : off + 0xC0]), start):
        mark = "<<" if insn.address == c else "  "
        print(f"{mark}{insn.address:#x}: {insn.mnemonic} {insn.op_str}")

# Also dump cmd 0,1,2,3,0xc,0xd windows briefly
for want in (0, 1, 2, 3, 0xC, 0xD, 0x48):
    sites = cmd_map.get(want, [])
    if not sites:
        continue
    print(f"\n--- first site cmd {want:#x} ---")
    c = sites[0][0]
    start = c - 0x40
    off = va_to_off(start)
    for insn in md.disasm(bytes(data[off : off + 0x70]), start):
        mark = "<<" if insn.address == c else "  "
        print(f"{mark}{insn.address:#x}: {insn.mnemonic} {insn.op_str}")
