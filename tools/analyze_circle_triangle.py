#!/usr/bin/env python3
"""Compare AutoLaser circle+triangle .out vs rect/square scaffold."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode, xor_buf
from walk_scaffold import walk, E0_LEN


def d5(b: bytes) -> int:
    v = 0
    for x in b[:5]:
        v = (v << 7) | (x & 0x7F)
    if v & (1 << 34):
        v -= 1 << 35
    return v


def d2(b: bytes) -> int:
    v = ((b[0] & 0x7F) << 7) | (b[1] & 0x7F)
    if v & 0x2000:
        v -= 0x4000
    return v


def scan_c0_c5(body: bytes, label: str) -> None:
    print(f"--- {label} c5 / c0 ---")
    i = 0
    while i + 2 < len(body):
        if body[i] == 0xC5 and i + 7 <= len(body):
            sub = body[i + 1]
            v = d5(body[i + 2 : i + 7])
            print(f"  {i:04x}  c5 sub={sub:02x}  val={v}  ({v/1000:.3f} mm-scale?)")
            i += 7
            continue
        if body[i] == 0xC0 and i + 4 <= len(body):
            pid = body[i + 1]
            val = d2(body[i + 2 : i + 4])
            pct = val * 100.0 / 0x3FFF if val else 0
            print(f"  {i:04x}  c0 id={pid:02x}  val={val}  (~{pct:.1f}% of 0x3FFF)")
            i += 4
            continue
        i += 1


def find_e3_01(body: bytes) -> None:
    print("--- e3 01 extents ---")
    i = 0
    n = 0
    while i + 9 <= len(body):
        if body[i] == 0xE3 and body[i + 1] == 0x01:
            axis, id2 = body[i + 2], body[i + 3]
            v = d5(body[i + 4 : i + 9])
            print(f"  {i:04x}  axis={axis} id2={id2:02x}  {v} u  {v/1000:.3f} mm")
            n += 1
            i += 9
            continue
        i += 1
    print(f"  count={n}")


def scan_moves(body: bytes) -> None:
    print("--- sequential-ish 0x80-83 (not inside known c0) ---")
    # After walking as much scaffold as possible, dump remaining and count opcodes
    counts = {0x80: 0, 0x81: 0, 0x82: 0, 0x83: 0}
    i = 0
    samples = []
    while i < len(body):
        op = body[i]
        if op in counts:
            counts[op] += 1
            if len(samples) < 12:
                samples.append((i, op, body[i : i + 12].hex()))
        i += 1
    print("  raw byte counts (includes false hits in params):", counts)
    for off, op, hx in samples:
        print(f"  sample {off:04x} op={op:02x} {hx}")


def try_move_walk(body: bytes, start: int, limit: int = 80) -> None:
    print(f"--- greedy move walk from 0x{start:04x} ---")
    i = start
    n = 0
    pts = []
    while i < len(body) and n < limit:
        op = body[i]
        if op == 0x80 and i + 11 <= len(body):
            x, y = d5(body[i + 1 : i + 6]), d5(body[i + 6 : i + 11])
            pts.append((op, x, y, 11))
            i += 11
        elif op == 0x81 and i + 5 <= len(body):
            x, y = d2(body[i + 1 : i + 3]), d2(body[i + 3 : i + 5])
            pts.append((op, x, y, 5))
            i += 5
        elif op == 0x82 and i + 3 <= len(body):
            x = d2(body[i + 1 : i + 3])
            pts.append((op, x, None, 3))
            i += 3
        elif op == 0x83 and i + 3 <= len(body):
            y = d2(body[i + 1 : i + 3])
            pts.append((op, None, y, 3))
            i += 3
        elif op == 0xA0 and i + 6 <= len(body):
            v = d5(body[i + 1 : i + 6])
            pts.append((op, v, None, 6))
            i += 6
        else:
            print(f"  stop at 0x{i:04x} byte={body[i]:02x}")
            break
        n += 1
    print(f"  records={n}")
    xs = [p[1] for p in pts if p[0] in (0x80, 0x81, 0x82) and p[1] is not None]
    ys = [p[2] for p in pts if p[0] in (0x80, 0x81, 0x83) and p[2] is not None]
    if xs:
        print(f"  X {min(xs)/1000:.3f} .. {max(xs)/1000:.3f} mm")
    if ys:
        print(f"  Y {min(ys)/1000:.3f} .. {max(ys)/1000:.3f} mm")
    for p in pts[:8]:
        print(f"    {p[0]:02x} x={p[1]} y={p[2]} n={p[3]}")
    if len(pts) > 8:
        print("    ...")
        for p in pts[-4:]:
            print(f"    {p[0]:02x} x={p[1]} y={p[2]} n={p[3]}")


def main() -> None:
    root = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth")
    newp = root / "circle-triangle" / "Tzoutput.out"
    rectp = root / "Tzoutput.out"
    sqp = root / "Tzoutput69.out"
    raw = newp.read_bytes()
    print(f"new file {len(raw)} B sha256 prefix {__import__('hashlib').sha256(raw).hexdigest()[:16]}")
    f = decode(raw)
    print(f"filename={f.filename!r} body={len(f.body)} trailer={f.trailer.hex()}")
    print(f"header {f.raw_header[:16].hex()} slot={f.raw_header[8:32]!r}")

    r = decode(rectp.read_bytes())
    s = decode(sqp.read_bytes())
    print(f"rect body={len(r.body)} square body={len(s.body)}")
    print(f"new starts like rect? {f.body[:36]==r.body[:36]}")
    print(f"new starts like square? {f.body[:36]==s.body[:36]}")
    print(f"prefix36 new {f.body[:36].hex()}")
    print(f"prefix36 rect {r.body[:36].hex()}")

    find_e3_01(f.body)
    scan_c0_c5(r.body, "rect")
    scan_c0_c5(f.body, "circle-triangle")

    # How far does rect skeleton walk into the new body?
    try:
        recs, i = walk(f.body)
        print(f"scaffold walk consumed {i}/{len(f.body)} recs={len(recs)}")
    except Exception as e:
        print(f"scaffold walk failed (expected if extra geometry): {e}")
        # walk as far as matching prefix
        n = 0
        while n < min(len(f.body), len(r.body)) and f.body[n] == r.body[n]:
            n += 1
        print(f"byte-identical prefix with rect: {n} B")
        n2 = 0
        while n2 < min(len(f.body), len(s.body)) and f.body[n2] == s.body[n2]:
            n2 += 1
        print(f"byte-identical prefix with square: {n2} B")

    # Find e2 02 markers
    pos = 0
    print("--- e2 markers ---")
    while True:
        j = f.body.find(bytes([0xE2]), pos)
        if j < 0:
            break
        print(f"  {j:04x} e2 {f.body[j+1]:02x}" if j + 1 < len(f.body) else f"  {j:04x} e2")
        pos = j + 1

    scan_moves(f.body)

    # Try move walk from after first c0 table (~0x14b in rect) and from divergence
    try_move_walk(f.body, 0x14B)
    # also from 0
    # locate first 0x80 not all-zero
    i = 0
    while i + 11 <= len(f.body):
        if f.body[i] == 0x80:
            payload = f.body[i + 1 : i + 11]
            if any(payload):
                print(f"first non-zero 0x80 at 0x{i:04x}")
                try_move_walk(f.body, i, 40)
                break
        i += 1
    else:
        print("no non-zero 0x80 payload found")

    # c1 power
    print("--- c1/c2 ---")
    for i in range(len(f.body) - 2):
        if f.body[i] in (0xC1, 0xC2):
            print(f"  {i:04x} {f.body[i]:02x} {d2(f.body[i+1:i+3])}")


if __name__ == "__main__":
    main()
