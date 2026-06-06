"""Debug STEX rendering: dump pixel samples and palette for ho_ui_150 and ho_ui_156."""
import pathlib, struct, sys
sys.stdout.reconfigure(encoding="utf-8")

SPRITE_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")

def decompress_lz11(data):
    if data[0] != 0x11: return data
    dec_size = data[1] | (data[2] << 8) | (data[3] << 16)
    pos = 4 if dec_size else 8
    if not dec_size:
        dec_size = data[4] | (data[5] << 8) | (data[6] << 16) | (data[7] << 24)
    out = bytearray()
    while len(out) < dec_size and pos < len(data):
        flags = data[pos]; pos += 1
        for bit in range(7, -1, -1):
            if len(out) >= dec_size or pos >= len(data): break
            if not (flags >> bit & 1):
                out.append(data[pos]); pos += 1
            else:
                b1 = data[pos]; pos += 1
                if pos >= len(data): break
                t = b1 >> 4
                if t == 0:
                    b2 = data[pos]; pos += 1
                    length = (b1 & 0xF) + 1; dist = b2 + 1
                elif t == 1:
                    b2 = data[pos]; pos += 1; b3 = data[pos]; pos += 1
                    length = ((b1 & 0xF) << 4 | b2 >> 4) + 17; dist = ((b2 & 0xF) << 8 | b3) + 1
                else:
                    b2 = data[pos]; pos += 1
                    length = t + 1; dist = ((b1 & 0xF) << 8 | b2) + 1
                for _ in range(length):
                    out.append(out[-dist] if len(out) >= dist else 0)
    return bytes(out[:dec_size])

for fname in ["ho_ui_150_sp.ospr", "ho_ui_156_sp.ospr"]:
    data = decompress_lz11((SPRITE_DIR / fname).read_bytes())
    stex = data.find(b'STEX')
    print(f"\n=== {fname} (decompressed {len(data)} bytes, STEX@0x{stex:04x}) ===")

    fmt     = struct.unpack_from('<I', data, stex + 0x08)[0]
    w       = struct.unpack_from('<H', data, stex + 0x0C)[0]
    h       = struct.unpack_from('<H', data, stex + 0x0E)[0]
    pix_rel = struct.unpack_from('<I', data, stex + 0x10)[0]
    pix_sz  = struct.unpack_from('<I', data, stex + 0x14)[0]
    pal_rel = struct.unpack_from('<I', data, stex + 0x18)[0]
    pal_sz  = struct.unpack_from('<I', data, stex + 0x1C)[0]

    pix_off = stex + pix_rel
    pal_off = stex + pal_rel

    print(f"  fmt={fmt}, w={w}, h={h}")
    print(f"  pix: rel=0x{pix_rel:04x}, abs=0x{pix_off:04x}, size={pix_sz}")
    print(f"  pal: rel=0x{pal_rel:04x}, abs=0x{pal_off:04x}, size={pal_sz}")

    # Show first 16 pixel bytes
    pix = data[pix_off:pix_off+16]
    print(f"  First 16 pix bytes: {' '.join(f'{b:02x}' for b in pix)}")

    # Show first 8 palette entries (indices 0-7)
    print("  Palette (BGR555 → RGB):")
    for i in range(min(8, pal_sz//2)):
        off = pal_off + i * 2
        c = struct.unpack_from('<H', data, off)[0]
        r = (c & 0x1F) << 3
        g = ((c >> 5) & 0x1F) << 3
        b = ((c >> 10) & 0x1F) << 3
        print(f"    [{i:3d}] 0x{c:04x} → R={r:3d} G={g:3d} B={b:3d}")

    # Show the most-used pixel indices
    pix_data = data[pix_off:pix_off + w*h]
    from collections import Counter
    counts = Counter(pix_data)
    print(f"  Top 8 pixel indices: {counts.most_common(8)}")
