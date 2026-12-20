# Contributing

These protocol notes are **GPL-3.0-or-later** ([LICENSE](LICENSE)). They are intended for reuse in [KizamuBeam](https://github.com/KizamuBeam/kizamubeam) under the same terms.

## Do

1. Prefer evidence: live captures, AutoLaser `.out` fixtures, or byte-identical round-trips.
2. Mark **CONFIRMED** vs guess in docs.
3. Laser-off / no-chiller shop policy unless tube safety is explicit.
4. Add MCU profiles via [`models/_template.md`](models/_template.md) + [`docs/ADDING-A-MODEL.md`](docs/ADDING-A-MODEL.md).
5. Keep Start/Job disabled for TopWisdom until non-rect `.out` path encoding is proven ([STATUS.md](STATUS.md)).

## Do not

- Publish vendor AutoLaser **decompile** trees or **proxy DLL** builds (scrubbed; ignored in `.gitignore`).
- Invent hardware opcodes.
- Re-enable Start because a rectangle Range looked good — rect/square `.out` files are extents-only.

## Upstream driver PR

See [docs/UPSTREAM-PR.md](docs/UPSTREAM-PR.md). Fork branch: `topwisdom-tl410` on `Funtimesgetfunner/kizamubeam-tl410`.

## Laser-off opcode smoke

Map: [`LASER-OFF-OPCODES.md`](LASER-OFF-OPCODES.md) (connect, status, jog, move, frame, stop). Start stays store-only / off.

`tw-probe` bin `smoke_opcodes` on **msi COM3** — [`SMOKE-OPCODES.md`](SMOKE-OPCODES.md). No tube, no `0x2B` / D2 `0x03`.

## Samples that unblock path RE

AutoLaser **file save only** (no Start/cut): **circle or triangle** `.out`, plus optional 100×50 mm rect and speed/power sweeps — drop under `ground-truth/`.
