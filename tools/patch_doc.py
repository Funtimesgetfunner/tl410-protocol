from pathlib import Path

p = Path(r"E:\autolaser\rea-work\tl410-protocol\FORMAT-out.md")
t = p.read_text(encoding="utf-8")

start_marker = "## 4. Body opcodes (observed in the reference file)"
end_marker = "## 5. Decoded reference file (annotated)"
i = t.index(start_marker)
j = t.index(end_marker)

new_section = """## 4. Body records (corrected)

The body is a sequence of typed records. Three forms are confirmed.

### A. Parameter record - 4 bytes: `op id vhi vlo`

| Byte | Meaning |
|---|---|
| 0 | opcode (`c0`/`c1`/`c2`/`c3`) |
| 1 | parameter id (small integer) |
| 2-3 | value, 14 bits as two 7-bit digits |

Twelve consecutive records parse cleanly from the reference file:

```
0x011b  c0 01 19 4c   param 1  = 3276
0x011f  c0 02 19 4c   param 2  = 3276
0x0123  c0 08 00 00   param 8  = 0
0x0127  c0 03 00 00   param 3  = 0
0x012b  c0 15 19 4c   param 21 = 3276
0x012f  c0 16 19 4c   param 22 = 3276
0x0133  c0 17 19 4c   param 23 = 3276
0x0137  c0 18 19 4c   param 24 = 3276
0x013b  c0 04 80 ...  param 4  = 128
0x013f  c0 05 00 00   param 5  = 0
0x0143  c0 06 00 00   param 6  = 0
0x0147  c0 09 00 00   param 9  = 0
```

`3276` recurs for params 1, 2, 21, 22, 23, 24 - and `3276 ~= 0x3FFF / 5`,
i.e. **20 % of full scale**. That suggests a power setting. Params 3, 5, 6, 8
and 9 are zero.

> **Correction to an earlier reading.** `c0` is *not* a move opcode. The
> sequence `c0 01 19 4c / c0 02 19 4c / ...` is a parameter table; reading it
> as absolute moves yields nonsense coordinates.

### B. Feed record - 7 bytes: `c5 sub v[5]`

```
0x010d  c5 02 00 00 00 36 58   sub=2, value=7000
0x0114  c5 04 00 00 06 0d 20   sub=4, value=100000  (exactly 100 mm)
```

`sub` selects the quantity; the value is a 35-bit field.

### C. `a0` records - 6 bytes: `a0 v[5]`

```
0x0159  a0 00 00 00 00 00   0
0x0164  a0 00 00 0c 7e 35   212789
0x016f  a0 00 00 0c 7e 35   212789
0x017a  a0 00 00 00 00 00   0
```

Two identical non-zero values bracketing a pair of zeros - consistent with a
per-axis extent or symmetric offset, but **not confirmed**.

### Move opcodes (from the decompile, not yet seen in this file)

`FUN_1800072e0` and `FUN_180007950` show a move family where the low two bits
select how coordinates are packed:

| Opcode | Form |
|---|---|
| `0x80` | both axes, 35-bit fields |
| `0x81` | both axes, 14-bit fields |
| `0x82` | X only, 14-bit |
| `0x83` | Y only, 14-bit |
| `0xa0` | flagged variant, 35-bit |

`0x40` sets a flag bit (`0x80 | 0x40 = 0xc0`), which is why the parameter
opcode and a flagged move share a value. Disambiguating them needs a file
where geometry actually differs.

### Still unresolved

About 250 of the 394 body bytes remain unaccounted for, concentrated in the
first `0x110` bytes - the `e3`/`e0` configuration blocks. The `e3` sub-records
(`e3 01 ...`, `e3 03 ...`, `e3 05 ...`) carry varied lengths and are not yet
delimited.

"""

p.write_text(t[:i] + new_section + t[j:], encoding="utf-8")
print("section replaced")
print(f"file now {len(p.read_text(encoding='utf-8'))} chars")
