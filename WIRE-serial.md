# Wire protocol — serial transport

Source: decompile [`decompiled-ntfs/0x18000fb70.c`](decompiled-ntfs/0x18000fb70.c) (port open) via callers [`0x180010620.c`](decompiled-ntfs/0x180010620.c) / [`0x180010a90.c`](decompiled-ntfs/0x180010a90.c). Write-up from that RE session (Grok 4.7 xhigh), 2026-12-12 America/Tijuana. Evidence: Ghidra pseudocode + instruction immediates in `SendData.dll` (base `0x180000000`). Pseudocode drops `sprintf_s` varargs; baud/parity come from those immediates.

## Headline

- Port: **19200 8N1** (not the high rates in public reports).
- Connect: logical `D1 09`, then per-byte XOR like every other write.
- ASCII `ccEccU` is **not** in this DLL.
- XOR key startup value **`0x63`** (`DAT_1800171e8`); optional `SetMainFramWnd(...,1)` → `0xAA`.

## Port settings (CONFIRMED)

Callers `FUN_180010620` / reconnect in `FUN_180010a90` → `FUN_18000fb70`:

| Setting | Value | Evidence |
|---|---|---|
| Baud | **19200** (`0x4B00`) | `mov r9d, 0x4B00` at `0x1800106b7`, `0x180010cee` |
| Parity | `'N'` | `[rsp+0x20] = 0x4E` |
| Data | 8 | `[rsp+0x28] = 8` |
| Stop | 1 | `[rsp+0x30] = 1` |
| Port | `\\.\COM%d` | `0x18000fb70.c` |
| Access | `GENERIC_READ\|WRITE`, share 0, `OPEN_EXISTING`, overlapped | |
| Timeouts | all 1000 ms | |
| Event mask | 5 | `SetCommMask` |
| RX buffer | `0x5000` | |
| TX buffer | `3 * 0x2800` = `0x7800` | |

DCB patch after `GetCommState`, before `BuildCommDCBA`/`SetCommState`:
`and eax, 0xffffdffb` ; `bts eax, 0xc`
→ `fOutxCtsFlow = 0`, `fRtsControl = RTS_CONTROL_ENABLE`.

**INFERENCE:** `BuildCommDCB` leaves unset flow fields alone; DTR/XON not written by this code.

Then `PurgeComm(handle, 0xF)`.

## Connect sequence (CONFIRMED)

Port open writes nothing. `TzStCommThrd_2` after pump start: `TZ_OnlineOperate(0, 0x45, NULL, 0, 0)`.

Opcode `0x45` → `FUN_18000ad40`: stores LE **`D1 09`**, length 2. `param_1 == 0` skips 50-byte Ethernet header.

`FUN_18000f9f0` XORs each byte then `WriteFile`.

| Stage | Bytes |
|---|---|
| Logical (before XOR) | `D1 09` |
| Wire if key `0x63` (startup) | **`B2 6A`** |
| Wire if key `0xAA` (`SetMainFramWnd(...,1)`) | `7B A3` |

`ccEccU` not present in DLL. `TzStCommThrd` (non-`_2`) opens port but does **not** queue connect.

## `DAT_1800171e8` (CONFIRMED)

File zeros; constructor writes `mov word [0x1800171e8], 0x163` → byte **`0x63`**. TX XOR uses one byte. `SetMainFramWnd(0)` → `0x63`; `(1)` → `0xAA`. Same key as `.out` XOR.

## Write framing (CONFIRMED)

`FUN_18000f9f0` adds no length/checksum/delimiter — copy, XOR, set `txlen`, `SetEvent`. Splits only if buffer > `0x2800`. Connect is one 2-byte write. 50-byte header only when `param_1 != 0` (Ethernet / file transfer paths).

Receive path does not XOR (see `WIRE-framing.md`).

## Still undetermined

- Whether AutoLaser calls `SetMainFramWnd(..., 1)` before connect (`0x63` vs `0xAA`).
- Whether EXE uses `TzStCommThrd` or `TzStCommThrd_2` (only `_2` sends `D1 09`).
- `fDtrControl` / XON/XOFF values from prior `GetCommState`.
- Controller reply bytes.
