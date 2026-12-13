#!/usr/bin/env python3
"""Print most recent Axis Control / position samples from tzproxy.log."""
from __future__ import annotations

import re
from pathlib import Path

KEY = 0x63
PATH = Path(r"E:\autolaser\rea-work\tl410-protocol\captures\tzproxy.log")
PAT = re.compile(
    r"^\[(\d+)\] (PC->LASER|LASER->PC) len=(\d+)\n((?:    [0-9A-F].*\n)+)",
    re.M,
)

# Axis Control poll ids (7-bit packed on wire as 04 21 .. 04 61)
AXIS_IDS = (0x221, 0x231, 0x241, 0x251, 0x261)
AXIS_LABEL = {
    0x221: "A/~X",
    0x231: "B/~Y",
    0x241: "C",
    0x251: "D",
    0x261: "E",
}


def parse_hex(block: str) -> bytes:
    out: list[int] = []
    for line in block.strip().splitlines():
        parts = line.strip().split()
        if len(parts) < 2 or not re.match(r"^[0-9A-Fa-f]{6}$", parts[0]):
            continue
        for tok in parts[1:]:
            if re.match(r"^[0-9A-Fa-f]{2}$", tok):
                out.append(int(tok, 16))
            else:
                break
    return bytes(out)


def dec5(b: bytes) -> int:
    v = 0
    for x in b:
        v = ((v << 7) | (x & 0x7F)) & 0xFFFFFFFF
    if v & 0x80000000:
        v -= 0x100000000
    return v


def pack_id(hi: int, lo: int) -> int:
    return ((hi & 0x7F) << 7) | (lo & 0x7F)


def parse_d4_reply(data: bytes) -> dict[int, int]:
    fields: dict[int, int] = {}
    i = 0
    while i + 9 <= len(data) and data[i : i + 2] == b"\xd4\x01":
        pid = pack_id(data[i + 2], data[i + 3])
        fields[pid] = dec5(data[i + 4 : i + 9])
        i += 9
    return fields


def main() -> None:
    text = PATH.read_text(encoding="utf-8", errors="replace")
    print(f"file={PATH} size={PATH.stat().st_size}")
    rows = [
        (int(m.group(1)), m.group(2), int(m.group(3)), parse_hex(m.group(4)))
        for m in PAT.finditer(text)
    ]

    print("=== last 12 IO ===")
    for tick, direc, _length, data in rows[-12:]:
        if direc.startswith("PC"):
            logical = bytes(x ^ KEY for x in data)
            print(f"[{tick}] TX logical={logical.hex(' ')}")
        else:
            print(f"[{tick}] RX {data.hex(' ')}")

    print("=== D1 12 position replies (all) ===")
    for tick, direc, _length, data in rows:
        if direc.startswith("LASER") and data[:2] == b"\xd1\x12" and len(data) >= 12:
            x, y = dec5(data[2:7]), dec5(data[7:12])
            print(f"[{tick}] x={x} ({x/1000:.3f} mm)  y={y} ({y/1000:.3f} mm)")

    polls: list[tuple[int, dict[int, int]]] = []
    for tick, direc, _length, data in rows:
        if not direc.startswith("LASER"):
            continue
        if not (len(data) >= 9 and data[:2] == b"\xd4\x01"):
            continue
        fields = parse_d4_reply(data)
        if 0x221 in fields or 0x231 in fields:
            polls.append((tick, fields))

    print("=== D4 Axis Control polls (0x221..0x261) last 8 ===")
    for tick, fields in polls[-8:]:
        parts = []
        for pid in AXIS_IDS:
            raw = fields.get(pid)
            if raw is None:
                parts.append(f"{AXIS_LABEL[pid]}=?")
            else:
                parts.append(f"{AXIS_LABEL[pid]}={raw/1000:.3f}mm")
        print(f"[{tick}]  " + "  ".join(parts))

    if polls:
        tick, fields = polls[-1]
        print(f"\nLATEST measurement  tick={tick}")
        for pid in AXIS_IDS:
            raw = fields.get(pid)
            if raw is None:
                print(f"  id 0x{pid:03X} ({AXIS_LABEL[pid]})  MISSING")
            else:
                print(f"  id 0x{pid:03X} ({AXIS_LABEL[pid]})  raw={raw:8d}  {raw/1000:10.3f} mm")


if __name__ == "__main__":
    main()
