"""Find xrefs (imm64 / relative) to the 0x2E-0x31 helper entry points; map D1 71-74 family."""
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


def off_to_va(off: int) -> int:
    for _n, va, vs, rp, rs in sections:
        if rp <= off < rp + rs:
            return ib + va + (off - rp)
    raise ValueError(off)


def va_to_off(va: int) -> int:
    return rva_to_off(va - ib)  # type: ignore


targets = {
    0x140110D2B: "cmd2e_D1_71",
    0x140110DCB: "cmd2f_D1_72",
    0x140110E6B: "cmd30_D1_73",
    0x140110F0B: "cmd31_D1_74",
    0x140110FAB: "cmd3b",
    0x14011104B: "cmd3c",
    0x14011122F: "cmd32_D1_75",
    0x1401112DF: "cmd3d_D1_78",
    0x140134D90: "cmd0d_stop",
}

print("=== imm64 pointer refs ===")
for tva, lab in targets.items():
    pat = struct.pack("<Q", tva)
    hits = []
    start = 0
    while True:
        i = data.find(pat, start)
        if i < 0:
            break
        try:
            hits.append(hex(off_to_va(i)))
        except ValueError:
            hits.append(f"off:{hex(i)}")
        start = i + 1
        if len(hits) >= 15:
            break
    print(f"{lab} {hex(tva)}: {hits}")

# Also search for relative call FF 15 won't work; look for lea rax, [rip+disp] to these
print("\n=== lea/rip absolute loads in .text ===")
text = next(s for s in sections if s[0] == ".text")
_n, va, _vs, rp, rs = text
want = set(targets)
for i in range(rs - 7):
    # REX.W lea r64, [rip+disp32] = 48 8D 05/0D/15/1D/...
    if data[rp + i] == 0x48 and data[rp + i + 1] == 0x8D and (data[rp + i + 2] & 0xC7) == 0x05:
        disp = struct.unpack_from("<i", data, rp + i + 3)[0]
        instr = ib + va + i
        tgt = instr + 7 + disp
        if tgt in want:
            print(hex(instr), "->", hex(tgt), targets[tgt])

# Read D1 builders for 0x3b/0x3c from SendData decompile if present
# Grep case in 2770 already - read ac* for 3b

# Search dialog for axis-control related Chinese near 复位 button
print("\n=== dialog items near 复位 / axis labels ===")
for text_s in ["X+", "X-", "Y+", "Y-", "Z+", "复位", "定位", "出光", "吹气", "开激光", "关激光"]:
    enc = text_s.encode("utf-16le")
    i = data.find(enc)
    if i < 0:
        print(text_s, "missing")
        continue
    prev = data[i - 12 : i]
    cid = None
    if prev[8:10] == b"\xff\xff":
        cid = struct.unpack_from("<I", prev, 4)[0]
    print(text_s, hex(i), "id?", hex(cid) if cid else prev.hex())

# List all SendData zero-arg D1* builders from decompiled-ntfs filenames we care about
decomp = Path(r"E:\autolaser\rea-work\tl410-protocol\decompiled-ntfs")
print("\n=== D1 builders (short) ===")
if not decomp.is_dir():
    print("skip: vendor decompile not published (decompiled-ntfs/ scrubbed)")
else:
    for p in sorted(decomp.glob("0x18000a*.c")):
        t = p.read_text(errors="ignore")
        if "*param_1 = 0x" in t and "0xd1" in t.lower():
            # extract assignment lines
            for line in t.splitlines():
                if "param_1" in line and ("0x" in line or "d1" in line.lower()):
                    if "=" in line and "param_1[" not in line or "param_1 =" in line or "*param_1" in line:
                        if any(x in line for x in ("0x", "d1", "D1")):
                            print(p.name, line.strip())
