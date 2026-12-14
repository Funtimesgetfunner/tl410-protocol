# TL-410C control panel — operator cheat sheet

Shop: laser PC **msi** (COM3 FTDI), work origin **upper-right**, **tube OFF** unless Funtimesgetfunner says otherwise.  
**No chiller** → do **not** live-prove Start/cut, Pulse, or Range with Laser On = Yes. Fire/laser-on opcodes are assumed OK and documented untested.  
The MCU has **no onboard laser-temp sensor**. Tube overheat is only the **WP** water-protect pin (and only if Cooling Check is Open).  
Photo of *this* panel: [`media/panel-face.jpg`](media/panel-face.jpg). Manual: 2016 *TL-410 User's Manual* (`User's Manual for TL-410 Laser Engraving and Cutting Control System.pdf`) — board drawing is labeled **TL-410C**. `tl410-full.txt` is the **TL-A1** book, not this card.  
**Full stock menu tree (levels):** [`PANEL-MENU.md`](PANEL-MENU.md).

**There is no “Frame” key and no “Contour” key.** Job-box scale = hard key **Range** (走边框), top-right of the 3×3 block (next to Origin).

Chinese in parentheses = common TopWisdom wording; faceplate on this machine is English.

---

## Contour vs Range

| Name | What it is |
|---|---|
| **Range** (panel key) | Walk or cut the job **scale** — the extents rectangle. 2016 §5.2.5: “run scale” / “cutting the scale”. TL-A1 §3.2.6: “walk the border” / “cut the border” of the **working range**. Same motion. |
| **Outline** (PC layer) | Vector stroke exported into the `.out`. **Start** runs it. KB **Kontur** / laser-off Frame (`0x2C`) is this path, not the Range key. |
| **Contour** (one sentence in the 2016 book, §4.4.4) | CAD **Carve** fills inside the vector contour. Not a key. |
| **Start** | “Start working” — the file’s Outline and/or Carve layers. |

Range power, if Laser On = Yes, is the **system default**, not the file layer. A laser-on Range does not prove layer power encoding.

## Range / scale now (laser off)

Walk the **±`e3 01` job extents rectangle** without cutting — **not** the design polyline.

**IRL (2026-12-13 America/Tijuana):** Funtimesgetfunner Ranged AutoLaser **`Tzoutput.OUT`** (LCD preview showed circle + square + red triangle). Head still only drew a **work-area rectangle**. Same for KB Saves with real `0xa1` paths. So panel **Range always frames extents**; path proof is LCD preview / KB **Kontur** (or eventual Start — still gated). Do not treat “Range didn’t follow the circle” as a Save-path bug.

1. Leave Memory File if you are in it: press **ESC** (middle-right of the 3×3) → standby (`Idle...`).
2. Confirm a file is selected (standby title + preview). **SMOKE.OUT** (e.g. file 207) shows a small square — enough for framing.
3. **Menu** (D-pad bottom-right) → **Range**.
4. Set **Laser On** (激光开) = **No** (walk border only).  
   - **Yes** = cut/engrave the border if the tube is armed.  
   - Toggle with the **hand / Select** key (D-pad center).
5. Optional: **Run Speed** (mm/s). Power only matters if Laser On = Yes.
6. Either stay on that screen and press **Range**, or **ESC** to standby then press **Range**.
7. Head traces the **extents frame**. **Pause/Run** stops early. **EMERGENCY** if anything is wrong.

If Menu→Range is already Laser On = No: standby → **Range** only.

**Proven on this machine:** Funtimesgetfunner — **SMOKE** square Range (2026-12-12); vendor **Tzoutput** path file still Ranges the extents box only (2026-12-13).

---

## This panel — physical map

```
[RESET]                                              LCD
                                                          ┌─ D-pad ─────────────┐
                                                          │ Speed    ▲    Power │
                                                          │    ◄  [hand]  ►     │  hand = Select
                                                          │ File     ▼    Menu  │
                                                          └─────────────────────┘
                                                          ┌─ 3×3 ───────────────┐
                                                          │ Pulse  Origin Range │  ← Range = frame
                                                          │ Axis   U-Disk  ESC  │
                                                          │ Start  Pause  Enter │  Enter = curved arrow
                                                          └─────────────────────┘
 green numpad 0–9 . CL   (1/2 also z+ / z−)

                    [ EMERGENCY ]  mushroom, below faceplate
