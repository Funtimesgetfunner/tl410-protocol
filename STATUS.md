# TL-410C driver — status

Target: an open-source TopWisdom TL-410C driver integrated into KizamuBeam.
Laser/COM: **msi** COM3 (user `Funtimesgetfunner`) — msi is connected to the laser. AutoLaser CAD copy: `E:\autolaser\rea-work\Autolaser\` on DESKTOP-9NLC4RM. Workspace: `E:\autolaser\rea-work`. Do **not** steal msi COM3 from the smoke worker.

**Test suite: 101 passing** in `kizamubeam-core` (`cargo test -p kizamubeam-core`: 83 lib + 7 parity + 1 filename + 10 `topwisdom_out` container).

---

## Done and verified against ground truth

### 1. `.out` container — **cracked, byte-identical round-trip**

| Element | Value | Evidence |
|---|---|---|
| Obfuscation | XOR `0x63` over the whole file | verified |
| Magic | `0xe2` at offsets 0 and 6 | verified |
| Length field | 28 bits / four 7-bit digits; `total - 0x14` | 410 + 20 = 430 ✓ |
| Header | 32 bytes (8 prefix + 24 filename) | verified |
| Filename | ASCII, NUL padded | `"Tzoutput"` ✓ |
| Trailer | `e3 02`, excluded from checksum | verified |
| Checksum | XOR accumulator, seed `0x2a`, over `[0x14 : total-0x18]` | `0x0073` ✓ |

Decoding the real file and re-encoding reproduces **all 430 bytes and the same
SHA-256**. This is the proof that the container is fully understood.

- Rust: `core/src/topwisdom.rs`
- Tests: `core/tests/topwisdom_out.rs` (10)
- Fixture: `core/tests/fixtures/topwisdom/rectangle.out`

### 2. Coordinate scale — **calibrated against a known drawing**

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

### 3. Record structures — **byte-exact against the reference**

| Form | Size | Layout | Example from the real file |
|---|---|---|---|
| parameter | 4 | `op id vhi vlo` (14-bit) | `c0 01 19 4c` → param 1 = 3276 |
| feed | 7 | `c5 sub v[5]` (35-bit) | `c5 04 00 00 06 0d 20` → 100 mm |
| offset | 6 | `a0 v[5]` (35-bit) | `a0 00 00 0c 7e 35` → 212789 |

Rust builders reproduce these byte sequences exactly (11 unit tests).

`3276` recurs for params 1, 2, 21, 22, 23, 24 and equals `0x3FFF/5` — i.e. **20 %
of full scale**, consistent with a power setting.

- Rust: `core/src/topwisdom_body.rs` (11 tests)

### 4. Move opcodes — **from SendData RE** (decompile not published)

`0x80` both axes 35-bit · `0x81` both 14-bit · `0x82` X only · `0x83` Y only ·
`0xa0` flagged 35-bit. Low two bits select the packing; `0x40` is a flag bit
(`0x80|0x40 = 0xc0`, which is why a flagged move collides with the parameter
opcode).

---

## Live wire — capture progress (2026-12-12)

| Fact | Evidence |
|---|---|
| COM3 FTDI @ **19200 8N1**, XOR TX **`0x63`**, RX **plaintext** | proxy `tzproxy.log` |
| Connect: `D1 09` (`B2 6A`) then `D4` reads — no reply to keepalive alone | `CAPTURE-connect-2026-12-12.md` |
| Position cmd 5: `D1 12` → µm (e.g. 569.050 / 68.202 mm) | same log |
| Axis Control = cmd **`0x2A`**: ids `0x221`…`0x261` | decompile + Axis Control poll |
| Version: `D4 00` id `0x2FF` → ASCII | connect capture |

Rust codec: `kizamubeam-src/src-tauri/core/src/topwisdom_wire.rs` (unit-tested against capture bytes).
Live probe: `tl410-protocol/tools/probe_live.py` — **ran successfully on COM3** (2026-12-12 ~9:16 PM America/Tijuana):

- version `V.L017.104` / `TZD_L017.TFL`
- `D1 12` → **210.437 / 187.969 mm**
- Axis `0x221`/`0x231` match that X/Y → **A=X, B=Y confirmed**

**TFL analysis (docs only):** [`FIRMWARE-tfl.md`](FIRMWARE-tfl.md) — `V.L017.110` container / XOR `0xAB` notes. **No** `.TFL` binary, full string table, or decoded dumps in git (copyright).

KizamuBeam session API:

- core: `topwisdom_wire.rs` + `topwisdom_session.rs` (scripted unit tests)
- tauri: `topwisdom_link.rs` commands `topwisdom_connect` / `_position` / `_axes` / `_disconnect`
- live smoke: `tl410-protocol/tw-probe` on COM3 → connect/position/axes OK
- **Session X step is live** (`Session::axis_step` / `step_x_um`, D2 axis `0x02`)
- connect params `0x26`/`0x36` = **700000/500000** µm (bed 700×500 mm)

Preference: drive next safe step; ask only for gantry motion, risky/destructive work, or a real fork; ask once before jog capture.

### Jog / motion (2026-12-12 evening America/Tijuana)

- Axis Control step = cmd **`0x24`** / `D2` (not cmd 7). X relative axis byte **`0x02`**. Capture: `CAPTURE-jog-1mm-2026-12-12.md`.
- Codec: `encode_axis_step`, `encode_cmd6_xy`, `encode_cmd7_xy`, `Session::axis_step` / `cmd6_xy` / `cmd7_xy`. Cmd 9 `D5` + cmd `0x2B` encoders exist in `topwisdom_wire.rs` (not proven as Y).
- Panel **origin is configurable** (not fixed top-right) → UI ± vs wire sign is machine-setup dependent.
- **D2 hunt failed for Y.** `hunt_y` skipped `0x02`/`0x03` over `0x00..=0x40` × param0 `{0,1}`; no ΔY. UI “Y±” capture still sent axis `0x02` and moved X. cmd7 `0x83` got no motion/ack.
- Avoid D2 axis **`0x03`** (unsafe/unexpected X travel).
- **Panel coords match wire:** panel X/Y equals `D1 12` / Axis Control poll (µm). Example after panel moves: **x≈209.4 / y≈171.776**.
- **D5 live (2026-12-12 night):** packing confirmed; **X can move**, **Y silent** across field/mode sweeps. D2 Y byte still unknown through `0x00`–`0x7E` (skip `0x03`). See `CAPTURE-d5-probe.md`.
- **Blocked on IRL:** panel Y alive check + true AutoLaser Y (`IRL-TEST-LIST.md`).

### Still open on wire

**Usable driver (laser-off):** firmware `topwisdom` — serial @ 19200 on **msi** COM3 (FTDI). MPos poll; Move relative `$J` = D2 (X/`0x02`, Y/`0x01`+`param0=1`). **Absolute Move / Frame** = OnlineOperate **`0x2C`/`0x85`** work µm — `(0,0)` and **non-zero XY live-proven** (`probe_abs_2c` +2/+2 mm HIT). **Start/Job** stays **disabled** / store-only (no live fire). **Stop/Pause/Resume** = `D1 01`/`02`/`03`. **Home `$H`** = same `0x2C`/`0x85`+(0,0). Host e-stop = Stop/`D1 01`. **Panel LCD:** host OnlineOperate moves update wire/`D1 12` (KB MPos) but the physical LCD paints only on panel key UI — no RE refresh opcode; post-move host re-poll + no-op `0x84` tick do not claim LCD sync.

**LightBurn Home TX (2026-12-20 America/Tijuana, Funtimesgetfunner):** KH-7050 / TL-410C, LightBurn **2.0.05**, COM3, 19200 8N1, XOR `0x63`. Frida **TX only** (32 TX, 0 RX). Home burst twice: `C5`/`C0` setup + **`0x85`+(0,0)**. Gantry reached 0/0 after the second burst. C0 payloads in that capture are **`00 00`**; KizamuBeam ungated `0x85` at speed 100% packs **`7f 7f`**. Record both — this capture does **not** prove speed 0 vs an unclamped 100% pack. Post-Home TX: `d1 44 00`, `d1 62`, `d4` position reads, then `d1 43` / `d1 45`. **RX / completion replies not captured.** Note: [`CAPTURE-lb-home-2026-12-20.md`](CAPTURE-lb-home-2026-12-20.md).

**LightBurn command-list TX (2026-12-20 America/Tijuana, Funtimesgetfunner):** MSI decode, XOR `0x63`, **98 TX**, **0 RX**. No new top-level opcode. 10 mm jogs at 5 mm/s were 12 absolute `0x85` moves (`C5` 5000 µm/s), not `D2`. Go to X69 Y42 used `0x85` at 69000 / 42000 µm. Stop TX: `D1 01` plus `CE`. Home twice matched the Home capture. Likely Go to Origin: `0x85` to 0.004 / 0.002 mm. `D1 02` not seen. New unknown TX: `D1 40 00`, `D1 41 00`, `D1 42 00`, `D1 60`, and `D4` ids `0x222` / `0x232` before the last move. **RX not captured.** Note: [`CAPTURE-lb-commands-2026-12-20.md`](CAPTURE-lb-commands-2026-12-20.md).

**LightBurn circle Frame TX (2026-12-20 America/Tijuana, Funtimesgetfunner):** XOR `0x63`, **TX only**, **RX 0**. No new top-level opcode. Frame used absolute `0x85` moves at 5 mm/s. Complete circle loops: 64 unique points, radius about 36.311 mm. Nonzero chords about 3.484 to 3.717 mm. Max sagitta 0.0476 mm, within LightBurn Curve Tolerance 0.050 mm. One repeated vertex made a 0.000 mm chord. One later stream was a bounding box, corners about 263.849 / 336.461 by 94.822 / 167.434 mm, not a circle. Pause `D1 02` was not present. LightBurn did not allow Pause. Stop `D1 01` appeared twice, plus `CE`. Note: [`CAPTURE-lb-frame-2026-12-20.md`](CAPTURE-lb-frame-2026-12-20.md).

**`E1 00` and `E1 01` banned (live, 2026-12-13 America/Tijuana, msi COM3):**
- ~11:16: `E1 01` → `D1 12` **0-byte**; `D1 03` writes failed; probe hung.
- Second smoke (no `E1 01`): **`E1 00`** also → `D1 12` **0-byte**; **later Connects FAIL**.
**Do not send `E1 00`/`E1 01` from KizamuBeam** (codec/tests only). **Do not send recovery opcodes.** See `WIRE-online.md`.

**Panel after that smoke (IRL, ~11:18 America/Tijuana):** LCD **`Laser 1 err`**. Treat as Laser 1 protection/alarm left by the stall. **Do not try extra opcodes to clear it.** Recovery unknown — possible panel Cooling Check / WP / power cycle only (Funtimesgetfunner). Start **gated**.

### Safety constraint (Funtimesgetfunner, 2026-12-12 America/Tijuana)

**Machine has no chiller. Do not pursue live Start/cut or tube-on fire.**
Non-zero power (`c0` / S→14-bit), panel Pulse, and Start-tail DSP cut behaviour are
**assumed correct from AutoLaser RE and documented as untested**. Softwaresmoke /
KB Start with S=0 proves transfer + Range geometry only — not a cut.

**Live (America/Tijuana):** first minimal SMOKE blank; scaffold 10 mm SMOKE (430 B) → **panel preview square OK**; Funtimesgetfunner: **panel Range walks the SMOKE square** (on that scaffold the extents box and the outline are the same rectangle) — extents geometry **live-validated** (laser off). The 2016 manual calls Range **run scale**, not the contour. Y+1 mm OK later. Driver: `build_centred_job_out` in `run_job` (**no** `0x80`–`0x83` polyline injection).

**Panel Range = extents always (2026-12-13 America/Tijuana):** Funtimesgetfunner Ranged vendor
**`Tzoutput.OUT`** (preview: circle + square + red triangle). Head drew only the
**work-area rectangle** — same as KB circle/triangle Saves that already had
`0xa1` paths. Conclusion: TL-410 **Range = ±`e3 01` frame**, not path outline.
Not a Save-path failure for Range. Path proof = LCD preview / KB **Kontur**
(Start still gated). Keep Rel14 polyline subdivision for triangle Abs encoding.

**Done recently:** Devices/Move/Wizard TW UX; extents S>0; Save/Import `.out`; upload-only; **abs Move/Frame via `0x2C`/`0x85`** (AutoLaser Axis; rel pad still D2); build host DESKTOP-9NLC4RM; fire/laser-on **assumed OK, untested**.

### KizamuBeam TopWisdom workflow checklist (software / laser-off)

| UX (match GRBL/Ruida) | Status |
|---|---|
| Devices: preset + serial @ 19200, hide GRBL baud/net/fire/homeOnConnect | **done** |
| Connect (COM, DTR, no GRBL home) | **done** (Rust forces 19200) |
| Move: relative `$J`→D2; abs G0/click/selection→`0x2C`/`0x85`; Home `$H`; no hold-jog | **done** (abs non-zero **live HIT** msi COM3) |
| Laser: Frame/Contour laser-off via abs `0x2C` (densify+stream; IRL stairs OK) | **done** (good-enough; no more densify) |
| Frame prep: skip GRBL `$$`/Marlin `M400` fence on TW (use D1 12 MPos) | **done** |
| Laser: Start → `.out` + Start-tail (S from job; cut **untested**) | **done** software |
| Laser: Save `.out` / Import `.out` | **done** |
| Laser: In Steuerung speichern (upload, no Start) | **done** |
| Stop mid-transfer / Pause / Resume | **done** |
| Setup Wizard TW path | **done** |
| Hide Starten-ab / Job-Ursprung (no effect on `.out`); don’t block Start on wpos | **done** |
| Soft-reset `$X` / Entsperren → `0x4D`/`D6` (复位); Move busy + F→speed% | **done** (TX live OK; alarm-clear untested) |
| Stop mid abs Home/Move settle (poll rx); Frame uses G1 `F`→speed% | **done** |
| GRBL-shaped `ok`/`error` after Line (macros work); TW macro presets; job-graph warn | **done** |
| Macro long-timeout for abs `G0`/`G1`/`$X` (0x2C settle) | **done** |
| Bed↔wire origin (`ruidaOrigin`, default top-right) for Move/Frame/jog/MPos | **done** (device bed + reconnect tip; reinstall) |
| Testfeuer / powered Start live | **deferred** (no chiller) |
| Eth job path | **unused** (serial only) |
| Proxy DLL restore on msi | **docs only** until Funtimesgetfunner asks |

**Chaining (software):** laser-off GRBL/Ruida parity closed for clear gaps; stand by. No powered Start unless Funtimesgetfunner scopes it.

**Build host:** DESKTOP-9NLC4RM (`E:\autolaser\rea-work`) — see `BUILD-HOST.md`. **msi = COM3 hardware.** AutoLaser CAD on DESKTOP under `Autolaser\`. **Smoke worker owns msi COM3** while TPR-10 is in progress — do not steal the port.

### Laser-off opcode smoke (TPR-10)

Suite: `tw-probe` bin **`smoke_opcodes`** · write-up [`SMOKE-OPCODES.md`](SMOKE-OPCODES.md).
Hard skips: Start/cut with power, Pulse, Range Laser On, non-zero `c0`, `0x2B`/`D2 0x03`, **all `E1`**. Suite exits if `D1 12` dies.

| Opcode | Automated | IRL still needed |
|---|---|---|
| `D1 01/02/03` mid laser-off `0x2C` | TX + MPos/CE | Same during a **cut** (no chiller → skip) |
| `$X` `0x4D`/`D6` | TX + idle MPos/CE | Alarm-clear when panel shows an alarm |
| All `E1` | **not TX** | `00`/`01` wedged; others unsmoked |
| Cmd 7 `0x82`/`0x83` | Dual +1000 X; Y ±1 | Scale if no Δ |
| `D5` field1/3 rel | ±300 µm | Full mode map |
| `CE` aux/35-bit | Samples | Map to Idle/Run (DLL has no enum) |
| `D4` ids | Read-only known set | Names beyond Axis A–E / bed |
| `D1 71`–`74` | TX + MPos | UI mapping |
| XOR `0x63` vs `0xAA` | `D1 12` under AA, restore 63 | `SetMainFramWnd(...,1)` |

Powered Start / Pulse / Range Laser On / non-zero PWM: **assumed OK, untested**.

### Start disabled until real `.out` paths (TPR-9)

KizamuBeam TopWisdom **Start is disabled** (UI + Rust). Frame / Range / motion /
“In Steuerung speichern” (upload without Start-tail) remain.

**Breakthrough (fixtures on disk, 2026-12-13):** AutoLaser **rectangle / square
exports are extents-only**. `reskin_rect_scaffold(rectangle.out → 69×69)` is
**byte-identical** to AutoLaser `square69.out` body (no `0x80`–`0x83` path moves).
So for axis-aligned rectangles, “path encoding” **is** the ±`e3 01` extents +
opaque scaffold — our builder already matches vendor files for that class.

**Why Start stays off:** no live fire (no chiller). Save / upload already emit
design paths (`build_save_out_from_gcode`). Upload is **store-only**
(`;KB_TW_UPLOAD=1`). Start-tail `E1 04 D1 00` stays refused.
`build_centred_job_out` is not on Start. Laser-off opcode map:
[`LASER-OFF-OPCODES.md`](LASER-OFF-OPCODES.md).

**Circles going forward:** **192** chords (`0xa1` Rel14 ring).

**Sample in (2026-12-13 10:42 America/Tijuana):** AutoLaser **circle+triangle**
`.out` (21697 B) + SVG in `ground-truth/circle-triangle/`. Path opcodes are
real (`0xa1` relative circle ≈192 pts; layer B `0x81`/`0xa2` + `0x80`/`0xa0`). Going forward, circles stay **192** chords.
Per-layer `c5`/`c0` differ from rect (100000 @ 20/30 % vs 300000 @ 0/20 %).
See `FORMAT-out.md` §4F.

**Two-layer writer:** `build_two_layer_job_out` — vendor **body byte-identical**
(headers + circle path + layer-B table + triangle/fill). XOR file matches after
stamping AutoLaser filename padding `c5 00 00`.

**Canvas geom (no Tzoutput clone):** `build_job_out_from_canvas` /
`build_save_out_from_gcode`. Save `.out` and upload (`;KB_TW_UPLOAD=1`) emit
**N KizamuBeam layers** 1:1 (`;KB_TW_LAYER=`, per-layer S/F). Start **gated**;
`build_centred_job_out` is not on the Start path.

**`cd` / `e0 11`:** Tzoutput-v2 (3 layers) **refutes** emit-index `2*i`. Byte 1 is
AutoLaser 0-based id (UI 2/4/9 → 1/3/8); `cd` is Cut=`00` / En=`02`; `7f` rank
in sorted ids. Isolated horizontal G1 scan fill → `80`/`a0` hatch; SVG closed-path
raster still a gap. See FORMAT-out §4F.

**Layer order:** Tzoutput-v2 writes **Cuts before Engrave**, not Work-tab / layer-number
order (2, 4, 9 → file **2, 9, 4**). Save/upload now stable-partitions the same way
(`cd 00` then `cd 02`). `e0 11` rank still uses sorted unique ids, not file order.
Start **gated**.

**Start hazard (keep gated):** if Start were re-enabled on `build_centred_job_out`
(rectangle scaffold + max layer power), a tube-on Start would cut a **full-power
extents rectangle**, not the design. Save/upload already use path emit
(`build_save_out_from_gcode`).

**Contour (2026-12-13 America/Tijuana, IRL on `b710318`):** densify ≤0.8 mm +
mid-stream `0x2C` fire made Contour **smoother but still stairs**. Cyrus: **skip
further smoothness** — Contour is **good-enough**; do **not** idle on densify.
Path proof stays LCD preview / Contour / eventual Start (gated).

**Contour densify going forward:** **2.0 mm** for laser-off PRs and the laser-on
test branch. Circles stay **192** chords.

**KB Save path proof (circle+triangle, 2026-12-13 ~14:25 America/Tijuana):**
emitted `ground-truth/circle-triangle/kb-circle-triangle-save.out` via
`emit_kb_circle_triangle_tz` (Tzoutput placement). Dump
`tools/dump_kb_vs_tzoutput_paths.py` vs vendor `Tzoutput.out`:

| Check | Result |
|---|---|
| Extents ±`e3` | **PASS** 72.612×128.791 mm identical |
| Layer A circle | **PASS** `80`+`82` + **192×`a1`** (chord phase ≠ vendor; packing OK) |
| Layer B outline | **PASS** line-style **`81`/`a2`** (not circle `a1`) |
| `c5` speeds | **PASS** 100000 + 300000 µm/s family |
| Hatch `a0` | **GAP** vendor ~870 vs KB sample/outline (SVG `fill:none`) |
| Start | **gated** — Save-only; no ungating without Cyrus OK (incl. 0% Start) |

**Panel LCD Save layout (2026-12-13 ~14:40 America/Tijuana):** blank KB
`KIZAMU.out` (61×`81`, no `c5` pad) vs USB Tzoutput oval OK. **Fixed KIZAMU LCD
showed circle** — locked into KB Save emit:

| Lock | Value |
|---|---|
| Path | Cut-flagged **`a1`/`a2`** (G-code polylines `flag20=true`) |
| First `e0 11` | **all zeros** |
| Filename pad | AutoLaser **`c5 00 00`** at plain `0x1d` (`OutFile::new`) |
| Fixtures | `KIZAMU-lcd.out` + `KIZAMU-lcd-circle-triangle.out` |
| msi staging | `upload-staging\KIZAMU-lcd*.out` (store-only re-upload) |

Start **gated**. Contour densify stays parked.

**KB Save vs Tzoutput gaps still open (path encode):** vendor hatch `80`/`a0` fill
density (~870 segs); optional triangle edge densification byte-identity; `c0`
1‑LSB rounding (3277 vs 3276). Rel14 long-edge Abs→compact **done**.

Optional extra **file-only** AutoLaser saves (no Start/cut) — drop on msi
`kizamubeam-tl410\` or USB; we auto-COM3 upload when useful:

| Ask | Why |
|---|---|
| Rectangle **100×50 mm** | Distinct-axis extents parity (rect = extents-only is OK) |
| **Same** closed shape @ **two speeds** (two files) | Isolate `c5` feed vs geometry |
| **Same** closed shape @ **two powers** (two files) | Isolate `c0` power encoding |
| Solo **circle** or **triangle** (if not already in Tzoutput) | One-layer path packing without hatch noise |

Vendor `SendData.dll` decompile / proxy DLL artifacts are **not published** here
(scrubbed from the tree and history).

## Not done

### Live wire protocol — RE notes + first captures in; driver incomplete

| Doc | Coverage |
|---|---|
| `WIRE-serial.md` | **19200 8N1**; connect `D1 09` → wire `B2 6A` under XOR `0x63`; no `ccEccU` |
| `WIRE-framing.md` | Opcode record stream; eth 50-byte header; RX does **not** un-XOR; no transport checksum |
| `WIRE-online.md` | Full `TZ_OnlineOperate` table; cmd9 `D5` layout; E1 short cmds; Axis Control=`0x2A`/`0x24` |
| `WIRE-transfer.md` | Eth job: 1024-byte chunks + 50-byte header, ack-before-next; no proven start-job |
| `TRANSFER-sketch.md` | Encode stubs for serial/eth file chunks + optional `E1 04 D1 00`; OnlineOperate does **not** send `.out` |

### Body config blocks — framed, ids unnamed

394-byte AutoLaser rect/square body is **sequentially delimited** (`walk_rect_scaffold_body`,
48 records; `FORMAT-out.md` §4E). `e3 03` is a 67-byte blob; `e0` sizes are
pinned; tail `0x80`/`0x82` are **all-zero** (not art). Semantic names of `e0`
ids / `dd`/`cd` still need speed/power/circle samples. Job path still clones
the vendor scaffold via `reskin_rect_scaffold`.

---

## Next experiments (cheap, safe, each one closes a gap)

Prefer **file-only** AutoLaser exports (draw → save → hand over). **No powered
Start/cut** (no chiller). Laser-off jog/Range already proven.

1. **Known geometry** — a rectangle of exactly 100 × 50 mm at a known origin.
   Diff against the current rectangle to confirm the coordinate mapping and
   isolate where geometry lives (no `0x80`–`0x83` moves appeared in the
   reference, so it must be encoded another way).
2. **Speed sweep** — same shape, two clearly different speeds (file compare only).
3. **Power sweep** — same shape, two clearly different powers (file compare only;
   confirms `3276` ≈ 20% — **do not** live-cut to validate).
4. **Second shape** — circle or triangle, to see how curves are represented.

With 1–3 the encoder can likely be completed and verified by having AutoLaser
*open* a file we wrote — a closed loop requiring no live protocol / no tube.

## Then

For the transport layer, in preference order:

1. **Hook `SendData.dll`** in a live AutoLaser session — log the actual bytes.
   Ground truth without needing to reverse the framing.
2. Finish the static analysis of `TzStCommThrd_2` / `GetMsgAnswer`.
3. USBPcap plus a reboot.

---

## Reproduce

```powershell
cd E:\autolaser\rea-work
.\.venv\Scripts\python.exe tl410-protocol\tools\out_format.py    # container proof

cd E:\autolaser\rea-work\kizamubeam-src\src-tauri\core
$env:USERPROFILE\.cargo\bin\cargo.exe test                       # 38 tests
```
