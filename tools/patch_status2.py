from pathlib import Path

p = Path(r"E:\autolaser\rea-work\tl410-protocol\STATUS.md")
t = p.read_text(encoding="utf-8")

anchor = "### 2c. Correction: `c5` records are constants, not geometry"
i = t.index(anchor)
j = t.index("### 3. Record structures")

new = """### 2c. Correction: `c5` records are constants, not geometry

The `c5 sub=2 → 7000` and `c5 sub=4 → 100000` records are **byte-identical in
both fixtures**, despite the drawings differing in size and position. They are
constant header/feed values (possibly a feed rate and a fixed 100 mm field), not
geometry. An earlier guess that they encoded feed or coordinates was wrong.

### 2d. The file stores relative geometry, not bed placement

Two fixtures were compared byte-for-byte:

| Fixture | Drawing | Placement |
|---|---|---|
| `square69.out` | 69 x 69 mm | 20, 20 |
| `rectangle.out` | 425.578 x 240.622 mm | (unrecorded) |

Findings:

- **42 of 394 body bytes differ**, and every one of them lies inside an extent
  record (`e3 01` at 0x00-0x23, repeated copies at 0x95/0xa8/0xb6/0xc3/0xcd,
  and the two `a0` records at 0x164/0x16f).
- The **15 `e0` parameter records are byte-identical** across both files.
- The 20 mm placement offset appears **nowhere** — searched for `20000` units in
  both 35-bit and 14-bit encodings, and for `20000000`. No match.

**Conclusion: the `.out` file carries the drawing relative to its own centre
(the extent records are symmetric about zero). Absolute bed placement is not
stored in the file.**

This is a useful simplification: a driver needs to emit size and shape, not
machine placement. Where AutoLaser keeps the placement (job origin setting, or
sent separately over the wire) is a separate question and does not block
encoding a valid file.

"""

p.write_text(t[:i] + new + t[j:], encoding="utf-8")
print("recorded the placement finding")
print(f"file now {len(p.read_text(encoding='utf-8'))} chars")
