# Wire protocol — online / manual opcodes (`TZ_OnlineOperate`)

Source: SendData.dll RE (`TZ_OnlineOperate` / builders / `GetMsgAnswer`). Vendor decompile is **not published** in this repo. Write-up from that RE session (Grok 4.7 xhigh), 2026-12-12 America/Tijuana.

Laser-off subset (connect, status, jog, move, frame, stop; Start store-only / off): [`LASER-OFF-OPCODES.md`](LASER-OFF-OPCODES.md).

## Headline

- Move = command id **7** (`80`/`81`/`82`/`83`); packing = same 7-bit digits as job file; **no ×1000 inside this function**.
- Position read = id **5** → `D1 12`; reply 12 bytes with two 35-bit ints.
- Status layout = id **1/2** → `CE` + aux + 35-bit; **no Idle/Running/Paused/Error enum** in DLL.
- Stop / pause / resume: **RE-mapped** from AutoLaser call sites + SendData builders (not live-proven).
- Home: App `$H` = OnlineOperate **`0x2C`/`0x85`+(0,0)** work-origin (live-proven). LightBurn 2.0.05 Home TX 2026-12-20 America/Tijuana used the same `C5`/`C0` + **`0x85`+(0,0)** burst; see [`CAPTURE-lb-home-2026-12-20.md`](CAPTURE-lb-home-2026-12-20.md). LightBurn command-list TX the same day: [`CAPTURE-lb-commands-2026-12-20.md`](CAPTURE-lb-commands-2026-12-20.md). Panel **机器原点** (`0x2B`/D2 ch3) stays unwired (unsafe). Not a simple `D1`.
- Connect keepalive = `0x45` → `D1 09`; teardown = `0x46` → `D1 0A`.

## Call shape

`TZ_OnlineOperate(char transport, int cmd, uint *args, int notify, longlong hwnd)`

- `transport`: `1` = TCP, `0` = serial/USB (from `TzStCommThrd_2`).
- Serial: buffer = opcode bytes only. Ethernet: 50-byte header + payload at `0x32`.
- Logical bytes below are **before** TX XOR (`0x63` default / `0xAA` if `SetMainFramWnd(...,1)`).
- “Wait” = local TX-ring drain (up to 6×100 ms), **not** a device ACK.

## Opcode table (logical request bytes)

