# TopWisdom `.out` job file format

Status: **verified against real output.** Derived from static analysis of
`SendData.dll` (`TZ_WorkData2File` @ `0x1800039a0`) and confirmed byte-for-byte
against `ground-truth/Tzoutput.out` (430 bytes, a single rectangle drawn in
AutoLaser V3.5.4).

SHA-256 of the reference file:
`BE869317BA7141EB0FBD9E7D93782E471913F7472F8976BF7694EE9B3B42FB4B`

Everything below was **predicted from SendData.dll RE** (vendor decompile **not
published** in this repo) **and then confirmed** against fixtures — observed, not
inferred.

---

## 1. Whole-file obfuscation

The entire buffer is XORed with a single constant byte **`0x63`**
(`DAT_1800171e8` in `.data`).

```c
for (i = 0; i < total_len; i++) buf[i] ^= 0x63;
```

First bytes as stored are `81 63 63 63 60 79 81 62`; XOR `0x63` gives
`e2 00 00 00 03 1a e2 01`.

## 2. Header (after de-XOR)

| Offset | Bytes | Meaning |
|---|---|---|
| 0 | 1 | `0xe2` — record magic |
| 1 | 1 | `0x00` — subtype |
| 2–5 | 4 | payload length, 28-bit as four 7-bit digits |
| 6 | 1 | `0xe2` — magic again |
| 7 | 1 | `0x01` — subtype |
| 8–31 | 24 | filename, null-padded |
| 32+ | … | body |

Length field encoding:

```python
length = ((b[2] & 0x7f) << 21) | ((b[3] & 0x7f) << 14) | ((b[4] & 0x7f) << 7) | (b[5] & 0x7f)
assert length == total_len - 0x14
```

Confirmed: reference file has bytes `00 00 03 1a` → `0x19a` = **410**, and
`430 - 20` = **410**. ✓

Header is **42 bytes** when `param_1[0x86] == 0`, **44** otherwise (an extra
`e0 19` pair is inserted).

### Filename encoding

Up to 24 bytes. Each character is written as 7 bits; if a byte has the high bit
set, the encoder first emits `0x0f` and the low 7 bits, and on returning to
7-bit land emits `0x0e`. Reference file contains plain ASCII `Tzoutput`.

## 3. Checksum

Stored as two 7-bit bytes at `total_len - 2` and `total_len - 1`:

```python
stored = (dec[total-2] << 7) | dec[total-1]
```

Computed as an **XOR accumulator seeded with `0x2a`**:

```python
chk = 0x2a
for b in dec[0x14 : 0x14 + (total - 0x18)]:
    chk ^= b
assert chk == stored
```

Range is `0x14 .. total-11` inclusive — `total - 0x18` bytes starting at
`0x14`. Note the range starts *inside* the filename slot and **excludes the
`e3 02` trailer**.

Confirmed on the reference file: computed `0x73`, stored `00 73`. ✓

> The decompile reads the seed from `DAT_1800171eb`/`DAT_1800171ec`; `0x2a`
> satisfies the reference file exactly. Treat it as a per-build constant and
> enumerate seeds if a future firmware disagrees.

### Verified tail layout

```
0x1a5  e2 02        section end
0x1a7  e0 00 d0     body
0x1aa  e3 02        trailer  <- NOT covered by the checksum
0x1ac  00 73        checksum (7-bit high, 7-bit low)
```

## 4. Body records (corrected)

The body is a sequence of typed records. Three forms are confirmed.

### A. Parameter record - 4 bytes: `op id vhi vlo`

| Byte | Meaning |
|---|---|
| 0 | opcode (`c0`/`c1`/`c2`/`c3`) |
| 1 | parameter id (small integer) |
| 2-3 | value, 14 bits as two 7-bit digits |

Twelve consecutive records parse cleanly from the reference file:

