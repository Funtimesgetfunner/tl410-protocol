# COM3 connect probe — 19200 / B2 6A

Time: 2026-12-12 20:39:47 America/Tijuana  
Host: msilaser `192.168.0.127` (SSH)  
Approved payload only: XOR’d connect, no jog/move/start-job.

## Settings

- Port: **COM3** (present among COM12,13,14,7,15,9,3)
- Baud: **19200 8N1**
- Handshake: None (no CTS)
- DtrEnable: True, RtsEnable: True
- TX: `B2 6A` (= logical `D1 09` XOR `0x63`)

## Result: **NO_REPLY**

| Step | Outcome |
|---|---|
| Open | OK |
| Passive listen 1.0 s pre-TX | nothing |
| Write | OK (2 bytes) |
| Listen 3.0 s | nothing |
| Late listen 1.5 s | nothing |

Raw reply hex: *(empty)*

## Notes

Write path works on this VCP. Controller either did not answer, is not listening on this UART path, or needs a different key/session prelude (`0xAA` / `SetMainFramWnd`) not covered by this approved probe.

## Follow-up: key 0xAA — 2026-12-12 20:51 America/Tijuana

Same settings; TX **`7B A3`** (logical `D1 09` XOR `0xAA`).

| Step | Outcome |
|---|---|
| Open | OK |
| Write | OK |
| Reply / late | **nothing** |

**Result: NO_REPLY.** Both DLL XOR keys exhausted on bare VCP connect. Next: capture AutoLaser connect (proxy / USBPcap) or eth :222.
