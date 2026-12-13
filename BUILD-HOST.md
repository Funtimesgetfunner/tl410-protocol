# KizamuBeam build host

**America/Tijuana:** roles updated 2026-12-13 ~11:19 — laser/COM is **local**, not msi.

| Machine | Role |
|---|---|
| **DESKTOP-9NLC4RM** (`E:\autolaser\rea-work`) | **Build + live COM3.** Develop / `npm run build` / `cargo` / `npm run tauri build` here. FTDI COM3 @ 19200 is on this PC. |
| **msi** | **Not** the current laser host. Older captures used msi COM3; do not SSH there for new smoke. |

**AutoLaser (local):** `E:\autolaser\rea-work\Autolaser\AutoLaser\AutoLaser.exe` (also `Autolaser\AutoLaser V3.5.4\`). **Do not launch AutoLaser against COM3 while `smoke_opcodes` / the smoke worker holds the port.** One owner at a time.

## Toolchain on DESKTOP-9NLC4RM (verified)

| Tool | Version / path |
|---|---|
| Node | **v26.15.0** — prefer `C:\Program Files\nodejs` on PATH (not Cursor agent node) |
| npm | 11.21.3 |
| Rust / cargo | **1.100.1** (`%USERPROFILE%\.cargo\bin`) |
| MSVC | VS 2022 Community (`VC.Tools.x86.x64`) |
| WebView2 | Edge WebView runtime present |
| Tree | `E:\autolaser\rea-work\kizamubeam-src` |

## Commands

```powershell
$env:Path = "C:\Program Files\nodejs;$env:USERPROFILE\.cargo\bin;" + $env:Path
cd E:\autolaser\rea-work\kizamubeam-src
npm install
# If esbuild binary missing (npm allowScripts):
#   npm install-scripts approve esbuild && npm rebuild esbuild
npm run build                 # frontend (tsc + vite)
cargo check -p kizamubeam     # from src-tauri
cargo build -p kizamubeam     # debug Rust binary
npm run tauri -- build        # Windows NSIS installer
```

TopWisdom is **built into** the app (`FIRMWARES` + Rust); packs cannot add the driver. Rebuild on this host after TW changes; live COM3 smoke is also this host — **do not steal COM3** from an in-progress smoke worker.
