#!/usr/bin/env python3
"""Dump KB Save path body vs AutoLaser Tzoutput (circle+triangle). Start gated / file-only."""
from __future__ import annotations

import hashlib
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from out_format import decode  # noqa: E402

GT = Path(__file__).resolve().parents[1] / "ground-truth" / "circle-triangle"
VENDOR = GT / "Tzoutput.out"
KB = GT / "kb-circle-triangle-save.out"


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


def e3_extents_mm(body: bytes) -> tuple[float, float] | None:
    xs: list[int] = []
    ys: list[int] = []
    i = 0
    while i + 9 <= len(body):
        if body[i] == 0xE3 and body[i + 1] == 0x01:
            axis = body[i + 2]
            v = abs(d5(body[i + 4 : i + 9]))
            if axis == 0:
                xs.append(v)
            elif axis == 1:
                ys.append(v)
            i += 9
            continue
        i += 1
    if not xs or not ys:
        return None
    return (max(xs) / 1000.0, max(ys) / 1000.0)


def c5_c0(body: bytes) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    c5: list[tuple[int, int]] = []
    c0: list[tuple[int, int]] = []
    i = 0
    while i + 2 < len(body):
        if body[i] == 0xC5 and i + 7 <= len(body):
            c5.append((body[i + 1], d5(body[i + 2 : i + 7])))
            i += 7
            continue
        if body[i] == 0xC0 and i + 4 <= len(body):
            c0.append((body[i + 1], d2(body[i + 2 : i + 4])))
            i += 4
            continue
        i += 1
    return c5, c0


def first_nonzero_80(body: bytes) -> int | None:
    i = 0
    while i + 11 <= len(body):
        if body[i] == 0x80 and any(body[i + 1 : i + 11]):
            return i
        i += 1
    return None


def e2_02_offsets(body: bytes) -> list[int]:
    out: list[int] = []
    pos = 0
    while True:
        j = body.find(bytes([0xE2, 0x02]), pos)
        if j < 0:
            break
        out.append(j)
        pos = j + 1
    return out


def walk_path(body: bytes, start: int, end: int) -> tuple[Counter, list[tuple[str, int, int | None]]]:
    """Greedy path-op walk; stop on unknown opcode."""
    counts: Counter = Counter()
    samples: list[tuple[str, int, int | None]] = []
    i = start
    while i < end:
        op = body[i]
        if op == 0x80 and i + 11 <= end:
            x, y = d5(body[i + 1 : i + 6]), d5(body[i + 6 : i + 11])
            counts["80"] += 1
            if len(samples) < 6:
                samples.append(("80", x, y))
            i += 11
        elif op == 0xA0 and i + 11 <= end:
            a, b = d5(body[i + 1 : i + 6]), d5(body[i + 6 : i + 11])
            counts["a0"] += 1
            if len(samples) < 8:
                samples.append(("a0", a, b))
            i += 11
        elif op in (0x81, 0xA1) and i + 5 <= end:
            key = "a1" if op == 0xA1 else "81"
            counts[key] += 1
            dx, dy = d2(body[i + 1 : i + 3]), d2(body[i + 3 : i + 5])
            if len(samples) < 4 or (key == "81" and counts[key] <= 3):
                samples.append((key, dx, dy))
            i += 5
        elif op in (0x82, 0xA2) and i + 3 <= end:
            key = "a2" if op == 0xA2 else "82"
            counts[key] += 1
            dx = d2(body[i + 1 : i + 3])
            if counts[key] <= 3:
                samples.append((key, dx, None))
            i += 3
        elif op in (0x83, 0xA3) and i + 3 <= end:
            key = "a3" if op == 0xA3 else "83"
            counts[key] += 1
            i += 3
        elif op == 0xE2:
            break
        elif op in (0xD8, 0xD9, 0xDA, 0xDB, 0xEA, 0xEB):  # common trailers / markers
            break
        else:
            # skip unknown single byte (layer header noise) carefully: stop
            break
    return counts, samples


def layer_path_slices(body: bytes) -> list[tuple[int, int]]:
    """Approximate path regions: from first non-zero 80, split on e2 02 (+80 B header)."""
    start = first_nonzero_80(body)
    if start is None:
        return []
    markers = [m for m in e2_02_offsets(body) if m > start]
    # layer B path usually starts ~80 B after e2 02
    ends = []
    # body end before common trailer — walk until last byte
    end_all = len(body)
    # trim trailing 0x00-ish trailer: find last path-ish op
    slices: list[tuple[int, int]] = []
    if not markers:
        slices.append((start, end_all))
        return slices
    # Layer A: start .. first e2 02 after path
    slices.append((start, markers[0]))
    for mi, m in enumerate(markers):
        p0 = m + 80  # LayerHeaderSpec size used in KB/vendor follow-ons
        p1 = markers[mi + 1] if mi + 1 < len(markers) else end_all
        if p0 < p1:
            slices.append((p0, p1))
    return slices


