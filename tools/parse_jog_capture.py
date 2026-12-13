#!/usr/bin/env python3
"""Find cmd-7 style jog frames (0x80..0x83) and nearby D1 12 / D4 axis samples."""
from __future__ import annotations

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


def dec2(b: bytes) -> int:
    v = ((b[0] & 0x7F) << 7) | (b[1] & 0x7F)
    if v & 0x2000:
        v -= 0x4000
    return v


def decode_jog(logical: bytes) -> str | None:
    if not logical:
        return None
    op = logical[0]
    if op == 0x82 and len(logical) >= 3:
        return f"X-only 0x82 dx={dec2(logical[1:3])} ({dec2(logical[1:3])/1000:.3f} mm?)"
    if op == 0x83 and len(logical) >= 3:
        return f"Y-only 0x83 dy={dec2(logical[1:3])} ({dec2(logical[1:3])/1000:.3f} mm?)"
    if op == 0x81 and len(logical) >= 5:
        return (
            f"both-short 0x81 dx={dec2(logical[1:3])} dy={dec2(logical[3:5])} "
            f"({dec2(logical[1:3])/1000:.3f},{dec2(logical[3:5])/1000:.3f} mm?)"
        )
    if op == 0x80 and len(logical) >= 11:
        return (
            f"both-wide 0x80 dx={dec5(logical[1:6])} dy={dec5(logical[6:11])} "
            f"({dec5(logical[1:6])/1000:.3f},{dec5(logical[6:11])/1000:.3f} mm?)"
        )
    return None


def main() -> None:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else r"E:\autolaser\rea-work\tl410-protocol\captures\tzproxy-jog.log")
    after = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    text = path.read_text(encoding="utf-8", errors="replace")
    rows = [
        (int(m.group(1)), m.group(2), parse_hex(m.group(4)))
        for m in PAT.finditer(text)
    ]
    print(f"file={path} frames={len(rows)} after_tick={after}")
    jogs = []
    for tick, direc, data in rows:
        if tick < after:
            continue
        if not direc.startswith("PC"):
            continue
        logical = bytes(x ^ KEY for x in data)
        info = decode_jog(logical)
        if info:
            jogs.append((tick, logical, info))
            print(f"[{tick}] JOG TX logical={logical.hex(' ')}  {info}")
        elif logical and logical[0] in (0x80, 0x81, 0x82, 0x83, 0xD3):
            print(f"[{tick}] MOVE-ish TX logical={logical.hex(' ')}")

    # Also show D1 12 and short frames near first jog
    if jogs:
        t0 = jogs[0][0]
        print(f"\n=== context ±3s around first jog tick={t0} ===")
        for tick, direc, data in rows:
            if abs(tick - t0) > 5000:
                continue
            if direc.startswith("PC"):
                logical = bytes(x ^ KEY for x in data)
                print(f"[{tick}] TX {logical.hex(' ')}")
            else:
                if data[:2] == b"\xd1\x12" and len(data) >= 12:
                    print(
                        f"[{tick}] RX pos x={dec5(data[2:7])/1000:.3f} y={dec5(data[7:12])/1000:.3f}"
                    )
                elif len(data) <= 16:
                    print(f"[{tick}] RX {data.hex(' ')}")
    else:
        print("No 0x80..0x83 jog frames found after threshold.")
        print("Recent TX opcodes:")
        for tick, direc, data in rows[-30:]:
            if not direc.startswith("PC"):
                continue
            logical = bytes(x ^ KEY for x in data)
            if not logical:
                continue
            print(f"[{tick}] TX op=0x{logical[0]:02X} len={len(logical)} {logical[:12].hex(' ')}")


if __name__ == "__main__":
    main()
