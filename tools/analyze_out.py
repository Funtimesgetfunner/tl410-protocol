import sys
from pathlib import Path

p = Path(r"E:\autolaser\rea-work\tl410-protocol\ground-truth\Tzoutput.out")
d = p.read_bytes()


def printable(b):
    return chr(b) if 0x20 <= b < 0x7f else "."


print(f"file: {p.name}  {len(d)} bytes")
print()
print("=== RAW HEX DUMP ===")
for off in range(0, len(d), 16):
    chunk = d[off:off+16]
    hx = " ".join(f"{b:02x}" for b in chunk)
    asc = "".join(printable(b) for b in chunk)
    print(f"  {off:04x}  {hx:<47}  {asc}")

print()
print("=== FIRST 16 BYTES (as stored) ===")
print("  " + " ".join(f"{b:02x}" for b in d[:16]))

# From TZ_WorkData2File: _Dst[0]=0xe2, _Dst[1]=0x00, then 4x7bit length,
# then _Dst[6]=0xe2, _Dst[7]=0x01. Then whole buffer XORed with DAT_1800171e8.
print()
print("=== TEST THE DECOMPILED HYPOTHESIS ===")
print(f"  byte[0] = 0x{d[0]:02x}   (expect 0xe2 ^ key)")
print(f"  byte[1] = 0x{d[1]:02x}   (expect 0x00 ^ key)")
print(f"  byte[6] = 0x{d[6]:02x}   (expect 0xe2 ^ key)")
print(f"  byte[7] = 0x{d[7]:02x}   (expect 0x01 ^ key)")

# If byte1 should decode to 0x00 and byte7 to 0x01, and byte0/byte6 both to 0xe2,
# then key = d[1] and we can verify d[7] ^ key == 1
key_from_b1 = d[1]
print()
print(f"  hypothesised XOR key = 0x{key_from_b1:02x}")
print(f"  check byte[0]^key = 0x{d[0]^key_from_b1:02x}  (want 0xe2)")
print(f"  check byte[6]^key = 0x{d[6]^key_from_b1:02x}  (want 0xe2)")
print(f"  check byte[7]^key = 0x{d[7]^key_from_b1:02x}  (want 0x01)")

if (d[0] ^ key_from_b1) == 0xE2:
    print()
    print("=== DECRYPTED WITH KEY 0x%02x ===" % key_from_b1)
    dec = bytes(b ^ key_from_b1 for b in d)
    for off in range(0, len(dec), 16):
        chunk = dec[off:off+16]
        hx = " ".join(f"{b:02x}" for b in chunk)
        asc = "".join(printable(b) for b in chunk)
        print(f"  {off:04x}  {hx:<47}  {asc}")

    # decode the 7-bit length field at bytes 2..5
    ln = ((dec[2] & 0x7F) << 21) | ((dec[3] & 0x7F) << 14) | ((dec[4] & 0x7F) << 7) | (dec[5] & 0x7F)
    print()
    print(f"  length field (bytes 2..5) = {ln}  (0x{ln:x})")
    print(f"  total file size          = {len(dec)}")
    print(f"  decompile said: iVar6 = total_len - 0x14 = {len(dec) - 0x14}")
