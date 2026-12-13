# Laser-off opcode smoke (`smoke_opcodes`)

**Tube off / no chiller.** Do not run Pulse, Range Laser On=Yes, powered Start, or a `.out` with non-zero `c0`/PWM. Those DSP effects are **assumed OK from AutoLaser RE, untested**.

**Never smoked here:** `机器原点` (`0x2B` / D2 channel `0x03`). **`E1 01` banned** after a live COM3 wedge (2026-12-13). After that stall the panel LCD showed **`Laser 1 err`** (~11:18 America/Tijuana). Note only — do **not** send extra opcodes to clear it. Recovery unknown (Cooling Check / WP / power cycle).

**Host (2026-12-13 ~11:19 America/Tijuana):** live COM3 is **DESKTOP-9NLC4RM**, not msi. AutoLaser: `E:\autolaser\rea-work\Autolaser\`. Do not launch AutoLaser or a second probe on COM3 while this suite (or the smoke worker) holds the port.

## Run (DESKTOP-9NLC4RM COM3)

On this PC (`E:\autolaser\rea-work`):

```powershell
cd E:\autolaser\rea-work\tl410-protocol\tw-probe
$env:Path = "$env:USERPROFILE\.cargo\bin;" + $env:Path
cargo run --release --bin smoke_opcodes -- COM3
```

Skips: `SKIP_JOB=1` `SKIP_CMD7=1` `SKIP_E1=1` `SKIP_D171=1` `SKIP_XOR_AA=1` `SKIP_SPR=1`.

Each step prints a `ROW` line: logical TX, XOR TX, RX hex (truncated), MPos Δ µm. **LCD** does not update from host OnlineOperate — note Idle/file list by eye.

## Automated vs IRL

| Candidate | Automated (this binary) | Still IRL |
|---|---|---|
| `D1 01/02/03` during laser-off **0x2C** move | TX + MPos/CE samples mid-move | Same cmds during a **cut** (no chiller → skip) |
| `$X` / `0x4D`/`D6` | TX + MPos/CE (idle) | Alarm-clear when the panel actually shows an alarm |
| E1 `00`/`03`/`08`/`09`/`0F` (+ cmd10 `D1 00`) | TX/RX + MPos | Meaning of payloads / preview bitmap |
| **`E1 01`** | **not run** (banned) | Live 2026-12-13: 0-byte `D1 12`, hung probe; LCD **Laser 1 err** — do not opcode-clear |
| `E1 04 D1 00` after S=0 `.out` | Transfer + tail + MPos 1.6 s | Tube-on Start (skip) |
| Cmd 7 `0x82`/`0x83` scale abs vs rel | Two +1000 X hops; Y ±1 | If neither hop moves, scale still unknown |
| Cmd 9 `D5` fields | Rel XY speeds=0 ±300 µm | Full mode-byte dictionary |
| `CE` aux / 35-bit | Idle + after cmds | State enum (DLL has none) vs panel Idle |
| `D4` param ids | Read-only dump of known ids | Human names beyond Axis poll A–E / bed |
| `D1 71`–`74` | TX + MPos/CE | UI mapping (none in Axis 原点) |
| XOR `0x63` vs `0xAA` | `D1 12` under `0xAA` then restore `0x63` | `SetMainFramWnd(...,1)` eth path |
| Powered Start / Pulse / Range Laser On / non-zero `c0` | **not run** | Assumed OK, untested |

## Driver hooks (KizamuBeam core)

`Session::exchange_logical`, `read_status_ce`, `d4_read`, `set_xor_key` — used by the probe. App Start stays gated.
