# Model profile — `<MODEL>`

Copy this file to `models/<slug>.md` (e.g. `tl-410c.md`). Fill every **Required** row before claiming jog/Frame/Start works. Link captures under `tl410-protocol/CAPTURE-*.md` or a folder `models/<slug>/`.

Guide: [`../docs/ADDING-A-MODEL.md`](../docs/ADDING-A-MODEL.md) · diagrams: [`../docs/ARCHITECTURE.md`](../docs/ARCHITECTURE.md).  
If your faceplate matches the shop TL-410C: [`../PANEL-GUIDE.md`](../PANEL-GUIDE.md) · [`../PANEL-MENU.md`](../PANEL-MENU.md).

| Field | Value |
|---|---|
| **Slug** | `…` (filename without `.md`) |
| **Marketing name** | |
| **Panel / MCU family** | TopWisdom / TZ… |
| **KizamuBeam preset id** | `generic.topwisdom-…` (or draft) |
| **Firmware strings** | (from `D4` version / Sys Info) |
| **Author / date** | |
| **Safety notes** | chiller? tube policy? |

---

## 1. Transport (Required)

| Knob | Value | How proven |
|---|---|---|
| Link | serial / eth / both | |
| Serial baud / framing | e.g. `19200 8N1` | AutoLaser DCB / capture |
| TX XOR key | e.g. `0x63` | |
| RX XOR? | usually **plaintext** | |
| DTR / RTS on open | | |
| COM chip | FTDI / CH340 / … | |

---

## 2. Work area & origin (Required)

| Knob | Value | How proven |
|---|---|---|
| Bed W × H (mm) | | panel + connect `0x26`/`0x36` |
| Panel work-origin corner | top-right / top-left / … | panel Origin + KB click test |
| KB `ruidaOrigin` setting | same vocabulary | |
| Wire (0,0) matches panel? | yes/no | `D1 12` vs LCD |

---

## 3. Motion opcodes (Required before Move)

| Action | Opcode / packing | Axis bytes / notes | Live? |
|---|---|---|---|
| Relative jog | D2 / `0x24` … | X= · Y= · param0= | |
| Absolute goto | `0x2C` / `0x85` … | speed% field? | |
| Work-origin Home | wire (0,0) via abs? | | |
| Soft reset | `0x4D` / D6? | | |
| Stop / Pause / Resume | D1 01/02/03? | | |

**Do not** enable App Home → machine limit-seek (`机器原点` / `0x2B`) until proven safe on that board.

---

## 4. Job / `.out` (Required before Start or upload)

| Knob | Value | How proven |
|---|---|---|
| Serial raw `.out` accepted? | | |
| Start-tail | `E1 04 D1 00` or other | |
| Upload-only (no Start) | | |
| Scaffold / extents-only OK? | | panel **Range** laser-off |
| Eth chunk transfer | unused / proven | |

---

## 5. Smoke checklist (laser-off)

Copy results into a dated capture note.

- [ ] Connect + version string
- [ ] `D1 12` position matches panel
- [ ] Relative jog X ±1 mm, then Y ±1 mm (signs vs KB pad)
- [ ] Absolute goto non-zero XY; Stop mid-move
- [ ] Home → wire work origin
- [ ] Soft reset TX (alarm-clear optional)
- [ ] Save/upload `.out`; panel Range outline matches extents
- [ ] KB corner click matches IRL (origin setting)

**Powered Start / Pulse / Laser-On Range:** only if the shop allows tube-on tests — record separately.

---

## 6. Diff vs TL-410C reference

What differs from [`tl-410c.md`](tl-410c.md)? Baud, bed, origin, Y axis byte, XOR, Start-tail, scaffold, eth-only, …

| Item | TL-410C | This model |
|---|---|---|
| | | |

---

## 7. Preset sketch (for KizamuBeam)

```json
{
  "id": "generic.topwisdom-<slug>",
  "name": { "en": "TopWisdom <MODEL> (USB)" },
  "fw": "topwisdom",
  "bedW": 0,
  "bedH": 0,
  "ruidaOrigin": "top-right",
  "conn": "serial",
  "baud": 19200,
  "dtr": true,
  "uploadName": "KIZAMU",
  "source": "fill-me"
}
```

Until the Rust backend reads a full “model profile”, treat **baud / axis bytes / XOR** as code or docs deltas — do not assume the TL-410C defaults.
