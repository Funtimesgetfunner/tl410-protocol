# Upstream PR notes — TopWisdom / TL-410 → KizamuBeam

Fork: [`Funtimesgetfunner/kizamubeam-tl410`](https://github.com/Funtimesgetfunner/kizamubeam-tl410)  
Branch: `topwisdom-tl410` (onto current upstream `main`)  
Protocol docs (GPL-3.0-or-later): [`Funtimesgetfunner/tl410-protocol`](https://github.com/Funtimesgetfunner/tl410-protocol)

## One-line summary

Add optional firmware id `topwisdom` for TopWisdom / TZ DSP (shop reference: TL-410C USB serial @ 19200), with Move/Frame/Home/Stop proven laser-off, `.out` extents scaffold for Range/upload, and **Start disabled** until non-rect path encoding is known.

## What to include for upstream

Keep the driver and UI wiring; **drop or split** fork-only packaging:

| Include | Skip / separate |
|---|---|
| `fw: topwisdom` preset, machine backend, session/wire/body, fixtures, tests | Version bump to `0.1.0-beta.1` (fork beta line) |
| Start disabled (UI + Rust refuse non-upload jobs) | `.github/workflows/release-windows.yml` (fork unsigned NSIS) |
| Laser-off live notes in comments / protocol link | Publishing vendor AutoLaser DLLs or any decompile |

Suggested PR title: `Add TopWisdom (TL-410C) serial driver; keep Start disabled until .out paths`

## Safety (call out in Machine safety)

- Shop reference machine has **no chiller**; no powered Start/cut in our tests.
- AutoLaser rect/square `.out` files are **extents-only**; Start would still send a bbox scaffold + max layer power for arbitrary designs → **Start gated off** (TPR-9).
- Frame / “In Steuerung speichern” (upload without Start-tail) / jog / abs Move remain.

## Tests already green on the fork

```text
cargo test -p kizamubeam-core
# 62 lib + 10 topwisdom_out (incl. reskin≡square69, 100mm preserves c5)
```

Also run upstream’s usual `npm run build` / focused gcode/macros checks before ask-for-review.

## Protocol / license

Protocol notes are **GPL-3.0-or-later** and explicitly OK to reuse in KizamuBeam. They cite SendData RE facts **without** shipping vendor decompile or proxy DLLs.

## Blocked follow-up (not this PR)

Need AutoLaser file-only exports of a **circle or triangle** (and optionally 100×50 + speed/power sweeps) before Start can be reconsidered. See `STATUS.md` in tl410-protocol.
