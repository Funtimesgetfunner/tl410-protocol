"""Decode most recent Axis Control D4 poll from tzproxy.log."""
from pathlib import Path

LOG = Path(r"E:\autolaser\rea-work\tl410-protocol\captures\tzproxy.log")


def xor63(b: bytes) -> bytes:
    return bytes(x ^ 0x63 for x in b)


def dec5(b: bytes) -> int:
    v = 0
    for x in b:
        v = ((v << 7) | (x & 0x7F)) & 0xFFFFFFFF
    if v & 0x80000000:
        v -= 0x100000000
    return v


def pack_id(hi: int, lo: int) -> int:
    return ((hi & 0x7F) << 7) | (lo & 0x7F)


def parse_d4_batch(plain: bytes) -> dict[int, int]:
    out: dict[int, int] = {}
    i = 0
    while i + 9 <= len(plain):
        if plain[i] != 0xD4 or plain[i + 1] != 0x01:
            break
        pid = pack_id(plain[i + 2], plain[i + 3])
        out[pid] = dec5(plain[i + 4 : i + 9])
        i += 9
    return out


def main() -> None:
    last_poll = None
    last_io: list[tuple[int, str, bytes]] = []
    for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.startswith("["):
            continue
        try:
            br = line.index("]")
            tick = int(line[1:br])
            rest = line[br + 1 :].strip()
            if rest.startswith("TX "):
                hx = bytes.fromhex(rest[3:].replace(" ", ""))
                plain = xor63(hx)
                last_io.append((tick, "TX", plain))
            elif rest.startswith("RX "):
                hx = bytes.fromhex(rest[3:].replace(" ", ""))
                last_io.append((tick, "RX", hx))
                if hx.startswith(b"\xd4\x01"):
                    last_poll = (tick, parse_d4_batch(hx))
        except Exception:
            continue

    print(f"file={LOG} size={LOG.stat().st_size}")
    print("=== last 10 IO (logical TX / plaintext RX) ===")
    for tick, kind, data in last_io[-10:]:
        print(f"[{tick}] {kind} {data.hex(' ')}")

    if last_poll is None:
        print("no D4 poll found")
        return

    tick, vals = last_poll
    print(f"\n=== LATEST Axis Control D4 poll  tick={tick} ===")
    labels = {
        0x221: "axis A / likely X",
        0x231: "axis B / likely Y",
        0x241: "axis C",
        0x251: "axis D / fixed?",
        0x261: "axis E",
    }
    for pid in (0x221, 0x231, 0x241, 0x251, 0x261):
        raw = vals.get(pid)
        if raw is None:
            print(f"  id 0x{pid:03X}  {labels.get(pid,'?'):20s}  MISSING")
        else:
            print(f"  id 0x{pid:03X}  {labels.get(pid,'?'):20s}  raw={raw:8d}  {raw/1000:10.3f} mm")


if __name__ == "__main__":
    main()