def summarize(label: str, path: Path) -> dict:
    raw = path.read_bytes()
    f = decode(raw)
    ext = e3_extents_mm(f.body)
    c5, c0 = c5_c0(f.body)
    slices = layer_path_slices(f.body)
    layer_counts = []
    for a, b in slices:
        counts, samples = walk_path(f.body, a, b)
        layer_counts.append(
            {
                "range": (a, b),
                "counts": dict(counts),
                "samples": samples[:6],
            }
        )
    return {
        "label": label,
        "path": str(path),
        "size": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "filename": f.filename,
        "body": len(f.body),
        "extents_mm": ext,
        "c5": c5,
        "c0": c0,
        "e2_02": e2_02_offsets(f.body),
        "layers": layer_counts,
    }


def print_summary(s: dict) -> None:
    print(f"=== {s['label']} ===")
    print(f"  file={s['path']}")
    print(f"  size={s['size']} body={s['body']} name={s['filename']!r}")
    print(f"  sha256={s['sha256']}")
    print(f"  extents_mm={s['extents_mm']}")
    print(f"  e2_02={[hex(x) for x in s['e2_02']]}")
    print(f"  c5={s['c5']}")
    print(f"  c0={s['c0']}")
    for i, ly in enumerate(s["layers"]):
        a, b = ly["range"]
        print(f"  layer[{i}] path 0x{a:04x}..0x{b:04x} counts={ly['counts']}")
        for samp in ly["samples"][:4]:
            print(f"    sample {samp}")


def compare(v: dict, k: dict) -> list[str]:
    notes: list[str] = []
    ve, ke = v["extents_mm"], k["extents_mm"]
    if ve and ke:
        dw, dh = abs(ve[0] - ke[0]), abs(ve[1] - ke[1])
        notes.append(
            f"extents Δw={dw:.3f} Δh={dh:.3f} mm "
            f"(vendor {ve[0]:.3f}×{ve[1]:.3f}, KB {ke[0]:.3f}×{ke[1]:.3f})"
        )
        if dw < 0.05 and dh < 0.05:
            notes.append("PASS extents match Tzoutput (±0.05 mm)")
        else:
            notes.append("FAIL extents diverge")
    vc = v["layers"][0]["counts"] if v["layers"] else {}
    kc = k["layers"][0]["counts"] if k["layers"] else {}
    notes.append(f"layer A path counts vendor={vc} KB={kc}")
    # Historical fixtures: vendor Tzoutput and 2026-12-13 KB Save used 192×a1.
    # Going-forward KB Save/upload circles use 64 chords (see LASER-OFF-OPCODES.md).
    va1, ka1 = vc.get("a1", 0), kc.get("a1", 0)
    if va1 == 192 and ka1 == 192:
        notes.append("PASS layer A: 192×a1 circle packing (historical fixtures)")
    elif va1 == 192 and ka1 == 64:
        notes.append("PASS layer A: vendor 192×a1 historical; KB 64 chords going forward")
    else:
        notes.append(
            f"CHECK layer A a1: vendor={va1} KB={ka1} (historical vendor 192; KB going-forward 64)"
        )
    if len(v["layers"]) > 1 and len(k["layers"]) > 1:
        vb, kb = v["layers"][1]["counts"], k["layers"][1]["counts"]
        notes.append(f"layer B path counts vendor={vb} KB={kb}")
        if kb.get("81", 0) or kb.get("a2", 0):
            notes.append("PASS layer B uses line-style 81/a2 (not circle a1)")
        if vb.get("a0", 0) > 100 and kb.get("a0", 0) < 10:
            notes.append(
                f"GAP hatch: vendor a0≈{vb.get('a0')} vs KB a0≈{kb.get('a0')} "
                "(SVG fill:none / sparse sample hatch — expected)"
            )
    # c5 family
    def speed_set(c5: list[tuple[int, int]]) -> set[int]:
        return {v for _s, v in c5 if v >= 1000}

    vs, ks = speed_set(v["c5"]), speed_set(k["c5"])
    notes.append(f"c5 speed µm/s sets vendor={sorted(vs)} KB={sorted(ks)}")
    if 100_000 in ks and 300_000 in ks:
        notes.append("PASS KB has Cut 100000 + Engrave 300000 family")
    notes.append("Start remains gated — this dump is Save-only path proof")
    return notes


def main() -> int:
    kb_path = Path(sys.argv[1]) if len(sys.argv) > 1 else KB
    vendor_path = Path(sys.argv[2]) if len(sys.argv) > 2 else VENDOR
    if not vendor_path.is_file():
        print(f"missing vendor {vendor_path}", file=sys.stderr)
        return 1
    if not kb_path.is_file():
        print(f"missing KB Save {kb_path}", file=sys.stderr)
        return 1
    v = summarize("Tzoutput (vendor)", vendor_path)
    k = summarize("KB Save (canvas)", kb_path)
    print_summary(v)
    print()
    print_summary(k)
    print()
    print("=== compare ===")
    for line in compare(v, k):
        print(f"  {line}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
