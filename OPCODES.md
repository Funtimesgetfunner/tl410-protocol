# TL-410 opcode catalog

Shop tracker for discovered TL-410 / TL-410C opcodes and for bytes whose meaning is still unknown.

Author: **Funtimesgetfunner**. America/Tijuana, 2026-12-20.

Logical bytes are **before** TX XOR `0x63` unless a row says otherwise. RX is plaintext where a reply was captured.

Sources used here: [`WIRE-online.md`](WIRE-online.md), [`STATUS.md`](STATUS.md), [`SMOKE-OPCODES.md`](SMOKE-OPCODES.md), PR 8 Home capture [`CAPTURE-lb-home-2026-12-20.md`](CAPTURE-lb-home-2026-12-20.md), PR 9 command-list capture [`CAPTURE-lb-commands-2026-12-20.md`](CAPTURE-lb-commands-2026-12-20.md), and the 2026-12-20 circle Frame capture [`CAPTURE-lb-frame-2026-12-20.md`](CAPTURE-lb-frame-2026-12-20.md). Job-file bytes named in `STATUS.md` are listed in a separate table. Detail stays in those notes. This file does not invent meanings.

**Confirmed** means the notes record live shop evidence for that row. **Unconfirmed** means RE-only, TX-only, partly named, or still unknown.

## LightBurn circle Frame decode — 2026-12-20

TX only, XOR `0x63`, RX 0. Detail: [`CAPTURE-lb-frame-2026-12-20.md`](CAPTURE-lb-frame-2026-12-20.md).

| Item | Decode |
|---|---|
| Frame path | absolute `0x85` moves at 5 mm/s |
| New top-level opcode | none |
| Complete circle loops | 64 unique points; radius about 36.311 mm |
| Nonzero chords | about 3.484 to 3.717 mm |
| Max sagitta | 0.0476 mm, within LightBurn Curve Tolerance 0.050 mm |
| Repeated vertex | one repeated vertex, chord 0.000 mm |
| Later stream | bounding box, not a circle; corners about 263.849 / 336.461 by 94.822 / 167.434 mm |
| Pause | `D1 02` not present; LightBurn did not allow Pause |
| Stop | `D1 01` appeared twice, plus `CE` |
| RX | 0 |

## Online / wire opcodes

