"""
Render all ho_ui_* sprites correctly (with palette) for inspection.
"""
import pathlib, struct
from PIL import Image

SPRITE_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")
OUT_DIR    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites\ospr_preview")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def decompress_lz11(data):
    if data[0] != 0x11:
        return None
    dec_size = data[1] | (data[2] << 8) | (data[3] << 16)
    pos = 4 if dec_size else 8
    if not dec_size:
        dec_size = data[4] | (data[5] << 8) | (data[6] << 16) | (data[7] << 24)
    out = bytearray()
    while len(out) < dec_size and pos < len(data):
        flags = data[pos]; pos += 1
        for bit in range(7, -1, -1):
            if len(out) >= dec_size or pos >= len(data):
                break
            if not (flags >> bit & 1):
                out.append(data[pos]); pos += 1
            else:
                b1 = data[pos]; pos += 1
                t = b1 >> 4
                if t == 0:
                    b2 = data[pos]; pos += 1
                    length = (b1 & 0xF) + 1
                    dist = b2 + 1
                elif t == 1:
                    b2 = data[pos]; pos += 1
                    b3 = data[pos]; pos += 1
                    length = ((b1 & 0xF) << 4 | b2 >> 4) + 17
                    dist = ((b2 & 0xF) << 8 | b3) + 1
                else:
                    if pos >= len(data): break
                    b2 = data[pos]; pos += 1
                    length = t + 1
                    dist = ((b1 & 0xF) << 8 | b2) + 1
                for _ in range(length):
                    out.append(out[-dist] if len(out) >= dist else 0)
    return bytes(out[:dec_size])


def render_ospr(raw_data):
    data = decompress_lz11(raw_data)
    if not data or data[:4] != b'ospr':
        return None
    stex = data.find(b'STEX')
    if stex < 0:
        return None
    fmt   = struct.unpack_from('<I', data, stex + 0x08)[0]  # 4=8bpp, 3=4bpp
    w     = struct.unpack_from('<H', data, stex + 0x0C)[0]
    h     = struct.unpack_from('<H', data, stex + 0x0E)[0]
    if not (0 < w <= 4096 and 0 < h <= 4096):
        return None
    # Use offsets directly from STEX header
    pix_rel = struct.unpack_from('<I', data, stex + 0x10)[0]
    pix_off = stex + pix_rel
    pal_off = stex + struct.unpack_from('<I', data, stex + 0x18)[0]
    pal_sz  = struct.unpack_from('<I', data, stex + 0x1C)[0]

    n_colors = min(pal_sz // 2, 256)
    palette = [(0, 0, 0, 0)] * n_colors
    for i in range(1, n_colors):
        off = pal_off + i * 2
        if off + 2 <= len(data):
            c = struct.unpack_from('<H', data, off)[0]
            palette[i] = ((c & 0x1F) << 3, ((c >> 5) & 0x1F) << 3, ((c >> 10) & 0x1F) << 3, 255)

    img = Image.new('RGBA', (w, h))
    px = img.load()
    if fmt == 3:  # 4bpp: 2 pixels per byte
        pix_data = data[pix_off:pix_off + w * h // 2]
        for y in range(h):
            for x in range(w):
                byte_idx = (y * w + x) // 2
                if byte_idx < len(pix_data):
                    byte = pix_data[byte_idx]
                    idx = byte & 0xF if x % 2 == 0 else (byte >> 4) & 0xF
                else:
                    idx = 0
                px[x, y] = palette[idx] if idx < len(palette) else (255, 0, 255, 255)
    else:  # 8bpp: 1 pixel per byte
        pix_data = data[pix_off:pix_off + w * h]
        for y in range(h):
            for x in range(w):
                idx = pix_data[y * w + x] if y * w + x < len(pix_data) else 0
                px[x, y] = palette[idx] if idx < len(palette) else (255, 0, 255, 255)
    return img


for f in sorted(SPRITE_DIR.glob("ho_ui_*_sp.ospr")):
    raw = f.read_bytes()
    img = render_ospr(raw)
    if img:
        out = OUT_DIR / f"{f.stem}.png"
        img.save(out)
        print(f"  {f.stem}: {img.size}")
    else:
        print(f"  {f.stem}: failed")

print(f"\nPreviews saved to: {OUT_DIR}")
