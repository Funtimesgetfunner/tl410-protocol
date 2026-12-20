# IRL checks (tube OFF)

## Retest: scaffold SMOKE preview

After the next `smoke_shared` job transfer (or hand-push of rebuilt SMOKE.out):

1. Panel file still named **SMOKE** / **SMOKE OUT**?
2. Preview: expect a **small centred square outline** (10 mm), not blank white.
3. Blue **+** may still sit at the work-origin corner (upper-right on this machine) — that is OK.
4. Power/Speed readouts may be **non-zero** (scaffold inherits AutoLaser params) — **do not Start** unless tube is confirmed OFF; hand on E-stop.
5. Reply: preview yes/no + any Power/Speed numbers shown while Idle.

## Optional Y sanity

1. AutoLaser closed; gantry **not** hard against top-right home (a bit into the bed).
2. Reply whether panel Y still moves with panel Y± (we soft-limited at home earlier).

## Stop / pause / resume (already TX-OK)

Host Stop=`D1 01`, Pause=`D1 02`, Resume=`D1 03`. Home `$H` = `0x2C` work-origin (≈0,0). LightBurn Home TX 2026-12-20 used the same `0x85`+(0,0) path; RX not captured ([`CAPTURE-lb-home-2026-12-20.md`](CAPTURE-lb-home-2026-12-20.md)). LightBurn command-list TX the same day used `D1 01` plus `CE` for Stop; `D1 02` was not seen; RX not captured ([`CAPTURE-lb-commands-2026-12-20.md`](CAPTURE-lb-commands-2026-12-20.md)). `机器原点` still unsafe.

## Absolute Move (done 2026-12-12 America/Tijuana)

Non-zero `0x2C`/`0x85` **PASS** (`probe_abs_2c` +2/+2 mm). No retest needed unless regressions.

## Soft-reset `$X` (TX done)

`probe_soft_reset` msi COM3: **TX OK**, MPos unchanged. If panel ever shows an alarm, try Move → Entsperren / `$X` and note whether it clears (tube off) — that effect still untested.

## Opcode smoke leftovers (after `smoke_opcodes`)

Automated: see [`SMOKE-OPCODES.md`](SMOKE-OPCODES.md). Still needs eyes on the panel:

1. LCD Idle vs `CE` aux while the suite runs (host does not paint LCD).
2. File list after S=0 `SMOKEOP.out` + start-tail (expect a file; **do not Start**).
3. If an **alarm** is on screen, `$X` / Entsperren whether it clears.
4. Never: Pulse, Range Laser On=Yes, powered Start, `机器原点`.
