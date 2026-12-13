#!/usr/bin/env python3
import re
import sys
from pathlib import Path

KEY = 0x63
PAT = re.compile(
    r"^\[(\d+)\] (PC->LASER|LASER->PC) len=(\d+)\n((?:    [0-9A-F].*\n)+)",
    re.M,
)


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


def main() -> None:
    path = Path(sys.argv[1])
    after = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    text = path.read_text(encoding="utf-8", errors="replace")
    rows = [
        (int(m.group(1)), m.group(2), parse_hex(m.group(4)))
        for m in PAT.finditer(text)
    ]
    print(f"file={path} size={path.stat().st_size} frames={len(rows)}")
    print("=== D2 frames after tick threshold ===")
    for tick, direc, data in rows:
        if tick < after:
            continue
        logical = bytes(x ^ KEY for x in data) if direc.startswith("PC") else data
        if not logical or logical[0] != 0xD2:
            continue
        axis = logical[2] if len(logical) > 2 else None
        um = dec5(logical[3:8]) if len(logical) >= 8 else None
        print(
            f"[{tick}] {direc[:2]} {logical.hex(' ')} axis={axis} um={um}"
        )
    print("=== last 20 IO (logical TX / RX) ===")
    for tick, direc, data in rows[-20:]:
        logical = bytes(x ^ KEY for x in data) if direc.startswith("PC") else data
        kind = "TX" if direc.startswith("PC") else "RX"
        print(f"[{tick}] {kind} {logical.hex(' ')}")


if __name__ == "__main__":
    main()
