# Architecture — TopWisdom in KizamuBeam

Shared stack for firmware id **`topwisdom`**: UI panels → TypeScript bridge → `TopWisdomStreamer` → `Session` → wire codecs → USB serial.

Per-model knobs live under [`../models/`](../models/). Contributor path: [`ADDING-A-MODEL.md`](ADDING-A-MODEL.md).  
Panel operator sheets: [`../PANEL-GUIDE.md`](../PANEL-GUIDE.md) · [`../PANEL-MENU.md`](../PANEL-MENU.md).

---

## 1. Stack (UI → machine → session → wire)

```mermaid
flowchart TB
  subgraph ui["KizamuBeam UI"]
    D[Devices]
    M[Move]
    L[Laser / Start]
    C[Console / Macros]
  end

  subgraph ts["TypeScript"]
    laser["laser.ts"]
    gcode["gcode.ts<br/>jogLines · jogToLines · frameGCode · buildJob"]
    machine["machine.ts<br/>connect · send · runJob"]
    macros["macros.ts · macroUi.ts"]
  end

  subgraph invoke["Tauri"]
    mc["machine_connect"]
    ms["machine_send / Cmd channel"]
  end

  subgraph rust["Rust backend"]
    TW["topwisdom_machine.rs<br/>TopWisdomStreamer"]
    SE["topwisdom_session.rs<br/>Session&lt;Transport&gt;"]
    WI["topwisdom_wire.rs<br/>encode_* / decode_* / xor_frame"]
    BO["topwisdom_body.rs + topwisdom.rs<br/>.out scaffold + XOR container"]
  end

  COM[(USB serial MCU)]

  D --> laser
  M --> gcode
  L --> laser
  C --> macros
  laser --> machine
  gcode --> machine
  macros --> machine
  machine --> mc
  machine --> ms
  mc --> TW
  ms --> TW
  TW -->|jog / abs / stop / poll| SE
  TW -->|Start / upload| BO
  BO --> SE
  SE --> WI
  WI --> COM
  SE -->|MPos| TW
  TW -->|GRBL-shaped status + ok| machine
```

**Coordinate rule:** KizamuBeam bed = front-left origin. Wire µm use the model’s work-origin corner (`ruidaOrigin`, TL-410C default `top-right`). Remap with the same helpers as Ruida: `to_ruida_abs` / `from_ruida_abs` / `to_ruida_rel`.

---

## 2. Blocks ↔ panel / KB UI

| Block | User-facing | Panel analogue |
|---|---|---|
| **Connect** | Devices → serial | USB link; panel stays powered |
| **Status** | Move position readout | LCD X/Y |
| **Rel jog** | Move pad | Standby arrows / Axis |
| **Abs move / Frame** | Click bed, Frame | laser-off `0x2C` walk; panel **Range** is the extents box |
| **Home** | Home / `$H` | work origin (定位), not 机器原点 |
| **Soft reset** | Unlock / `$X` | RESET-ish / 复位 |
| **Upload `.out`** | In Steuerung speichern | Memory File write |
| **Start job** | Start | **disabled** / store-only upload (no Start-tail) |
| **Stop / Pause** | Stop / Pause | Pause/Run · host stop |

---

## 3. Call chains (expand a block)

Each dropdown is one user action: UI → TS → streamer → session → wire.

<details>
<summary><b>A. Devices / connect</b></summary>

```mermaid
flowchart LR
  UI[Devices → Connect] --> TS["machine.connect<br/>fw: topwisdom"]
  TS --> INV["invoke machine_connect"]
  INV --> MR["machine.rs<br/>force 19200 + DTR"]
  MR --> TW["TopWisdomStreamer::connect"]
  TW --> SE["Session::connect"]
  SE --> W1["encode_connect_keepalive<br/>D1 09"]
  SE --> W2["encode_read_version<br/>D4 0x2FF"]
  SE --> W3["encode_connect_param_reads<br/>0x26 / 0x36 bed"]
  SE --> XOR["xor_frame · XOR 0x63"]
  XOR --> COM[(COM)]
```

