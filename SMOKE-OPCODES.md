# Laser-off opcode smoke (`smoke_opcodes`)

**Tube off / no chiller.** Do not run Pulse, Range Laser On=Yes, powered Start, or a `.out` with non-zero `c0`/PWM. Those DSP effects are **assumed OK from AutoLaser RE, untested**. Opcode map: [`LASER-OFF-OPCODES.md`](LASER-OFF-OPCODES.md).

**Never smoked here:** `机器原点` (`0x2B` / D2 channel `0x03`). **All `E1` subtypes banned live** (`00`/`01`/`03`/`04`/`08`/`09`/`0F`). `E1 00` and `E1 01` (2026-12-13) made `D1 12` 0-byte; `E1 00` then Connect FAIL; `E1 01` LCD **`Laser 1 err`**. Do **not** send extra opcodes to clear. Suite **exits** if `D1 12` dies after a probe.

**Host:** live COM3 is **msi** (laser connected). AutoLaser CAD copy: `E:\autolaser\rea-work\Autolaser\` on DESKTOP-9NLC4RM — do not point it at msi COM3 while this suite holds the port.

**Live run 2026-12-13 ~11:26 America/Tijuana** (controller restarted; **no E1**): raw `D1 12` TX `b2 71` RX n=12 `d1 12 00 00 00 00 00 00 00 07 63 2a` (**alive**). Connect OK, start MPos **0.000,127.402**. CE/D4/`D1 71–74` MPos unchanged. cmd7 `0x82`/`0x83` **no Δ**. D5 field1 +300 → **+4 µm X** (not 300). Laser-off `0x2C` +15 mm X **HIT** (15.000); `D1 02` pause-hold Δ 0 µm; restore end **0.008,127.402**. `D1 12` stayed alive. LCD Laser 1 err = IRL.

## Run (msi COM3)

On the hardware host (or SSH `msilaser` if the FTDI is there):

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
| **All `E1` (`00`/`01`/`03`/`04`/`08`/`09`/`0F`)** | **not run** | `00`/`01` wedged `D1 12`; others not smoked. Do not opcode-clear Laser 1 err |
| Cmd 7 `0x82`/`0x83` scale abs vs rel | Two +1000 X hops; Y ±1 | If neither hop moves, scale still unknown |
| Cmd 9 `D5` fields | Rel XY speeds=0 ±300 µm | Full mode-byte dictionary |
| `CE` aux / 35-bit | Idle + after cmds | State enum (DLL has none) vs panel Idle |
| `D4` param ids | Read-only dump of known ids | Human names beyond Axis poll A–E / bed |
| `D1 71`–`74` | TX + MPos/CE | UI mapping (none in Axis 原点) |
| XOR `0x63` vs `0xAA` | `D1 12` under `0xAA` then restore `0x63` | `SetMainFramWnd(...,1)` eth path |
| Powered Start / Pulse / Range Laser On / non-zero `c0` | **not run** | Assumed OK, untested |

## Driver hooks (KizamuBeam core)

`Session::exchange_logical`, `read_status_ce`, `d4_read`, `set_xor_key` — used by the probe. App Start stays gated.
