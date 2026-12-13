from pathlib import Path

p = Path(r"E:\autolaser\rea-work\tl410-protocol\FORMAT-out.md")
t = p.read_text(encoding="utf-8")

anchor = "## 5. Decoded reference file (annotated)"
new = """### D. Axis extent record - 9 bytes: `e3 01 axis id2 value[5]`

This is where the drawing geometry lives. Confirmed on the reference file:

```
0x0000  e3 01 00 02 00 00 0c 7e 35   id1=00  +212789  = +212.789 mm
0x0009  e3 01 01 02 00 00 07 2b 77   id1=01  +120311  = +120.311 mm
0x0012  e3 01 00 02 7f 7f 73 01 4b   id1=00  -212789  = -212.789 mm
0x001b  e3 01 01 02 7f 7f 78 54 09   id1=01  -120311  = -120.311 mm
```

| Field | Meaning |
|---|---|
| byte 0 | `0xe3` |
| byte 1 | `0x01` — sub-record type |
| byte 2 | axis: `0x00` = X, `0x01` = Y |
| byte 3 | `0x02` — observed constant |
| bytes 4-8 | signed 35-bit value, mm x 1000 |

Negative values are two's complement in the 35-bit field: `7f 7f 73 01 4b`
reads unsigned as `34359525579`, which is `-212789` signed.

So the reference rectangle spans **425.578 mm in X and 240.622 mm in Y**,
symmetric about the origin. The `a0` record carrying `212789` independently
corroborates the X extent.

### E. Other `e3` sub-records

```
0x002d  e3 03 00 00 ...     config block, length not yet delimited
0x00ed  e3 05 00 ...        config block
0x00f5  e3 05 01 ...        config block
```

These are followed by large runs of zeros and `e0` parameters. They are the
remaining unknown; without them a generated file would not be machine-ready.

"""
i = t.index(anchor)
p.write_text(t[:i] + new + t[i:], encoding="utf-8")
print("inserted axis-extent section")
print(f"file now {len(p.read_text(encoding='utf-8'))} chars")
