#!/usr/bin/env python3
"""
Reassemble an FTDI FT232 serial byte stream out of a USBPcap (.pcapng) capture.

Why this exists
---------------
The TopWisdom TL-410C exposes an FTDI FT232 (VID:PID 0403:6001) as a virtual COM
port. Windows does not let two programs open one COM port, so passively sniffing
the port from user space is impossible. USBPcap records the USB transfers
*underneath* the serial driver instead, which is passive and cannot disturb the
laser or a running job.

FT232 USB layout (bulk endpoints, per the FTDI AN232B-04 datasheet):
  OUT 0x02  host -> device : raw serial bytes
  IN  0x81  device -> host : 2 bytes modem status + raw serial bytes

So the byte stream is the concatenation of the bulk OUT payloads (host->laser)
and, separately, the bulk IN payloads with the leading 2 status bytes removed
(laser->host). That is exactly what this script emits.

Usage
-----
    python usbpcap_ftdi.py capture.pcapng
    python usbpcap_ftdi.py capture.pcapng --json out.json --hex out.hex
    python usbpcap_ftdi.py capture.pcapng --endpoint 0x02   # only one direction

Output: a readable timeline of both directions with offsets, plus optional
JSON (one record per transfer) and a plain hex stream per direction for
diffing against a known-good capture.
"""

from __future__ import annotations

import argparse
import json
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

# pcapng block types
BT_SHB = 0x0A0D0D0A
BT_IDB = 0x00000001
BT_EPB = 0x00000006
BT_SPB = 0x00000003
BT_ISB = 0x00000005

# link types
LT_USBPCAP = 249

# USBPcap transfer types (usbpcap.h)
XFER_ISOCHRONOUS = 0
XFER_INTERRUPT = 1
XFER_CONTROL = 2
XFER_BULK = 3

# FT232 endpoint conventions
EP_OUT = 0x02
EP_IN = 0x81


@dataclass
class Transfer:
    """One USB transfer that carried serial payload bytes."""

    index: int
    bus: int
    device: int
    endpoint: int
    transfer: int
    direction: str  # "out" (host->laser) or "in" (laser->host)
    payload: bytes
    status: int = 0

    @property
    def hex(self) -> str:
        return self.payload.hex()


@dataclass
class Capture:
    transfers: list[Transfer] = field(default_factory=list)
    interfaces: list[int] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    def stream(self, direction: str) -> bytes:
        return b"".join(t.payload for t in self.transfers if t.direction == direction)


def _iter_blocks(data: bytes):
    """Yield (block_type, body) for every pcapng block. Raises on truncation."""
    off = 0
    n = len(data)
    while off + 12 <= n:
        btype = struct.unpack_from("<I", data, off)[0]
        # A Section Header Block at offset 0 has its byte-order magic reversed
        # when read little-endian; both orders are handled by re-reading.
        if btype == BT_SHB:
            bom = data[off + 8 : off + 12]
            # 0x1A2B3C4D stored little-endian is 4D 3C 2B 1A.
            if bom == b"\x1a\x2b\x3c\x4d":  # big-endian file
                raise ValueError("big-endian pcapng is not supported")
            if bom != b"\x4d\x3c\x2b\x1a":
                raise ValueError(f"not a pcapng file (bad byte-order magic {bom.hex()} at offset {off})")
            blen = struct.unpack_from("<I", data, off + 4)[0]
            if blen < 28 or off + blen > n:
                raise ValueError(f"truncated SHB at offset {off}")
            yield btype, data[off : off + blen]
            off += blen
            continue

        blen = struct.unpack_from("<I", data, off + 4)[0]
        if blen < 12 or off + blen > n:
            # Trailing partial block: stop cleanly rather than fail the whole file.
            remaining = n - off
            if remaining < 12:
                return
            raise ValueError(
                f"truncated block type 0x{btype:08x} at offset {off} "
                f"(need {blen}, have {remaining})"
            )
        yield btype, data[off : off + blen]
        off += blen


