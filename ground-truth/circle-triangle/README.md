# Circle + triangle AutoLaser export

**America/Tijuana 2026-12-13 ~10:42.** File-save only (no Start). Start stays disabled in KizamuBeam.

| File | Size | mtime | SHA-256 |
|---|---|---|---|
| Source `E:\autolaser\rea-work\Tzoutput.out` | 21697 | 10:42:26 | `45cca399…5c950013` |
| `Tzoutput.out` (copy) | 21697 | | same |
| `red-circle-green-triangle-inkscape.svg` | 809 | 10:39:26 | — |

SVG on disk: **red** circle `#ff0000` (r≈36.306 mm) + **green** triangle `#00ff00`. User said the AutoLaser layer for the circle was changed **red→blue**; that is a controller/layer colour, not this SVG. `.out` stores per-layer **speed/power**, not SVG hex.

## Vs square69 / rectangle (430 B, extents-only)

| | Rect / square69 | This file |
|---|---|---|
| File size | 430 | **21697** |
| Body | 394 B, one `e2 02` | **21661 B**, two `e2 02` (two layers) |
| Path moves | tail `0x80`/`0x82` **all zero** | **real** `0x80` + `0xa1`/`0x81`/`0xa2` |
| `c5` | 7000 / 100000 (one table) | **layer A 100000/100000**, **layer B 300000/300000** |
| `c0` 01/02 | both 3276 (20 %) | A: **3276 / 4915 (20 % / 30 %)**; B: **0 / 3276** |

Extents (±`e3 01`): **72.612 × 128.791 mm** = SVG circle diameter + stacked triangle height.

Path packing (CONFIRMED vs this file): `0xa1` = 5-byte 14-bit XY (`0x81 | 0x20`). Circle ≈ 192 `0xa1` after one absolute `0x80` **in this vendor capture**. Going forward, KB Save/upload circles use **64** chords. Triangle layer uses `0x81`/`0xa2` then a long `0x80`/`0xa0` run (likely fill). Flag `0x20` meaning still INFERENCE.

## Tzoutput-v2 (third orange layer)

**America/Tijuana 2026-12-13 ~11:10.** File-save only. Source `E:\autolaser\rea-work\Tzoutput-v2.out`.

| File | Size | SHA-256 |
|---|---|---|
| `Tzoutput-v2.out` | 21835 | `b99a59155d6cf9cd0e9b38874d60015e161a0d197edc98a0038968d8bb1c60c4` |

Work tab: Layer 2 blue Cut 30/100; Layer 4 green En 20/300; Layer 9 orange Cut 69/50.
Body 21799 B = two-layer Tzoutput + **138 B** orange follow-on (`80` B header + `58` B rect) inserted at the first `e2 02`. Suffix after orange matches Tzoutput from that point. +X 141.277 mm.

`cd`/`e0 11` use AutoLaser 0-based ids `1`/`8`/`3`, not emit index. File order is Cuts then Engrave (2, 9, 4), not Work-tab 2, 4, 9. See FORMAT-out §4F. Start stays gated.

KizamuBeam `build_two_layer_job_out` **byte-matches the two-layer Tzoutput body**
(replayed path/fill `PathOp`s + reskinned headers). Canvas polyline/circle/hatch
emit is `build_job_out_from_canvas` (does **not** clone that file). Hatch-from-SVG
is still a gap (this SVG is `fill:none`; AutoLaser filled in the layer). Default
Start is still bbox-reskin — **do not Start**.

## KB Save proof (2026-12-13 ~14:25 America/Tijuana)

| File | Size | SHA-256 | Notes |
|---|---|---|---|
| `kb-circle-triangle-save.out` | 1562 | `00c16e18…e55c5e` | Canvas emit at Tzoutput placement (`KBCT`) |
| Emit | `kizamubeam-core` example `emit_kb_circle_triangle_tz` | | |
| Dump | `tools/dump_kb_vs_tzoutput_paths.py` | | |

Vs `Tzoutput.out`: extents **PASS**; layer A **192×a1 PASS** (historical fixture). Going forward, KB circles use **64** chords. Layer B **81/a2 PASS**;
`c5` 100000/300000 **PASS**; hatch `a0` density **GAP** (expected). Start **gated**.
Contour IRL: smoother but still stairs — **good-enough**, no further densify.

## Panel LCD layout (locked 2026-12-13 ~14:40 America/Tijuana)

Cyrus: fixed KIZAMU LCD **shows circle**. Locked into KB Save:

| File | Size | Notes |
|---|---|---|
| `KIZAMU-lcd.out` | 1346 | historical 192×`a1`, `e0 11` zeros, `c5 00 00` pad |
| `KIZAMU-lcd-circle-triangle.out` | 1537 | same + cut-flagged triangle (`a1`/`a2`) |
| Emit | `emit_kizamu_lcd_fix` [`--triangle`] | |

msi: `upload-staging\KIZAMU-lcd*.out` for store-only re-upload. Start gated.