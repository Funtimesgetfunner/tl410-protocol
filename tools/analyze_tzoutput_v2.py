#!/usr/bin/env python3
"""Dump Tzoutput-v2 layer headers vs sequential inference."""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode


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


def pct(val: int) -> float:
    return val * 100.0 / 0x3FFF if val else 0.0


def hx(b: bytes) -> str:
    return " ".join(f"{x:02x}" for x in b)


def scan_c0_c5(body: bytes, start: int, end: int, label: str) -> None:
    print(f"--- {label} c5 / c0 in [{start:#x},{end:#x}) ---")
    i = start
    while i + 2 < end:
        if body[i] == 0xC5 and i + 7 <= end:
            sub = body[i + 1]
            v = d5(body[i + 2 : i + 7])
            print(f"  {i:04x}  c5 sub={sub:02x}  val={v}")
            i += 7
            continue
        if body[i] == 0xC0 and i + 4 <= end:
            pid = body[i + 1]
            val = d2(body[i + 2 : i + 4])
            print(f"  {i:04x}  c0 id={pid:02x}  val={val}  (~{pct(val):.2f}%)")
            i += 4
            continue
        i += 1


def main() -> None:
    p = Path(sys.argv[1])
    raw = p.read_bytes()
    of = decode(raw)
    body = of.body
    print("file", p.name, "bytes", len(raw), "body", len(body))
    print("filename", repr(of.filename))
    print("sha256", hashlib.sha256(raw).hexdigest())

    e2 = []
    i = 0
    while True:
        j = body.find(b"\xe2\x02", i)
        if j < 0:
            break
        e2.append(j)
        i = j + 2
    print("e2 02 offsets", [hex(x) for x in e2], "count", len(e2))

    print("--- cd 01 ---")
    i = 0
    while True:
        j = body.find(b"\xcd\x01", i)
        if j < 0:
            break
        ctx = hx(body[max(0, j - 2) : j + 12])
        print(f"  {j:04x}  cd 01 {body[j + 2]:02x}  {ctx}")
        i = j + 2

    print("--- e0 11 ---")
    payloads = []
    i = 0
    while True:
        j = body.find(b"\xe0\x11", i)
        if j < 0:
            break
        pl = body[j + 2 : j + 10]
        payloads.append((j, pl))
        print(f"  {j:04x}  e0 11 {hx(pl)}")
        i = j + 2

    inferred = {
        0: (0, bytes([0x00, 0x01, 0x00, 0x7F, 0x00, 0x00, 0x00, 0x00])),
        1: (2, bytes([0x00, 0x03, 0x00, 0x00, 0x00, 0x7F, 0x00, 0x00])),
        2: (4, bytes([0x00, 0x05, 0x00, 0x00, 0x00, 0x7F, 0x00, 0x00])),
    }
    # AutoLaser Work tab layer numbers 2, 4, 9
    alt_layer_ids = [2, 4, 9]

    bounds = e2 + [len(body)]
    for n, off in enumerate(e2):
        end = bounds[n + 1]
        print(f"===== section {n} e2 02 @ {off:#x} len={end-off} =====")
        print("  head", hx(body[off : off + 20]))
        scan_c0_c5(body, off, min(off + 120, end), f"section{n}")
        cd = body.find(b"\xcd\x01", off, min(off + 20, end))
        e011 = body.find(b"\xe0\x11", off, min(off + 30, end))
        if cd >= 0:
            print(f"  cd_sub={body[cd+2]} vs sequential inf {inferred.get(n, ('?',))[0]} vs AL layer id {alt_layer_ids[n] if n < 3 else '?'}")
        if e011 >= 0:
            pl = body[e011 + 2 : e011 + 10]
            inf = inferred.get(n)
            print(f"  e0_11 {hx(pl)}")
            if inf:
                print(f"  sequential inference match={pl==inf[1]} expected {hx(inf[1])}")

    # first-layer e0 11 is before first e2 02 (in prefix)
    print("--- prefix e0 11 (layer 0, before first follow-on) ---")
    first = body.find(b"\xe0\x11")
    if first >= 0 and (not e2 or first < e2[0]):
        print(f"  {first:04x} {hx(body[first+2:first+10])}")
        scan_c0_c5(body, 0, e2[0] if e2 else 400, "prefix")


if __name__ == "__main__":
    main()
