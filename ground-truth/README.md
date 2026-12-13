# Ground-truth `.out` files

| File | Origin | Notes |
|---|---|---|
| `Tzoutput.out` / `rectangle.out` (KB fixture) | AutoLaser | 425.578×240.622 mm rect; scaffold source |
| `Tzoutput69.out` / `square69.out` | AutoLaser | 69×69 mm square; body ≡ reskin(rect→69) |
| `generated_100mm_all.out` | Our reskin | Complete square→100 mm (all extent copies) |
| `generated_100mm.out` | Our reskin | **Incomplete** — still has 69000 blobs; keep as cautionary sample |
| [`circle-triangle/`](circle-triangle/) | AutoLaser + Inkscape SVG | **21697 B** circle+triangle; real path moves; two layer speeds/powers |

Rect/square jobs are **extents-only** (`FORMAT-out.md` §4E). The circle+triangle
file is **not** — §4F. Start stays disabled until KizamuBeam can *write* those
paths.
