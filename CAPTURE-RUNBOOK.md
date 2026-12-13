# TL-410C protocol capture — runbook

Goal: obtain ground-truth bytes for the TopWisdom TL-410C protocol so the KizamuBeam
driver is derived from evidence rather than guessed.

The TL-410C presents as an **FTDI FT232** (`0403:6001`) virtual COM port. Windows
allows only one program to open a COM port, so the port cannot be sniffed from user
space. We capture at the **USB layer** with USBPcap instead: entirely passive, and it
cannot disturb AutoLaser or a running job.

---

## Step 1 — install USBPcap on the machine that owns the laser

Download: <https://github.com/desowin/usbpcap/releases>

Take the latest installer (`USBPcapSetup-*.exe`) and **tick "Install USBPcap"** in the
component list. If Wireshark is already installed this is often already present —
check for `USBPcapCMD.exe` in `C:\Program Files\USBPcap\`.

No reboot is normally needed.

Verify:

```powershell
& "C:\Program Files\USBPcap\USBPcapCMD.exe" --help
```

## Step 2 — find the right root hub

```powershell
& "C:\Program Files\USBPcap\USBPcapCMD.exe" -A
```

This lists the `\\.\USBPcapN` devices with attached hardware. Note the number whose
description matches the hub the laser is plugged into. If unsure, list all and pick
the one that appears/disappears when you unplug the laser.

## Step 3 — capture while driving AutoLaser

Close everything else that might talk to the laser first.

```powershell
# replace 1 with your hub number from step 2
$out = "$env:USERPROFILE\Desktop\tl410-session1.pcapng"
& "C:\Program Files\USBPcap\USBPcapCMD.exe" -d "\\.\USBPcap1" -o $out
```

While it runs, do this in AutoLaser **slowly and one action at a time**, pausing ~2
seconds between steps so each action is a distinct burst in the capture:

| # | Action in AutoLaser | What we learn |
|---|---|---|
| 1 | Plug in / power the controller | enumeration, handshake `ccEccU`, baud |
| 2 | Click **Connect** / read device info | version query + reply `V.L017.xxx` |
| 3 | Read **Version Information** | firmware/params read opcodes |
| 4 | Jog X+ a few mm, then Y+ | jog opcodes, units, direction encoding |
| 5 | Click-to-move to a known spot | absolute move encoding |
| 6 | Set/clear origin | origin opcodes |
| 7 | Read the **file list** | file enumeration opcodes |
| 8 | Download a **tiny** job (a 5 mm square, low power, **laser disabled / no material**) | job container, framing, checksum |
| 9 | **Start** that job, then let it finish | run/stop opcodes |
| 10 | Pause, resume, then stop | control opcodes |

> Safety: for steps 8–10 keep the tube disabled or power at 0 and no material in the
> bed. We only need the command bytes, not a burn. If unsure, stop after step 7 —
> steps 1–7 already give us connect, query, jog, and file list, which is enough to
> build a first working driver.

Press **Ctrl+C** in the console to stop, or close the window. The `.pcapng` is written
continuously.

### If USBPcapCMD refuses to start

Run as Administrator; capturing needs elevation. Also stop any other capture tool
(Wireshark, another USBPcapCMD) first.

## Step 4 — hand me the file

Copy `tl410-session1.pcapng` into the repo workspace (`E:\autolaser\rea-work\tl410-protocol\captures\`)
or tell me a path I can read. Then:

```powershell
.\.venv\Scripts\python.exe tl410-protocol\tools\usbpcap_ftdi.py `
    tl410-protocol\captures\tl410-session1.pcapng --json out.json --hex out.hex
```

That reassembles the FT232 bulk transfers into the two serial byte streams
(host→laser and laser→host) and prints a timeline. The `--json` output preserves every
transfer boundary, which is what reveals framing.

---

## Alternative: serial MITM with com0com

Only if USBPcap will not work. `com0com` installs an unsigned kernel driver (needs
test-signing or a signed build) and creates a virtual COM pair. AutoLaser is pointed at
one side; our bridge opens the other and relays to the real port, logging both ways.
More moving parts, and a bridge crash aborts the job mid-transfer — which is why USBPcap
is preferred.

## Alternative: share the USB device with usbipd-win

Already installed on the analysis machine (`C:\Program Files\usbipd-win\usbipd.exe`).
On the laser machine: `usbipd list`, then `usbipd bind --busid <id>`. On the analysis
machine: `usbipd attach --wsl` or `usbip attach -r <laser-host> -b <id>`. The device then
appears locally and can be captured or logged directly. Fragile with FTDI
re-enumeration, and the laser is unusable while attached remotely — use only if the
other two options are impractical.

---

## What we still cannot do without a capture

Documented facts are thin: the `ccEccU` handshake, an FT232 transport at a reported
~3 Mbps 8N1, a `V.L017.105` / `TZD_L017.TFL` reply, and one partial packet
(`00 01 00 … b7 63 66 1c`). Two public sources contradict each other on whether the
protocol has a checksum at all, and no opcode table has ever been published.

So these remain **unknown until captured**:

- command opcode assignments
- packet framing (length field? delimiter? fixed-size records?)
- the checksum algorithm, if any
- how job geometry, speed, and power are encoded in the `.out` work file
- jog/move units and direction sign conventions
- the meaning of the status query and its reply

Building a driver on invented values would risk erratic head motion on a live CO₂
machine. The capture is the minimum bar for code that is safe to run.
