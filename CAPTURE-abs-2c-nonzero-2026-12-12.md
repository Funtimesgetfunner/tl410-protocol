# Capture — non-zero `0x2C`/`0x85` absolute goto

**When:** 2026-12-12 ~11:45 PM America/Tijuana  
**Host:** msi (`msilaser`) COM3 @ 19200 8N1, tube **OFF**  
**Tool:** `tw-probe` `probe_abs_2c.exe COM3 2 2` (built on DESKTOP-9NLC4RM)

## Result — **HIT / PASS**

| Step | X mm | Y mm |
|---|---|---|
| before | 49.993 | 0.002 |
| target (+2,+2) | 51.993 | 2.002 |
| after abs | 51.989 | 2.000 |
| restored | 49.997 | 0.003 |

- Δ ≈ +1.996 / +1.998 mm  
- err_to_target ≈ 0.004 / 0.002 mm  
- Wire: OnlineOperate `0x2C`, opcode `0x85`, absolute work µm (same packing as Home)

Confirms KizamuBeam Move abs / Frame corners path for arbitrary XY (not only work-origin zeros).
