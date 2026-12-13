# Ground-truth `.out` files

| File | Origin | Notes |
|---|---|---|
| `Tzoutput.out` / `rectangle.out` (KB fixture) | AutoLaser | 425.578×240.622 mm rect; scaffold source |
| `Tzoutput69.out` / `square69.out` | AutoLaser | 69×69 mm square; body ≡ reskin(rect→69) |
| `generated_100mm_all.out` | Our reskin | Complete square→100 mm (all extent copies) |
| `generated_100mm.out` | Our reskin | **Incomplete** — still has 69000 blobs; keep as cautionary sample |
| [`circle-triangle/`](circle-triangle/) | AutoLaser + Inkscape SVG | **21697 B** circle+triangle; real path moves; two layer speeds/powers |

Rect/square jobs are **extents-only** (`FORMAT-out.md` §4E) — that is correct
vendor behaviour for axis-aligned rectangles. The circle+triangle file carries
**real path moves** — §4F. Panel **Range** still only walks ±`e3` extents even
on path files (IRL 2026-12-13).

**Start stays disabled:** re-enabling Start on the rectangle scaffold + max layer
power would cut a full-power bbox, not the design. Save/upload already emit
paths; Start must use that path builder (not `build_centred_job_out`) when
ungated.

### Wanted AutoLaser file-only exports (no Start/cut)

| File | Purpose |
|---|---|
| 100×50 mm rectangle | Distinct X/Y extents |
| Same shape, two speeds (two `.out`) | `c5` isolation |
| Same shape, two powers (two `.out`) | `c0` isolation |
| Solo circle or triangle | One-layer path packing |
