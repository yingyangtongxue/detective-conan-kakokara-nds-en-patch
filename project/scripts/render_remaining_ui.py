"""
Render ho_ui_450 with ho_ui_150's palette, and small sprites with their own palettes.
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

def read_palette_abs(data, abs_off, n_colors):
    palette = [(0, 0, 0, 0)] * n_colors
    for i in range(1, n_colors):
        off = abs_off + i * 2
        if off + 2 > len(data): break
        c = struct.unpack_from('<H', data, off)[0]
        palette[i] = ((c & 0x1F) << 3, ((c >> 5) & 0x1F) << 3, ((c >> 10) & 0x1F) << 3, 255)
    return palette

def render_8bpp(data, pix_off, w, h, palette):
    pix_data = data[pix_off:pix_off + w * h]
    img = Image.new('RGBA', (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            i = y * w + x
            idx = pix_data[i] if i < len(pix_data) else 0
            px[x, y] = palette[idx] if idx < len(palette) else (255, 0, 255, 255)
    return img

def render_4bpp(data, pix_off, w, h, palette):
    pix_data = data[pix_off:pix_off + w * h // 2]
    img = Image.new('RGBA', (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            byte_idx = (y * w + x) // 2
            if byte_idx < len(pix_data):
                byte = pix_data[byte_idx]
                idx = byte & 0xF if x % 2 == 0 else (byte >> 4) & 0xF
            else:
                idx = 0
            px[x, y] = palette[idx] if idx < len(palette) else (255, 0, 255, 255)
    return img

# Load ho_ui_150's palette (shared palette for chapter buttons)
data150 = decompress_lz11((SPRITE_DIR / "ho_ui_150_sp.ospr").read_bytes())
stex150 = data150.find(b'STEX')
pal150 = read_palette_abs(data150, stex150 + 0x8028, 256)

# Render ho_ui_450 with ho_ui_150's palette
data450 = decompress_lz11((SPRITE_DIR / "ho_ui_450_sp.ospr").read_bytes())
stex450 = data450.find(b'STEX')
img = render_8bpp(data450, stex450 + 0x28, 256, 128, pal150)
img.save(OUT_DIR / "ho_ui_450_pal150.png")
print("Saved ho_ui_450_pal150.png")

# Also render ho_ui_450 with its own palette
pal450 = read_palette_abs(data450, stex450 + 0x8028, 256)
img2 = render_8bpp(data450, stex450 + 0x28, 256, 128, pal450)
img2.save(OUT_DIR / "ho_ui_450_own_pal.png")
print("Saved ho_ui_450_own_pal.png")

# Render small 4bpp sprites with their own palettes
small_sprites = ["ho_ui_458_sp.ospr", "ho_ui_459_sp.ospr", "ho_ui_460_sp.ospr",
                 "ho_ui_461_sp.ospr", "ho_ui_462_sp.ospr", "ho_ui_463_sp.ospr"]
for fname in small_sprites:
    data = decompress_lz11((SPRITE_DIR / fname).read_bytes())
    stex = data.find(b'STEX')
    w = struct.unpack_from('<H', data, stex + 0x0C)[0]
    h = struct.unpack_from('<H', data, stex + 0x0E)[0]
    pix_rel = struct.unpack_from('<I', data, stex + 0x10)[0]
    pal_rel = struct.unpack_from('<I', data, stex + 0x18)[0]
    pal_sz  = struct.unpack_from('<I', data, stex + 0x1C)[0]
    fmt     = struct.unpack_from('<I', data, stex + 0x08)[0]
    pal = read_palette_abs(data, stex + pal_rel, pal_sz // 2)
    print(f"\n{fname}: {w}x{h}, fmt={fmt}, pal_sz={pal_sz} ({pal_sz//2} colors)")
    print(f"  palette[0:4] = {pal[:4]}")
    pix_off = stex + pix_rel
    if fmt == 3:  # 4bpp
        img = render_4bpp(data, pix_off, w, h, pal)
    else:
        img = render_8bpp(data, pix_off, w, h, pal)
    out_name = fname.replace('.ospr', '_fixed.png')
    img.save(OUT_DIR / out_name)
    print(f"  Saved {out_name}")

# ho_ui_550 (tiny 64x32)
for fname in ["ho_ui_550_sp.ospr", "ho_ui_649_sp.ospr"]:
    data = decompress_lz11((SPRITE_DIR / fname).read_bytes())
    stex = data.find(b'STEX')
    w = struct.unpack_from('<H', data, stex + 0x0C)[0]
    h = struct.unpack_from('<H', data, stex + 0x0E)[0]
    pix_rel = struct.unpack_from('<I', data, stex + 0x10)[0]
    pal_rel = struct.unpack_from('<I', data, stex + 0x18)[0]
    pal_sz  = struct.unpack_from('<I', data, stex + 0x1C)[0]
    fmt     = struct.unpack_from('<I', data, stex + 0x08)[0]
    pal = read_palette_abs(data, stex + pal_rel, pal_sz // 2)
    pix_off = stex + pix_rel
    print(f"\n{fname}: {w}x{h}, fmt={fmt}")
    if fmt == 3:
        img = render_4bpp(data, pix_off, w, h, pal)
    else:
        img = render_8bpp(data, pix_off, w, h, pal)
    out_name = fname.replace('.ospr', '_fixed.png')
    img.save(OUT_DIR / out_name)
    print(f"  Saved {out_name}")

print("\nDone.")
