# TL-410 / TL-410C stock panel — menu levels

Easy-read map of the **stock controller UI**. Primary layout from the official TopWisdom **TL-410 User's Manual** (2016, Main Menu Fig. 5-12). That book’s controller drawing is labeled **TL-410C**. Later leaf names (Cooling Check, Display Track, Menu→Range) come from the **TL-A1** manual `E:\autolaser\rea-work\tl410-full.txt` — not a TL-410C firmware dump.

**Nav:** ▲▼◄► move · **hand/Select** toggle options · **Enter** open/confirm · **ESC** back · **Menu** opens Level 1 from standby.

Operator shortcuts (Range / Start / File): see [`PANEL-GUIDE.md`](PANEL-GUIDE.md).

---

## Level 0 — Standby (home screen)

After boot / init. Status: `Idle...` / `Working...` / `Pause`.

```
Standby
├── [hard keys]  → jump screens (table below)
├── Enter        → Level 0b quick list
├── Speed        → work / idle speed edit
└── Power        → min / max power edit
```

### Hard-key jumps (not inside Menu)

| Key | Opens |
|---|---|
| **File** | Memory File list |
| **U-Disk** | U Disk File list |
| **Menu** | **Main Menu** (Level 1) |
| **Range** | Range / frame preview (uses Menu→…→Range params) |
| **Axis** | Single-axis move |
| **Origin** | Set work start (定位) |
| **Pulse** | One-shot test fire |
| **Start** | Run current file |
| **Pause/Run** | Pause / resume / stop Range walk |
| **RESET** | Soft reset → Return point |
| **EMERGENCY** | Hardware stop |

### Level 0b — Standby → Enter

| Item | Notes |
|---|---|
| **Layer Parameter** | Layer #, Work/Idle Speed, Power Min/Max, Speed Factor, Speed Mode |
| **Clear** | Clear completion count for current file |
| **Focus** | Autofocus (if equipped; uses Laser → Focus Length) |
| **Knife / …** | Rotary-cutter machines only (Knife, Nip Rolls, Automation, …) |

---

## Level 1 — Main Menu

**Official layout** (TL-410 Fig. 5-12):

```
Main Menu                          [Network: Connect / Disconnect]
├── Memory File
├── U Disk File
├── File Set
├── Integrate          ← machine / laser / axis / user / home
├── System Test
└── Sys Info           ← version, upgrade, admin, factory reset
```

The **TL-A1** manual (`tl410-full.txt`) uses flatter or renamed leaves. Same jobs, later English:

| Official 2016 (Fig. 5-12) | TL-A1 manual name |
|---|---|
| File Set | File Settings (under File) |
| Integrate → … | Axis Move, User, Axis, Zero Point Return, Equipment, Laser as nearer top-level |
| Sys Info | System (+ Language, Records) |
| Back Set | Zero Point Return |
| Laser Set / Axis Set / User Set / Equipment Set | Laser / Axis / User / Equipment |

If your LCD shows **Integrate**, use the official tree below. If items sit one level higher, same leaves — just fewer clicks.

---

## Level 2+ — under Main Menu

### Memory File

```
Memory File
├── (list) ▲▼ highlight · Select = jump to current · preview pane
└── Enter →
    ├── Reading File / Read File     ← make current job
    ├── File Edit
    │   ├── Layer Parameter          (Blowing, Power, Speed, On/Off Delay, …)
    │   └── File Parameter           (feed times / length mm)
    ├── Write to U Disk
    ├── Delete
    └── Delete all
```

Hard **File** key = shortcut here.

### U Disk File

```
U Disk File
├── (list)
└── Enter →
    ├── Write to Memory              ← copy onto card
    └── Delete
```

Hard **U-Disk** key = shortcut here.

### File Set (File Settings)

```
File Set
├── Save Type            General | Temporary (Temp)
├── Current Select / Save as CurSel     Yes | No
├── Save and Execute     Yes | No        ← keep No for RE
└── File Work Mode       General | Cycle
```

### Integrate

```
Integrate
├── Laser Set
├── Equipment Set
├── Axis Set
├── Back Set             (= Zero Point Return)
└── User Set
```

#### Laser Set

```
Laser Set
├── Laser Type           Common(CO2) | RF | RF (pre-ignition)
├── Frequency / PWM Frequency (Hz)
├── Laser Min / Max      PWM duty %
├── PWM DIR
├── X / Y Compensation (+ %)
├── On Delay / Off Delay (ms)
└── Focus Length (mm)
```

#### Equipment Set

```
Equipment Set
├── Table Mode           General | Double (+ Table Size)
├── Laser Config         e.g. Single
├── Equipment Type       Common | Round | Knife | Ribbon Cutter
├── Z/U Option           Z Axis | Feeding | Lifting | …
├── OUT1                 Completion | Feeding | Laser | Press | Work Status | Pen | Nip Rolls
├── Feeding First
├── Beep / Buzzer
├── Power off Delay (ms)
└── (Round only) Reference Diameter / Reference Resolution
                 → related: Diameter (when Round) for new material
```