| id | Logical request | Args | Wait | Reply `GetMsgAnswer` accepts |
|---|---|---|---|---|
| 1, 2 | `CE` | none | no | `CE` + u8 + 5-byte; answer id **1** |
| 3 | `D4 00` id `0x222`, then `0x232` | none | no | not parsed. LightBurn command-list 2026-12-20 TX sent ids `0x222` and `0x232` before the last move. Meaning **unknown**. RX not captured. |
| 4 | `D4 00 05 7F` (id `0x2FF`) | none | no | `D4 01` id `0x2FF` + C string; id 4 |
| 5 | `D1 12` | none | yes | `D1 12` + two 35-bit; id 5 |
| 6 | `D3 00` + X + Y 35-bit (12) | 2× int32 | yes | same layout; id 6 |
| 7 | `80`/`81`/`82`/`83` | 2× int32 | yes | same opcode unpacked; id 7 |
| 8 | no bytes | none | yes | inbound `85` tagged id 8 |
| 9 | `D5` + mode + 5×35-bit + 4×14-bit (35) | struct | yes | not parsed — see below |
| 10 | `D1 00` only (`FUN_18000a690` flag 0) | none | yes | not parsed. `E1 04 D1 00` is the **transfer-thread** path of the same builder, not this cmd |
| 0x0B | `D1 02` (`FUN_18000a6c0`) | none | yes | not parsed — **pause** (RE) |
| 0x0C | `D1 03` (`FUN_18000a6d0`) | none | yes | not parsed — **resume** (RE) |
| 0x0D | `D1 01` (`FUN_18000a6b0`) | none | yes | not parsed — **stop** (RE) |
| 0x0E–0x1C | various `D1 4x/6x` ± u8 | see agent | mixed | not parsed. LightBurn Home 2026-12-20 TX: `D1 44 00`, `D1 62`, then `D1 43` / `D1 45` after `D4` position reads. Command-list TX the same day also sent `D1 40 00`, `D1 41 00`, `D1 42 00`, and `D1 60`. Meaning **unknown**. RX **not captured**. |
| 0x1D–0x21 | `D1 50`/`70`/`55`/`56`/`5D` | mixed | mixed | not parsed |
| 0x22 | 154 × `D4 00` (settings dump) | none | no | `D4 01` + id + 35-bit; id 0x22 |
| 0x23 | many `D4 01` (settings download) | `uint[]` | own wait | then calls 0x22 |
| 0x24 | `D2` + u8 + u8 + 35-bit | struct | yes | Axis Control step — see below |
| 0x25 | six `D4 00` + `0x2FF` + `CE` | none | no | trailing `CE` → id 1 |
| 0x26–0x29 | various `D4` read/write | mixed | mixed | not parsed |
| 0x2A | five `D4 00` ids `0x221`/`0x231`/`0x241`/`0x251`/`0x261` | none | no | Axis Control poll; see below |
| 0x2B | `C5`/`C0`/`D2` block (31) | struct | yes | not parsed — Axis continuous jog + 机器/轴原点 |
| 0x2C | same prefix + `84`/`85` + two 35-bit | 5× int | yes | `85` → id 8 — Axis plane 原点. LightBurn Home TX: `C5`/`C0` prefix + `0x85`+(0,0). LightBurn 10 mm jogs and Go to X69 Y42 used the same prefix with `C5` **5000** µm/s. |
| 0x2D | `D1 1F 01` (`FUN_18000ac80`) | none | yes | not parsed |
| 0x2E–0x31 | `D1 71`/`72`/`73`/`74` | none | yes | **not** Axis 原点 (no Axis map site) |
| 0x32 | `D1 75` | none | yes | empty; id 0x32 |
| 0x33 | `E1 08 CE` (`FUN_18000ad10`) | none | yes | inbound `E1 08` + two 14-bit dims + `w*h` bytes; id 0x33 |
| 0x34–0x3C | `D4`/`D1` settings | mixed | mixed | not parsed |
| 0x3D | `D1 78` | none | yes | empty; id 0x3D |
| 0x3E | `E1 01` + 14-bit (`FUN_18000a3d0`, 4 B) | 1× uint | no | **DO NOT TX live** — see below |
| 0x3F | `E1 00` + 14-bit duplicated (`FUN_18000a3f0`, 6 B) | 1× uint | yes | **DO NOT TX live** — same stall class as `E1 01` |
| 0x40 | `E1 03` + 14-bit (`FUN_18000a440`, 4 B) | 1× uint | yes | not parsed |
| 0x41–0x43 | `D4`/`D1` | mixed | mixed | not parsed |
| 0x44 | `E1 09` (`FUN_18000a430`, 2 B) | none | yes | not parsed |
| 0x4F | `E1 0F` + 14-bit (`FUN_18000de10`, 4 B) | 1× uint | no | not parsed |
| 0x45 | `D1 09` | none | yes | not parsed (connect/keepalive) |
| 0x46 | `D1 0A` | none | yes | not parsed (teardown) |
| 0x47+ | empty / specials | — | — | inbound `D1 08` → id 0x47 |
| 0x48 | `D1 06` or `D1 07` | bool | yes | not parsed |
| 0x4B–0x59 | more `DF`/`D4`/`D1` | mixed | mixed | see full agent text |

`D4 00 hi lo` = 4-byte read; `D4 01 hi lo` + 10 bytes = 14-byte write; id = `(hi<<7)|lo`.

Full case-by-case detail for 0x0E–0x59 is in the agent transcript; settings dump/download (0x22/0x23) and channel writes (0x29) are not jog commands.

**Job file bytes are not an `TZ_OnlineOperate` command.** The `.out` download is `TZ_TransFileOperate` → `FUN_180003e20` (see `WIRE-transfer.md` / `TRANSFER-sketch.md`). Online `E1` cmds above are short control/query frames; none carry the work-data body.

## Cmd 9 / `D5` layout (`FUN_18000a460`) — CONFIRMED packing + capture decode

35-byte logical frame (`return 0x23`). `TZ_OnlineOperate` case 9: mode = low byte of `args[0]`; remaining ints packed as below.

| Offset | Size | Field |
|---|---|---|
| 0 | 1 | `D5` |
| 1 | 1 | mode |
| 2–6 | 5 | field0, 35-bit (five 7-bit digits) |
| 7–11 | 5 | field1 |
| 12–16 | 5 | field2 |
| 17–21 | 5 | field3 |
| 22–26 | 5 | field4 |
| 27–28 | 2 | speed0, 14-bit |
| 29–30 | 2 | speed1 |
| 31–32 | 2 | speed2 |
| 33–34 | 2 | speed3 |