```

| Faceplate | Role |
|---|---|
| **RESET** (small red, top-left) | Soft reset from any state; returns toward **Return point** (User setting) |
| **EMERGENCY** (mushroom) | Hardware E-stop |
| **Speed** / **Power** | Edit work speed / min·max power (also after Pause during a job) |
| **File** | Memory file list |
| **Menu** | Main menu |
| **hand** (D-pad center) | **Select** — standby: jog High/Slow; menus: toggle Yes/No & non-numeric options |
| **Arrows** | Jog X/Y (standby) or move cursor; during a job: ◄/► bump power ±1% |
| **Pulse** | One-shot test fire (duration = User → Pulse Time) — live if tube on |
| **Origin** | Set work start (定位) for the selected job |
| **Range** | Job **scale** / 走边框 — extents rectangle, not the path |
| **Axis** | Single-axis / Z·U move UI (also has its own Laser On — keep **No**) |
| **U-Disk** | USB file shortcut |
| **ESC** | Back / cancel |
| **Start** | Run current file — **not** outline |
| **Pause/Run** | Pause / resume; stop a Range walk; from Stop → return to anchor |
| **Enter** (↷) | Confirm; standby → Layer / Focus / Clear menus |
| **CL** | Clear numeric entry |

Status: `Idle...` / `Working...` / `Pause`.

---

## Select a file

1. **File** → Memory File list.
2. ▲▼ highlight (preview upper-right). **hand/Select** jumps to the currently selected file.
3. **Enter** → choose:
   - **Reading File** — make this the current job (required before Start/Range matter)
   - **File Edit** — layer speed/power, delays, feed
   - **Write to U Disk** / **Delete** / **Delete all**
4. **ESC** → standby; title bar shows the name.

Also: **U-Disk** hard key, or **Menu → File → Memory File / U Disk File / File Settings**.

U Disk copy-in: open U Disk File → **Enter** → **Write to Memory**, then select it under Memory File.

PC download (2016 §4.1.5): **Output** or **OutFromFile** sends the `.out`. The card **beeps**, and the file shows up **last** in the File list (8.3 name, `NAME.OUT`). **Save** only writes the PC copy. It is not current unless File Set **Save as CurSel** / **Current Select** = Yes. **Save and Execute** runs it immediately — leave that **No**. One program owns the COM port; COM number must be **3–9**.

**File Settings** traps (Menu → File → File Settings):

| Setting | Safe for RE | Risk |
|---|---|---|
| **Current Select** = No | Prefer | Yes → download becomes current; Start runs it |
| **Save and Execute** = No | Prefer | Yes → may auto-run after download |
| **Save Type** Temporary | OK for smoke | Next download overwrites temp slot |
| **File Work Mode** General | Prefer | Cycle runs files in a loop |

---

## Start vs Range

| | **Range** (走边框, “run scale”) | **Start** (开始, “start working”) |
|---|---|---|
| Purpose | Walk / cut the **±e3 extents box** (never the path) | Process the file (Outline and/or Carve) |
| Laser | Range screen **If Laser On**; power = **system default** | Layer power — real cut/engrave |
| Use for | Align material, check size vs bed | Only when intentional (Start **gated** in KB) |
| Stop early | **Pause/Run** | Pause, or **RESET** / **EMERGENCY** |

Do **not** press **Start** to frame. Frame = **Range** + Laser On = **No**. Path shape check ≠ Range — use LCD preview / KB Kontur.

---

## Pause / stop / abort

| Action | When | Effect |
|---|---|---|
| **Pause/Run** | `Working...` or during Range | → `Pause`; press again → resume |
| Jog then **Pause/Run** | While paused | Returns to breakpoint, continues |
| **Pause/Run** | Stopped / idle-ish “Stop” state | Head returns to **anchor** (return/position point) |
| **RESET** | Any state | Reset, then move toward **Return point** (User: mechanical origin / none / positioning point) |
| **EMERGENCY** | Panic | Hardware stop — use if motion or beam is wrong |

Host software Stop/Pause/Resume (`D1 01`/`02`/`03`) is PC-side; still know these keys.

**Live power tweaks (job running):** ◄/► = power −/+ 1% immediately. Or **Pause** → **Speed** / **Power** hard keys → edit layer; after finish it may ask to save.

---

## Origin & jog

- **Origin** = job start (定位), not machine home (机器原点).
- This machine: work origin **upper-right**; blue **+** / PX≈0 PY≈0 there is expected after work-origin home.
- 2016 Corel coordinate: home at upper right → **Right-Top**. The file is then processed on the **lower-left side of the head** (into the bed from that corner).
- Jog to start → **Origin** → **Start** only if cutting.
- Standby **hand/Select** toggles jog **High** / **Slow** (Slow ≈ half of User → Jog Speed).
- User → **Jog Continue** Open = hold-to-move; Close = step by **Jog Step** mm each press.
- Do not seek **机器原点** during RE unless approved.

---

## Menu → Range parameters

| Item | Meaning |
|---|---|
| **Laser On** Yes | Cut/engrave border (“cut the border”) |
| **Laser On** No | Walk the scale only (TL-A1: “walk the border”) — **framing default** |
| **Run Speed** | Scale travel (mm/s) |
| **Power** Min/Max | Only if Laser On = Yes. **System default**, not the layer (2016 §5.2.5) |

Same Laser On trap exists under **Menu → Axis Move** / **Axis** key — keep **No** unless testing fire intentionally.

---

## Operator Q&A

**Where is Frame?**  
Hard key **Range** (3×3 top-right). CN: 走边框. No key labeled Frame.

**I pressed Range and nothing useful happened.**  
ESC to standby first; make sure **Reading File** selected the job (preview not blank). Then Range again.

**Will Range fire the laser?**  
Only if Menu→Range **Laser On = Yes** and the tube/PSU is armed. For outline: Laser On = **No**.

**Start vs Range — which for “just check the box”?**  
**Range**. Start runs the job.

**How do I stop a Range walk?**  
**Pause/Run**. Panic → **EMERGENCY**.

**How do I stop a real job?**  
**Pause/Run** to hold; **RESET** for soft abort toward return point; **EMERGENCY** for hard stop.

**What does Origin do?**  
Sets where the job starts from (work origin / 定位). Does not home the machine.

**Why is the blue + at upper-right?**  
Configured work origin on this machine — expected, not a failed home.

**Blank white preview but filename shows?**  
File name is on the card but body/preview scaffold is empty or incomplete. Re-send a real AutoLaser-shaped `.out` (see STATUS / smoke notes). Range of an empty body is useless. A good smoke file shows a square preview **and** Range walks that square — confirmed for **SMOKE** on this panel.

**Power/Speed non-zero while Idle on a smoke file?**  
Scaffold may inherit AutoLaser layer params. Still **do not Start** unless tube intent is clear.

**If the laser / tube gets too hot — is there a cutoff?**  
**Not on the MCU die.** Official spec is only *environment*: work **5–40 °C**, store **0–50 °C** (2016 §1.3 and the TL-A1 book) — not a firmware trip.

CO₂ cooling safety is an **external input**:

| | |
|---|---|
| Pin | LASER connector **WP** (pin 4), **active low** |
| Menu | **User → Cooling Check** Open = detect, Close = ignore |
| LCD | `"The Laser 1 protection is alarm"` when WP is not happy |
| What it is | Chiller / flow / water-protect **switch** into WP, not a thermistor on the DSP |

This shop has **no chiller**. Do not treat the board as a thermal fuse. Tube heat is on you (don’t fire without cooling). Closing Cooling Check (or jumpering WP) **disables** that interlock.

**LCD says “Outrange, whether to continue?”**  
Job extents vs origin exceed table/max range. Re-check Origin, drawing size, and bed limits before Yes.

**U Disk empty/error?**  
FAT32 stick; try another USB; check cable. Format/replace if needed (manual §5.4).

**Pulse — safe?**  
One flash for optical-path test. Treat as live laser if tube is on. User → Pulse Time sets duration (ms).

**Can I change speed mid-job?**  
Pause → **Speed** (or Power). Or ◄/► while running for ±1% power. May prompt to save after finish.

**Clear completion count?**  
Standby → **Enter** → **Clear** (when a file is selected).

---

## Common mistakes

1. Looking for **Frame** — it is **Range**.
2. **Start** instead of **Range** → full job.
3. Laser On = **Yes** while “just framing.”
4. **Pulse** / Axis **Laser On** with tube on by accident.
5. No **Reading File** / blank preview.
6. **Save and Execute** or Cycle mode after download.
7. Mixing **Origin** with **RESET** / machine home.
8. Treating upper-right **+** as a bad home.
9. Answering **Yes** to Outrange without checking placement.

---

## Safe RE / smoke habit

1. Tube **OFF**.
2. File selected + preview OK.
3. Menu → Range → **Laser On = No** → **Range**.
4. Hand near **EMERGENCY**; **Pause/Run** to stop the walk.
5. Never **Start** to check shape. Range only shows the scale box.

---

## Quick card

```
Select:  File → ▲▼ → Enter → Reading File → ESC
Scale:   Menu → Range → Laser On=No (hand) → Range
Stop:    Pause/Run     Abort: RESET / EMERGENCY
Cut:     Start   (never to check the box)
Jog:     arrows; hand = High/Slow
```

---

*Evidence: Funtimesgetfunner panel photo 2026-12-12 America/Tijuana (`media/panel-face.jpg`); SMOKE square Range walk confirmed same day. 2016 TL-410 manual §5.1.2 / §5.2.5 (“run scale”) and §4.1.1 Outline vs Carve; TL-A1 `tl410-full.txt` §3.2.6 (“walk/cut the border”) is the same scale motion, not a path outline. Faceplate English. Menu→Range LCD photo not required — EN manual text is enough for Laser On Yes/No.*