| Bytes | Meaning in the notes | Evidence | Status |
|---|---|---|---|
| `CE` | Status request. Reply layout `CE` + aux + 35-bit. No Idle/Run enum in the DLL. Aux / 35-bit meaning still open. LightBurn Stop TX included `CE` on the command list and on the circle Frame capture. | `WIRE-online.md` cmds 1/2; `SMOKE-OPCODES.md`; `STATUS.md`; PR 9; circle Frame capture | layout **confirmed**; state enum **unconfirmed** |
| `D4 00` id `0x222`, then `0x232` | OnlineOperate cmd 3. Reply not parsed. Meaning unknown. LightBurn command list sent these ids before the last move. | `WIRE-online.md`; PR 9 | **unconfirmed** |
| `D4 00 05 7F` (id `0x2FF`) | Version read. Reply `D4 01` + C string, shop `V.L017.104`. | `WIRE-online.md` cmd 4; `STATUS.md` connect capture | **confirmed** |
| `D4 00` ids `0x26` / `0x36` | Connect bed reads. Returned 700000 / 500000 µm. | `WIRE-online.md`; `STATUS.md` | **confirmed** |
| `D4 00` ids `0x221` / `0x231` / `0x241` / `0x251` / `0x261` | Axis Control poll. `0x221` = X, `0x231` = Y. C/D/E labeled from capture values; human names beyond that stay open. | `WIRE-online.md` cmd `0x2A`; `STATUS.md` | X/Y **confirmed**; other ids partly named |
| `D1 12` | Position read. Reply 12 bytes, two 35-bit µm, X then Y. Panel matches wire. | `WIRE-online.md` cmd 5; `STATUS.md`; `SMOKE-OPCODES.md` | **confirmed** |
| `D3 00` + X + Y 35-bit | OnlineOperate cmd 6. Always 12 bytes. Live use thinner than cmd 7 / D2. | `WIRE-online.md` | packing **unconfirmed** live |
| `80` / `81` / `82` / `83` | OnlineOperate cmd 7 move packing. `80` both 35-bit, `81` both 14-bit, `82` X, `83` Y. Axis Control live step used D2 instead. Cmd 7 scale abs vs rel still open. Smoke `0x82`/`0x83` showed no Δ. | `WIRE-online.md`; `STATUS.md`; `SMOKE-OPCODES.md` | packing from RE; live scale **unconfirmed** |
| inbound `85` | OnlineOperate cmd 8 accepts inbound `85` as answer id 8. LightBurn Home RX was not captured. | `WIRE-online.md`; `WIRE-framing.md`; PR 8 | inbound reply **unconfirmed** on the 2026-12-20 logs |
| `D5` + mode + five 35-bit + four 14-bit | Cmd 9, 35-byte frame. Packing confirmed. Mode and full field dictionary still open. Speeds=0: field1 relative X, field3 relative Y. Not stop/home. | `WIRE-online.md`; `STATUS.md`; `SMOKE-OPCODES.md` | packing **confirmed**; mode **unconfirmed** |
| `D1 00` | OnlineOperate cmd 10. Reply not parsed. `E1 04 D1 00` is the transfer-thread path, not this cmd. | `WIRE-online.md` | **unconfirmed** |
| `D1 01` | Stop. Host e-stop is this same byte. LightBurn command-list Stop TX was `D1 01` plus `CE`. Circle Frame capture: `D1 01` appeared twice, plus `CE`. Cut-time abort still uncaptured. | `WIRE-online.md` cmd `0x0D`; `STATUS.md`; `SMOKE-OPCODES.md`; PR 9; circle Frame capture | laser-off TX **confirmed**; cut effect **unconfirmed** |
| `D1 02` | Pause (RE). Laser-off mid-`0x2C` TX in smoke. LightBurn command list did **not** see `D1 02`. Circle Frame capture: `D1 02` was **not present**. LightBurn did not allow Pause. | `WIRE-online.md` cmd `0x0B`; `STATUS.md`; `SMOKE-OPCODES.md`; PR 9; circle Frame capture | laser-off TX **confirmed**; LightBurn Frame Pause TX **unconfirmed** because it was not sent |
| `D1 03` | Resume (RE). Laser-off TX noted. Cut-time effect uncaptured. | `WIRE-online.md` cmd `0x0C`; `STATUS.md`; `SMOKE-OPCODES.md` | TX **confirmed**; cut effect **unconfirmed** |
| `D1 40 00` | Meaning unknown. | PR 9 command list; `WIRE-online.md` | **unconfirmed** |
| `D1 41 00` | Meaning unknown. | PR 9; `WIRE-online.md` | **unconfirmed** |
| `D1 42 00` | Meaning unknown. | PR 9; `WIRE-online.md` | **unconfirmed** |
| `D1 43` | Post-Home poll TX. Name stays open. RX not captured. | PR 8; `WIRE-online.md` | **unconfirmed** |
| `D1 44 00` | Post-Home poll TX. Name stays open. RX not captured. | PR 8; `WIRE-online.md` | **unconfirmed** |
| `D1 45` | Post-Home poll TX. Name stays open. RX not captured. | PR 8; `WIRE-online.md` | **unconfirmed** |
| `D1 60` | Meaning unknown. | PR 9; `WIRE-online.md` | **unconfirmed** |
| `D1 62` | Post-Home poll TX. Name stays open. RX not captured. | PR 8; `WIRE-online.md` | **unconfirmed** |
| `D1 4x` / `D1 6x` group | OnlineOperate `0x0E`–`0x1C`. Various `D1 4x/6x` ± u8. Not parsed beyond the captured bytes above. | `WIRE-online.md` | **unconfirmed** |
| `D1 50` / `70` / `55` / `56` / `5D` | OnlineOperate `0x1D`–`0x21`. Not parsed. | `WIRE-online.md` | **unconfirmed** |
| 154 × `D4 00` | Settings dump, cmd `0x22`. Reply `D4 01` + id + 35-bit. | `WIRE-online.md` | RE layout; names mostly **unconfirmed** |
| many `D4 01` | Settings download, cmd `0x23`. | `WIRE-online.md` | **unconfirmed** |
| `D2` + param0 + axis + 35-bit µm | Axis Control step, cmd `0x24`. X axis `0x02`. Y axis `0x01` with `param0=1`. Axis `0x00` nudged X in one probe. Axis `0x03` is not Y and is unsafe for jog. LightBurn 10 mm jogs used absolute `0x85`, not `D2`. | `WIRE-online.md`; `STATUS.md`; PR 9 | D2 X/Y **confirmed**; LightBurn jog path is separate evidence |
| six `D4 00` + `0x2FF` + `CE` | OnlineOperate cmd `0x25`. Trailing `CE` → id 1. | `WIRE-online.md` | **unconfirmed** |
| various `D4` read/write | Cmds `0x26`–`0x29`. Not parsed. | `WIRE-online.md` | **unconfirmed** |
| `C5` / `C0` / `D2` 31-byte block | OnlineOperate `0x2B`. Axis continuous jog + 机器/轴原点. `机器原点` uses D2 first=`3`. Limit-seek vs large move unknown. Unsafe / unwired. | `WIRE-online.md`; `STATUS.md`; `SMOKE-OPCODES.md` | **unconfirmed**; do not TX live |
| `C5` / `C0` prefix + `84` or `85` + two 35-bit | OnlineOperate `0x2C`. Flag 0 → `0x85` + XY µm. Absolute Move / Frame / Home. | `WIRE-online.md`; `STATUS.md`; PR 8; PR 9; circle Frame capture | `0x85` path **confirmed** live |
| `0x85` + X µm + Y µm | Absolute work move. `(0,0)` and non-zero XY live-proven. Home `$H` is `0x85` to `(0,0)`. LightBurn Home used `C5`/`C0` + `0x85` `(0,0)`. LightBurn 10 mm jogs and Go to X69 Y42 used the same prefix. Likely Go to Origin: `0x85` to X 0.004 mm, Y 0.002 mm. LightBurn circle Frame used absolute `0x85` moves at 5 mm/s: 64 unique points, radius about 36.311 mm. | `WIRE-online.md`; `STATUS.md`; PR 8; PR 9; circle Frame capture | **confirmed** for recorded moves; Origin label stays **likely** |
| `0x84` | Named in `0x2C` as the other trailing opcode beside `0x85`. `STATUS.md` records a no-op `0x84` tick that does not claim LCD sync. | `WIRE-online.md`; `STATUS.md` | LCD sync **unconfirmed** |
| `C5 02` + 35-bit | Setup / feed field on the `0x2C` / `0x2B` prefix. LightBurn Home used value **0**. LightBurn jogs / Go to used `00 00 00 27 08` = **5000** µm/s. Circle Frame decode records 5 mm/s. The Frame burst hex was not in the decode used here. | PR 8; PR 9; `WIRE-online.md`; circle Frame capture | Home / jog speed bytes **confirmed** as TX decode; Frame 5 mm/s noted, burst bytes not listed |
| `C0` ids `01` / `02` / `08` / `03` | Prefix tags on `0x2C`. LightBurn captures packed **`00 00`**. KizamuBeam ungated `0x85` at speed 100% packs **`7f 7f`**. Home capture does not prove speed 0 versus an unclamped 100% pack. | PR 8; PR 9; `WIRE-online.md` | byte strings **confirmed**; speed meaning **unconfirmed** |
| `D1 1F 01` | Cmd `0x2D`. Not parsed. | `WIRE-online.md` | **unconfirmed** |
| `D1 71` / `72` / `73` / `74` | Cmds `0x2E`–`0x31`. Not Axis 原点. UI mapping open. Smoke TX left MPos unchanged. | `WIRE-online.md`; `SMOKE-OPCODES.md` | TX seen; UI meaning **unconfirmed** |
| `D1 75` | Cmd `0x32`. Reply empty. | `WIRE-online.md` | **unconfirmed** |
| `E1 08 CE` | Cmd `0x33`. Inbound `E1 08` + dims + raster. Not TX by smoke. Semantics open. | `WIRE-online.md`; `SMOKE-OPCODES.md` | **unconfirmed**; do not TX live until a safe probe |
| `D4` / `D1` settings | Cmds `0x34`–`0x3C`. Not parsed. | `WIRE-online.md` | **unconfirmed** |
| `D1 78` | Cmd `0x3D`. Reply empty. | `WIRE-online.md` | **unconfirmed** |
| `E1 01` + 14-bit | Cmd `0x3E`. Live 2026-12-13: `D1 12` 0-byte, LCD `Laser 1 err`. | `WIRE-online.md`; `STATUS.md`; `SMOKE-OPCODES.md` | stall **confirmed**; do not TX |
| `E1 00` + 14-bit twice | Cmd `0x3F`. Live: `D1 12` 0-byte; later Connect FAIL. | `WIRE-online.md`; `STATUS.md`; `SMOKE-OPCODES.md` | stall **confirmed**; do not TX |
| `E1 03` + 14-bit | Cmd `0x40`. Not parsed. Not smoked. | `WIRE-online.md`; `SMOKE-OPCODES.md` | **unconfirmed**; banned live |
| `D4` / `D1` | Cmds `0x41`–`0x43`. Not parsed. | `WIRE-online.md` | **unconfirmed** |
| `E1 09` | Cmd `0x44`. Not parsed. Not smoked. | `WIRE-online.md`; `SMOKE-OPCODES.md` | **unconfirmed**; banned live |
| `E1 0F` + 14-bit | Cmd `0x4F`. Not parsed. Not smoked. | `WIRE-online.md`; `SMOKE-OPCODES.md` | **unconfirmed**; banned live |
| `D1 09` | Connect / keepalive. No reply expected to keepalive alone. | `WIRE-online.md` cmd `0x45`; `STATUS.md` | **confirmed** |
| `D1 0A` | Teardown. | `WIRE-online.md` cmd `0x46` | TX noted; reply **unconfirmed** |
| inbound `D1 08` | Cmd `0x47+`. Node type `0x47`. | `WIRE-online.md`; `WIRE-framing.md` | **unconfirmed** |
| `D1 06` or `D1 07` | Cmd `0x48`, bool. Not parsed. | `WIRE-online.md` | **unconfirmed** |
| `D6` + five zeros | Soft reset / `$X` / 复位. TX live OK. Alarm-clear untested. | `WIRE-online.md` cmd `0x4D`; `STATUS.md`; `SMOKE-OPCODES.md` | TX **confirmed**; alarm-clear **unconfirmed** |
| more `DF` / `D4` / `D1` | Cmds `0x4B`–`0x59`. Notes say see full agent text. Bytes not listed in this repo. | `WIRE-online.md` | **unconfirmed** |
| `E1 04 D1 00` | Start-tail after `.out` drain. Documented. Start stays gated. DSP cut effect untested. | `STATUS.md`; `WIRE-online.md` | **unconfirmed**; do not TX while Start is gated |