Speed scale (truncate toward zero, then clamp `> 0x3FFF` → `0x3FFF`):

```text
wire14 = (int)(((v / 100.0) * 16384.0) / 100.0)
```

`v=2000` → `3276`; `v=3000` → `4915`. Same 14-bit pair as the recurring `.out` `3276` (20 % of `0x3FFF`).

**Capture** (`captures/tzproxy*.log`, ticks 1390921 / 1479359 / 1495281; TX XOR `0x63`):

| | |
|---|---|
| mode | `0` |
| fields | `0`, `310295`, `0`, `115068`, `200000` |
| EXE speeds | ≈ `2000` / `3000` / `2000` / `3000` |
| wire 14-bit | `3276`, `4915`, `3276`, `4915` (`19 4C` / `26 33`) |

Logical bytes:

`d5 00  00 00 00 00 00  00 00 12 78 17  00 00 00 00 00  00 00 07 02 7c  00 00 0c 1a 40  19 4c 26 33 19 4c 26 33`

**Live field meaning (2026-12-12):** not named in the DLL, but observed:

- With **speeds all zero**: field1 = **relative X** µm, field3 = **relative Y** µm (additive — do not load current absolute X into field1).
- With capture speeds (~2000/3000): field3 −300 moved Y (−298 µm); +Y was soft-limited near wire Y≈0 in that session.
- Prefer D2 (`0x02` X / `0x01`+`param0=1` Y) for normal jog. Do not treat D5 as stop/home. Reply is not parsed by `GetMsgAnswer`.

## Axis Control step (cmd `0x24`) — CONFIRMED from 1 mm capture

`FUN_18000a950`: 8-byte frame. **This** is what Axis Control sent for a 1 mm step (not cmd 7).

| Offset | Field | Capture (UI X+ 1 mm) |
|---|---|---|
| 0 | `D2` | `D2` |
| 1 | `param0` (struct+0) | `0x00` |
| 2 | axis / channel (struct+4) | `0x02` |
| 3–7 | signed µm, five 7-bit digits | `7F 7F 7F 78 19` → **−999** |

Reply: `D2 00 00 00 00 00 00 00`. `(int)(-1.0*1000+0.5)` → −999. UI X+ → wire **−1 mm**.

**Origin:** TL-410C control-panel origin is user-configurable (not fixed top-right). UI “+” vs wire sign depends on that origin / axis direction — do not assume Ruida-style top-right.

**D2 axis byte (live):**
- `0x02` = relative **X** in µm (confirmed; small ± steps OK). `param0` `0x00` or `0x01`.
- `0x01` + **`param0=0x01`** = relative **Y** in µm (confirmed off-corner: +300 µm → Δy≈+294). Near top-right home (wire ≈0,0) Y may soft-limit to no motion — jog into bed first.
- `0x00` also nudged X relatively in one probe.
- `0x03` = **not Y**. Controlled test: value=`current_x` (209442) → gantry moved **+209438 µm** (≈ relative add of the payload). Large/negative payloads previously slammed toward X≈0. **Do not use `0x03` for jogging.** Restore with `0x02` relative.

Panel position matches wire (`D1 12` / poll).

## Jog / move (cmd 7) — CONFIRMED packing

`FUN_18000ae70`: two `int32`, **no ×1000**.

- `|x|` or `|y|` > `0x1FFF` (8191) → `0x80` + two 5-digit fields (11 bytes)
- else both nonzero → `0x81` + two 2-digit (5 bytes)
- X only → `0x82` (3); Y only → `0x83` (3)
- Digits: 7-bit groups, high first; negatives = arithmetic right-shift two’s complement
- No direction byte; arg0 = first field, arg1 = second

| x | y | Bytes |
|---|---|---|
| +500 | 0 | `82 03 74` |
| 0 | −1 | `83 7F 7F` |
| +1000 | −1000 | `81 07 68 78 18` |
| +10000 | 0 | `80 00 00 00 4E 10 00 00 00 00 00` |
| +69000 | 0 | `80 00 00 04 1B 08 00 00 00 00 00` |

Cmd 7 packing is from the DLL; **Axis Control live step used cmd `0x24` instead.** Scale/abs for cmd 7 still needs its own capture if that path is used.

Cmd 6: always `D3 00` + two 35-bit (12 bytes); same shifts; no short form.

## Read position (cmd 5) — CONFIRMED

