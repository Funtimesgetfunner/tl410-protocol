# Laser-off opcode map — TL-410C

Shop map for **connect, status, jog, move, frame, stop**. Tube **off**. No COM3 Start. No flash.

Author: **Funtimesgetfunner**. America/Tijuana, 2026-12-19.

Logical bytes below are **before** TX XOR `0x63`. RX is plaintext. Serial **19200 8N1**, DTR on. Detail and captures: [`WIRE-online.md`](WIRE-online.md), [`WIRE-serial.md`](WIRE-serial.md), [`SMOKE-OPCODES.md`](SMOKE-OPCODES.md), [`models/tl-410c.md`](models/tl-410c.md).

**Start / Job stays off.** Store-only upload (`;KB_TW_UPLOAD=1`, no Start-tail) remains. Start-tail `E1 04 D1 00` is documented and **not** sent. Shop unit has **no chiller**.

## Allowed laser-off actions

| Action | Logical TX | Notes | Live |
|---|---|---|---|
| **Connect** | `D1 09` then `D4 00 00 26` / `D4 00 00 36` / `D4 00 05 7F` | Keepalive `D1 09` has **no** reply. Success is the `D4` reads: bed 700000/500000 µm, version `V.L017.104`. Teardown `D1 0A`. | yes |
| **Status / MPos** | `D1 12` | Reply 12 B: X then Y, 35-bit µm. Panel LCD matches wire. Host OnlineOperate does **not** paint the physical LCD. | yes |
| **Status word** | `CE` | Reply `CE` + aux + 35-bit. DLL has **no** Idle/Run enum. Not a substitute for `D1 12`. | layout yes; enum open |
| **Jog (relative)** | `D2` + param0 + axis + 35-bit µm (`0x24`) | X axis **`0x02`**. Y axis **`0x01`** + `param0=1`. Prefer D2 over `D5` / cmd 7. | yes |
| **Move (absolute)** | `0x2C` → `0x85` + X µm + Y µm + speed% | Work µm. `(0,0)` and non-zero XY live-proven. Home `$H` is the same opcode at wire `(0,0)`. | yes |
| **Frame** | repeated laser-off `0x2C`/`0x85` | Walk the job extents / contour with tube off. Panel **Range** is the `±e3 01` scale box, not this stream. | yes (laser-off) |
| **Stop** | `D1 01` | Host Stop. Host e-stop is this same byte. | yes (laser-off) |
| **Pause / Resume** | `D1 02` / `D1 03` | Laser-off mid-`0x2C` TX proven. Cut-time effect uncaptured. | TX yes |
| **Soft reset** | `D6` + five zeros (`$X`) | TX OK; alarm-clear untested. | TX yes |

## Start stays store-only / off

| Path | Status |
|---|---|
| Save `.out` on disk | allowed (file only) |
| Upload / “In Steuerung speichern” | **store-only** — no Start-tail |
| Start / Job | **disabled** |
| Start-tail `E1 04 D1 00` | documented; **do not TX** |
| Pulse, Range Laser On=Yes, non-zero `c0` | **do not TX** |

## Do not send

| Bytes / cmd | Why |
|---|---|
| All `E1` (`00`/`01`/`03`/`04`/`08`/`09`/`0F`) | `E1 00` / `E1 01` wedged `D1 12`; others unsmoked |
| D2 axis **`0x03`** | unexpected X travel |
| `0x2B` / `机器原点` | unsafe / unwired |
| Cmd 7 `0x80`–`0x83` as jog | Axis Control live step used **D2**, not cmd 7 |
| Recovery opcodes for LCD `Laser 1 err` | IRL clear unknown |

## Circles — 64 chords going forward

| Source | Circle packing |
|---|---|
| AutoLaser `Tzoutput.out` (historical) | ≈ **192** × `0xa1` after `0x80`/`0x82` |
| Earlier KB Save fixtures (historical) | **192** × `0xa1` (later driver experiment used **128**) |
| **KB / protocol going forward** | **64** chords (`0xa1` Rel14 ring, close on start) |

Vendor and old KB dumps that count 192 stay valid as **captures**. New Save/upload docs and encoder defaults use **64**.

## Policy

No flash. No COM3 Start. No tube. This map does not authorize a live Start.
