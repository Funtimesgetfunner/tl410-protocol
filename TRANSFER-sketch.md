# Transfer path sketch (TL-410C)

Grounded in `TZ_TransFileOperate` / `FUN_180003e20` / `FUN_18000a690` + `WIRE-transfer.md`. No stop/home guessing.

**Status:** encode helpers below are now in `kizamubeam-src/src-tauri/core/src/topwisdom_wire.rs` (`encode_eth_file_header`, `encode_file_slice`, `encode_e1_04_d1_00`, `FILE_CHUNK`, …). This file remains the narrative sketch; prefer the Rust source as source of truth.

## What actually sends a job

| Path | API | Wire | Sends `.out` body? |
|---|---|---|---|
| File download | `TZ_TransFileOperate` → thread `FUN_180003e20` | 1024-byte slices + transport header (eth) or XOR’d raw (serial/USB) | **yes** |
| Optional tail | same thread, if context `+0x24 != 0` | `E1 04 D1 00` via `FUN_18000a690(..., 1)` | no |
| OnlineOperate cmd 10 | `FUN_18000a690(..., 0)` | `D1 00` only | no |
| OnlineOperate `E1` | ids below | 2–6 byte frames | **no** |

`.out` bytes are built in the transfer thread (inlined; not a call to `TZ_WorkData2File` at send time). Host encode of the container is already in `topwisdom.rs` / `topwisdom_body.rs`.

## OnlineOperate `E1` ids (not the file)

| cmd | Builder | Logical TX | `GetMsgAnswer` inbound |
|---|---|---|---|
| `0x33` | `FUN_18000ad10` | `E1 08 CE` | `E1 08` + two 14-bit dims + `w*h` raster |
| `0x3E` | `FUN_18000a3d0` | `E1 01` + 14-bit | **Do not TX live** (COM3 wedge 2026-12-13; `WIRE-online.md`) |
| `0x3F` | `FUN_18000a3f0` | `E1 00` + 14-bit twice | **Do not TX live** (COM3 wedge 2026-12-13; `WIRE-online.md`) |
| `0x40` | `FUN_18000a440` | `E1 03` + 14-bit | not parsed |
| `0x44` | `FUN_18000a430` | `E1 09` | not parsed |
| `0x4F` | `FUN_18000de10` | `E1 0F` + 14-bit | not parsed |
| *(transfer only)* | `FUN_18000a690` flag 1 | `E1 04 D1 00` | not proven as start-job |

**Do not send** any of these as “run job” / stop / home. Serial proxy captures on COM3 (`captures/tzproxy*.log`) contain **no** `E1` at all; they do contain cmd 9 `D5` (jog-adjacent, see `WIRE-online.md`).

## Ethernet chunk (CONFIRMED)

One `send()` = 50-byte **clear** header + up to 1024 plaintext `.out` bytes XOR’d with `0x63` (payload only, offset ≥ `0x32`). Port **222**. Ack before next frame (`00 04` + matching seq). See `WIRE-transfer.md` for the header table.

## Serial / USB (CONFIRMED different)

XOR **entire** pull; no type-4 ack parse. USB slice ≤ `0x1000`; serial ≤ `0x2800`. Raw mode (`context+0x38 == 0`) queues bare slices — this is the COM3-shaped path, **not captured** for a real job yet.

---

## Encode stubs (landed in `topwisdom_wire.rs`; kept here for reading)

```rust
// Start (0x404) sets object+0x98629=1 → DLL context+0x24 → E1 04 D1 00 after drain.
// Session::send_out_file_ex(..., post_drain_start=true) emits that tail on serial.
// Serial job send still uncaptured live — raw chunks ≤0x2800, no eth header on COM3.

pub const FILE_CHUNK: usize = 0x400; // 1024; same as upgrade FUN_1800034d0
pub const ETH_HEADER: usize = 0x32;  // 50
pub const ETH_SEQ_START: u32 = 1;
pub const ETH_COUNTER_START: u16 = 0x0070;

/// Optional post-drain payload. Builder FUN_18000a690(flag=1).
pub fn encode_e1_04_d1_00() -> [u8; 4] {
    [0xE1, 0x04, 0xD1, 0x00]
}

/// Ethernet 50-byte header (clear). `remaining_before` is bytes left *including* this slice.
pub fn encode_eth_file_header(
    total_out_len: u32,
    seq: u32,           // starts at 1
    remaining_before: u32,
    filename_stem: &[u8], // ≤8, zero-padded; then ASCII "OUT"
    slice_len: u16,
    counter: u16,       // starts at 0x0070
) -> [u8; 50] {
    let mut h = [0u8; 50];
    // 0–1 type 00 00; 2–3 00 00
    h[4..8].copy_from_slice(&total_out_len.to_be_bytes());
    h[8..12].copy_from_slice(&seq.to_be_bytes());
    h[12] = if remaining_before <= 1024 { 1 } else { 0 };
    let n = filename_stem.len().min(8);
    h[13..13 + n].copy_from_slice(&filename_stem[..n]);
    h[21..24].copy_from_slice(b"OUT");
    h[29..31].copy_from_slice(&slice_len.to_be_bytes());
    h[31..33].copy_from_slice(&counter.to_be_bytes());
    h
}

/// XOR only the `.out` slice for ethernet; XOR the whole buffer for serial raw mode.
pub fn encode_file_slice(plain_out: &[u8], xor_key: u8) -> Vec<u8> {
    plain_out.iter().map(|b| b ^ xor_key).collect()
}

/// Split a finished `.out` (already XOR-container from topwisdom.rs) into 1024-byte plaintext
/// slices *of the file bytes*. The transfer thread copies `_Dst` then the pump XOR’s on TX.
pub fn file_chunks(out_bytes: &[u8]) -> impl Iterator<Item = &[u8]> {
    out_bytes.chunks(FILE_CHUNK)
}
```

Wait / ack (eth, CONFIRMED): after each frame, `select` 5 s, `recv` up to `0x432`; type `00 04` + seq match → next; mismatch → resend (2 retries then drop). Serial: no that ack loop.

Progress HWND posts `wParam=2, lParam=100` on **success and abort** — cannot use 100 as “job started.”

## KizamuBeam serial path (driver, 2026-12-12)

- Host sends on-disk XOR `.out` in `SERIAL_CANCEL_CHUNK` (0x100) slices while Stop/0x18 is polled between writes; abort skips Start-tail.
- After full drain: `E1 04 D1 00` (`append_start_tail`).
- Body is a reskinned AutoLaser scaffold (extents-only); panel Range live-validated.

## Not determined / deferred

- Live COM3 job download (no proxy capture of `TZ_TransFileOperate` yet)
- Live DSP effect of Start-gated `E1 04 D1 00` — **assumed OK, untested** (no chiller → no powered Start)
- Non-zero power / laser-on / panel Pulse — **assumed OK, untested**
- Eth framed TX — encoded in `topwisdom_wire` but **unused** on Session (serial raw only)
- Effect of other `E1` subtypes (`00`/`01`/`03`/`08`/`09`/`0F`)
- Multi-file select / panel-only start
- Header counter meaning (`0x70`)
