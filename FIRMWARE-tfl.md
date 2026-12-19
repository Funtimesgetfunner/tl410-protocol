# TFL firmware container (`V.L017.110`)

Status: **container and panel strings observed** on vendor image `TZD_L017.TFL` (501506 bytes, SHA-256 `80a59e66fa05660eeed22b036339673aeb4e86f371438c042b68f241d88bfc24`). The image is **not** in this repo. Shop connect capture is the older build `V.L017.104` with the same file name. This pass did not open COM3.

Path / power **bytes** stay in [`FORMAT-out.md`](FORMAT-out.md). Online `0x2C` contour is out of scope here.

## Copyright / what this repo publishes

**Safe here (original analysis):** sync/record layout, XOR `0xAB` + 16-bit swap rule, token-prefix stats, fair-use panel label excerpts for interoperability, SHA-256 of the shop image.

**Do not commit (vendor product):**

| Withhold | Why |
|---|---|
| `TZD_L017.TFL` / `.tld` / full ROM dumps | Proprietary firmware binary |
| `TZD_L017_110.rar` and similar archives | Redistributes the same image |
| Full decoded UI string table | Verbatim product localization |
| Decoded record dumps / token streams | Reconstructs substantial program content |
| Disassembly or Ghidra/IDA project of the image | Same — substantial literal copy |

Keep the image outside git (shop path only). `.gitignore` blocks `*.TFL` / `*.tld`.

## Header

| Offset | Bytes | Reading |
|---|---|---|
| `0x00` | `V.L017\0` | family |
| `0x07` | `0x01` | format byte, unnamed |
| `0x0B` | `07 A6 CA` | big-endian length `501450` = file size − `0x38` |
| `0x15` | `L017` | model |
| `0x19`–`0x37` | `00` | pad |

Bytes at `0x08`, `0x0E`, `0x10`, and `0x14` did not match a sum, XOR, or CRC-32 of the payload.

## Records

Each record starts with sync `42 B2 F0 05 78 ED CE 01 12 3B`, then four bytes `K, K XOR param, K, K XOR tail`. `K` changes per record. `tail` is `0x30` on the first record and `0x33` on the rest. `K` is **not** the payload key.

| # | Offset | Param | Payload | Contents after decode |
|---|---|---|---|---|
| 0 | `0x38` | `0x78` | 373384 | token stream |
| 1 | `0x5B2CE` | `0x00` | 83074 | panel strings |
| 2 | `0x6F75E` | `0x72` | 12026 | neither strings nor the token prefix |
| 3 | `0x72666` | `0x07` | 31780 | same token stream |
| 4 | `0x7A298` | `0x72` | 848 | one token |
| 5 | `0x7A5F6` | `0x70` | 66 | short |
| 6, 8 | `0x7A646`, `0x7A692` | `0x7D` | 22 | UTF-16 `V.L017.110` |
| 7, 9 | `0x7A66A`, `0x7A6B6` | `0x7D` | 26 | UTF-16 `TZD_L017.TFL` |
| 10 | `0x7A6DE` | `0x43` | 22 | trailer through EOF |

Identity records are a `u16` whose low byte is `0xAE`, then the UTF-16 string. The four prefixes are `30 AE`, `20 AE`, `D0 AE`, `C0 AE` (version, filename, version, filename).

PC tools that name `TZD_L017.TFL` (AutoLaser, TLSim) do not contain this sync. Decode is on the controller.

## Payload decode

For each record payload:

1. XOR every byte with **`0xAB`**.
2. Swap the two bytes of each 16-bit word.

Checked on the four identity records, then on the whole string record. zlib does not expand records 0–3.

The string record is UTF-16: `\` between phrases, `|` between languages. `#` is an LCD line break inside a phrase. Languages read cleanly: simplified Chinese, English, traditional Chinese, Italian, Spanish, Portuguese, Vietnamese.

## Program records are not the `.out` opcode table

After the same decode, records 0 and 3 are a **16-bit little-endian halfword stream**, not a Cortex-M image (no vector table; Thumb `push {…,lr}` does not survive decode). A Thumb hit on the **still-encoded** file was a false positive on raw `DD B4` (= encoded `0x761F`).

Searching that stream for `.out` opcode-then-length pairs (`0x80`+11, `0x81`+5, `0x82`+3, `0xA1`+5, `0xC0`+4, `0xC5`+7, `0xE2`+2) finds only scattered hits. Longest packed run is **1**. Start / path dispatch is still **not** lifted; host path bytes stay in [`FORMAT-out.md`](FORMAT-out.md).

## ISA — TMS320C28x (`MOVW DP`) with continuity

**Texas Instruments C28x** (C2000). Not a custom VM marker. Continuity checked with a length-aware walker (SPRU430 + public goodasm C28x opcode table); **no** full disassembly listing in git.

