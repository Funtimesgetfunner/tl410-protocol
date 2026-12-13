"""Find dialog control IDs for stop/pause/origin and code refs to those IDs."""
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


def va_to_off(va: int) -> int:
    return rva_to_off(va - ib)  # type: ignore


def off_to_va(off: int) -> int:
    for _n, va, vs, rp, rs in sections:
        if rp <= off < rp + rs:
            return ib + va + (off - rp)
    raise ValueError(off)


# Parse nearby DLGITEMTEMPLATEEX by scanning back from UTF-16 titles
labels = {
    "停止": "stop",
    "暂停": "pause",
    "继续": "continue",
    "回原点": "origin",
    "复位": "reset",
    "走边框": "frame",
    "开始": "start",
}


def try_parse_item(title_off: int):
    # title is WCHAR; class is usually FFFF 80 00 immediately before title for BUTTON
    # id is DWORD before class
    if title_off < 10:
        return None
    if data[title_off - 4 : title_off - 2] == b"\xff\xff":
        # class ordinal at title_off-4
        ctrl_id = u32(title_off - 8)
        style = u32(title_off - 20) if title_off >= 20 else None
        # geometry shorts at title_off-16
        if title_off >= 16:
            x, y, cx, cy = struct.unpack_from("<hhhh", data, title_off - 16)
        else:
            x = y = cx = cy = None
        return {"id": ctrl_id, "style": style, "geom": (x, y, cx, cy)}
    return None


found = []
for text, lab in labels.items():
    enc = text.encode("utf-16le")
    start = 0
    while True:
        i = data.find(enc, start)
        if i < 0:
            break
        info = try_parse_item(i)
        if info and 1 <= info["id"] <= 0xFFFF:
            found.append((lab, text, i, info))
        start = i + 2

# unique by lab+id
seen = set()
print("Dialog items (id plausible):")
for lab, text, off, info in found:
    key = (lab, info["id"])
    if key in seen:
        continue
    seen.add(key)
    print(f"  {lab:8} id={info['id']:#x} ({info['id']}) style={info['style'] and hex(info['style'])} geom={info['geom']} off={hex(off)}")

# Also English
for text in [b"Pause", b"Stop", b"Home", b"Origin", b"Resume", b"Reset", b"Frame"]:
    # utf16
    enc = b"".join(bytes([c, 0]) for c in text)
    idxs = []
    start = 0
    while True:
        i = data.find(enc, start)
        if i < 0:
            break
        info = try_parse_item(i)
        if info and 1 <= info["id"] <= 0xFFFF:
            idxs.append((i, info["id"]))
        start = i + 2
        if len(idxs) > 5:
            break
    if idxs:
        print(text, idxs[:5])

# Search .text for cmp with interesting IDs we found
ids = sorted({info["id"] for _a, _b, _c, info in found if 0x100 <= info["id"] <= 0x2000})
print("candidate ids", [hex(i) for i in ids])

textsec = [s for s in sections if s[0] == ".text"][0]
_n, va, vs, rp, rs = textsec
md = Cs(CS_ARCH_X86, CS_MODE_64)

# Find OnlineOperate IAT
import_rva = u32(opt + 120)
ioff = rva_to_off(import_rva)
oo_iat = None
while True:
    ilt, _td, _fwd, nr, iat_r = struct.unpack_from("<IIIII", data, ioff)
    if ilt == 0 and nr == 0:
        break
    dll = bytes(data[rva_to_off(nr) :]).split(b"\0", 1)[0].decode(errors="ignore")
    if "SendData" in dll:
        i = 0
        while True:
            ent = u64(rva_to_off(ilt) + i * 8)
            if ent == 0:
                break
            if not (ent & (1 << 63)):
                hoff = rva_to_off(ent & 0x7FFFFFFF)
                name = bytes(data[hoff + 2 :]).split(b"\0", 1)[0].decode(errors="ignore")
                if name == "TZ_OnlineOperate":
                    oo_iat = ib + iat_r + i * 8
            i += 1
    ioff += 20

# collect all OnlineOperate call sites
oo_calls = []
for i in range(rs - 6):
    if data[rp + i] == 0xFF and data[rp + i + 1] == 0x15:
        disp = struct.unpack_from("<i", data, rp + i + 2)[0]
        instr = ib + va + i
        if instr + 6 + disp == oo_iat:
            oo_calls.append(instr)

# For each candidate id, find cmp reg, imm32 / cmp reg, imm8 in .text and see if same function has OnlineOperate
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


print("\nControl ID compares near OnlineOperate functions:")
for cid in ids:
    hits = []
    # cmp eax/ecx/edx/r8d/r9d, imm32 = 3d / 81 f9 / etc - scan with capstone per function is slow; byte scan
    # 3D id id id id = cmp eax, imm32
    pat = b"\x3d" + struct.pack("<I", cid)
    start = rp
    end = rp + rs
    while True:
        i = data.find(pat, start, end)
        if i < 0:
            break
        hits.append(ib + va + (i - rp))
        start = i + 1
    # 81 /7 id = cmp r/m32, imm32 with modrm for ecx=0xf9 edx=0xfa etc
    for modrm, regn in [(0xF9, "ecx"), (0xFA, "edx"), (0xF8, "eax"), (0xFB, "ebx"), (0xFF, "edi"), (0xFE, "esi")]:
        pat2 = bytes([0x81, modrm]) + struct.pack("<I", cid)
        start = rp
        while True:
            i = data.find(pat2, start, end)
            if i < 0:
                break
            hits.append(ib + va + (i - rp))
            start = i + 1
    if not hits:
        continue
    print(f"\nid {cid:#x}: {len(hits)} cmp hits")
    for h in hits[:8]:
        fn = containing(h)
        oo = []
        if fn:
            oo = [c for c in oo_calls if fn[0] <= c < fn[1]]
        print(f"  cmp@{hex(h)} fn={hex(fn[0]) if fn else None} oo_in_fn={[hex(x) for x in oo[:6]]} n={len(oo)}")