```
0x011b  c0 01 19 4c   param 1  = 3276
0x011f  c0 02 19 4c   param 2  = 3276
0x0123  c0 08 00 00   param 8  = 0
0x0127  c0 03 00 00   param 3  = 0
0x012b  c0 15 19 4c   param 21 = 3276
0x012f  c0 16 19 4c   param 22 = 3276
0x0133  c0 17 19 4c   param 23 = 3276
0x0137  c0 18 19 4c   param 24 = 3276
0x013b  c0 04 80 ...  param 4  = 128
0x013f  c0 05 00 00   param 5  = 0
0x0143  c0 06 00 00   param 6  = 0
0x0147  c0 09 00 00   param 9  = 0
```

`3276` recurs for params 1, 2, 21, 22, 23, 24 - and `3276 ~= 0x3FFF / 5`,
i.e. **20 % of full scale**. That suggests a power setting. Params 3, 5, 6, 8
and 9 are zero.

> **Correction to an earlier reading.** `c0` is *not* a move opcode. The
> sequence `c0 01 19 4c / c0 02 19 4c / ...` is a parameter table; reading it
> as absolute moves yields nonsense coordinates.

### B. Feed record - 7 bytes: `c5 sub v[5]`

```
0x010d  c5 02 00 00 00 36 58   sub=2, value=7000
0x0114  c5 04 00 00 06 0d 20   sub=4, value=100000  (exactly 100 mm)
```

`sub` selects the quantity; the value is a 35-bit field.

### C. `a0` records - 6 bytes: `a0 v[5]`

```
0x0159  a0 00 00 00 00 00   0
0x0164  a0 00 00 0c 7e 35   212789
0x016f  a0 00 00 0c 7e 35   212789
0x017a  a0 00 00 00 00 00   0
```

Two identical non-zero values bracketing a pair of zeros - consistent with a
per-axis extent or symmetric offset, but **not confirmed**.

### Move opcodes (from SendData RE, not yet seen in AutoLaser rect/square files)

`FUN_1800072e0` and `FUN_180007950` show a move family where the low two bits
select how coordinates are packed:

| Opcode | Form |
|---|---|
| `0x80` | both axes, 35-bit fields |
| `0x81` | both axes, 14-bit fields |
| `0x82` | X only, 14-bit |
| `0x83` | Y only, 14-bit |
| `0xa0` | flagged variant, 35-bit |

`0x40` sets a flag bit (`0x80 | 0x40 = 0xc0`), which is why the parameter
opcode and a flagged move share a value. Disambiguating them needs a file
where geometry actually differs.

### Still unresolved (semantics, not framing)

The 394-byte AutoLaser rect/square body is **fully delimited** (see §4E). Open:
names of `e0` ids, `e3 03` inner bytes, `dd`/`d1`/`cd`, and whether empty
`0x80`/`0x82` tail records ever become real path moves (need circle/triangle).

### D. Axis extent record - 9 bytes: `e3 01 axis id2 value[5]`

This is where the drawing geometry lives. Confirmed on the reference file:

```
0x0000  e3 01 00 02 00 00 0c 7e 35   id1=00  +212789  = +212.789 mm
0x0009  e3 01 01 02 00 00 07 2b 77   id1=01  +120311  = +120.311 mm
0x0012  e3 01 00 02 7f 7f 73 01 4b   id1=00  -212789  = -212.789 mm
0x001b  e3 01 01 02 7f 7f 78 54 09   id1=01  -120311  = -120.311 mm
```

| Field | Meaning |
|---|---|
| byte 0 | `0xe3` |
| byte 1 | `0x01` — sub-record type |
| byte 2 | axis: `0x00` = X, `0x01` = Y |
| byte 3 | `0x02` — observed constant |
| bytes 4-8 | signed 35-bit value, mm x 1000 |

Negative values are two's complement in the 35-bit field: `7f 7f 73 01 4b`
reads unsigned as `34359525579`, which is `-212789` signed.

So the reference rectangle spans **425.578 mm in X and 240.622 mm in Y**,
symmetric about the origin. The `a0` record carrying `212789` independently
corroborates the X extent.

### E. Other `e3` / `e0` records — sequential scaffold (2026-12-13)

