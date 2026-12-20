# Capture — LightBurn circle Frame on TL-410

**When:** 2026-12-20 America/Tijuana  
**Serial:** TX XOR **`0x63`**  
**Capture:** **TX only**. **RX 0**.  
**Author:** Funtimesgetfunner

Home TX stays in [`CAPTURE-lb-home-2026-12-20.md`](CAPTURE-lb-home-2026-12-20.md). The command list stays in [`CAPTURE-lb-commands-2026-12-20.md`](CAPTURE-lb-commands-2026-12-20.md). This note adds the circle Frame decode. Opcode meanings stay as already recorded unless a byte here is named in those notes.

Logical bytes are **before** TX XOR `0x63`.

## Seen opcodes — no new top-level opcode

Frame used absolute **`0x85`** moves at **5 mm/s**. No new top-level opcode appeared in this decode.

Full burst hex for these Frame moves was not in the decode used here. This note does not invent those bytes.

## Circle loops

Complete circle loops:

| Item | Decode |
|---|---|
| Unique points | **64** |
| Radius | about **36.311** mm |
| Nonzero chords | about **3.484** to **3.717** mm |
| Max sagitta | **0.0476** mm |
| Repeated vertex | one vertex repeated, chord **0.000** mm |

Max sagitta **0.0476** mm stays within LightBurn Curve Tolerance **0.050** mm.

## Later stream — bounding box, not a circle

One later stream was a bounding box, not a circle. Corners about **263.849 / 336.461** by **94.822 / 167.434** mm.

## Pause

**`D1 02`** was **not present**. LightBurn did not allow Pause in this session.

## Stop

Stop **`D1 01`** appeared **twice**, plus **`CE`**. `D1 01` was already the host Stop byte. `CE` was already the status request. **RX not captured.**

## RX — not captured

- Capture: **TX only**, **RX 0**.
- Frame, bounding-box, Pause, and Stop replies: **not captured**.

## Policy

Docs only. No flash. No COM3 Start. No tube. No SSH. `机器原点` `0x2B` stays unwired. Do not invent opcode meanings.
