> [!CAUTION]
> **THIS WAS MADE WITH GROK** I AM NOT RESPONSIBLE FOR ANY DAMAGES OR FIRES
>![Whiplash](media/whiplash.gif)
>
> I was unable to test fire the tube on my KH7050 laser cutter as I do not have a chiller yet lol


# TopWisdom / TL-410 protocol notes

Open protocol notes and driver map for **TopWisdom / TZ** laser controllers used with KizamuBeam.

## Maintainer snapshot

| | |
|---|---|
| **License** | [GPL-3.0-or-later](LICENSE) — OK to reuse in KizamuBeam under the same terms |
| **Not in this repo** | Vendor AutoLaser binaries as a product, **Ghidra decompile trees**, and **proxy DLL builds** (scrubbed from history). Protocol facts stay in the markdown. |
| **Start / Job** | **Disabled** / store-only. Upload without Start-tail remains. Laser-off map: [`LASER-OFF-OPCODES.md`](LASER-OFF-OPCODES.md). Details: [`STATUS.md`](STATUS.md). |
| **Driver fork** | [`Funtimesgetfunner/kizamubeam-tl410`](https://github.com/Funtimesgetfunner/kizamubeam-tl410) branch `topwisdom-tl410` · unsigned beta [`v0.1.0-beta.1`](https://github.com/Funtimesgetfunner/kizamubeam-tl410/releases/tag/v0.1.0-beta.1) |
| **Upstream PR notes** | [`docs/UPSTREAM-PR.md`](docs/UPSTREAM-PR.md) (also mirrored under the driver tree) |

Firmware id in the app: **`topwisdom`**. Each MCU model gets its own profile under [`models/`](models/) so boards can be added and smoke-tested without treating TL-410C defaults as universal.

| | |
|---|---|
| **Reference model** | [TL-410C](models/tl-410c.md) — serial **19200 8N1**, XOR TX **`0x63`**, bed **700×500**, origin **top-right** |
| **Add a model** | [`docs/ADDING-A-MODEL.md`](docs/ADDING-A-MODEL.md) · template [`models/_template.md`](models/_template.md) |
| **Architecture** | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — UI → machine → session → wire |
| **Panel (shop TL-410C)** | [`PANEL-GUIDE.md`](PANEL-GUIDE.md) · [`PANEL-MENU.md`](PANEL-MENU.md) |
| **Live status** | [`STATUS.md`](STATUS.md) |
| **Safety** | Shop TL-410C has **no chiller** → no powered Start/cut in reference tests · **Start button gated off** until real path encoding |

---

## Start here

| If you want to… | Open |
|---|---|
| **Add / test another MCU** | [`docs/ADDING-A-MODEL.md`](docs/ADDING-A-MODEL.md) → fill `models/<slug>.md` |
| **See how the driver is layered** | [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) (expandable call chains) |
| **Operate the TL-410C panel** | [`PANEL-GUIDE.md`](PANEL-GUIDE.md) · [`PANEL-MENU.md`](PANEL-MENU.md) |
| **Laser-off opcode map** | [`LASER-OFF-OPCODES.md`](LASER-OFF-OPCODES.md) — connect, status, jog, move, frame, stop; Start store-only / off |
| **Opcode catalog** | [`OPCODES.md`](OPCODES.md) — known opcodes and bytes whose meaning is still unknown |
| **Read opcodes / `.out` format** | [`WIRE-online.md`](WIRE-online.md) · [`FORMAT-out.md`](FORMAT-out.md) |
| **LightBurn Home capture (2026-12-20)** | [`CAPTURE-lb-home-2026-12-20.md`](CAPTURE-lb-home-2026-12-20.md) — `C5`/`C0` + `0x85`+(0,0); RX not captured |
| **LightBurn command list (2026-12-20)** | [`CAPTURE-lb-commands-2026-12-20.md`](CAPTURE-lb-commands-2026-12-20.md) — absolute `0x85` jogs, Go to X69 Y42, Stop; RX not captured |
| **LightBurn circle Frame (2026-12-20)** | [`CAPTURE-lb-frame-2026-12-20.md`](CAPTURE-lb-frame-2026-12-20.md) — absolute `0x85` circle loops; Pause `D1 02` not present; RX 0 |
| **TFL container (`V.L017.110`)** | [`FIRMWARE-tfl.md`](FIRMWARE-tfl.md) — strings and record layout; path bytes stay in `FORMAT-out.md` |
| **Build / COM host split** | [`BUILD-HOST.md`](BUILD-HOST.md) |
| **Upstream KizamuBeam PR notes** | [`docs/UPSTREAM-PR.md`](docs/UPSTREAM-PR.md) |

---

## Model registry (short)

Full table: [`models/README.md`](models/README.md).

| Slug | Model | Status |
|---|---|---|
| `tl-410c` | TL-410C USB serial | Reference — live-proven laser-off |

```mermaid
flowchart LR
  subgraph shared["Shared — fw topwisdom"]
    UI[KB Devices / Move / Laser]
    M[topwisdom_machine]
    S[topwisdom_session]
    W[topwisdom_wire]
    O[.out body]
  end
  subgraph profiles["Per model"]
    R[models/slug.md]
    P[preset JSON]
  end
  UI --> M --> S --> W
  M --> O
  R -.->|bed · origin · baud · axis| P
  P -.-> UI
```

---

## Code map (KizamuBeam)

Driver sources live in the KizamuBeam tree (separate ownership from these protocol docs).

| Layer | Path |
|---|---|
| Presets | `kizamubeam-src/presets/devices/generic/topwisdom-*.json` |
| UX / G-code bridge | `src/laser.ts`, `machine.ts`, `gcode.ts`, `macros.ts` |
| Connect + baud force | `src-tauri/src/machine.rs` |
| Machine backend | `src-tauri/src/topwisdom_machine.rs` |
| Session + wire + `.out` | `src-tauri/core/src/topwisdom_{session,wire,body,}.rs` |
| Probes | `tl410-protocol/tw-probe/` |

Layer diagrams and per-action function chains: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Short version:

1. Copy [`models/_template.md`](models/_template.md) → `models/<slug>.md`.
2. Laser-off smokes only until tube policy is clear; **do not re-enable Start** until non-rect path encoding is proven.
3. Record **CONFIRMED** vs guess; attach captures.
4. Add registry row + preset JSON; call out baud/axis/XOR diffs (may need a small Rust patch in the driver tree).
5. Do **not** invent hardware opcodes or publish vendor decompile / proxy DLLs.

Protocol docs are shop RE for the open driver. Prefer evidence-backed, small PRs.
