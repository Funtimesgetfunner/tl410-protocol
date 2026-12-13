#!/usr/bin/env python3
"""Live TL-410C serial probe: connect → params → version → position → disconnect.

Requires exclusive COM access (AutoLaser must Disconnect / exit first).
Default: COM3 @ 19200 8N1, TX XOR 0x63, RX plaintext.
"""
from __future__ import annotations

import argparse
import sys
import time

KEY = 0x63


def xor_bytes(data: bytes, key: int = KEY) -> bytes:
    return bytes(b ^ key for b in data)


def enc5(v: int) -> bytes:
    v &= 0xFFFFFFFF
    return bytes(((v >> s) & 0x7F) for s in (28, 21, 14, 7, 0))


def dec5(b: bytes) -> int:
    v = 0
    for x in b:
        v = ((v << 7) | (x & 0x7F)) & 0xFFFFFFFF
    if v & 0x80000000:
        v -= 0x100000000
    return v


def d4_read(pid: int) -> bytes:
    return bytes([0xD4, 0x00, (pid >> 7) & 0x7F, pid & 0x7F])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM3")
    ap.add_argument("--baud", type=int, default=19200)
    ap.add_argument("--timeout", type=float, default=1.0)
    args = ap.parse_args()

    try:
        import serial
    except ImportError:
        print("pyserial missing: pip install pyserial", file=sys.stderr)
        return 2

    print(f"open {args.port} {args.baud} 8N1")
    try:
        ser = serial.Serial(
            port=args.port,
            baudrate=args.baud,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=args.timeout,
            write_timeout=args.timeout,
            dsrdtr=True,
            rtscts=False,
        )
    except serial.SerialException as e:
        print(f"OPEN_FAIL: {e}")
        print("Close AutoLaser (or Disconnect) so COM3 is free, then re-run.")
        return 1

    ser.dtr = True
    ser.rts = True
    time.sleep(0.05)
    ser.reset_input_buffer()

    def tx(logical: bytes, label: str) -> None:
        wire = xor_bytes(logical)
        print(f"TX {label}: logical={logical.hex(' ')}  wire={wire.hex(' ')}")
        ser.write(wire)
        ser.flush()

    def rx(n: int = 256, settle: float = 0.25) -> bytes:
        time.sleep(settle)
        data = ser.read(n)
        if data:
            print(f"RX {len(data)}: {data.hex(' ')}")
            ascii_bits = "".join(chr(b) if 32 <= b < 127 else "." for b in data)
            print(f"   ascii={ascii_bits!r}")
        else:
            print("RX (empty)")
        return data

    try:
        # Mirror AutoLaser Connect capture (no jog).
        tx(bytes([0xD1, 0x09]), "keepalive")
        rx(64, 0.15)  # often empty — expected

        tx(d4_read(0x26) + d4_read(0x36), "params 0x26/0x36")
        rx(64, 0.4)

        tx(d4_read(0x2FF), "version 0x2FF")
        rx(128, 0.5)

        tx(bytes([0xD1, 0x12]), "position")
        pos = rx(32, 0.4)
        if len(pos) >= 12 and pos[0] == 0xD1 and pos[1] == 0x12:
            x, y = dec5(pos[2:7]), dec5(pos[7:12])
            print(f"POSITION: x={x/1000:.3f} mm  y={y/1000:.3f} mm  (raw {x},{y})")

        tx(d4_read(0x221) + d4_read(0x231) + d4_read(0x241) + d4_read(0x251) + d4_read(0x261), "axis 0x2A")
        axis = rx(64, 0.4)
        if len(axis) >= 45 and axis[0] == 0xD4:
            for i, name in enumerate("ABCDE"):
                chunk = axis[i * 9 : (i + 1) * 9]
                if len(chunk) < 9:
                    break
                val = dec5(chunk[4:9])
                print(f"AXIS {name}: {val/1000:.3f} mm")

        tx(bytes([0xD1, 0x0A]), "disconnect")
        rx(32, 0.2)
    finally:
        ser.close()
        print("closed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
