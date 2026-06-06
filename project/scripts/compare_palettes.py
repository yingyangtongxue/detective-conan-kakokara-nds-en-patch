"""Compare palette bytes of ho_ui_150 vs ho_ui_156, also dump file structure."""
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
    pal_off = stex + struct.unpack_from('<I', data, stex + 0x18)[0]
    pal_sz  = struct.unpack_from('<I', data, stex + 0x1C)[0]

    print(f"\n=== {fname}: palette at 0x{pal_off:04x}, {pal_sz} bytes, {pal_sz//2} colors ===")
    print("  First 16 colors (BGR555 → R G B):")
    for i in range(16):
        off = pal_off + i * 2
        c = struct.unpack_from('<H', data, off)[0]
        r = (c & 0x1F) << 3
        g = ((c >> 5) & 0x1F) << 3
        b = ((c >> 10) & 0x1F) << 3
        print(f"    [{i:3d}] 0x{c:04x} R={r:3d} G={g:3d} B={b:3d}")

    # Also dump ospr structure (first 0x30 bytes before STEX)
    print(f"\n  ospr header (before STEX at 0x{stex:04x}):")
    pre = data[:stex]
    for i in range(0, len(pre), 16):
        hex_part = " ".join(f"{b:02x}" for b in pre[i:i+16])
        print(f"    0x{i:04x}: {hex_part}")

    # Find all STEX sections
    pos = 0
    print(f"\n  All STEX sections found:")
    while True:
        pos = data.find(b'STEX', pos)
        if pos < 0: break
        w = struct.unpack_from('<H', data, pos + 0x0C)[0]
        h = struct.unpack_from('<H', data, pos + 0x0E)[0]
        pr = struct.unpack_from('<I', data, pos + 0x10)[0]
        palr = struct.unpack_from('<I', data, pos + 0x18)[0]
        palsz = struct.unpack_from('<I', data, pos + 0x1C)[0]
        print(f"    STEX@0x{pos:04x}: {w}x{h}, pix_rel=0x{pr:04x}, pal_rel=0x{palr:04x}, pal_sz={palsz}")
        pos += 4
