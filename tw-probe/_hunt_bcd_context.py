"""Disassemble handlers that issue OnlineOperate 0x0B/0x0C/0x0D."""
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


e_lfanew = u32(0x3C)
opt = e_lfanew + 24
num_sections = u16(e_lfanew + 6)
opt_size = u16(e_lfanew + 20)
image_base = u64(opt + 24)
sections = []
sec_off = e_lfanew + 24 + opt_size
for i in range(num_sections):
    o = sec_off + i * 40
    name = bytes(data[o : o + 8]).rstrip(b"\0").decode()
    vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
    sections.append((name, va, vsize, rawptr, rawsize))


def rva_to_off(rva: int) -> int | None:
    for _n, va, vsize, rawptr, rawsize in sections:
        if va <= rva < va + max(vsize, rawsize):
            return rawptr + (rva - va)
    return None


def va_to_off(va: int) -> int:
    return rva_to_off(va - image_base)  # type: ignore


def parse_pdata():
    pdata = [s for s in sections if s[0] == ".pdata"][0]
    _, _va, _vsize, rawptr, rawsize = pdata
    funcs = []
    for o in range(rawptr, rawptr + rawsize, 12):
        begin, end, _u = struct.unpack_from("<III", data, o)
        if begin == 0 and end == 0:
            break
        funcs.append((image_base + begin, image_base + end))
    return funcs


funcs = parse_pdata()


def containing(va: int):
    for a, b in funcs:
        if a <= va < b:
            return a, b
    return None


# IAT names for SendData
import_rva = u32(opt + 120)
ioff = rva_to_off(import_rva)
iat_names = {}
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
                iat_names[image_base + iat + i * 8] = name
            i += 1
    ioff += 20

md = Cs(CS_ARCH_X86, CS_MODE_64)


def disasm_fn(fn_va: int, label: str):
    fn = containing(fn_va)
    assert fn
    a, b = fn
    print(f"\n======== {label} fn {hex(a)}-{hex(b)} size={b-a:#x} ========")
    off = va_to_off(a)
    blob = bytes(data[off : off + (b - a)])
    for insn in md.disasm(blob, a):
        annot = ""
        if insn.mnemonic == "call" and insn.bytes[:2] == b"\xff\x15":
            disp = struct.unpack_from("<i", insn.bytes, 2)[0]
            iat = insn.address + insn.size + disp
            annot = f"  ; {iat_names.get(iat, hex(iat))}"
        elif insn.mnemonic == "call" and insn.op_str.startswith("0x"):
            annot = "  ; local"
        # highlight cmd loads
        if insn.mnemonic in ("mov", "lea") and "edx" in insn.op_str:
            if any(x in insn.op_str for x in ("0xb", "0xc", "0xd", "+ 0xb", "+ 0xc", "+ 0xd", "0x0b", "0x0c", "0x0d")):
                annot += "  ** CMD **"
        # compare immediates that look like message/control IDs
        if insn.mnemonic in ("cmp", "sub") and "0x" in insn.op_str:
            annot += ""
        line = f"{insn.address:#x}: {insn.mnemonic:8} {insn.op_str}{annot}"
        # print selective: calls, branches, edx loads, cmp eax
        if (
            insn.mnemonic.startswith("j")
            or insn.mnemonic in ("call", "ret", "cmp", "test")
            or (insn.mnemonic in ("mov", "lea") and ("edx" in insn.op_str or "ecx" in insn.op_str[:3]))
            or "**" in annot
            or annot.startswith("  ; TZ")
            or annot.startswith("  ; local")
        ):
            print(line)


# Primary sites
for site, lab in [
    (0x1401367E6, "handler_A_0bcd"),
    (0x14027EB17, "handler_B_0bcd"),
    (0x140134EF2, "handler_C_0d"),
    (0x14011DE19, "handler_cmd3"),
]:
    disasm_fn(site, lab)

# Disasm helper 0x140195e70 (flag check before 0xb vs 0xc)
fn = containing(0x140195E70)
print(f"\n======== flag helper {hex(fn[0]) if fn else '?'} ========")
if fn:
    a, b = fn
    # only first 0x120 bytes
    off = va_to_off(a)
    for insn in md.disasm(bytes(data[off : off + min(0x150, b - a)]), a):
        print(f"{insn.address:#x}: {insn.mnemonic:8} {insn.op_str}")

# Absolute VA loads of origin string 0x140a64a60
origin_va = 0x140A64A60
print("\n======== absolute refs to 回原点 ========")
# search for 48 B8 imm64 or mov reg, imm32 of low part - PE uses RIP lea mostly
# Also search for the RVA 0xa64a60 as imm32
rva = origin_va - image_base
pat = struct.pack("<I", rva)
# and full VA
pat64 = struct.pack("<Q", origin_va)
text = [s for s in sections if s[0] == ".text"][0]
_, va0, _vs, rawptr, rawsize = text
count = 0
for i in range(rawsize - 8):
    if data[rawptr + i : rawptr + i + 8] == pat64:
        print("imm64 at", hex(image_base + va0 + i))
        count += 1
    elif data[rawptr + i : rawptr + i + 4] == pat:
        # filter false positives
        va = image_base + va0 + i
        print("imm32 rva at", hex(va))
        count += 1
        if count > 40:
            break
print("hits", count)

# Search all string VAs as imm64 in .text for pause/stop/continue/origin/reset
needles = {
    "pause0": 0x140A5CA00,
    "cont0": 0x140A5CA06,
    "stop0": 0x140A5CA54,
    "origin": 0x140A64A60,
    "reset": 0x140A5CDBC,
    "frame0": 0x140A5C9D8,
    "pause_cont_block": 0x140A6C0C0,
}
print("\n======== imm64 string refs ========")
for lab, sva in needles.items():
    p = struct.pack("<Q", sva)
    hits = []
    for i in range(rawsize - 8):
        if data[rawptr + i : rawptr + i + 8] == p:
            hits.append(image_base + va0 + i)
    print(lab, [hex(h) for h in hits[:10]], "n=", len(hits))
