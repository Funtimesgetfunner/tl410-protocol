"""Deeper OnlineOperate cmd recovery + string proximity + wrapper hunt."""
from __future__ import annotations

import struct
from collections import defaultdict
from pathlib import Path

from capstone import CS_ARCH_X86, CS_MODE_64, Cs, CS_OP_IMM, CS_OP_REG, CS_OP_MEM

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


def off_to_va(off: int) -> int:
    for _name, va, vsize, rawptr, rawsize in sections:
        if rawptr <= off < rawptr + rawsize:
            return image_base + va + (off - rawptr)
    raise ValueError(off)


import_rva = u32(opt + 120)
ioff = rva_to_off(import_rva)
assert ioff is not None
target = None
iat_names: dict[int, str] = {}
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
                va = image_base + iat + i * 8
                iat_names[va] = name
                if name == "TZ_OnlineOperate":
                    target = va
            i += 1
    ioff += 20

text = [s for s in sections if s[0] == ".text"][0]
va0, _vsize, rawptr, rawsize = text[1], text[2], text[3], text[4]
calls: list[int] = []
for i in range(rawsize - 6):
    if data[rawptr + i] == 0xFF and data[rawptr + i + 1] == 0x15:
        disp = struct.unpack_from("<i", data, rawptr + i + 2)[0]
        instr_va = image_base + va0 + i
        if instr_va + 6 + disp == target:
            calls.append(instr_va)

md = Cs(CS_ARCH_X86, CS_MODE_64)
md.detail = True

# Find function starts via preceding INT3/CC or previous RET padding - crude: scan back for CC CC or 90 90 after ret
# Better: use pdata RUNTIME_FUNCTION


def parse_pdata():
    pdata = [s for s in sections if s[0] == ".pdata"][0]
    _, va, vsize, rawptr, rawsize = pdata
    funcs = []
    for o in range(rawptr, rawptr + rawsize, 12):
        begin, end, unwind = struct.unpack_from("<III", data, o)
        if begin == 0 and end == 0:
            break
        funcs.append((image_base + begin, image_base + end))
    return funcs


funcs = parse_pdata()


def containing(va: int):
    lo, hi = 0, len(funcs) - 1
    # linear since may not be sorted perfectly - binary search
    for a, b in funcs:
        if a <= va < b:
            return a, b
    return None


# Capstone symbolic tracking with stack slots
REG = {
    "rax": "rax",
    "eax": "rax",
    "rcx": "rcx",
    "ecx": "rcx",
    "rdx": "rdx",
    "edx": "rdx",
    "r8": "r8",
    "r8d": "r8",
    "r9": "r9",
    "r9d": "r9",
    "rsi": "rsi",
    "esi": "rsi",
    "rdi": "rdi",
    "edi": "rdi",
    "rbx": "rbx",
    "ebx": "rbx",
    "r10": "r10",
    "r10d": "r10",
    "r11": "r11",
    "r11d": "r11",
    "r12": "r12",
    "r12d": "r12",
    "r13": "r13",
    "r13d": "r13",
    "r14": "r14",
    "r14d": "r14",
    "r15": "r15",
    "r15d": "r15",
}


