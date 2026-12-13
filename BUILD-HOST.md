# KizamuBeam build host

**America/Tijuana note:** roles set 2026-12-12.

| Machine | Role |
|---|---|
| **DESKTOP-9NLC4RM** (`E:\autolaser\rea-work`) | **Builds** — better hardware. Develop / `npm run build` / `cargo` / `npm run tauri build` here. |
| **msi** | **Hardware only** — COM3 FTDI @ 19200 for TopWisdom live tests. Do not treat as primary build box. |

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

TopWisdom is **built into** the app (`FIRMWARES` + Rust); packs cannot add the driver. Rebuild on this host after TW changes; copy the installer to msi only when doing COM3 smoke.