Both AutoLaser bodies (394 B) share **one skeleton**; only ±extent 5-byte blobs
differ. `tools/walk_scaffold.py` / `walk_rect_scaffold_body` cover **all 394
bytes** (48 records). Inner payload meaning of `e3 03` / most `e0` ids is still
unnamed. **Speed/power** mapped on the 2026-12-13 100×50 Cut sweep (below).

| At | Kind | Len | Notes |
|---|---|---|---|
| `0x00` | 4 × `e3 01` | 9 each | ±X ±Y extents |
| `0x24` | pad | 9 | zeros |
| `0x2d` | `e3 03` blob | 67 | includes inner `e0 12 00 3b 0e` + sparse `0e`; ends at `dd` |
| `0x70` | `dd 00 00` | 3 | unclassified |
| `0x73` | `d1 11` / `d1 00` | 2+2 | unclassified (not OnlineOperate D1) |
| `0x77`… | `e0` table | see ids | `e0 07`/`09`/`04`/`16` duplicate +X/+Y |
| `0xed` | 2 × `e3 05` | 8 each | `e3 05 00` then `e3 05 01` + 5-byte zeros |
| `0xfd` | `cd 01 00` | 3 | unclassified |
| `0x100` | `e0 11` | 10 | zeros |
| `0x10a` | `c3 01 00` | 3 | flag param |
| `0x10d` | `c5 02` / `c5 04` | 7 each | feed 7000 / 100000 |
| `0x11b` | 12 × `c0` | 4 each | power table (3276 ≈ 20 %) |
| `0x14b` | `0x80` + zeros | 11 | **empty** full move, not art |
| `0x156` | `0x82 00 00` | 3 | **empty** X-short move |
| `0x159` | 4 × `a0` pair | 11 each | `a0` + two 5-byte fields; copies of +X/+Y |
| `0x185` | `e2 02` | 2 | section end |
| `0x187` | `e0 00 d0` | 3 | trailer (outside checksum) |

`e0` sizes in this scaffold (including opcode): `00`→3, `04`→16, `05`→12,
`06`/`07`/`08`/`09`/`0c`→7, `0a`/`0b`/`0e`→3, `11`→10, `16`→23.

`generated_100mm_all.out` walks the same skeleton; `generated_100mm.out` does not
(incomplete extent copies).

### Job generation (KizamuBeam / live 2026-12-12 America/Tijuana)

**Panel Range (走边框) always walks the ±`e3 01` job extents frame** — live-
validated on extents-only SMOKE (2026-12-12) **and** on AutoLaser path-bearing
`Tzoutput.OUT` (2026-12-13 America/Tijuana: LCD showed circle+triangle; Range
still only a work-area rectangle). Same for KB Saves that already contain
`0xa1` paths. Range is **not** a path-outline check and **not** evidence that
Save dropped paths. The 2016 TL-410 manual (controller drawing labeled
**TL-410C**) calls this **run scale** / **cutting the scale** (§5.2.5), with
If Laser On and **system-default** power — not the drawing. Software **Outline**
(§4.1.1) is the vector layer **Start** runs. The book’s only **contour**
(§4.4.4) is CAD scan-fill inside the vector, not a panel key. `tl410-full.txt`
is the TL-A1 book; its “walk the border” line is the same scale. Path proof =
panel LCD preview / KB **Kontur** (Start still gated). Tail `0x80`/`0x82` in
the rect/square scaffold are **all-zero** records, not a design polyline.

**Fixture parity (2026-12-13):** reskin of AutoLaser `rectangle.out` to 69×69 mm
is **byte-identical** to AutoLaser `square69.out` body. Axis-aligned rectangles
therefore need no path-move injection to match vendor exports. After zeroing
extent 5-byte fields, rect vs square differ in **0** structural bytes.

**Extent copy map (body offsets, rectangle fixture):** each ±axis value appears
in the leading `e3 01` quartet **and** is duplicated in mid-body / tail slots
(reskin must rewrite all copies):

