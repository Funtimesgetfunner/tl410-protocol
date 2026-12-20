# Wire protocol — reply / receive framing

Source: SendData.dll RE (`GetMsgAnswer` / RX helpers). Vendor decompile is **not published** in this repo. Write-up from that RE session (Grok 4.7 xhigh), 2026-12-12 America/Tijuana. Decompile-derived notes. CONFIRMED vs INFERENCE as marked below.

## Headline

- Live command stream ≠ `.out` job image (different layers).
- Command records use the same 7-bit integers as the file.
- Ethernet adds a 50-byte header; length is plain big-endian `u16`.
- Receive path does **not** un-XOR; command frames have **no** checksum.
- `.out` `0xe2` magic is job-image only, not command-frame magic.

## Transports → answer ring

| `param_1` | Thread | Receive behavior |
|---|---|---|
| `1` | `FUN_18000ebd0` (TCP **222**) | Reassemble 50-byte header; queue **payload only** |
| `0` + name like `COM` | `FUN_180010a90` | `ReadFile` → ring → answer ring; no header |
| `0` otherwise | `FUN_18000e410` / `FUN_18000e630` | USB IN `0x82` → ring → answer ring; no header |

All three: `FUN_180010540` appends to answer ring `DAT_180028a70` (65535, mod `0xFFFF`), `PostMessage(hwnd, 0x464)`. Parent pulls `GetMsgAnswer`; `DelAnswerList` frees the list only.

## Record stream (serial / USB / Ethernet payload)

No start/end delimiter, no length prefix. Opcode selects length; unknown bytes skipped one at a time.

| Opcode | Size | Layout | Node type |
|---|---|---|---|
| `0x80` | 11 | `80` + 5-byte + 5-byte | `7` |
| `0x81` | 5 | `81` + 2-byte + 2-byte | `7` |
| `0x82` / `0x83` | 3 | opcode + 2-byte | `7` |
| `0x85` | 11 | like `0x80` | `8`. LightBurn Home TX 2026-12-20 packed two 35-bit zeros after `0x85`. Inbound `0x85` reply **not captured** in that Frida log. |
| `0xce` | 7 | `ce` + `u8 sub` + 5-byte | `1` |
| `0xd1 0x08` | 2 | | `0x47` |
| `0xd1 0x12` | 12 | + two 5-byte | `5` |
| `0xd1 0x75` | 2 | | `0x32` |
| `0xd1 0x78` | 2 | | `0x3d` |
| `0xd3 0x00` | 12 | + two 5-byte | `6` |
| `0xd4 0x01` | 4+ | 14-bit id + body | `4` or `0x22` |
| `0xe1 0x01` | 4+ | + C string | `0x3e` |
| `0xe1 0x08` | 6+ | two 14-bit dims + raster | `0x33` |

5-byte int = five 7-bit digits (`>> 28/21/14/7/0`, `& 0x7f`). Reply decode stores as `u32` (drops bits above 31).

## Ethernet header (50 bytes)

Only when `TZ_OnlineOperate` first arg nonzero. Payload length BE `u16` at `0x1D`/`0x1E`; payload at `0x32`. Type LE at offset 0 (`00 01` ordinary; `00 10` cmd `0x22`; `00 0F` cmd `0x23`).

Serial/USB: first arg `0` → no header; bare records.

## XOR

Key `DAT_1800171e8` = **`0x63`** (constructor `0x163` then clear next byte; also `SetMainFramWnd(...,0)`). TX XOR on serial/USB full buffer; TCP XOR only bytes `>= 0x32`. **Receive never un-XORs.** Capture must confirm whether controller replies are plaintext.

## Checksum

None on command frame / answer ring. XOR-`0x2A` checksum is **inside `.out` image only**.

## Dispatch

No sequence numbers in `GetMsgAnswer`. FIFO by node `type`. TCP file-transfer ACK: header type `4`, match chunk index at bytes 8..11.

Connect sends cmd `0x45` = `D1 09`; teardown `0x46` = `D1 0A` (not reply-parsed into nodes).

## Undetermined (from report)

- Whether replies are plaintext on the wire (DLL assumes yes).
- Baud/parity/data/stop (serial setup report).
- Meaning of node types `8` / `0x47`; `e1 08` width axis; file-chunk `u16` at `0x1F`.
- Full human names for `TZ_OnlineOperate` command numbers (parent EXE).
