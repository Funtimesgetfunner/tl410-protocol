# Wire protocol — job file transfer / start

Source: SendData.dll RE (transfer thread / wire path). Vendor decompile is **not published** in this repo. Write-up from that RE session (Grok 4.7 xhigh), 2026-12-12 America/Tijuana. Decompile-derived notes; no live capture.

## Headline

- Ethernet job path: **50-byte clear header** + up to **1024** bytes of plaintext `.out` per TCP frame; controller **ack before next frame**.
- DLL never sends a **proven** “start job” command after the file.
- Progress `wParam=2, lParam=100` posts on abort **and** success.
- TCP port **222**; payload XOR with `0x63` (header clear).

## Call chain

`TZ_TransFileOperate` → CreateThread(`FUN_180003e20`) → sets flag → returns `0` **before** any byte is sent. Builder is inlined in the transfer thread (not a call to `TZ_WorkData2File`). `TzStCommThrd_2(1, ip)` → `FUN_18000ebd0` puts frames on the wire.

## Chunking — CONFIRMED

Fixed **1024 (`0x400`)** slices of plaintext `.out`; no record-boundary split. Last slice shorter. Same in upgrade path `FUN_1800034d0`.

Framed mode requires caller `context+0x38 != 0` and TX ring free > `0x431`. Raw mode (`+0x38 == 0`) queues bare slices (USB/serial pumps); ethernet sender expects framed form.

## Ethernet frame — CONFIRMED

One `send()` = header + slice (max `0x432` = 1074). XOR only bytes at offset `≥ 0x32`. Header has **no** host checksum; `.out` checksum lives inside payload.

| Offset | Size | Field |
|---|---|---|
| 0–1 | 2 | `00 00` (type 0) |
| 2–3 | 2 | `00 00` |
| 4–7 | 4 | total `.out` length, BE (same every chunk) |
| 8–11 | 4 | sequence BE, **starts at 1**, +1 per chunk |
| 12 | 1 | `01` if remaining before slice ≤ 1024, else `00` |
| 13–20 | 8 | filename (≤8 chars, zero-padded) |
| 21–23 | 3 | `OUT` |
| 24–28 | 5 | `00` |
| 29–30 | 2 | this slice length, BE |
| 31–32 | 2 | counter BE, starts **`0x0070`**, +1 per chunk |
| 33–49 | 17 | `00` |
| 50… | N | `.out` bytes, each XOR key |

Ack compare uses bytes 8–11. Length recover: BE u16 at 29–30 + `0x32`.

Example (430-byte image, one chunk, name `Tzoutput`, key `0x63`): frame length 480; header as in agent worked example + 430 XOR’d payload bytes.

Socket: port 222, SO_RCV/SNDTIMEO 5000 ms; connect `select` 3 s then blocking.

## Ack / retry / timeout — CONFIRMED

File thread does **not** wait for ack; ethernet thread does, one frame at a time.

After send: `select` **5 s**, `recv` up to `0x432`. Complete when length@29 + 0x32 arrived.

For response size 50 or 51:
- `00 04` + transfer active: bytes 8–11 must match last sent → next frame; mismatch → immediate resend (**no** counter).
- `00 01` → end wait, no seq check.
- Else → copy to RX ring + `PostMessage 0x464`.

| Event | Behavior |
|---|---|
| `select` timeout during transfer | Resend same frame; **2** allowed; 3rd drops link |
| `select` timeout idle | Drop link immediately |
| Short frame spin | Sleep 1–20 ms; stop after ~20000−frame_len; drop link |
| send/recv/select −1 | Drop link |

Link drop: `0x47A`, kill file thread, reconnect, `TZ_OnlineOperate(1, 0x45)`, `0x479`. **File not resumed.**

File-thread stall (framed): abort if > **20000 ms** since last queue/empty-ring. Abort posts progress 100 same as success.

## Start / file select

CONFIRMED optional tail: if thread-arg byte **`+0x24 != 0`**, after drain queue framed payload **`E1 04 D1 00`** (header mostly copied from last data chunk; type → `00 01`; length → 4). Progress 100 is posted **before** that optional frame.

**EXE sets `+0x24` (RE, 2026-12-12 America/Tijuana):** AutoLaser Start (BN_CLICKED `0x404` → `0x140134850` → ctor `0x140102f50`) stores stack arg **`1`** at object **`+0x98629`**. TransFile wrapper `0x1401dc020` copies that byte to `rdi+0x3c`, then calls `TZ_TransFileOperate(rdi+0x18)` — DLL context `+0x24` = EXE `rdi+0x3c`. Some download/export paths pass **`0`** (file only, no tail). Start and several other call sites pass **`1`**.

**Still uncaptured / untested live:** DSP meaning of `E1 04 D1 00` (whether the board begins cutting). Driver sends it after serial `.out` drain on the shared Start/Job path to match AutoLaser Start. **Assume it works; do not live-prove cut** — shop machine has **no chiller** (Funtimesgetfunner 2026-12-12 America/Tijuana). Online cmds `0x33`/`0x3E`/`0x3F`/`0x40`/`0x44`/`0x4F` are other `E1` forms (see `WIRE-online.md`); they do **not** carry the `.out` body. Encode: `TRANSFER-sketch.md` / `encode_e1_04_d1_00`.

## Filename — CONFIRMED

Not a separate message: header bytes 13–20 (≤8) + `OUT`; also up to 24 chars inside `.out` body. Stem strips trailing `.out`/`.OUT` when source ≥5 chars.

## Progress — CONFIRMED

HWND/msg from context `+0x48`/`+0x50`:
- wParam 1, lParam = size (once after build)
- wParam 2, lParam = percent while transferring
- wParam 2, lParam 100 = drain success **or** abort **or** link already down

Also: `0x47A` eth fail, `0x479` reconnect OK, `0x464` non-ack RX, `0x476` serial/USB hard error.

Idle keepalive every 5 s when not transferring: `TZ_OnlineOperate(1, 0x45)` → `D1 09`.

## USB / serial — CONFIRMED different

XOR **entire** pull; no type-4 ack parse. USB slice ≤ `0x1000`; serial ≤ `0x2800`. Raw mode = bare `.out` XOR’d. Framed eth needs EXE `context+0x38 != 0` (**INFERENCE** for AutoLaser call site).

**KizamuBeam serial cancel (driver):** while a cancel flag / Cmd poll is active, the host slices TX at `SERIAL_CANCEL_CHUNK` (`0x100`) and drains the Stop/0x18 queue between slices, then skips the Start-tail (`E1 04 D1 00`) if cancelled. Full-size `SERIAL_RAW_CHUNK` (`0x2800`) remains the AutoLaser-compatible max when not abortable.

## Undetermined / deferred

- Live DSP effect of `E1 04 D1 00` after serial/eth drain (EXE Start sets the gate) — **assumed OK, untested** (no chiller → no powered Start)
- Non-zero `.out` power/`c0` and panel Pulse / laser-on — **assumed OK, untested**
- Effect of `E1 03` / `E1 08` / `E1 09` / `E1 0F` on machine
- **`E1 00` / `E1 01`:** live COM3 2026-12-13 — wedge `D1 12` (0-byte); `E1 00` then Connect FAIL; **do not TX** (see `WIRE-online.md`)
- Multi-job storage / select
- Live `context+0x38` value (framed vs raw) for AutoLaser COM3
- Meaning of header counter starting at `0x70`
- Controller ack generation (host-accepted shape only)
- Live COM3 capture of a full **powered** Start transfer (deferred)
- Eth framed TX on live driver — **unused** (serial raw only; helpers kept for RE)