| Role | Body offsets (5-byte value) |
|---|---|
| +X | `0x04`, `0x93`, `0xa6`, `0xc1`, `0x165`, `0x170` |
| +Y | `0x0d`, `0x98`, `0xb4`, `0xcb`, `0x15f`, `0x16a` |
| −X / −Y | leading `0x16` / `0x1f` only (no mid-body negatives in this scaffold) |

Mid-body copies sit under `e0` id fields (`e0 07`/`09`/`16`…) and in the `a0`
tail cluster before `e2 02`. `generated_100mm_all.out` matches a full
square→100 mm reskin; `generated_100mm.out` is **incomplete** (still contains
69000 blobs). Reskin replaces only *old* extent blobs so scaffold `c5 sub=4`
(= 100000) is not corrupted when the new size is also 100 mm.

KizamuBeam therefore **clones a real AutoLaser body** (`reskin_rect_scaffold` +
optional zeroed `c0`/`c5`) instead of emitting a minimal hand-built stream.
`PathOp` / `encode_rel_polyline` plus [`build_two_layer_job_out`] reconstruct
the circle+triangle vendor **body** (headers + fill + paths). Canvas millimetre
polyline / circle / hatch go through `build_job_out_from_canvas` (does not clone
Tzoutput). Save/upload use that path; [`build_centred_job_out`] is tests/SMOKE
only. **Start remains disabled** (no live fire).

### F. Non-rect sample — circle + triangle (2026-12-13)

Files: [`ground-truth/circle-triangle/`](ground-truth/circle-triangle/)
(`Tzoutput.out` 21697 B, SHA-256 `45CCA399…`). Inkscape SVG alongside (red
circle + green triangle; AutoLaser layer colour may be blue).

This file **adds real path moves** (cut/preview content) on top of the same
±`e3 01` extent frame Range always uses. Two layer sections (`e2 02` at body
`0x0519` and `0x5498`). Combined ±`e3 01` = **72.612 × 128.791 mm** (SVG circle
⌀72.612 mm + triangle below) — that rectangle is what panel **Range** walks.

**Layer cut params vs rect/square** (legacy square69 / early rect had one table,
`c5` 7000/100000, all power `c0` 3276 ≈ 20 %):

| | `c5` sub2 / sub4 | `c0` id1 / id2 (and 15/16, 17/18) |
|---|---|---|
| Rect/square (legacy) | 7000 / 100000 | 3276 / 3276 (20 % / 20 %) |
| Layer A (circle outline) | **100000 / 100000** | **3276 / 4915 (20 % / 30 %)** |
| Layer B (triangle + long `80`/`a0` run) | **300000 / 300000** | **0 / 3276 (0 % / 20 %)** |

#### 100×50 Cut speed/power sweep (America/Tijuana 2026-12-13)

Five AutoLaser exports under `rectangle test/` (also
`kizamubeam-src/.../fixtures/topwisdom/rectangle-100x50/`). Same 430 B / 394 B
body; **only** `c5` sub2 and `c0` power ids change. Path + ±`e3 01` identical.

| File (label) | `c5` sub2 | `c5` sub4 | `c0` id1 (min %) | `c0` id2 (max %) |
|---|---|---|---|---|
| 50cutspeed-50maxpw | **50000** | **100000** | 4915 (**30**) | 8192 (**50**) |
| 150cutspeed-50maxpw | **150000** | 100000 | 4915 (30) | 8192 (50) |
| 5cutspeed-50maxpw | **15000**† | 100000 | 4915 (30) | 8192 (50) |
| 50cutspeed-5maxpw | 50000 | 100000 | 819 (**5**) | 819 (**5**) |
| 50cutspeed-95maxpw | 50000 | 100000 | 4915 (30) | 15564 (**95**) |

† Filename says `5cutspeed`; bytes are **15 mm/s** (15000 µm/s). Trust bytes.

#### Engrave fill of same 100×50 (secondary; shop settings 2026-12-13)

