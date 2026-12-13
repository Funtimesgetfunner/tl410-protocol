from pathlib import Path

p = Path(r"E:\autolaser\rea-work\tl410-protocol\STATUS.md")
t = p.read_text(encoding="utf-8")

old_start = "### 2. Coordinate encoding"
old_end = "### 3. Record structures"
i = t.index(old_start)
j = t.index(old_end)

new = """### 2. Coordinate scale — **calibrated against a known drawing**

This was the open question. It is now settled empirically.

Machine: TL-410C, work area **500 x 700 mm** (control panel and AutoLaser UI agree).

A square known to be exactly **69 x 69 mm** was drawn and exported. Its `e3 01`
records carry **±69000 units**:

| Interpretation | Result | Verdict |
|---|---|---|
| units = mm x 1000 | **69.000 mm** | **matches the drawn size** |
| units = mm x 2000 | 34.500 mm | refuted |

So the scale is **millimetres x 1000** — micrometres — rounded away from zero,
emitted as signed 35-bit values in five 7-bit digits, clamped to ±100000 mm.
This also agrees with `FUN_180007470`, which computes `(int)(value * 1000.0 + 0.5)`.

Two fixtures now pin this down:
- `square69.out` — 69 x 69 mm, ±69000 units, both axes identical
- `rectangle.out` — 425.578 x 240.622 mm

### 2b. Correction: these records are *size*, not position

The 69 mm square was placed at **20, 20** on the bed, yet its `e3 01` records are
**symmetric about zero** (±69000, no 20000 anywhere). The same holds for the
rectangle.

Therefore the four `e3 01` records describe **extents around a local origin**,
not an absolute bed position. A test now asserts this symmetry for both files.

**Absolute placement is still unlocated.** The `e0` parameter block is the most
likely home; that is the next thing to pin down.

### 2c. Correction: `c5` records are constants, not geometry

The `c5 sub=2 → 7000` and `c5 sub=4 → 100000` records are **byte-identical in
both fixtures**, despite the drawings differing in size and position. They are
constant header/feed values (possibly a feed rate and a fixed 100 mm field), not
geometry. An earlier guess that they encoded feed or coordinates was wrong.

"""

p.write_text(t[:i] + new + t[j:], encoding="utf-8")
print("updated coordinate section")
print(f"file now {len(p.read_text(encoding='utf-8'))} chars")
