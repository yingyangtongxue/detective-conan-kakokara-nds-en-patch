"""
Try rendering ho_ui_156 using ho_ui_150's palette — test shared palette hypothesis.
Also try the SECOND STEX block palette for ho_ui_150 to understand ospr structure.
"""
import pathlib, struct
from PIL import Image

SPRITE_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")
OUT_DIR    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites\ospr_preview")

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

def read_palette(data, stex, pal_rel):
    pal_off = stex + pal_rel
    pal_sz = struct.unpack_from('<I', data, stex + 0x1C)[0]
    palette = [(0, 0, 0, 0)] * min(pal_sz // 2, 256)
    for i in range(1, len(palette)):
        off = pal_off + i * 2
        if off + 2 > len(data): break
        c = struct.unpack_from('<H', data, off)[0]
        palette[i] = ((c & 0x1F) << 3, ((c >> 5) & 0x1F) << 3, ((c >> 10) & 0x1F) << 3, 255)
    return palette

def render_pixels(data, stex, pix_rel, w, h, palette):
    pix_off = stex + pix_rel
    pix_data = data[pix_off:pix_off + w * h]
    img = Image.new('RGBA', (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            i = y * w + x
            idx = pix_data[i] if i < len(pix_data) else 0
            px[x, y] = palette[idx] if idx < len(palette) else (255, 0, 255, 255)
    return img

# Load both files
data150 = decompress_lz11((SPRITE_DIR / "ho_ui_150_sp.ospr").read_bytes())
data156 = decompress_lz11((SPRITE_DIR / "ho_ui_156_sp.ospr").read_bytes())

stex150 = data150.find(b'STEX')
stex156 = data156.find(b'STEX')

pal150 = read_palette(data150, stex150, 0x8028)
pal156 = read_palette(data156, stex156, 0x8028)

print("Palette 150 [0:4]:", pal150[:4])
print("Palette 156 [0:4]:", pal156[:4])

# Render ho_ui_156 with 150's palette (shared palette test)
img_156_with_150_pal = render_pixels(data156, stex156, 0x28, 256, 128, pal150)
img_156_with_150_pal.save(OUT_DIR / "ho_ui_156_sp_pal150.png")
print("Saved: ho_ui_156_sp_pal150.png")

# Also render each STEX block of ho_ui_150
stex2_off = data150.find(b'STEX', stex150 + 4)
if stex2_off > 0:
    w2 = struct.unpack_from('<H', data150, stex2_off + 0x0C)[0]
    h2 = struct.unpack_from('<H', data150, stex2_off + 0x0E)[0]
    pr2 = struct.unpack_from('<I', data150, stex2_off + 0x10)[0]
    palr2 = struct.unpack_from('<I', data150, stex2_off + 0x18)[0]
    pal2 = read_palette(data150, stex2_off, palr2)
    print(f"\nSTEX2 of ho_ui_150 @ 0x{stex2_off:04x}: {w2}x{h2}, pix_rel=0x{pr2:04x}, pal_rel=0x{palr2:04x}")
    print(f"STEX2 palette [0:4]: {pal2[:4]}")
    img2 = render_pixels(data150, stex2_off, pr2, w2, h2, pal2)
    img2.save(OUT_DIR / "ho_ui_150_stex2.png")
    print("Saved: ho_ui_150_stex2.png")

# Also look at what's at 0x8248 in ho_ui_156 (where 150's stex2 is)
offset_156 = 0x8248
print(f"\nho_ui_156 bytes at 0x8248 (where 150's STEX2 starts):")
chunk = data156[offset_156:offset_156+16]
print("  " + " ".join(f"{b:02x}" for b in chunk))

# Find STEX2 in ho_ui_156
stex2_156 = data156.find(b'STEX', stex156 + 4)
if stex2_156 > 0:
    print(f"\nho_ui_156 STEX2 @ 0x{stex2_156:04x}")
    w2 = struct.unpack_from('<H', data156, stex2_156 + 0x0C)[0]
    h2 = struct.unpack_from('<H', data156, stex2_156 + 0x0E)[0]
    pr2 = struct.unpack_from('<I', data156, stex2_156 + 0x10)[0]
    palr2 = struct.unpack_from('<I', data156, stex2_156 + 0x18)[0]
    print(f"  {w2}x{h2}, pix_rel=0x{pr2:04x}, pal_rel=0x{palr2:04x}")
    pal2_156 = read_palette(data156, stex2_156, palr2)
    print(f"  palette [0:4]: {pal2_156[:4]}")