| Layer | Symbol | Role |
|---|---|---|
| TS | `machine.connect` | Opens COM; passes `uploadName`, `ruidaOrigin`, bed |
| Rust | `machine::machine_connect` | Forces **19200**, DTR; spawns streamer |
| Streamer | `TopWisdomStreamer::connect` | Builds `Session`, sets bed from `0x26`/`0x36`, parses origin |
| Session | `connect` | keepalive → version → param reads |
| Wire | `encode_connect_keepalive`, `encode_read_version`, `encode_connect_param_reads`, `xor_frame` | |

Preset: `presets/devices/generic/topwisdom-*.json` · profile: `models/<slug>.md`.

</details>

<details>
<summary><b>B. Status poll (MPos)</b></summary>

```mermaid
flowchart LR
  T["~400 ms timer"] --> P["poll_status"]
  P --> RP["Session::read_position<br/>or read_position_retries"]
  RP --> E["encode_read_position<br/>D1 12"]
  E --> XOR["xor_frame"]
  XOR --> COM[(COM)]
  COM --> D["decode_position_reply"]
  D --> MAP["wire_um_to_bed_mm"]
  MAP --> EM["emit_status<br/>&lt;Idle\|MPos:…\|WPos:…&gt;"]
  EM --> UI[Move readout]
```

| Layer | Function | Role |
|---|---|---|
| Streamer | `poll_status` → `emit_status` | GRBL-like status line |
| Session | `read_position` / `read_position_retries` | |
| Wire | `encode_read_position`, `decode_position_reply` | µm |
| Streamer | `wire_um_to_bed_mm` | origin remap → KB bed mm |

</details>

<details>
<summary><b>C. Relative jog (Move pad)</b></summary>

```mermaid
flowchart TB
  UI[Move pad] --> JL["jogLines / $J=G91…"]
  JL --> SEND["machine.send"]
  SEND --> HL["handle_line"]
  HL --> PJ["parse_jog_or_move"]
  PJ --> REL["to_ruida_rel + vendor_mm_to_um"]
  REL --> JOG["jog_um"]
  JOG --> SX["step_x_um"]
  JOG --> SY["step_y_um"]
  SX --> AX["axis_step_ex"]
  SY --> AX
  AX --> ENC["encode_axis_step<br/>D2 / cmd 0x24"]
  ENC --> COM[(COM)]
```

| Layer | Function | Role |
|---|---|---|
| TS | `jogLines` → `machine.send` | |
| Streamer | `handle_line` → `parse_jog_or_move` → `jog_um` | sign flip per origin |
| Session | `step_x_um` / `step_y_um` → `axis_step_ex` | |
| Wire | `encode_axis_step` | **model-specific axis bytes** |

TL-410C: X=`0x02`, Y=`0x01` + `param0=1`. Avoid axis `0x03`. Re-prove for other MCUs.

</details>

<details>
<summary><b>D. Absolute move / Frame / Home</b></summary>

```mermaid
flowchart TB
  subgraph inputs["Inputs"]
    CLICK["bed click / G0 / $J=G90"]
    FRAME["Frame → frameGCode"]
    HOME["Home / $H"]
  end

  CLICK --> HL["handle_line"]
  FRAME --> RF["run_frame"]
  HOME --> HL

  HL --> ABS["goto_abs_mm<br/>bed mm → wire µm"]
  HL --> WIRE0["goto_wire_um(0,0)<br/>Home only"]
  RF --> ABS

  ABS --> WIRE["goto_wire_um"]
  WIRE0 --> WIRE
  WIRE --> C2C["Session::cmd_0x2c"]
  C2C --> ENC["encode_cmd_0x2c<br/>0x85 + XY µm + speed%"]
  ENC --> COM[(COM)]

  WIRE -.->|Stop mid-settle| STOP["poll_cancel → job_stop<br/>D1 01"]
```

