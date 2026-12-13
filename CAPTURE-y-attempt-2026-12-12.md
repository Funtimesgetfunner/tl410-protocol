# Live capture — claimed Y± 1 mm (proxy)

2026-12-12 ~9:30 PM America/Tijuana. User reported Axis Control Distance 1.0 mm, **Y+** then **Y−**.

## Wire (new frames)

| Tick | Logical TX | axis | µm |
|---|---|---|---|
| 2648828 | `D2 01 02 7F 7F 7F 78 19` | **0x02** | **−999** |
| 2650656 | `D2 01 02 00 00 00 07 68` | **0x02** | **+1000** |

`param0=0x01` (earlier X-only capture used `0x00`).

## Position after

Axis poll: X=**209.448 mm**, Y=**187.970 mm**  
Prior Session probe: X≈210.437, Y≈187.969

**Y unchanged** (±1 µm). **X moved ~−1 mm net.** Both D2 frames used axis byte **0x02** (same as confirmed X).

## Conclusion

These clicks did **not** produce a distinct Y axis byte. Likely UI still commanded X (wrong button / axis selector still on X). Y D2 axis remains **unknown**.

## Next

Prefer: close AutoLaser → our `find_y_axis` Session probe (tiny steps, restore).  
Or: retry with Axis Control clearly on **Y** (watch live Y readout change).