| Fact | Detail |
|---|---|
| Dominant halfword `0x761F` | **`MOVW DP, #16bit`** (SPRU430: `0111 0110 0001 1111` + immediate) |
| Counts (record 0 / 3 / 4) | 18798 + 2054 + 1 = 20853 — entire raw `0xB4DD` population |
| Following halfword | DP page immediate; top `0x0315` / `0x0318` / `0x0316` / … |
| Continuity (record 0) | **≈84%** of `MOVW DP`→next gaps fully decode on unambiguous C28 fills (**≈88%** if C27-compat ACC-shift forms included); first-after-DP ≈**98%**; longest greedy streak **1798** |
| Other opcodes in those gaps | `movl` (incl. `MOVL loc32,XARn`), `mov`, `B …,COND` (`0xFFEx`), `MPYXU`, `movb`/`MOVB XARn`, `sbf`/`sb`, `lcr`, `EALLOW`/`EDIS`, … |
| Record 3 | Same walker ≈**87%**; **232** LCR-like sites / **89** unique targets (33 shared with record 0’s 5009) — distinct section, not a copy |
| Marketing / manual | “32-bit … FPU … up to 150 MHz” |

### Silicon — TMS320F28335PGFA (shop marking)

| Clue | Reading |
|---|---|
| Record 0 size | **186692** halfwords → larger than F28334 **128K×16** flash; fits **F28335 256K×16** |
| `EALLOW` windows | `MOVW DP,#0x01C0` → **0x7000** SysCtrl; `DP,#0x01BE` → **0x6F80** GPIO_CTRL |
| Other DP hits | GPIO data/int, ePWM1–6, PIE — F2833x peripheral map |
| Board marking (IRL, 2026-12-19) | **TMS320 F28335PGFA**; lot `G4A-79O0LDW`; rev `G4`; TI logo |

Silicon is **TMS320F28335PGFA** (176-pin LQFP, −40…85 °C). JTAG IDCODE not taken. No firmware binary in git.

### Record roles (brief)

| # | Role |
|---|---|
| 0 | Primary C28x program |
| 1 | Panel UI strings |
| 2 | **Not code** (no `0x761F`); opaque ~12 KB blob |
| 3 | Second C28x section (~87% continuity; 232 LCR-like / 89 unique targets; not a copy of 0) |
| 6–9 | Version / filename identity |

**Ruled out:** Cortex-M Thumb as the decoded ISA; `0x761F` as non-CPU magic; F28334 as the only on-chip flash target for this image size.

**Custom flash:** C2000/CCS is the right tooling family; packager, load map, bootloader, and explicit flash authorization remain open. Analysis only.

Image: public TopWisdom `V.L017.110` package, SHA-256 match above. Binary stays out of git.

## File Work names (strings only)

These are panel labels in this image. They do **not** assign new `.out` opcodes. Cut speed, power, and path packing remain the `c5` / `c0` / `cd` / `0x80`–`0xa2` map in [`FORMAT-out.md`](FORMAT-out.md).

| Chinese | English | Notes |
|---|---|---|
| 文件工作模式 | File Work Mode | job run, not keypad jog |
| 运行 | Run | panel verb for a job |
| 运行中... | Working... | already on the status line in [`PANEL-GUIDE.md`](PANEL-GUIDE.md) |
| 存储并执行 | Save and Execute | already documented; keep **No** so download does not auto-run |
| 工作起始位置: | Work Start Pos: | name only; which `.out` field is open |
| 是否发光 | If laser on | name only |
| 开光延时 / 关光延时 | Open Delay / Close Delay | also grouped as Laser on/off delay; `.out` id open |
| 光强1: / 光强2: | Power1: / Power2: | status labels |
| 最大/最小光强 | Power Max/Min | matches the `c0` min/max percent map; bytes not re-derived here |
| 打孔光强(%) | Drill Power(%) | name only |
| 加工速度 | Work Speed | cut speed (`c5` sub2 on Cut files) |
| 空程速度 / 空程加速度 / 加加速度 | Idle Speed / Idle Acc / Jerk | rapid between cuts; continuous profile, not per-chord `0x2C` |
| 速度模式 | Speed Mode | next entries are 普通/Normal and 快速/Fast |
| 按键点动距离 | Key Move Dist. | one keypad step |
| 按键连续模式 | Key Move Continue | keypad hold-to-run, not host streaming |
| 边框速度 | Run Speed | border / Range, already in the panel guide |
| 不支持雕刻工作! | Do not support scan in this mode! | raster can be refused |

Host **Start** stays gated. This image does not show a separate start opcode, and it does not show whether File Work feeds the same interpolator as a streamed path or only the saved `.out` body.