| Layer | Function | Role |
|---|---|---|
| TS | `jogToLines` / `frameGCode` / Home | G0 / `$J=G90` / `$H` |
| Streamer | `goto_abs_mm` | bed mm → wire µm |
| Streamer | `goto_wire_um` | `$H` seeks wire (0,0); settle + cancel poll |
| Streamer | `run_frame` | densify + mid-stream `0x2C` fire; settle endpoints |
| Session | `cmd_0x2c` | |
| Wire | `encode_cmd_0x2c` | opcode `0x85` + XY + speed%. LightBurn Home TX 2026-12-20: `C5`/`C0` + `0x85`+(0,0); C0 **`00 00`** vs ungated 100% **`7f 7f`**. See [`../CAPTURE-lb-home-2026-12-20.md`](../CAPTURE-lb-home-2026-12-20.md). RX not captured. |

</details>

<details>
<summary><b>E. Soft reset / Pause / Resume / Stop</b></summary>

```mermaid
flowchart LR
  subgraph ui["UI / console"]
    X["$X"]
    P[Pause]
    R[Resume]
    S[Stop]
  end

  X --> HL["handle_line"]
  HL --> SR["Session::soft_reset"]
  SR --> WX["encode_soft_reset<br/>0x4D / D6"]

  P --> CP["Cmd::Pause"]
  CP --> JP["job_pause"]
  JP --> WP["encode_job_pause<br/>D1 02"]

  R --> CR["Cmd::Resume"]
  CR --> JR["job_resume"]
  JR --> WR["encode_job_resume<br/>D1 03"]

  S --> RC["request_cancel"]
  RC --> JS["job_stop"]
  JS --> WS["encode_job_stop<br/>D1 01"]
```

| Cmd | Streamer | Session | Wire |
|---|---|---|---|
| `$X` | `handle_line` | `soft_reset` | `encode_soft_reset` |
| Pause | `Cmd::Pause` | `job_pause` | `encode_job_pause` |
| Resume | `Cmd::Resume` | `job_resume` | `encode_job_resume` |
| Stop | `request_cancel` | `job_stop` | `encode_job_stop` |

</details>

<details>
<summary><b>F. Job Start / upload / Save `.out`</b></summary>

```mermaid
flowchart TB
  UI["Start / Save .out / In Steuerung speichern"] --> BJ["buildJob"]
  BJ --> RJ["machine.runJob<br/>optional ;KB_TW_UPLOAD=1 · ;KB_OUT="]
  RJ --> RUN["TopWisdomStreamer::run_job"]
  RUN --> OUT["build_out_from_gcode_lines<br/>→ build_save_out_from_gcode (N layers)"]
  OUT --> CONT["topwisdom:: encode<br/>XOR file container"]
  CONT --> SEND["Session::send_out_file_ex"]
  SEND --> RAW["write_raw slices"]
  SEND -.->|unless upload-only| TAIL["append_start_tail<br/>E1 04 D1 00"]
  RAW --> COM[(COM)]
  TAIL --> COM
```

| Layer | Function | Role |
|---|---|---|
| TS | `buildJob` → `machine.runJob` | optional `;KB_TW_UPLOAD=1`, `;KB_OUT=` |
| TS | `uploadTopWisdomToController` / Save | upload-only or file download |
| Streamer | `run_job` → body builder | |
| Body | `build_out_from_gcode_lines` → `build_save_out_from_gcode` | Save/upload: N path layers, per-layer S/F |
| Body (bbox) | `build_centred_job_out*` | SMOKE / tests only — **not** Start |
| Container | `topwisdom::` encode | XOR file |
| Session | `send_out_file_ex` / `append_start_tail` | raw serial; Start-tail unless upload-only |

Panel check: Memory File → **Range**, Laser On = **No** ([PANEL-GUIDE](../PANEL-GUIDE.md)).

</details>

<details>
<summary><b>G. Macros / Console</b></summary>

```mermaid
flowchart LR
  UI[Console / Macros] --> MP["macroPresets('topwisdom')"]
  MP --> RL["runMacroLines"]
  RL --> SEND["machine.send"]
  SEND --> HL["handle_line"]
  HL --> ACK["ack_ok / ack_err"]
  ACK --> WAIT["longLine waits for synthetic ok"]
```