def track(call_va: int, lookback: int = 0x200):
    start = max(call_va - lookback, containing(call_va)[0] if containing(call_va) else call_va - lookback)
    off = va_to_off(start)
    blob = bytes(data[off : off + (call_va - start)])
    regs: dict[str, int | None] = {}
    stack: dict[int, int] = {}
    edx_hist = []

    def set_reg(name: str, val: int | None):
        canon = REG.get(name, name)
        regs[canon] = val

    def get_reg(name: str):
        return regs.get(REG.get(name, name))

    for insn in md.disasm(blob, start):
        mnem = insn.mnemonic
        ops = insn.operands
        if mnem == "mov":
            if len(ops) == 2:
                dst, src = ops
                if dst.type == CS_OP_REG and src.type == CS_OP_IMM:
                    set_reg(insn.reg_name(dst.reg), src.imm & 0xFFFFFFFF)
                elif dst.type == CS_OP_REG and src.type == CS_OP_REG:
                    set_reg(insn.reg_name(dst.reg), get_reg(insn.reg_name(src.reg)))
                elif dst.type == CS_OP_REG and src.type == CS_OP_MEM:
                    # [rsp+disp]
                    if src.mem.base != 0 and insn.reg_name(src.mem.base) in ("rsp", "rbp"):
                        slot = src.mem.disp
                        set_reg(insn.reg_name(dst.reg), stack.get(slot))
                    else:
                        set_reg(insn.reg_name(dst.reg), None)
                elif dst.type == CS_OP_MEM and src.type == CS_OP_IMM:
                    if dst.mem.base != 0 and insn.reg_name(dst.mem.base) in ("rsp", "rbp"):
                        stack[dst.mem.disp] = src.imm & 0xFFFFFFFF
                elif dst.type == CS_OP_MEM and src.type == CS_OP_REG:
                    if dst.mem.base != 0 and insn.reg_name(dst.mem.base) in ("rsp", "rbp"):
                        v = get_reg(insn.reg_name(src.reg))
                        if v is not None:
                            stack[dst.mem.disp] = v
        elif mnem in ("xor", "sub") and len(ops) == 2 and ops[0].type == CS_OP_REG and ops[1].type == CS_OP_REG:
            if ops[0].reg == ops[1].reg:
                set_reg(insn.reg_name(ops[0].reg), 0)
        elif mnem == "lea" and len(ops) == 2 and ops[0].type == CS_OP_REG and ops[1].type == CS_OP_MEM:
            mem = ops[1].mem
            base_v = get_reg(insn.reg_name(mem.base)) if mem.base else 0
            if base_v is not None:
                set_reg(insn.reg_name(ops[0].reg), (base_v + mem.disp) & 0xFFFFFFFF)
            else:
                set_reg(insn.reg_name(ops[0].reg), None)
        elif mnem == "add" and len(ops) == 2 and ops[0].type == CS_OP_REG and ops[1].type == CS_OP_IMM:
            v = get_reg(insn.reg_name(ops[0].reg))
            if v is not None:
                set_reg(insn.reg_name(ops[0].reg), (v + ops[1].imm) & 0xFFFFFFFF)
        edx = get_reg("edx")
        if edx is not None:
            edx_hist.append((insn.address, edx))
    return get_reg("edx"), edx_hist[-3:] if edx_hist else []


cmd_map: dict[int, list[int]] = defaultdict(list)
unknown = []
for c in calls:
    edx, hist = track(c)
    if edx is not None and 0 <= edx < 0x100:
        cmd_map[edx].append(c)
    else:
        unknown.append(c)

print("Resolved:")
for k in sorted(cmd_map):
    print(f"  {k:#04x}: {len(cmd_map[k])}  e.g. {[hex(x) for x in cmd_map[k][:3]]}")
print("unknown", len(unknown))

# Focus: function containing 0xb/0xc pair
site = 0x1401367E6
fn = containing(site)
print("\nfn containing 0xb:", None if not fn else (hex(fn[0]), hex(fn[1]), f"size={fn[1]-fn[0]:#x}"))

# Disassemble whole function looking for OnlineOperate + lea edx patterns
if fn:
    a, b = fn
    off = va_to_off(a)
    blob = bytes(data[off : off + (b - a)])
    print("\nOnlineOperate / interesting edx in this fn:")
    for insn in md.disasm(blob, a):
        is_call = insn.mnemonic == "call" and insn.op_str.startswith("qword ptr [rip")
        tgt_name = None
        if is_call:
            # compute rip target
            # insn bytes FF 15 disp32
            if insn.bytes[0] == 0xFF and insn.bytes[1] == 0x15:
                disp = struct.unpack_from("<i", insn.bytes, 2)[0]
                iat = insn.address + insn.size + disp
                tgt_name = iat_names.get(iat)
        if tgt_name == "TZ_OnlineOperate" or (
            insn.mnemonic in ("mov", "lea") and "edx" in insn.op_str and any(
                x in insn.op_str for x in ("0xb", "0xc", "0xd", "0x1", "0x2", "0x3", "0x48", "+ 0xb", "+ 0xc", "+ 0xd")
            )
        ):
            print(f"  {insn.address:#x}: {insn.mnemonic} {insn.op_str}  {tgt_name or ''}")