Request: `D1 12`. Reply: 12 bytes `D1 12` + X five digits + Y five digits → two `uint32` (bit 31 = sign). No ÷1000 in DLL. Order = first arg then second (= X then Y by encoder convention). Live capture scale = **µm** (÷1000 → mm), e.g. `x=569050` → 569.050 mm.

**Panel match (CONFIRMED):** control-panel readout **X 209.448 / Y 171.777** equals wire `D1 12` / Axis Control poll (209.442–209.448 / 171.776–171.777). Same coordinate frame as the panel (origin-configurable).

Connect param reads (`D4 00` ids `0x26` / `0x36`) returned **700000 / 500000** on this TL-410C (700×500 mm bed) — treat as bed extent in µm.

## Axis Control poll (cmd `0x2A`) — CONFIRMED

Builder `FUN_18000a9a0` stacks five `FUN_18000aff0` reads:

| id | Wire `hi lo` | Role | Evidence |
|---|---|---|---|
| `0x221` | `04 21` | **X** | equals `D1 12` X (probe 210.437 mm) |
| `0x231` | `04 31` | **Y** | equals `D1 12` Y (±1 µm) |
| `0x241` | `04 41` | C | 0 in both captures |
| `0x251` | `04 51` | D | constant **50.000 mm** |
| `0x261` | `04 61` | E | 0 in both captures |

TX (logical): 20 bytes `D4 00`×5. RX: 45 bytes `D4 01`×5 + five 35-bit values each.
Independent `probe_live.py` (no AutoLaser) confirmed X/Y against `D1 12`. Earlier UI “Y = 0.0” was almost certainly the jog Distance field, not live position.

## Status (cmd 1/2) — CONFIRMED layout only

Request: `CE`. Reply 7 bytes: `CE` | aux u8 | 35-bit int. **No state enum** in DLL. Link events (`0x464`/`0x476`/`0x479`/`0x47A`) are not gantry state. `D1 09` = keepalive, not status word.

## Stop / pause / resume / home / e-stop

**Encoding is not `id → D1 id` sequential.** SendData `TZ_OnlineOperate` (`0x180002770.c`):

| OnlineOperate cmd | Builder | Logical TX | RE role |
|---|---|---|---|
| `0x0B` | `FUN_18000a6c0` → `0x2d1` | `D1 02` | **pause** |
| `0x0C` | `FUN_18000a6d0` → `0x3d1` | `D1 03` | **resume** |
| `0x0D` | `FUN_18000a6b0` → `0x1d1` | `D1 01` | **stop** (host Stop button) |
| `0x4D` | `FUN_18000ae30` | `D6` + five zero bytes | **复位** — KB `$X` / Entsperren; **TX live OK** msi 2026-12-12 (`probe_soft_reset`, pos unchanged); alarm-clear still **untested** |

Evidence (AutoLaser.exe, Capstone on IAT `TZ_OnlineOperate`, 2026-12-12 America/Tijuana):

- **Stop (`0x0D`):** sole dedicated helper `0x140134d90` — `KillTimer`, clear work flag `[obj+0x2668]`, then OnlineOperate `0x0D`. Called from timer `0xA8` path when feature check `0x14d` is false. **This is the host “Stop” path — there is no separate host e-stop opcode.**
- **Pause/resume (`0x0B`/`0x0C`):** poll handlers `0x1401364c0` / `0x14027e5f0` toggle from status bits → `D1 02`/`03`. Pause button path also issues `CE` (cmd 1) + timer; the wire pause/resume pair remains `D1 02`/`03`.
- **E-stop vs panel:** UTF-16 search finds **zero** `急停` strings in AutoLaser.exe. Host software stop = `D1 01` only. Panel / cabinet hardware e-stop is board-local (not an OnlineOperate command). Do not invent a distinct e-stop `D1`.
- **Home (Axis Control, map @ `0x1405cc8xx`):** not a `D1`. Buttons call `0x2B` / `0x2C`:

| Control id | UI (resource) | OnlineOperate | Args → trailing wire |
|---|---|---|---|
| `0x584` | plane / Y-cluster `原点` | **`0x2C`** | flag `0` → opcode **`0x85`** + X=0 + Y=0 (work-origin candidate) |
| `0x587` | X `原点` | `0x2B` | D2 first=`2`, second=`0`, distance=`0` |
| `0x58a` | Z `原点` | `0x2B` | D2 first=`3`, second=`0`, distance=`0` |
| `0x58d` | U `原点` | `0x2B` | D2 first=`4`, second=`0`, distance=`0` |
| **`0x58b`** | **`机器原点`** | **`0x2B`** | D2 first=**`3`**, second=config flag `0..3`, distance=UI mm→µm (signed) |
| `0x582`/`583` | Y± | `0x2B` | first=`1` + UI distance |
| `0x585`/`586` | X± | `0x2B` | first=`0` + UI distance |
| `0x588`/`589` | Z± | `0x2B` | first=`2` + UI distance |

  `回原点` remains a STATIC label (class `0x82`), not a button. `D1 71`–`74` (cmds `0x2E`–`0x31`) exist in SendData but have **no** Axis Control 原点 call site — do not treat them as home.