## Job-file opcodes named in STATUS / format notes

These are `.out` body bytes, not `TZ_OnlineOperate` commands.

| Bytes | Meaning in the notes | Evidence | Status |
|---|---|---|---|
| `0x80` | Absolute / both-axes 35-bit move in the job body. | `STATUS.md` §4; format notes cited there | file packing **confirmed** on fixtures |
| `0x81` | Both axes 14-bit. | `STATUS.md` §4 | file packing noted |
| `0x82` | X only. | `STATUS.md` §4 | file packing noted |
| `0x83` | Y only. | `STATUS.md` §4 | file packing noted |
| `0xa0` | Flagged 35-bit. Absolute waypoint or hatch end in path notes. | `STATUS.md` | file role noted |
| `0xa1` | Relative circle steps. Going-forward circle dumps expect 192 chords. | `STATUS.md` | fixture **confirmed** |
| `0xa2` | Line-style relative X (`0x82` with flag `0x20`) on the triangle outline. | `STATUS.md` | fixture **confirmed** |
| `c5` | Feed / speed record in `.out`. | `STATUS.md` | fixture values noted |
| `c0` | Parameter / power record in `.out`. Non-zero power untested live. | `STATUS.md` | file values noted; live power **unconfirmed** |
| `e3 01` | Extents records. Panel Range walks this box. | `STATUS.md` | **confirmed** on Range |
| `e0` ids / `e3 03` / `dd` / `cd` | Present in vendor bodies. Inner meaning of `e3 03` and most `e0` ids still unnamed. `dd` / some `cd` unclassified in format notes. | `STATUS.md` points at format notes | **unconfirmed** |