`base-rectnagle-engrave.out` (22397 B). Work tab: **Layer 9 Engraving**, speed
**300 mm/s**, **X unidirectional**, accuracy **0.050 mm**, Laser1 **min 20 % /
max 40 %**.

| Field | Cut 50 mm/s 50% | Engrave |
|---|---|---|
| `cd 01` | **00** (Cut) | **02** (Engrave) |
| `e0 11` | Layer 9 `00 08 … 66 … 7f` | same Layer 9 |
| `c5` sub2 / sub4 | 50000 / **100000** | **300000 / 300000** |
| `c0` id1 / id2 | 30 % / 50 % | **20 % / 40 %** |
| ±`e3 01` | ±100×±50 mm | identical |
| Path | `80`+`82`+4×`a0` outline | `80`+`82`+`a0`(100 mm,0) then **1000×** `80`/`a0` scanlines |

Hatch packing: every line is horizontal L→R (`x0=0` → `x1=100000`), y = 0, 50,
100, … 50000 µm (**50 µm** = accuracy 0.050 mm) → **1001** lines. No `a1`/`a2`.
Engrave `c5` sets **both** slots to speed µm/s (unlike Cut’s fixed sub4=100000).

**Map (CONFIRMED):** Cut `c5` sub2 = cut speed **µm/s** (= mm/s × 1000); sub4 stays
**100000** on every Cut file in this sweep. `c0` id1 = Work-tab **min** %, id2 =
**max** % on 14-bit scale (`per_mille_to_14bit`). Ids 0x15/0x17 copy id1; 0x16/0x18
copy id2. KB Save Cut: `cut_params_from_layer_smin_smax` + `;KB_TW_LAYER=… sMin= sMax=`.
KB Save Engrave/hatch: `engrave_params_from_layer_smin_smax` (dual `c5`) + `cd 02` +
vendor hatch packing; 100×50@0.05 mm path ops byte-match this Engrave file.

**AABB rect path (CONFIRMED on all five):** `0x80` Abs(0,0) + pad `0x82 00 00`
then four `0xa0` absolute corners `(0,50k)→(100k,50k)→(100k,0)→(0,0)` — **no**
cut-flagged `0xa1`/`0xa2`.

**Path packing (CONFIRMED on circle+triangle file):**

| Opcode | Size | Role |
|---|---|---|
| `0x80` | 11 | **absolute** 35-bit XY (µm) |
| `0x82` | 3 | relative X 14-bit; vendor emits `0x82 00 00` right after the start `0x80` (circle / empty scaffold) |
| `0xa1` (`0x81\|0x20`) | 5 | **relative** 14-bit XY. Vendor `Tzoutput.out` uses **192** steps around the circle, closing on start. **Going forward, KB Save/upload circles use 64 chords.** Earlier KB fixtures at 192 (and a later 128-step experiment) stay historical. |
| `0x81` / `0xa2` | 5 / 3 | relative XY / X (`0xa2` = `0x82\|0x20`) — triangle outline |
| `0xa0` + two 35-bit | 11 | absolute waypoint (AABB rect corners) **or** hatch end (with matching `0x80`) |

Circle geometry: start `(72.612, 36.306)` mm, centroid `(36.306, 36.306)`, r≈36.306 mm
(= SVG radius). `encode_rel_polyline` **byte-matches** body `0x14B..0x519`.
Layer B path `0x569..0x5498` round-trips `encode(decode(slice))`.

**Two-layer file emit (2026-12-13):** `build_two_layer_job_out` reskins the
rect scaffold to 72.612×128.791 mm, writes layer-A `c5`/`c0`/`e0 11`, splices
the circle path, then layer-B header (`e2 02 cd 01 02 e0 11 …` 80 B) + triangle
outline + 870×`80`/`a0` fill + trailer `e2 02 e0 00 d0`. Body is
**byte-identical** to `Tzoutput.out`. One mid-body `+Y` copy before `e0 16` is
**128763** µm (not the leading 128791). AutoLaser filename padding may keep
`c5 00 00` at header `0x1d`; our `OutFile::new` NULs that slot (checksum
follows). Stamp vendor header bytes to match the **whole XOR file**.