def _parse_idb_options(body: bytes) -> dict:
    """Interface Description Block: extract linktype and any if_name option."""
    info = {"linktype": struct.unpack_from("<H", body, 8)[0]}
    # body layout: type(4) len(4) linktype(2) reserved(2) snaplen(4) options...
    pos = 16
    while pos + 4 <= len(body) - 4:
        code, olen = struct.unpack_from("<HH", body, pos)
        if code == 0:  # opt_endofopt
            break
        val = body[pos + 4 : pos + 4 + olen]
        if code == 2:  # if_name
            info["name"] = val.decode("utf-8", "replace")
        pos += 4 + ((olen + 3) & ~3)
    return info


def parse_usbpcap_header(pkt: bytes) -> dict | None:
    """Decode one LINKTYPE_USBPCAP packet's pseudo-header."""
    if len(pkt) < 2:
        return None
    header_len = struct.unpack_from("<H", pkt, 0)[0]
    if header_len < 20 or header_len > len(pkt):
        return None
    # usbpcap_header_t (packed):
    #   u16 headerLen; u64 irpId; u32 status; u16 function; u8 info;
    #   u16 bus; u16 device; u8 endpoint; u8 transfer; u32 dataLength;
    #   [u32 stage]  <- only for control transfers
    (irp_id,) = struct.unpack_from("<Q", pkt, 2)
    (status,) = struct.unpack_from("<I", pkt, 10)
    (function,) = struct.unpack_from("<H", pkt, 14)
    (info,) = struct.unpack_from("<B", pkt, 16)
    (bus,) = struct.unpack_from("<H", pkt, 17)
    (device,) = struct.unpack_from("<H", pkt, 19)
    (endpoint,) = struct.unpack_from("<B", pkt, 21)
    (transfer,) = struct.unpack_from("<B", pkt, 22)
    (data_len,) = struct.unpack_from("<I", pkt, 23)
    payload = pkt[header_len:]
    # Trust the declared length when it is sane; USBPcap pads to 4 bytes.
    if data_len <= len(payload):
        payload = payload[:data_len]
    return {
        "irp_id": irp_id,
        "status": status,
        "function": function,
        "info": info,
        "bus": bus,
        "device": device,
        "endpoint": endpoint,
        "transfer": transfer,
        "payload": payload,
    }


def extract_ftdi(cap_bytes: bytes) -> Capture:
    """Pull the bulk OUT/IN payloads that belong to an FT232 out of the capture."""
    cap = Capture()
    idx = 0
    for btype, body in _iter_blocks(cap_bytes):
        if btype == BT_IDB:
            cap.interfaces.append(_parse_idb_options(body).get("linktype", -1))
            continue
        if btype != BT_EPB:
            continue
        # EPB: type(4) len(4) iface(4) tshigh(4) tslow(4) caplen(4) pktlen(4) data... len(4)
        iface, _th, _tl, caplen, _orig = struct.unpack_from("<IIIII", body, 8)
        data_off = 8 + 20
        pkt = body[data_off : data_off + caplen]
        hdr = parse_usbpcap_header(pkt)
        if hdr is None:
            continue
        if hdr["transfer"] != XFER_BULK:
            continue

        ep = hdr["endpoint"]
        if ep == EP_OUT:
            payload, direction = hdr["payload"], "out"
        elif ep == EP_IN:
            # FT232 prepends two modem-status bytes to every IN transfer.
            raw = hdr["payload"]
            payload, direction = (raw[2:] if len(raw) >= 2 else b""), "in"
        else:
            continue

        if not payload:
            continue
        cap.transfers.append(
            Transfer(
                index=idx,
                bus=hdr["bus"],
                device=hdr["device"],
                endpoint=ep,
                transfer=hdr["transfer"],
                direction=direction,
                payload=payload,
                status=hdr["status"],
            )
        )
        idx += 1

    out_s, in_s = cap.stream("out"), cap.stream("in")
    cap.stats = {
        "transfers": len(cap.transfers),
        "host_to_laser_bytes": len(out_s),
        "laser_to_host_bytes": len(in_s),
        "out_transfers": sum(1 for t in cap.transfers if t.direction == "out"),
        "in_transfers": sum(1 for t in cap.transfers if t.direction == "in"),
    }
    return cap


