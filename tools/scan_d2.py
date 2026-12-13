#!/usr/bin/env python3
import re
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
    for name in ("tzproxy-jog.log", "tzproxy-axis.log", "tzproxy.log"):
        path = Path(r"E:\autolaser\rea-work\tl410-protocol\captures") / name
        if not path.exists():
            print("missing", path)
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        print("===", name, "===")
        for m in PAT.finditer(text):
            tick = int(m.group(1))
            direc = m.group(2)
            data = parse_hex(m.group(4))
            if direc.startswith("PC"):
                logical = bytes(x ^ KEY for x in data)
            else:
                logical = data
            if not logical:
                continue
            if logical[0] == 0xD2:
                axis = logical[2] if len(logical) > 2 else None
                val = dec5(logical[3:8]) if len(logical) >= 8 else None
                print(
                    f"[{tick}] {direc[:2]} D2 {logical.hex(' ')} axis={axis} um={val}"
                )
            elif logical[0] == 0xD5 and direc.startswith("PC"):
                print(f"[{tick}] TX D5 len={len(logical)} {logical.hex(' ')}")


if __name__ == "__main__":
    main()
