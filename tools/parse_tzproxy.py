#!/usr/bin/env python3
"""Parse tzproxy.log PC->LASER / LASER->PC bursts."""
from __future__ import annotations

import re
import sys
from pathlib import Path

KEY = 0x63
PAT = re.compile(
    r"^\[(\d+)\] (PC->LASER|LASER->PC) len=(\d+)\n((?:    [0-9A-F].*\n)+)",
    re.M,
)


def decode5(b: bytes) -> int:
    v = 0
    for x in b:
        v = ((v << 7) | (x & 0x7F)) & 0xFFFFFFFF
    if v & 0x80000000:
        v -= 0x100000000
    return v


def parse_hex_block(block: str) -> bytes:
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


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else "tzproxy.log")
    text = path.read_text(encoding="utf-8", errors="replace")
    rows = []
    for m in PAT.finditer(text):
        tick, direc, length, block = m.groups()
        rows.append((int(tick), direc, int(length), parse_hex_block(block)))

    print(f"file={path} io_records={len(rows)}")
    pos_samples = []
    for tick, direc, length, data in rows:
        if direc == "PC->LASER":
            logical = bytes(x ^ KEY for x in data)
            note = ""
            if logical[:1] == b"\xd1" and len(logical) >= 2:
                note = f"  # D1 {logical[1]:02X}"
            elif logical[:2] == b"\xd4\x00":
                note = "  # D4 read"
            elif logical[:1] == b"\xce":
                note = "  # CE"
            elif logical[:1] in (b"\x80", b"\x81", b"\x82", b"\x83"):
                note = "  # MOVE"
            print(f"[{tick}] TX logical={logical.hex(' ')} wire={data.hex(' ')}{note}")
        else:
            note = ""
            if data[:2] == b"\xd1\x12" and len(data) >= 12:
                x = decode5(data[2:7])
                y = decode5(data[7:12])
                note = f"  # POS x={x} y={y} mm=({x/1000:.3f},{y/1000:.3f})"
                pos_samples.append((tick, x, y))
            elif data[:1] == b"\xce" and len(data) >= 7:
                note = f"  # CE aux={data[1]} val={decode5(data[2:7])}"
            elif data[:2] == b"\xd4\x01":
                note = "  # D4 reply"
            hx = data.hex(" ")
            if len(hx) > 96:
                hx = hx[:96] + "..."
            print(f"[{tick}] RX len={length} {hx}{note}")

    if pos_samples:
        print("\n# position samples (raw units, /1000 => mm)")
        for tick, x, y in pos_samples:
            print(f"  tick={tick} x={x} y={y} mm=({x/1000:.3f},{y/1000:.3f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
