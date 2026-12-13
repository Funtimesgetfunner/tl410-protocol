# Remote COM/USB inventory — msilaser (MSI)

Time: 2026-12-12 20:49 America/Tijuana. No motion.

## COM3 owner — CONFIRMED

| Field | Value |
|---|---|
| Friendly name | **USB Serial Port (COM3)** |
| Instance | `FTDIBUS\VID_0403+PID_6001+…\0000` |
| USB parent | **USB Serial Converter** `USB\VID_0403&PID_6001\…` |
| Chip | **FTDI FT232** (VID `0403` PID `6001`) |
| Status | OK |

So COM3 is a real FTDI VCP on the USB tree, not Bluetooth.

## Other COMs

COM7,9,12,13,14,15 = **Bluetooth RFCOMM** (Intel Wireless Bluetooth VID `8087` PID `0026`). Irrelevant to the cutter.

## Other findings

- **UsbDk** is installed as USB class **UpperFilters** (can intercept/claim USB devices; AutoLaser ships libusbK).
- AutoLaser / SendData: **not running** at inventory time.
- TCP **222**: no local listeners / no connected remotes seen.
- `Win32_SerialPort` omitted COM3 (PnP + `GetPortNames` still show it).