#### Axis Set

```
Axis Set
└── per axis (X / Y / Z / U …)
    ├── Resolution       (+ measure Set/Actual helper)
    ├── Max Speed
    ├── Corner / Stop Speed
    ├── Acceleration
    ├── Jerk
    ├── Max Range
    ├── Backlash
    ├── Direction Polarity
    ├── Limit Polarity
    ├── Jog Polarity
    ├── Protection       limit detect
    └── Edge Trigger
```

#### Back Set (Zero Point Return)

```
Back Set
├── Init / Automatic     which axes home on power-up (Open/Close)
└── Manual Back
    └── X / Y / Z / U … back to origin   (Pause stops)
```

#### User Set

```
User Set
├── Protection / Door    cover open detect + polarity
├── Return point         mechanical origin | none | positioning point
├── Jog Continue         Open (hold) | Close (step)
├── Jog Step (mm)
├── Jog Speed (mm/s)
├── Return / Back Speed (mm/s)
├── Pulse Time (ms)
├── Feeding Delay
├── Min Acc / Idle Speed / Idle Acc / Idle Jerk / Idle Delay
├── Cooling Check        TL-A1 name; 2016 says Water Protect. Open = WP water-protect (tube cooler), not MCU temp
├── Pulse Blowing
├── Display Track        TL-A1: LCD working-track simulation. Not the Range walk
├── Speed Limit Mode
├── Times Alarm
└── Times Homing
```

2016: the **Range** key opens the scale screen (If Laser On, Run Speed, Power, OK/Cancel) — “run scale” / “cutting the scale”, system-default power. TL-A1: hard **Range** runs immediately; **Menu → Range** edits those params; Laser On Yes/No = cut/walk **the border** of the working range. Not the vector contour. Hard key always runs the scale.

### System Test

```
System Test
├── IO Input test
├── IO Output test
├── Clock
├── SRAM
└── Flash
```

### Sys Info / System

```
Sys Info  (System in the TL-A1 manual)
├── Version
├── System Upgrade / Sys. Update     (U Disk .TFL)
├── Administrator                    (default pwd 00000000)
│   ├── Time, ID, WIFI SSID
│   ├── Admin password
│   ├── Password Status / lock dates / times
│   ├── Password Preview / Export
│   └── Factory Data Backup
├── System Test                      (same as Level-1 System Test on some builds)
└── Factory Data Reset               (pwd 12344321)
```

### Extra names in the TL-A1 manual

```
Language     Chinese | English | Trad. Chinese | Korean | Russian | …
Records      Power On / Laser On / Work Time / Process Times / X·Y travel
             (clear: Select + pwd 12344321; Menu + same = clear all)
Axis Move    same as hard Axis   (Laser On, jog/goto X Y Z U)
Network      IP, Wi-Fi AP | Station
Diameter     Round / wheel machines only
```

---

## Range (frame) — where it lives

```
Standby
├── hard Range                    → run frame now
└── Menu → … → Range params       → Laser On Yes|No, Run Speed, Power
    then hard Range (or Range on that screen)
```

**Scale walk:** Laser On = **No**. Proven: SMOKE square Range walk OK on this machine. A path file still Ranges the extents box.

---

## One-page tree (scan this)

```
Standby
├─ File ────────────────── Memory File → Reading / Edit / UDisk / Delete
├─ U-Disk ──────────────── U Disk File → Write to Memory / Delete
├─ Axis ────────────────── Single-axis move (Laser On!)
├─ Range ───────────────── Job scale walk/cut (Laser On!) — not the path
├─ Speed / Power / Origin / Pulse / Start / Pause
├─ Enter ───────────────── Layer Param / Clear / Focus [/ Knife…]
└─ Menu ── Main Menu
           ├─ Memory File
           ├─ U Disk File
           ├─ File Set
           ├─ Integrate
           │  ├─ Laser Set
           │  ├─ Equipment Set
           │  ├─ Axis Set
           │  ├─ Back Set
           │  └─ User Set   (+ Range params on many builds)
           ├─ System Test
           └─ Sys Info / System
              ├─ Version / Upgrade
              ├─ Administrator
              └─ Factory Reset
```

---

## Sources

1. **Official Main Menu figure** — TopWisdom TL-410 User Manual, ManualsLib [page 78 / Fig. 5-12](https://www.manualslib.com/manual/2322055/Topwisdom-Tl-410.html?page=78): Memory File, U Disk File, File Set, Integrate, System Test, Sys Info.
2. **Integrate children** — same manual §§5.4.x (Laser / Equipment / Axis / Back / User Set).
3. **TL-A1 manual** — `tl410-full.txt` §3.1–3.3 (later menu names: Cooling Check, Display Track, Current Select). Not the TL-410C board book.
4. **This panel faceplate** — `media/panel-face.jpg` (hard-key map).

Vendor download hub: [topwisdom.com.cn Download](http://www.topwisdom.com.cn/Download/index/l/cn/id/19/p/1.html) (TL-410C 说明书).
