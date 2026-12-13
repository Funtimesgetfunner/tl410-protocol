# TopWisdom model registry

One markdown profile per controller model. KizamuBeam firmware id stays **`topwisdom`** (shared wire family); **per-model differences** live here + in a device preset JSON.

| Slug | Model | Transport | Bed (mm) | Origin | Preset | Status |
|---|---|---|---|---|---|---|
| [`tl-410c`](tl-410c.md) | TL-410C | serial 19200 / XOR `0x63` | 700×500 | top-right | `generic.topwisdom-tl410c` | **reference (live)** |

**Add a model:** copy [`_template.md`](_template.md) → `models/<slug>.md`, fill Required sections, run the smoke list. Step-by-step: [`../docs/ADDING-A-MODEL.md`](../docs/ADDING-A-MODEL.md).

Architecture (UI → machine → session → wire): [`../docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md).  
TL-410C panel: [`../PANEL-GUIDE.md`](../PANEL-GUIDE.md) · [`../PANEL-MENU.md`](../PANEL-MENU.md).

```mermaid
flowchart TB
  subgraph shared["Shared (fw = topwisdom)"]
    W[topwisdom_wire]
    S[topwisdom_session]
    M[topwisdom_machine]
    B[.out body / scaffold]
  end
  subgraph per["Per model"]
    P[models/slug.md]
    J[presets/.../topwisdom-slug.json]
    C[captures + smoke]
  end
  P --> J
  P --> C
  J --> M
  C --> P
  M --> S --> W
  M --> B
```

### Shared vs per-model

| Concern | Shared code | Override via |
|---|---|---|
| Opcode encoders / XOR frame | `topwisdom_wire.rs` | profile + capture (new encode only if bytes differ) |
| Connect / jog / abs / job session | `topwisdom_session.rs` | axis bytes, timeouts if needed |
| KB Move/Frame/Start backend | `topwisdom_machine.rs` | `ruidaOrigin`, bed from connect/`bedW`×`bedH` |
| Device defaults | preset JSON | baud, dtr, bed, origin, uploadName |
| Forced 19200 on connect | `machine.rs` (TL-410C-safe) | **code change** if your model needs another baud |

If baud or Y-axis byte differ, record it in the profile **and** call it out in the PR — those are still TL-410C hard defaults in code.
