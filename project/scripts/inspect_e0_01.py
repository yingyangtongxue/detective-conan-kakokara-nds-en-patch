"""Inspect e0_000_01.bin content."""
import struct, sys, pathlib
sys.stdout.reconfigure(encoding='utf-8')

def decompress_lz11(data):
    if not data or data[0] != 0x11:
        return data
    dec_size = data[1] | (data[2] << 8) | (data[3] << 16)
    pos = 4 if dec_size else 8
    if not dec_size:
        dec_size = data[4] | (data[5] << 8) | (data[6] << 16) | (data[7] << 24)
    out = bytearray()
    while len(out) < dec_size and pos < len(data):
        try:
            flags = data[pos]; pos += 1
            for bit in range(7, -1, -1):
                if len(out) >= dec_size or pos >= len(data): break
                if not (flags >> bit & 1):
                    if pos < len(data): out.append(data[pos]); pos += 1
                else:
                    if pos >= len(data): break
                    b1 = data[pos]; pos += 1; t = b1 >> 4
                    if t == 0:
                        b2 = data[pos]; pos += 1
                        length = (b1 & 0xF) + 1; dist = b2 + 1
                    elif t == 1:
                        b2 = data[pos]; pos += 1; b3 = data[pos]; pos += 1
                        length = ((b1 & 0xF) << 4 | b2 >> 4) + 17
                        dist = ((b2 & 0xF) << 8 | b3) + 1
                    else:
                        b2 = data[pos]; pos += 1
                        length = t + 1; dist = ((b1 & 0xF) << 8 | b2) + 1
                    for _ in range(length):
                        out.append(out[-dist] if len(out) >= dist else 0)
        except IndexError:
            break
    return bytes(out[:dec_size])

base = r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)"
for fname in ['e0_000_01.bin']:
    f = pathlib.Path(f"{base}/project/original/data/script/{fname}")
    raw = f.read_bytes()
    dec = decompress_lz11(raw)
    print(f"\n{fname}: {len(raw)} bytes compressed -> {len(dec)} bytes decompressed")
    print("Magic:", dec[:4])
    print("Hex dump:")
    for i in range(0, len(dec), 16):
        row = dec[i:i+16]
        hex_part = ' '.join(f'{b:02X}' for b in row)
        # Try UTF-16LE decode
        chars = []
        for j in range(0, len(row)-1, 2):
            w = struct.unpack_from('<H', row, j)[0]
            if w == 0xE000: chars.append('[E000]')
            elif 0xE001 <= w <= 0xE0FF: chars.append(f'[E0{w&0xFF:02X}]')
            elif 0x20 <= w <= 0x7E: chars.append(chr(w))
            elif 0x3000 <= w <= 0x9FFF: chars.append(chr(w))
            else: chars.append(f'[{w:04X}]')
        print(f"  {i:04X}: {hex_part:<47}  {''.join(chars)}")
