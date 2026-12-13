def dec5(b):
    v = 0
    for x in b:
        v = ((v << 7) | (x & 0x7F)) & 0xFFFFFFFF
    if v & 0x80000000:
        v -= 0x100000000
    return v

for label, hx in [
    ("x", "00 00 0c 64 28"),
    ("y", "00 00 0b 3c 42"),
    ("old y sample", "00 00 0b 3c 41"),
]:
    b = bytes(int(x, 16) for x in hx.split())
    v = dec5(b)
    print(label, v, v / 1000)
