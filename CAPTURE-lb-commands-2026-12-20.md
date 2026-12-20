# Capture — LightBurn command list on KH-7050 / TL-410C

**When:** 2026-12-20 America/Tijuana  
**Host:** KH-7050 / TL-410C, MSI decode  
**Serial:** TX XOR **`0x63`**  
**Capture:** **TX only**. Log had **98 TX** and **0 RX**.  
**Author:** Funtimesgetfunner

Home-only burst from the same day stays in [`CAPTURE-lb-home-2026-12-20.md`](CAPTURE-lb-home-2026-12-20.md). This note adds the later command-list decode. Existing opcode notes stay unless a byte here is new.

Logical bytes are **before** TX XOR `0x63`.

## Seen opcodes — no new top-level opcode

Seen on TX: **`C5`**, **`C0`**, **`0x85`**, **`D1`**, **`D4`**, **`CE`**.

No `D2` in this command-list decode.

## 10 mm jogs at 5 mm/s — absolute `0x85`, not `D2`

The 10 mm jogs at **5 mm/s** were **12** absolute **`0x85`** moves. They were not `D2` relative steps.

`C5` speed bytes **`00 00 00 27 08`** decode to **5000 µm/s** (5 mm/s).

First jog:

```text
c5 02 00 00 00 27 08 c0 01 00 00 c0 02 00 00 c0 08 00 00 c0 03 00 00 85 00 00 07 6d 7f 00 00 04 74 1a
```

| Field | Bytes | Decode |
|---|---|---|
| `C5` | `c5 02 00 00 00 27 08` | sub=`2`, **5000** µm/s |
| `C0` | ids `01` / `02` / `08` / `03`, payloads **`00 00`** | same zero C0 payloads as the Home capture |
| `0x85` | `85 00 00 07 6d 7f 00 00 04 74 1a` | absolute **X 128767 µm**, **Y 80410 µm** |

KizamuBeam relative jog notes (`D2`) stay. This capture only records that LightBurn used absolute `0x85` for those 10 mm jogs.

## Go to X69 Y42

```text
c5 02 00 00 00 27 08 c0 01 00 00 c0 02 00 00 c0 08 00 00 c0 03 00 00 85 00 00 04 1b 08 00 00 02 48 10
```

| Field | Decode |
|---|---|
| `C5` | sub=`2`, **5000** µm/s |
| `C0` | payloads **`00 00`** |
| `0x85` | **X 69000 µm** (69 mm), **Y 42000 µm** (42 mm) |

## Stop

Stop TX: **`D1 01`** plus **`CE`**. `D1 01` was already the host Stop byte. `CE` was already the status request. This log shows both on the LightBurn Stop path. **RX not captured.**

## Home

Home was sent twice. Same **`0x85`** to **`(0,0)`** as [`CAPTURE-lb-home-2026-12-20.md`](CAPTURE-lb-home-2026-12-20.md).

## Likely Go to Origin

**Likely** Go to Origin: **`0x85`** to **X 0.004 mm**, **Y 0.002 mm** (4 µm, 2 µm). Label stays **likely**. Full burst bytes for that move were not in the decode used here.

## Pause

**`D1 02`** was **not seen** in this log. The later circle Frame capture also did not send `D1 02`: [`CAPTURE-lb-frame-2026-12-20.md`](CAPTURE-lb-frame-2026-12-20.md).

## New polls vs earlier notes — meaning unknown

These TX frames were not in the earlier Home note. The repo does not define their meaning:

| Logical TX | Repo status |
|---|---|
| `D1 40 00` | meaning **unknown** |
| `D1 41 00` | meaning **unknown** |
| `D1 42 00` | meaning **unknown** |
| `D1 60` | meaning **unknown** |
| `D4` ids **`0x222`** and **`0x232`** before the last move | OnlineOperate cmd **3** already lists those two reads and marks the reply **not parsed**. Meaning stays **unknown**. |

`D1 44 00`, `D1 62`, `D1 43`, and `D1 45` remain the Home-capture polls. Their names also stay open.

## RX — not captured

- Log: **98 TX**, **0 RX**.
- Jog, goto, Stop, Home, Origin, and poll replies: **not captured**.

## Policy

Docs only. No flash. No COM3 Start. No tube. No SSH. `机器原点` `0x2B` stays unwired.