def _printable(b: int) -> str:
    return chr(b) if 0x20 <= b < 0x7F else "."


def render(cap: Capture, max_bytes: int = 0) -> str:
    lines: list[str] = []
    s = cap.stats
    lines.append("=" * 78)
    lines.append("FTDI FT232 serial traffic (reassembled from USBPcap)")
    lines.append("=" * 78)
    lines.append(f"  transfers            : {s['transfers']}")
    lines.append(f"  host -> laser        : {s['host_to_laser_bytes']} bytes in {s['out_transfers']} transfers")
    lines.append(f"  laser -> host        : {s['laser_to_host_bytes']} bytes in {s['in_transfers']} transfers")
    if not cap.transfers:
        lines.append("")
        lines.append("  NOTHING CAPTURED. Check that:")
        lines.append("   - USBPcap was capturing the root hub the laser is plugged into")
        lines.append("   - the laser was actually connected/jogged during the capture")
        lines.append("   - the device is a bulk FTDI chip (0403:6001); CDC-ACM boards differ")
        return "\n".join(lines)

    lines.append("")
    lines.append("Timeline")
    lines.append("-" * 78)
    out_off = in_off = 0
    shown = 0
    for t in cap.transfers:
        if max_bytes and shown >= max_bytes:
            lines.append(f"... ({len(cap.transfers) - t.index} more transfers omitted)")
            break
        arrow = "PC->LASER" if t.direction == "out" else "LASER->PC"
        off = out_off if t.direction == "out" else in_off
        if t.direction == "out":
            out_off += len(t.payload)
        else:
            in_off += len(t.payload)
        asc = "".join(_printable(b) for b in t.payload)
        asc = asc if len(asc) <= 48 else asc[:48] + "..."
        lines.append(f"[{t.index:04d}] {arrow:<10} off={off:<6} len={len(t.payload):<4} | {asc}")
        shown += 1

    lines.append("")
    lines.append("Raw streams (hex)")
    lines.append("-" * 78)
    for name, blob in (("HOST -> LASER", cap.stream("out")), ("LASER -> HOST", cap.stream("in"))):
        lines.append(f"-- {name} ({len(blob)} bytes) --")
        for i in range(0, len(blob), 32):
            chunk = blob[i : i + 32]
            hx = " ".join(f"{b:02x}" for b in chunk)
            asc = "".join(_printable(b) for b in chunk)
            lines.append(f"  {i:06x}  {hx:<96}  {asc}")
        lines.append("")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Reassemble FT232 serial bytes from a USBPcap capture")
    ap.add_argument("pcapng", type=Path, help="capture file (.pcapng)")
    ap.add_argument("--json", type=Path, help="write per-transfer JSON records here")
    ap.add_argument("--hex", type=Path, help="write raw reassembled streams as .hex")
    ap.add_argument("--max-transfers", type=int, default=0, help="limit timeline output (0 = all)")
    args = ap.parse_args(argv)

    if not args.pcapng.exists():
        print(f"error: no such file: {args.pcapng}", file=sys.stderr)
        return 2

    data = args.pcapng.read_bytes()
    if not data:
        print("error: capture file is empty", file=sys.stderr)
        return 2

    try:
        cap = extract_ftdi(data)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(render(cap, max_bytes=args.max_transfers))

    if args.json:
        recs = [
            {
                "i": t.index,
                "dir": t.direction,
                "ep": t.endpoint,
                "len": len(t.payload),
                "status": t.status,
                "hex": t.hex,
            }
            for t in cap.transfers
        ]
        args.json.write_text(json.dumps({"stats": cap.stats, "transfers": recs}, indent=1), encoding="utf-8")
        print(f"\nwrote {args.json}")

    if args.hex:
        parts = [
            f"# host->laser {len(cap.stream('out'))} bytes",
            cap.stream("out").hex(),
            f"# laser->host {len(cap.stream('in'))} bytes",
            cap.stream("in").hex(),
        ]
        args.hex.write_text("\n".join(parts) + "\n", encoding="utf-8")
        print(f"wrote {args.hex}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
