#!/usr/bin/env python3
"""
Self-test for usbpcap_ftdi.py.

Builds a synthetic .pcapng in the exact USBPcap format (linktype 249) containing
a fake FT232 conversation, then checks the reassembler recovers the byte streams.

This proves the parser handles: pcapng block framing, the USBPcap pseudo-header,
bulk OUT passthrough, and the 2-byte modem-status strip on bulk IN.

Run:  python test_usbpcap_ftdi.py
"""

from __future__ import annotations

import struct
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import usbpcap_ftdi as U  # noqa: E402


def _pad4(b: bytes) -> bytes:
    return b + b"\x00" * ((4 - len(b) % 4) % 4)


def _shb() -> bytes:
    body = struct.pack("<I", 0x1A2B3C4D)  # byte-order magic
    body += struct.pack("<HH", 1, 0)  # version 1.0
    body += struct.pack("<q", -1)  # section length unknown
    # no options; body is already 4-byte aligned (4 + 4 + 8 = 16)
    total = 8 + len(body) + 4
    return struct.pack("<II", U.BT_SHB, total) + body + struct.pack("<I", total)


def _idb(linktype: int) -> bytes:
    body = struct.pack("<HHI", linktype, 0, 65535)
    total = 8 + len(body) + 4
    return struct.pack("<II", U.BT_IDB, total) + body + struct.pack("<I", total)


def _usbpcap_header(bus: int, dev: int, ep: int, transfer: int, data_len: int) -> bytes:
    # struct usbpcap_header_bulk_t is packed: 27 bytes, no control stage field
    h = struct.pack("<H", 27)  # headerLen
    h += struct.pack("<Q", 1)  # irpId
    h += struct.pack("<I", 0)  # status
    h += struct.pack("<H", 0)  # function
    h += struct.pack("<B", 0)  # info
    h += struct.pack("<H", bus)
    h += struct.pack("<H", dev)
    h += struct.pack("<B", ep)
    h += struct.pack("<B", transfer)
    h += struct.pack("<I", data_len)
    assert len(h) == 27, len(h)
    return h


def _epb(pkt: bytes) -> bytes:
    body = struct.pack("<IIIII", 0, 0, 0, len(pkt), len(pkt)) + _pad4(pkt)
    total = 8 + len(body) + 4
    return struct.pack("<II", U.BT_EPB, total) + body + struct.pack("<I", total)


def build_capture(conversation: list[tuple[str, bytes]]) -> bytes:
    """conversation: list of ("out"|"in", payload)."""
    blob = _shb() + _idb(U.LT_USBPCAP)
    for direction, payload in conversation:
        ep = U.EP_OUT if direction == "out" else U.EP_IN
        wire = payload if direction == "out" else b"\x00\x00" + payload
        pkt = _usbpcap_header(1, 7, ep, U.XFER_BULK, len(wire)) + wire
        blob += _epb(pkt)
    return blob


def main() -> int:
    # A plausible TL-410C-ish exchange. The point is byte-exact round-tripping,
    # not protocol accuracy.
    host_msg = b"ccEccU"
    dev_msg = b"V.L017.105\x00TZD_L017.TFL\x00"
    host_msg2 = bytes.fromhex("00010000000000000000000100000000")
    dev_msg2 = bytes.fromhex("b763661c")

    convo = [
        ("out", host_msg),
        ("in", dev_msg),
        ("out", host_msg2),
        ("in", dev_msg2),
    ]
    blob = build_capture(convo)

    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "fake.pcapng"
        p.write_bytes(blob)

        # 1) direct API
        cap = U.extract_ftdi(blob)
        want_out = host_msg + host_msg2
        want_in = dev_msg + dev_msg2
        got_out, got_in = cap.stream("out"), cap.stream("in")

        ok = True
        def check(label: str, cond: bool, detail: str = "") -> None:
            nonlocal ok
            print(f"  {'PASS' if cond else 'FAIL'}  {label}{(' — ' + detail) if detail and not cond else ''}")
            ok = ok and cond

        print("parser")
        check("4 transfers parsed", len(cap.transfers) == 4, str(len(cap.transfers)))
        check("host->laser stream byte-exact", got_out == want_out, f"{got_out.hex()} != {want_out.hex()}")
        check("laser->host stream byte-exact", got_in == want_in, f"{got_in.hex()} != {want_in.hex()}")
        check(
            "2-byte modem status stripped",
            all(not t.payload.startswith(b"\x00\x00") for t in cap.transfers if t.direction == "in"),
        )
        check("dirs labelled", [t.direction for t in cap.transfers] == ["out", "in", "out", "in"])
        check("bulk only", all(t.transfer == U.XFER_BULK for t in cap.transfers))

        # 2) CLI
        print("cli")
        r = subprocess.run(
            [sys.executable, str(HERE / "usbpcap_ftdi.py"), str(p), "--max-transfers", "10"],
            capture_output=True,
            text=True,
        )
        check("exit code 0", r.returncode == 0, r.stderr[:300])
        check("reports host->laser bytes", "host -> laser" in r.stdout, r.stdout[:200])
        check("shows handshake ascii", "ccEccU" in r.stdout)
        check("shows firmware string", "V.L017.105" in r.stdout)

        # 3) error handling
        print("robustness")
        empty = Path(td) / "empty.pcapng"
        empty.write_bytes(b"")
        r2 = subprocess.run([sys.executable, str(HERE / "usbpcap_ftdi.py"), str(empty)], capture_output=True, text=True)
        check("empty file -> non-zero exit", r2.returncode != 0)

        trunc = Path(td) / "trunc.pcapng"
        trunc.write_bytes(blob[: len(blob) // 2])
        r3 = subprocess.run([sys.executable, str(HERE / "usbpcap_ftdi.py"), str(trunc)], capture_output=True, text=True)
        # Either it parses the intact prefix or reports truncation; must not traceback.
        check("truncated file handled cleanly", "Traceback" not in r3.stderr, r3.stderr[:300])

    print()
    print("RESULT:", "ALL PASS" if ok else "FAILURES")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