## Unknown or partly known bytes

| Bytes | What is known | What stays unknown | Evidence | Status |
|---|---|---|---|---|
| `D1 40 00` | Seen on LightBurn command-list TX | meaning | PR 9 | **unconfirmed** |
| `D1 41 00` | Seen on LightBurn command-list TX | meaning | PR 9 | **unconfirmed** |
| `D1 42 00` | Seen on LightBurn command-list TX | meaning | PR 9 | **unconfirmed** |
| `D1 60` | Seen on LightBurn command-list TX | meaning | PR 9 | **unconfirmed** |
| `D1 43` / `D1 44 00` / `D1 45` / `D1 62` | Seen on LightBurn Home TX after Home | names / replies | PR 8 | **unconfirmed** |
| `D4` ids `0x222` / `0x232` | Cmd 3 pair; LightBurn sent them before the last move | reply parse and meaning | `WIRE-online.md`; PR 9 | **unconfirmed** |
| `CE` aux + 35-bit | Layout known | Idle/Run map | `WIRE-online.md`; `SMOKE-OPCODES.md` | **unconfirmed** |
| `C0` `00 00` vs `7f 7f` | Both packings recorded | whether `00 00` is speed 0 or an unclamped 100% pack | PR 8 | **unconfirmed** |
| `D5` mode and five fields | Some live field observations | full dictionary | `WIRE-online.md`; `SMOKE-OPCODES.md` | **unconfirmed** |
| cmd 7 `0x82` / `0x83` | Packing known | live scale abs vs rel | `SMOKE-OPCODES.md` | **unconfirmed** |
| `0x2B` / D2 ch3 | Mapped to 机器原点 path | limit-seek vs large move | `WIRE-online.md` | **unconfirmed**; unsafe |
| `D1 71`–`74` | TX; not Axis home | UI mapping | `SMOKE-OPCODES.md` | **unconfirmed** |
| `E1 03` / `08` / `09` / `0F` | Builders named | live semantics | `WIRE-online.md` | **unconfirmed** |
| `E1 04 D1 00` | Start-tail bytes named | DSP start/cut effect | `STATUS.md` | **unconfirmed** |
| XOR `0xAA` | Tried in smoke plan | live `SetMainFramWnd(...,1)` path | `SMOKE-OPCODES.md` | **unconfirmed** |
| other `D4` param ids | Read-only dump of known ids | names beyond Axis A–E / bed | `SMOKE-OPCODES.md` | **unconfirmed** |
| inbound `0x85` / LightBurn RX | TX of `0x85` recorded | replies on the 2026-12-20 Home, command-list, and circle Frame logs | PR 8; PR 9; circle Frame capture | **unconfirmed** |
| `0x84` LCD refresh | No-op tick noted | LCD sync | `STATUS.md` | **unconfirmed** |
| Laser 1 err clear | Stall followed `E1 00` / `E1 01` | recovery opcode | `STATUS.md` | **unconfirmed**; do not send recovery opcodes |

## Policy

No flash. No COM3 Start. No tube. No SSH. Do not invent opcode meanings. `机器原点` `0x2B` stays unwired. All `E1` stay banned live until a dedicated safe probe.