- **`$H` / work-origin:** Live smoke 2026-12-12 America/Tijuana (`smoke_shared` COM3, tube off): `0x2C`/`0x85`+(0,0) moved gantry from ≈(365.0, 1.0) mm → ≈(0.003, 0.002) mm. **Work-origin proven.** `机器原点` (`0x2B`/D2 ch3) stays unwired (unsafe). Do not invent a home `D1`.
- **LightBurn Home TX (2026-12-20 America/Tijuana, KH-7050 / TL-410C):** LightBurn **2.0.05**, COM3, **19200 8N1**, TX XOR **`0x63`**. Frida **TX only** (log **32 TX**, **0 RX**). Same 34-byte burst twice (**12:29:49** and **12:30:36** PT):

  `c5 02 00 00 00 00 00 c0 01 00 00 c0 02 00 00 c0 08 00 00 c0 03 00 00 85 00 00 00 00 00 00 00 00 00 00`

  Decode: `C5` sub=`2` value **0**; `C0` ids `01`/`02`/`08`/`03` payloads **`00 00`**; opcode **`0x85`** + X=0 + Y=0. Gantry **reached 0/0 after the second burst**. Full note: [`CAPTURE-lb-home-2026-12-20.md`](CAPTURE-lb-home-2026-12-20.md).
- **C0 packing on Home / ungated `0x85`:** LightBurn capture payloads are **`00 00`**. KizamuBeam ungated already sends **`0x85`** to `(0,0)`, and at speed **100%** packs C0 payloads **`7f 7f`**. Record both. This capture does **not** prove speed **0** versus an unclamped 100% pack.
- **Post-Home polls (same LightBurn session, TX only):** after the second burst, `d1 44 00`, `d1 62`, `d4` position reads, then `d1 43` / `d1 45`. **RX / completion replies not captured.**
- **LightBurn command list (2026-12-20 America/Tijuana, MSI decode, TX XOR `0x63`):** TX only, **98 TX**, **0 RX**. No new top-level opcode. Seen: `C5`, `C0`, `0x85`, `D1`, `D4`, `CE`. Full note: [`CAPTURE-lb-commands-2026-12-20.md`](CAPTURE-lb-commands-2026-12-20.md).
  - 10 mm jogs at 5 mm/s were **12** absolute **`0x85`** moves, not `D2`. `C5` **`00 00 00 27 08`** = **5000** µm/s. First jog target **X 128767 µm**, **Y 80410 µm**.
  - Go to X69 Y42: `0x85` **X 69000 µm**, **Y 42000 µm**, same `C5` 5000 µm/s and `C0` **`00 00`**.
  - Stop TX: `D1 01` plus `CE`. Pause `D1 02` was **not seen**.
  - Home twice: same `0x85` to `(0,0)` as the Home capture.
  - **Likely** Go to Origin: `0x85` to X **0.004** mm, Y **0.002** mm.
  - New TX vs earlier notes, meaning **unknown**: `D1 40 00`, `D1 41 00`, `D1 42 00`, `D1 60`, and `D4` ids `0x222` / `0x232` before the last move.
- **LightBurn circle Frame (2026-12-20 America/Tijuana, TX XOR `0x63`):** TX only, **RX 0**. No new top-level opcode. Full note: [`CAPTURE-lb-frame-2026-12-20.md`](CAPTURE-lb-frame-2026-12-20.md).
  - Frame used absolute **`0x85`** moves at **5 mm/s**.
  - Complete circle loops: **64** unique points, radius about **36.311** mm. Nonzero chords about **3.484** to **3.717** mm. Max sagitta **0.0476** mm. One repeated vertex made a **0.000** mm chord. That stays within LightBurn Curve Tolerance **0.050** mm.
  - One later stream was a bounding box, corners about **263.849 / 336.461** by **94.822 / 167.434** mm, not a circle.
  - Pause `D1 02` was **not present**. LightBurn did not allow Pause. Stop `D1 01` appeared twice, plus `CE`.
