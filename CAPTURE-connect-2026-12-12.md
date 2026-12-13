# Live capture — AutoLaser Connect (proxy)

Source: `captures/tzproxy.log` via SendData IAT proxy, 2026-12-12 ~8:56 PM America/Tijuana.  
Action: Connect only (user confirmed).

## CONFIRMED from wire

| Item | Value |
|---|---|
| Port | `\\.\COM3` (handle opens successfully) |
| DCB string | `baud=19200 parity=N data=8 stop=1` |
| DCB flags | BaudRate=19200, ByteSize=8, Parity=0, StopBits=0, fDtrControl=1, fRtsControl=1, fOutxCtsFlow=0, fOutX=0 |
| XOR key | **`0x63`** (TX only; RX is plaintext) |

## Connect sequence (first session)

Wire TX is post-XOR. Logical = wire XOR `0x63`.

| Dir | Wire hex | Logical (XOR 0x63) | Meaning |
|---|---|---|---|
| PC→ | `B2 6A` | `D1 09` | connect/keepalive (cmd 0x45) — **no reply expected** |
| PC→ | `B7 63 63 45 B7 63 63 55` | `D4 00 00 26 D4 00 00 36` | cmd 0x26: read params `0x26`, `0x36` |
| ←LASER | `D4 01 00 26 … D4 01 00 36 …` | (plaintext) | param replies |
| PC→ | `B7 63 66 1C` | `D4 00 05 7F` | cmd 4: read id `0x2FF` |
| ←LASER | `D4 01 05 7F` + ASCII | (plaintext) | version `V.L017.104`, `TZD_L017.TFL`, … |
| PC→ | `B2 69` | `D1 0A` | teardown (cmd 0x46) |

### Why our earlier probes looked “dead”

`D1 09` / `B2 6A` alone does **not** produce an RX frame in this capture. Success is the following `D4` exchange. Probing only `B2 6A` and waiting for bytes was the wrong success criterion.

### “ccEccU” myth

ASCII gutter on wire `B7 63 63 45 B7 63 63 55` looks like `.ccE.ccU` because `0x00^0x63='c'`. That is XOR noise over `D4 00 00 26 D4 00 00 36`, not a plaintext handshake string.

## Version reply (excerpt)

NUL/0xFF-padded fields include: `V.L017.104`, `TZD_L017.TFL`, repeated version token.

## Notes

- Proxy scanned COM3–COM100; only COM3 (+ spurious open-success handles on some BT ports during enum) matter.
- A second COM enum/open cycle appears later in the same log (reconnect or UI refresh).