| Layer | Function | Role |
|---|---|---|
| TS | `macroPresets('topwisdom')` | Home, G0 X0 Y0, soft-reset |
| TS | `runMacroLines` + `longLine` | waits for synthetic `ok`; long timeout on G0/`$H` |
| Streamer | `ack_ok` / `ack_err` | TW has no native `ok` stream |

Laser macros blocked for `topwisdom` in `macroUi.ts` (no App Testfeuer).

</details>

---

## 4. Module map (functions that matter)

```mermaid
flowchart TB
  subgraph machine_rs["topwisdom_machine.rs"]
    conn["connect"]
    poll["poll_status · emit_status"]
    line["handle_line"]
    frame["run_frame"]
    job["run_job"]
    abs["goto_abs_mm · goto_wire_um · jog_um"]
    cancel["request_cancel · poll_cancel"]
  end

  subgraph session_rs["topwisdom_session.rs"]
    scon["connect · disconnect"]
    spos["read_position · read_position_retries · poll_axes"]
    sjog["step_x_um · step_y_um · axis_step_ex"]
    sabs["cmd_0x2c"]
    sctl["soft_reset · job_stop · job_pause · job_resume"]
    sout["send_out_file_ex · append_start_tail · write_raw"]
  end

  subgraph wire_rs["topwisdom_wire.rs"]
    xor["xor_frame"]
    wconn["encode_connect_* · encode_read_version"]
    wpos["encode_read_position · decode_position_reply"]
    wjog["encode_axis_step"]
    wabs["encode_cmd_0x2c"]
    wctl["encode_soft_reset · encode_job_*"]
    wtail["encode_e1_04_d1_00"]
  end

  subgraph body_rs["topwisdom_body.rs"]
    bout["build_out_from_gcode_lines"]
    bscaf["reskin_rect_scaffold · build_centred_job_out*"]
  end

  line --> sjog
  line --> sabs
  line --> sctl
  abs --> sjog
  abs --> sabs
  poll --> spos
  job --> bout
  bout --> bscaf
  job --> sout
  frame --> abs
  cancel --> sctl
  scon --> wconn
  scon --> xor
  spos --> wpos
  sjog --> wjog
  sabs --> wabs
  sctl --> wctl
  sout --> wtail
```

---

## 5. Panel menu → software map

Stock menu levels: [`PANEL-MENU.md`](../PANEL-MENU.md). Operator shortcuts: [`PANEL-GUIDE.md`](../PANEL-GUIDE.md).

| Panel area | Driver interest |
|---|---|
| Standby jog / Axis | Rel D2 jog |
| Origin (定位) | Sets panel work origin — KB Home seeks that wire (0,0) |
| Range | Always ±`e3` extents frame (laser-off); not path outline (Tzoutput IRL 2026-12-13) |
| Start | DSP cut — deferred without chiller |
| File / Memory | Sees uploaded `.out` name |
| Sys Info | Version strings → model profile |
| Zero Point Return / 机器原点 | **Not** wired in KB (`0x2B` unsafe on TL-410C) |

---

## 6. File map

```
tl410-protocol/
  README.md                 ← landing
  models/                   ← per-MCU profiles
  docs/
    ARCHITECTURE.md         ← this file
    ADDING-A-MODEL.md       ← contributor test path
  PANEL-GUIDE.md            ← TL-410C shop operator sheet
  PANEL-MENU.md             ← stock menu tree
  WIRE-*.md · FORMAT-out.md ← protocol depth
  tw-probe/                 ← live serial probes

kizamubeam-src/             ← driver (owned separately)
  presets/devices/generic/topwisdom-*.json
  src/{machine,laser,gcode,macros,macroUi}.ts
  src-tauri/src/{machine,topwisdom_machine}.rs
  src-tauri/core/src/topwisdom_{wire,session,body,}.rs
```