# Find LEA edx, [reg+0xb/0xc/0xd] or mov edx, 0xb/c/d anywhere in .text near OnlineOperate
print("\nAll lea/mov edx with 0xb/0xc/0xd near OnlineOperate (±0x30):")
for c in calls:
    start = c - 0x30
    off = va_to_off(start)
    for insn in md.disasm(bytes(data[off : off + 0x30]), start):
        if insn.address >= c:
            break
        if insn.mnemonic in ("mov", "lea") and insn.op_str.startswith("edx"):
            if any(s in insn.op_str for s in ("0xb", "0xc", "0xd", "11", "12", "13")):
                print(hex(c), "<-", f"{insn.address:#x}: {insn.mnemonic} {insn.op_str}")

# Proximity of Chinese UI string file offsets to code? strings are in .rdata/.rsrc
# Find rip-relative LEA that load those string VAs, then find OnlineOperate in same function

needles = {
    "pause": "暂停".encode("utf-16le"),
    "continue": "继续".encode("utf-16le"),
    "stop": "停止".encode("utf-16le"),
    "origin": "回原点".encode("utf-16le"),
    "reset": "复位".encode("utf-16le"),
    "frame": "走边框".encode("utf-16le"),
}
str_vas = {}
for label, enc in needles.items():
    idxs = []
    start = 0
    while True:
        i = data.find(enc, start)
        if i < 0:
            break
        try:
            idxs.append(off_to_va(i))
        except ValueError:
            pass
        start = i + 2
        if len(idxs) >= 8:
            break
    str_vas[label] = idxs
    print(label, [hex(v) for v in idxs])

# Scan .text for lea reg, [rip+disp] targeting these string VAs
print("\nCode refs to UI strings (lea/rip):")
refs: dict[str, list[int]] = defaultdict(list)
want = {v: lab for lab, vas in str_vas.items() for v in vas}
for i in range(rawsize - 7):
    # 48 8D 0D disp32 = lea rcx,[rip+disp] ; also 4C 8D / 8D 0D etc
    b0 = data[rawptr + i]
    # lea r64/r32, [rip+disp] : rex? 8D /r with modrm RIP
    # simpler: any 8D xx disp32 where modrm mod=0 rm=5 (rip) — xx & 0xC7 == 0x05
    if data[rawptr + i] == 0x8D and (data[rawptr + i + 1] & 0xC7) == 0x05:
        disp = struct.unpack_from("<i", data, rawptr + i + 2)[0]
        instr_va = image_base + va0 + i
        tgt = instr_va + 6 + disp
        # account for REX prefix
        # if previous was REX, instr is 7 bytes - adjust
        # check if i>0 and (data[rawptr+i-1] & 0xf0)==0x40:
        pass
    # With optional REX
for i in range(rawsize - 7):
    rex = None
    if (data[rawptr + i] & 0xF0) == 0x40 and data[rawptr + i + 1] == 0x8D and (data[rawptr + i + 2] & 0xC7) == 0x05:
        disp = struct.unpack_from("<i", data, rawptr + i + 3)[0]
        instr_va = image_base + va0 + i
        tgt = instr_va + 7 + disp
        if tgt in want:
            refs[want[tgt]].append(instr_va)
    elif data[rawptr + i] == 0x8D and (data[rawptr + i + 1] & 0xC7) == 0x05:
        disp = struct.unpack_from("<i", data, rawptr + i + 2)[0]
        instr_va = image_base + va0 + i
        tgt = instr_va + 6 + disp
        if tgt in want:
            refs[want[tgt]].append(instr_va)

for lab, vas in refs.items():
    print(lab, len(vas), "refs")
    for v in vas[:10]:
        fn = containing(v)
        print(" ", hex(v), "fn", None if not fn else hex(fn[0]))
        # OnlineOperate calls in same function
        if fn:
            oo = [c for c in calls if fn[0] <= c < fn[1]]
            if oo:
                print("    OnlineOperate in fn:", [hex(x) for x in oo[:8]], f"count={len(oo)}")
                for c in oo[:8]:
                    edx, _ = track(c, lookback=0x100)
                    print("     ", hex(c), "edx=", edx)
