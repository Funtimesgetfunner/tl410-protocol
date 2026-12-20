# Capture — LightBurn Home (`0x85`) on KH-7050 / TL-410C

**When:** 2026-12-20, Home bursts at **12:29:49** and **12:30:36** America/Tijuana (PT)  
**Host:** KH-7050 / TL-410C, COM3  
**Software:** LightBurn **2.0.05**  
**Serial:** **19200 8N1**, TX XOR **`0x63`**  
**Capture:** Frida **TX only**. Log had **32 TX** and **0 RX**.  
**Author:** Funtimesgetfunner

Shop capture note path (MSI disk; this checkout does not include that volume): `D:\tl410c\lb-home-capture-20261220-122644\home-decode.txt`. Bytes below are the decoded Home burst from that session.

Logical bytes are **before** TX XOR `0x63`.

## Home burst — CONFIRMED TX

LightBurn sent the same 34-byte logical burst twice:

```text
c5 02 00 00 00 00 00 c0 01 00 00 c0 02 00 00 c0 08 00 00 c0 03 00 00 85 00 00 00 00 00 00 00 00 00 00
```

| Field | Bytes | Decode |
|---|---|---|
| `C5` setup | `c5 02 00 00 00 00 00` | sub=`2`, 35-bit value **0** |
| `C0` | `c0 01 00 00` | id `1`, 14-bit payload **`00 00`** |
| `C0` | `c0 02 00 00` | id `2`, 14-bit payload **`00 00`** |
| `C0` | `c0 08 00 00` | id `8`, 14-bit payload **`00 00`** |
| `C0` | `c0 03 00 00` | id `3`, 14-bit payload **`00 00`** |
| `0x85` | `85` + two 35-bit zeros | absolute **(0, 0)** µm |

This is the OnlineOperate **`0x2C`** prefix (`C5`/`C0`) plus opcode **`0x85`** at wire `(0,0)`. Existing `$H` / work-origin notes stay: [`WIRE-online.md`](WIRE-online.md). This capture adds LightBurn TX evidence for that same Home path.

Gantry **reached 0/0 after the second burst**. Motion after the first burst is not recorded here.

## C0 payloads — record both packings

| Source | C0 14-bit payloads on the Home / ungated `0x85` path |
|---|---|
| LightBurn 2.0.05 Home capture | **`00 00`** on ids `01` / `02` / `08` / `03` |
| KizamuBeam ungated `0x85` to `(0,0)` at speed **100%** | **`7f 7f`** |

**`7f 7f`** is 14-bit `0x3FFF` (16383). **`00 00`** is 14-bit 0.

This capture does **not** prove speed **0** versus an **unclamped 100%** pack. Both byte strings stay on the record. Do not treat either packing as the decoded meaning of the other.

## Post-Home polls — TX seen, RX not captured

After the second burst, LightBurn transmitted:

| Logical TX | Notes |
|---|---|
| `d1 44 00` | post-Home poll |
| `d1 62` | post-Home poll |
| `d4` position reads | position-read family already documented as `D4 00` + id; exact ids from this Frida log are not listed in the decode used here |
| `d1 43` / `d1 45` | post-Home polls after the `d4` reads |

These `D1 4x` / `D1 62` frames sit in the previously unnamed `D1 4x/6x` OnlineOperate group. **Semantic names stay open.** These polls were not in the earlier published capture notes.

## RX / completion — not captured

- Frida log: **32 TX**, **0 RX**.
- Home completion reply, `0x85` inbound node, and poll replies: **not captured**.
- Do not treat gantry arrival at 0/0 as a captured wire ACK.

Later same-day command list (jogs, Go to X69 Y42, Stop, extra polls): [`CAPTURE-lb-commands-2026-12-20.md`](CAPTURE-lb-commands-2026-12-20.md).

## Policy

Docs only. No flash. No COM3 Start. No tube. `机器原点` `0x2B` stays unwired.
