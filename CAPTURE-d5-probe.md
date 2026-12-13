# D5 (cmd 9) live smoke — 2026-12-12 ~9:50–10:00 PM America/Tijuana

COM3 @ 19200 8N1, XOR TX `0x63`, RX plaintext. Tube OFF.

## Codec (unit-tested)

`encode_cmd9_d5` / `Session::cmd9_d5` match `FUN_18000a460` and the capture frame:

| | |
|---|---|
| logical | `D5` \| mode \| five 35-bit ints \| four 14-bit speeds |
| capture | `d5 00` + fields `[0, 310295, 0, 115068, 200000]` + speeds 2000/3000/2000/3000 |
| speed | `((v/100)*16384)/100` clamp `0x3fff` as 2×7 → wire `3276/4915` (`19 4c` / `26 33`) |

Round-trip test: `cmd9_d5_matches_capture`.

`encode_cmd_0x2b` / `Session::cmd_0x2b` match `FUN_18000aa20` (31 bytes: `C5 02` + lead 35-bit + four `C0` speed tags + trailing `D2`).

## Live D5 motion (this worker)

Start after other RE had already dragged the gantry to the origin (`x≈0.608 y≈0.303`).

| Trial | fields / speeds | Δx | Δy | Notes |
|---|---|---|---|---|
| abs f3=Y+300, f1=cur X, speeds 2000/3000 | `[0,608,0,603,200000]` | ~0 | 0 | no move |
| rel f3=+300 keep X | `[0,608,0,300,200000]` | 0 | 0 | no move |
| **rel f3=−300 keep X** | `[0,608,0,-300,200000]` | ~0 | **−298** | **Y HIT** `0.303→0.004 mm` |
| later +f3 300/2000/5000, speeds 2000/3000 | hold X | 0 | 0 | +Y silent at/near 0 |
| **speeds=[0,0,0,0]** f1=cur X f3=+2000 | `[0,209434,0,2000,200000]` | **+209430** | **+2000** | relative **add** both axes |

**D5 Y path (observed):** cmd 9 / `D5` **field3**, signed µm. One-way −300 with capture speeds from y≈0.3 mm. Zero speeds treats field1 as **relative X** and field3 as **relative Y** (do **not** put current X in field1 with speeds=0 — it doubles X).

Non-zero capture speeds did **not** produce +Y in this session (soft-limit at wire Y≈0, or +direction unused). Undo via capture-shaped “hold” (`field3=old Y`) did **not** restore; Y stayed ~0 until a later D2 Y step.

## cmd 0x2B (this worker)

Compact axis sweep skip `0x02`/`0x03`, delta +300 µm, `param0=0`:

| axis | Δx | Δy |
|---|---|---|
| `0x01` | **−304** | 0 | X alias when `param0=0` |
| `0x04` `0x05` `0x12` `0x22` `0x31` | 0 | 0 |

No Y from 0x2B in this pass. (`param0=0` + axis `0x01` yanks X; D2 Y needs **`param0=0x01`**.)

## D2 Y (separate RE, same night)

Off-corner: **`D2 param0=0x01 axis=0x01`** relative µm, +300 → Δy≈+294. Codec: `STEP_AXIS_Y=Some(0x01)`, `STEP_PARAM0_Y=0x01`. This worker re-confirmed at origin: `step_y_um(+2000)` → **y 0.000 → 1.998 mm**. Near wire (0,0) Y still moves with this D2 pair.

## RESULT

- **Y found?** Yes.
- **Primary jog path:** D2 **`param0=0x01`, axis `0x01`** (relative µm).
- **D5 path:** field3 signed µm; confirmed −Y with capture speeds; +Y seen only with **speeds=0** (and then field1 is also relative X).
- **0x2B:** no Y; axis `0x01`/`param0=0` is X.
- **Final park:** **x=209.434 mm, y=1.998 mm** (D2 X `0x02` + D2 Y `0x01`/`param0=1`).
