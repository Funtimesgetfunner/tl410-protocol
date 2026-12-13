# Ground-truth `.out` files

| File | Origin | Notes |
|---|---|---|
| `Tzoutput.out` / `rectangle.out` (KB fixture) | AutoLaser | 425.578×240.622 mm rect; scaffold source |
| `Tzoutput69.out` / `square69.out` | AutoLaser | 69×69 mm square; body ≡ reskin(rect→69) |
| `generated_100mm_all.out` | Our reskin | Complete square→100 mm (all extent copies) |
| `generated_100mm.out` | Our reskin | **Incomplete** — still has 69000 blobs; keep as cautionary sample |

All AutoLaser jobs on disk are **extents-only**. Tail `0x80`/`0x82` in the
scaffold are **zero** moves, not polylines. Sequential map: `FORMAT-out.md` §4E
/ `tools/walk_scaffold.py`. For circle/triangle asks see `STATUS.md` (Start stays
disabled until those exist).
