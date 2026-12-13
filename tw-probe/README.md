# tw-probe

Session live probes for TopWisdom / TL-410C. **Tube off.** Host: **msi COM3** @ 19200.

Do **not** probe `机器原点` (`0x2B`) or D2 axis `0x03`.

| Bin | Role |
|---|---|
| `tw-probe` | Connect / version / MPos / axes |
| `smoke_shared` | Jog + idle D1 stop/pause/resume + optional 0x2C + S=0 job |
| **`smoke_opcodes`** | Remaining unknown opcodes (see [`../SMOKE-OPCODES.md`](../SMOKE-OPCODES.md)) |
| `probe_abs_2c` | Non-zero abs `0x2C`/`0x85` |
| `probe_soft_reset` | `$X` / `0x4D` TX only |

```powershell
cargo run --release --bin smoke_opcodes -- COM3
```
