# Live capture — Axis Control 1 mm step (proxy)

Source: `captures/tzproxy-jog.log` (new frames after tick ~2260125), 2026-12-12 ~9:23 PM America/Tijuana.  
Action: user set Distance **1.0 mm**, clicked **X+** once.

## CONFIRMED

| Item | Value |
|---|---|
| Not cmd 7 (`0x80`–`0x83`) | Axis Control uses **cmd `0x24`** / opcode **`D2`** |
| Builder | `FUN_18000a950` |
| TX wire | `B1 63 61 1C 1C 1C 1B 7A` |
| TX logical (XOR `0x63`) | `D2 00 02 7F 7F 7F 78 19` |
| RX | `D2 00 00 00 00 00 00 00` (8-byte ack/echo) |
| Layout | `D2` \| `param0`=`0x00` \| `axis`=`0x02` \| signed 35-bit µm |
| Decoded delta | **−999 µm** ≈ **−1.0 mm** |

## Rounding

Vendor style `(int)(mm * 1000.0 + 0.5)` on **−1.0** yields **−999** (toward-zero cast of −999.5). Matches wire.

## Polarity note

UI **X+** produced a **negative** −1 mm on the wire with `axis=0x02`. Treat UI “+” vs machine sign as machine-specific until an X− capture exists. Y axis byte still unknown.

## Preamble

Immediately before the step: COM3 re-open + `D1 09` keepalive, then the `D2` frame.