- **Absolute live goto (KizamuBeam Move / Frame):** same OnlineOperate **`0x2C` / `0x85`** with non-zero work µm (`FUN_18000ab30`: `param_2[0]==0` → abs; `[1]`/`[2]` = X/Y µm). **Live-proven 2026-12-12 America/Tijuana** (`probe_abs_2c` msi COM3, tube off): from ≈(50.0, 0.0) → target +(2,2) mm → landed ≈(51.989, 2.000), err &lt;0.01 mm; restore to start OK. Relative pad jogs stay D2 `0x24`.

Codec: `encode_job_stop`/`pause`/`resume`; `encode_cmd_0x2b`; `encode_cmd_0x2c`. `D1 01`/`02`/`03` TX confirmed on wire in same smoke (DSP behavior during a running job still thin).

## Framing / XOR / ACK (aligns with `WIRE-framing.md` / `WIRE-serial.md`)

- No sequence number on online commands.
- Ethernet header type `00 01` normal; id 0x22 → `00 10`; 0x23 → `00 0F`.
- Payload length BE at `0x1D`; payload at `0x32`; XOR payload only on Ethernet; whole buffer on serial.
- Short type-1 frames (50–51) = transport ACK, not given to `GetMsgAnswer`.

Worked ethernet position query (key `0x63`): header clear + payload `B2 71` (`D1 12` ^ `0x63`).

## Not determined

Live laser-off probes: `tw-probe` **`smoke_opcodes`** ([`SMOKE-OPCODES.md`](SMOKE-OPCODES.md)). Cut/Pulse/Range-laser/non-zero `c0` stay **assumed OK, untested** (no chiller). Do not smoke `机器原点` `0x2B`/D2 ch3.

- Whether `D1 01`/`02`/`03` abort/hold a *running cut* (idle TX confirmed; **laser-off mid-`0x2C`** is in `smoke_opcodes`; cut effect uncaptured)
- Whether `机器原点` `0x2B`/D2 ch3 is limit-seek vs large move (still unsafe — do not smoke casually)
- LightBurn Home 2026-12-20: **RX / completion replies not captured** (Frida TX only, 32 TX / 0 RX). `D1 44 00` / `D1 62` / `D1 43` / `D1 45` names stay open. C0 **`00 00`** (LightBurn) vs **`7f 7f`** (KizamuBeam 100%) is recorded; speed **0** vs unclamped 100% pack is **not** decided by this capture.
- LightBurn command list 2026-12-20: **RX not captured** (98 TX / 0 RX). Meaning of `D1 40 00` / `D1 41 00` / `D1 42 00` / `D1 60` stays **unknown**. `D4` ids `0x222` / `0x232` stay **not parsed**.
- Distinct host e-stop opcode (RE: none — panel HW only)
- Meaning of `CE` aux / 35-bit status integer (layout + idle samples automated; no DLL enum)
- Cmd 7 unit and absolute vs relative (packing confirmed; `smoke_opcodes` dual `0x82` +1000 / `0x83` ±1)
- Sign → gantry direction
- Whether jog reply is echo, new position, or only eth ACK
- Live XOR key `0x63` vs `0xAA` (`smoke_opcodes` tries `D1 12` under `0xAA` then restores `0x63`)
- Names of `D4` parameter ids (read-only dump of known ids; Axis A–E + bed already labeled)
- Meaning of cmd 9 `D5` mode / five 35-bit fields (rel XY speeds=0 live: field1 ΔX, field3 ΔY)
- Effect of OnlineOperate `E1` subtypes `03`/`08`/`09`/`0F` (**not TX’d** by `smoke_opcodes`; semantics open)
- **All `E1` — do not send live.** `E1 00` (cmd `0x3F`) and `E1 01` (cmd `0x3E`) on msi COM3, tube off:
  - ~11:16 America/Tijuana: `E1 01` → `D1 12` 0-byte, `D1 03` writes failed, probe hung. LCD **`Laser 1 err`**.
  - Second smoke (no `E1 01`): **`E1 00`** also → `D1 12` 0-byte; **later Connects FAIL**.
  KizamuBeam must **never** TX `E1 00`/`E1 01` (or other `E1` until a dedicated safe probe). **Do not send recovery opcodes.** IRL clear unknown (Cooling Check / WP / power cycle).
- Live DSP effect of Start-gated `E1 04 D1 00` after S=0 `.out` (**not TX’d** by suite; **tube-on** still untested)
