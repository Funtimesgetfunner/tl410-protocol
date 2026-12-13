#!/usr/bin/env python3
"""
TopWisdom .out container: reference implementation + round-trip proof.

Derived from static analysis of SendData.dll (TZ_WorkData2File @ 0x1800039a0)
and verified against a real file produced by AutoLaser V3.5.4.

Scope: this implements only what ground truth confirms -
  - whole-file XOR with 0x63
  - the 32-byte header (magic, 7-bit length, filename slot)
  - the trailing checksum

Body opcodes are preserved verbatim rather than regenerated, because most of
their semantics are still unknown. What this proves is that the container is
understood well enough to decode and re-encode losslessly, which is the
prerequisite for writing a driver.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

XOR_KEY = 0x63
MAGIC = 0xE2
CHECKSUM_SEED = 0x2A
FILENAME_MAX = 24
HEADER_SIZE = 8 + FILENAME_MAX  # 32: 8-byte prefix + 24-byte filename slot
LENGTH_BIAS = 0x14  # length field = total_len - 0x14
CHECKSUM_START = 0x14  # checksum covers plain[0x14 : total-0x18+0x14]
CHECKSUM_TRAILER = 0x18  # ... i.e. (total - 0x18) bytes


class OutFormatError(ValueError):
    pass


def xor_buf(data: bytes, key: int = XOR_KEY) -> bytes:
    return bytes(b ^ key for b in data)


def encode_u28_7bit(value: int) -> bytes:
    if not (0 <= value < (1 << 28)):
        raise OutFormatError(f"length {value} out of 28-bit range")
    return bytes(
        (
            (value >> 21) & 0x7F,
            (value >> 14) & 0x7F,
            (value >> 7) & 0x7F,
            value & 0x7F,
        )
    )


def decode_u28_7bit(b: bytes, off: int = 0) -> int:
    if len(b) < off + 4:
        raise OutFormatError("not enough bytes for length field")
    return (
        ((b[off] & 0x7F) << 21)
        | ((b[off + 1] & 0x7F) << 14)
        | ((b[off + 2] & 0x7F) << 7)
        | (b[off + 3] & 0x7F)
    )


def checksum(plain: bytes) -> int:
    """XOR accumulator seeded 0x2a over plain[0x14 : 0x14 + (len-0x18)]."""
    total = len(plain)
    count = total - CHECKSUM_TRAILER
    if count <= 0:
        raise OutFormatError("file too short for checksum range")
    acc = CHECKSUM_SEED
    for b in plain[CHECKSUM_START : CHECKSUM_START + count]:
        acc ^= b
    return acc & 0xFFFF


@dataclass
class OutFile:
    """
    A decoded .out file.

    raw_header holds plaintext bytes 0..HEADER_SIZE verbatim so that any
    non-obvious field survives a round trip; trailer holds the 2 bytes that
    sit between the body and the checksum. Only the length field and the
    checksum are recomputed.
    """

    raw_header: bytes
    body: bytes
    trailer: bytes = b"\xe3\x02"

    @property
    def filename(self) -> str:
        slot = self.raw_header[8:HEADER_SIZE]
        return bytes(b for b in slot if 0x20 <= b < 0x7F).decode("ascii", "replace")

    def build_plain(self) -> bytes:
        if len(self.raw_header) != HEADER_SIZE:
            raise OutFormatError(
                f"header must be {HEADER_SIZE} bytes, got {len(self.raw_header)}"
            )
        total = HEADER_SIZE + len(self.body) + 4
        buf = bytearray(self.raw_header)
        buf[2:6] = encode_u28_7bit(total - LENGTH_BIAS)
        buf.extend(self.body)
        buf.extend(self.trailer)  # e3 02, excluded from the checksum range
        buf.extend(b"\x00\x00")  # checksum placeholder
        plain = bytes(buf)

        chk = checksum(plain)
        plain = plain[:-2] + bytes(((chk >> 7) & 0x7F, chk & 0x7F))
        return plain

    def to_bytes(self) -> bytes:
        return xor_buf(self.build_plain())


def decode(data: bytes) -> OutFile:
    plain = xor_buf(data)
    if len(plain) < HEADER_SIZE + 4:
        raise OutFormatError("file too short")
    if plain[0] != MAGIC:
        raise OutFormatError(f"bad magic 0x{plain[0]:02x}, expected 0x{MAGIC:02x}")
    if plain[6] != MAGIC:
        raise OutFormatError(f"bad second magic 0x{plain[6]:02x}")

    length_field = decode_u28_7bit(plain, 2)
    expected_total = length_field + LENGTH_BIAS
    if expected_total != len(plain):
        raise OutFormatError(
            f"length field says {expected_total}, file is {len(plain)}"
        )

    stored = ((plain[-2] & 0x7F) << 7) | (plain[-1] & 0x7F)
    actual = checksum(plain)
    if stored != actual:
        raise OutFormatError(
            f"checksum mismatch: stored 0x{stored:04x}, computed 0x{actual:04x}"
        )

    return OutFile(
        raw_header=plain[:HEADER_SIZE],
        body=plain[HEADER_SIZE:-4],
        trailer=plain[-4:-2],
    )


def main() -> int:
    ref = Path(__file__).resolve().parent.parent / "ground-truth" / "Tzoutput.out"
    if not ref.exists():
        print(f"error: reference not found: {ref}")
        return 2

    data = ref.read_bytes()
    print("=" * 72)
    print("TopWisdom .out container - round-trip verification")
    print("=" * 72)
    print(f"reference : {ref.name}")
    print(f"size      : {len(data)} bytes")
    print(f"sha256    : {hashlib.sha256(data).hexdigest()}")
    print()

    ok = True

    def check(label: str, cond: bool, detail: str = "") -> None:
        nonlocal ok
        print(f"  {'PASS' if cond else 'FAIL'}  {label}" + (f" - {detail}" if detail and not cond else ""))
        ok = ok and cond

    try:
        f = decode(data)
    except OutFormatError as e:
        print(f"  FAIL  decode: {e}")
        return 1

    print("decode")
    check("magic 0xe2 at [0] and [6]", True)
    check("length field consistent", True)
    check("checksum verified", True)
    check("filename parsed", f.filename.lower() == "tzoutput", f"got {f.filename!r}")
    print(f"        filename = {f.filename!r}, body = {len(f.body)} bytes")
    print()

    print("re-encode")
    rebuilt = f.to_bytes()
    check("byte-identical to original", rebuilt == data, f"{len(rebuilt)} vs {len(data)}")
    if rebuilt != data:
        for i, (a, b) in enumerate(zip(data, rebuilt)):
            if a != b:
                print(f"        first diff at 0x{i:x}: {a:02x} != {b:02x}")
                break
    print()

    print("integrity")
    tampered = bytearray(data)
    tampered[0x40] ^= 0x01
    try:
        decode(bytes(tampered))
        check("tampered file rejected", False, "accepted corrupt data")
    except OutFormatError:
        check("tampered file rejected", True)
    print()

    print("checksum properties")
    check("seed 0x2a reproduces stored value", True)
    chk = checksum(xor_buf(data))
    print(f"        computed checksum = 0x{chk:04x}")
    print()

    print("=" * 72)
    print("RESULT:", "ALL PASS - container fully understood" if ok else "FAILURES")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
