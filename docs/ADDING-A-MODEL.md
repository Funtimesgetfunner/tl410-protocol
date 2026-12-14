# Adding / testing another TopWisdom MCU

Goal: contribute a **model profile** + smoke evidence for a different TopWisdom (or TZ) controller without rewriting the whole driver.

| | |
|---|---|
| Reference | [`../models/tl-410c.md`](../models/tl-410c.md) |
| Blank form | [`../models/_template.md`](../models/_template.md) |
| Architecture | [`ARCHITECTURE.md`](ARCHITECTURE.md) |
| Panel (TL-410C shop) | [`../PANEL-GUIDE.md`](../PANEL-GUIDE.md) · [`../PANEL-MENU.md`](../PANEL-MENU.md) |

---

## What you are testing

```mermaid
flowchart LR
  A[Capture transport] --> B[Motion smoke]
  B --> C[Origin / corners]
  C --> D[.out + panel Range]
  D --> E[Preset + profile]
```

Stay **laser-off** until you have a chiller / shop OK for tube-on. Panel **Range** with Laser On = **No** is the safe outline check ([`PANEL-GUIDE.md`](../PANEL-GUIDE.md)).

---

## Step 0 — Identify the board

1. Panel **Sys Info** / version strings (and any AutoLaser “controller type” label).
2. USB serial chip + Windows COM port (or Linux `/dev/tty…`).
3. Work area from the panel (mm).
4. Where the blue work-origin sits (front/back × left/right).

Create `models/<slug>.md` from the template and fill the header table.

---

## Step 1 — Transport capture (Required)

Prove how the PC talks to the board (AutoLaser USBPcap / proxy DLL / serial sniff):

| Record | TL-410C reference | Your board |
|---|---|---|
| Baud, data, stop, parity | 19200 8N1 | |
| TX XOR | `0x63` | |
| First connect bytes | `D1 09` keepalive | |
| Version read | `D4` id `0x2FF` | |

If baud ≠ 19200: note it boldly — KizamuBeam currently **forces 19200** for `fw=topwisdom` (safe for TL-410C). Supporting another baud is a small Rust change in `machine_connect`.

Tools: `tl410-protocol/tw-probe` (on a free COM), captures as `CAPTURE-*.md` or `models/<slug>/`.

Wire depth: [`../WIRE-online.md`](../WIRE-online.md) · [`../WIRE-serial.md`](../WIRE-serial.md).

---

## Step 2 — Position + origin (Required)

1. Read position (`D1 12` / Session `read_position`) — compare to panel X/Y.
2. Set KB device **Maschinennullpunkt** (`ruidaOrigin`) to the panel work-origin corner.
3. Click bed corners in Move; confirm IRL matches KB (not 180° flipped).

| Symptom | Likely fix |
|---|---|
| Top-left KB ↔ bottom-right IRL | Wrong origin (try `top-right` ↔ `bottom-left`, etc.) |
| Only X or only Y wrong | Axis sign / jog byte — capture AutoLaser jog |

Call chain: [`ARCHITECTURE.md`](ARCHITECTURE.md) §B / §C.

---

## Step 3 — Motion smoke (Required)

Laser off. Prefer `tw-probe` or KB Move with tube disabled.

| Test | Pass criteria |
|---|---|
| Rel jog X ±1 mm | Panel ΔX ≈ command; pad direction matches KB |
| Rel jog Y ±1 mm | Same for Y (find axis byte if silent) |
| Abs goto +2/+2 mm | Settles near target |
| Stop during abs | Motion aborts |
| Home / `$H` | Gantry → wire work origin (0,0 on panel) |
| Soft reset `$X` | TX OK; note alarm behavior if any |

**Never** enable machine limit-seek Home until that opcode is proven safe on *your* mechanics.

Call chains: [`ARCHITECTURE.md`](ARCHITECTURE.md) §C / §D / §E.

---

## Step 4 — Job file smoke (Required for upload/Start path)

1. KB **Save `.out`** or **In Steuerung speichern** (upload-only).
2. On panel: select file → **Range**, Laser On = **No** ([PANEL-GUIDE](../PANEL-GUIDE.md)).
3. Range walks the **±e3 extents box only** (vendor path files too — 2026-12-13).
   Confirm paths via LCD preview / KB **Kontur**, not Range. Save/upload should
   still emit polylines/hatch for cut/preview (Start gated).

Powered **Start** only with shop approval — record as a separate “tube-on” section.

Format notes: [`../FORMAT-out.md`](../FORMAT-out.md). Call chain: [`ARCHITECTURE.md`](ARCHITECTURE.md) §F.

---

## Step 5 — Ship the model record

1. Complete `models/<slug>.md` (especially **Diff vs TL-410C**).
2. Add a row to [`../models/README.md`](../models/README.md).
3. Add preset JSON under `kizamubeam-src/presets/devices/generic/topwisdom-<slug>.json` (see template §7).
4. If baud / axis bytes / XOR differ: patch Rust with a clear constant or config + unit test from capture bytes (driver tree — separate ownership).
5. Link captures; update [`../STATUS.md`](../STATUS.md) only for facts you proved.

### Do / don’t

| Do | Don’t |
|---|---|
| Separate CONFIRMED vs guess in the profile | Invent opcodes “because AutoLaser has a button” |
| Keep laser-off smokes first | Assume eth path works because serial does |
| Reuse `fw: topwisdom` until a real fork appears | Fork a new firmware id for bed size alone |
| Document panel menu quirks in a model-specific note | Overwrite TL-410C PANEL-GUIDE as if universal |

---

## Code touch map (when defaults differ)

| Difference | Where to look |
|---|---|
| Bed / origin / dtr / upload name | Preset JSON + Devices UI (`ruidaOrigin`) |
| Baud | `src-tauri/src/machine.rs` (`machine_connect` TopWisdom branch) |
| XOR key | `topwisdom_wire::XOR_KEY_DEFAULT` / Session `with_xor_key` |
| Jog axis bytes | `Session::step_x_um` / `step_y_um` / `encode_axis_step` |
| Abs / Home / reset | `topwisdom_machine::handle_line`, `Session::cmd_0x2c`, `soft_reset` |
| `.out` + Start-tail | `topwisdom_body::build_*`, `Session::send_out_file*`, `append_start_tail` |

Shared diagrams: [`ARCHITECTURE.md`](ARCHITECTURE.md).