`0x20` flag (cut vs traverse) is still **INFERENCE**. Save/upload emit design
paths; **do not re-enable Start**. Vendor hatch fill can be replayed as `PathOp`;
KB scan fill uses isolated horizontal G1 → `80`/`a0`.

### Full two-layer writer

On `build_two_layer_job_out` / `build_layered_job_out` (Tzoutput body parity).
Canvas geometry: `build_job_out_from_canvas` / `build_save_out_from_gcode`.
KizamuBeam UI layers map **1:1** via `;KB_TW_LAYER=` (G-code from TopWisdom
`gcodeLines`) into N `PathLayer`s — same idea as GRBL/Ruida, as many as the
document has. Per-layer S/F → that layer’s `c0`/`c5` (not job-max bbox power).

`cd` / `e0 11` (8 bytes after `e0 11`), **Tzoutput-v2** (3 AutoLaser layers, 2026-12-13 America/Tijuana):

Work tab: Layer **2** blue Cut 30 % / 100; Layer **4** green En 20 % / 300; Layer **9** orange Cut 69 % / 50.

File order is **2, then 9, then 4** (both Cuts before Engrave). Orange 138 B inserted at the first `e2 02`; suffix after that is byte-identical to two-layer Tzoutput from its first follow-on. +X extent 72.612 → **141.277** mm; +Y still 128.791 mm.

| Work tab | 0-based id | `cd 01` | `e0 11` payload | Mode | `c5` 02/04 | `c0` 01/02 (unsigned 14-bit) |
|---|---|---|---|---|---|---|
| Layer 2 blue | `1` | `00` | `00 01 00 7f 00 00 00 00` | Cut | 100000 / 100000 | 3276 / 4915 (20 % / **30 %**) |
| Layer 9 orange | `8` | `00` | `00 08 00 00 00 66 00 7f` | Cut | **50000** / 100000 | 6881 / **11304** (42 % / **69 %**) |
| Layer 4 green | `3` | `02` | `00 03 00 00 00 7f 00 00` | En | 300000 / 300000 | 0 / 3276 (0 % / **20 %**) |

Rules **CONFIRMED** on this file (the old `2*i` / `2*i+1` emit-index guess is **wrong**):

- `e0 11` byte 1 = AutoLaser **0-based layer id** (UI Layer N → N−1).
- `7f` sits at bytes 3, 5, or 7 = rank of that id among **sorted unique** ids `{1,3,8}`.
- `cd 01` = `00` Cut / `02` Engrave (not the layer number). First-layer `cd` in the prefix stays `00` on these two files.
- Displayed Power is **`c0` id 02** as unsigned 14-bit (`69 %` = 11304 = `58 28`; bit 13 set — do not sign-extend).
- Layer 9 `e0 11` byte 5 `0x66` is **unexplained** (generic KB emit writes `00` there).
- Orange rectangle path is `80` + dummy `82` + four `a0` corner pairs (58 B), not a G1 polyline.

Save / upload use id + rank + Cut/En, and emit **Cuts before Engrave** (stable within
each group) so a job with layers 2, 4-En, 9 matches v2 file order 2, 9, 4. **Start
stays gated**; `build_centred_job_out` is not on Start.

**Gaps (do not pretend these are done):**

| Gap | Why |
|---|---|
| Hatch-from-SVG / closed fill | Inkscape SVG was `fill:none`; AutoLaser fill is a 50 µm scan + `80`/`a0`. **KB scan fill** (isolated horizontal G1) now emits that form. Arbitrary SVG closed-path raster still not AutoLaser-identical. |
| Axis-aligned rectangle as `80`/`a0` corners | Tzoutput-v2 orange uses that packing; KB still emits a polyline. |
| `e0 11` byte `0x66` on layer 9 | Present in vendor file; meaning unknown. |
| `0x20` flag | Cut vs traverse still INFERENCE. Canvas cut geom uses `flag20=true`. |
| Start | **Gated.** Do not fire. |

**Power / laser-on:** non-zero `c0` power slots and Start with S>0 are encoded to
match AutoLaser exports and are **assumed correct but untested live** — shop
machine has no chiller; do not pursue powered Start/cut (Funtimesgetfunner 2026-12-12
America/Tijuana).

**KizamuBeam extents:** `gcode_scaffold_extents_mm` prefers modal S>0 moves so a
GRBL-style return-to-origin does not inflate the centred scaffold; S=0 dry jobs
use all G0/G1 points.

## 5. Decoded reference file (annotated)

```
0000  e2 00 00 00 03 1a e2 01   magic, len=410, magic
0008  54 7a 6f 75 74 70 75 74   "Tzoutput"
0010  00 x 13                    null padding to 24 bytes
0020  e3 01 00 02 00 00 0c 7e 35   parameter block
0028  e3 01 01 02 00 00 07 2b 77   parameter block
0030  e3 01 00 02 7f 7f 73 01 4b   parameter block (7f 7f = 16383, full scale)
0038  e3 01 01 02 7f 7f 78 54 09   parameter block
0040  00 x 9                    padding
0049  e3 03 00 00 e0 12 00 3b 0e
0054  00 x ...
0090  dd 00 00 d1 11 d1 00 e0 05
0098  e0 0c ... e0 0e ... e0 04
00b0  01 00 01 00 00 0c 7e 35     repeated 0c 7e 35 / 07 2b 77 pairs
...
0136  c5 04 00 00 06 0d 20         vector move
013c  c0 01 19 4c                  corner 1
0142  c0 02 19 4c                  corner 2
0148  c0 08 00 00
014b  c0 03 00 00
014e  c0 15 19 4c                  corner 3
0154  c0 16 19 4c
015a  c0 17 19 4c
0160  c0 18 19 4c
0166  c0 04 01 00
0169  c0 05 00 00  c0 06 00 00  c0 09 00 00
0176  82 00 00  a0 00 ...
0188  a0 00 00 0c 7e 35  a0 00 00 07 2b 77
0198  a0 00 00 0c 7e 35
01a0  a0 00 00 ...
01a6  e2 02                        section end
01a8  e0 00 d0 e3 02 00            trailer
01ac  00 73                        checksum
```

## 6. Motion constants

From `tl_sim_param.json` (shipped with AutoLaser, used by `TLSim.dll`):

```json
axis_x:  max_speed 2000000, stop_speed 20000, max_acc 12000000,
         max_acc_acc 480000000, max_coor 100000000, um_per_pix 1000000000
axis_y:  max_speed 2000000, stop_speed 10000, max_acc 1200000,
         max_acc_acc 40000000,  max_coor 100000000, um_per_pix 1100000000
axis_z / axis_u / x2 / y2: as above with um_per_pix 1.2e9..1.6e9
work_param: idle_speed 400000, idle_acc 1200000, idle_acc_acc 60000000,
            min_acc 220000, speed_mode 1, speed_factor 200
```

These are the simulator's defaults, not necessarily the machine's configured
values — the controller holds its own. Treat as a starting point only.

---

## What is NOT yet known

- Live serial/USB streaming is in `WIRE-*.md` / the KizamuBeam driver (this file
  is the `.out` container + body).
- Names of `e0` ids; `e3 03` inner bytes; `dd` / body-`d1` / `cd`.
- Power/speed mapping vs layer S/F (need two-speed / two-power AutoLaser saves).
- Whether empty tail `0x80`/`0x82` become polylines on non-rect drawings.
- Whether the `0x2a` checksum seed is constant across firmware versions.

## Next verification steps

1. Draw a **known** shape (e.g. exactly 100 mm × 50 mm at a known origin) and
   diff its `.out` against the rectangle to solve the coordinate scale.
2. Draw the same shape with **two different speeds** to isolate the speed field
   in the `e3` blocks.
3. Draw the same shape with **two different powers**.
4. Diff the results to build an exact opcode table.

Each of these is a cheap, safe experiment: draw, save, hand over the file.
