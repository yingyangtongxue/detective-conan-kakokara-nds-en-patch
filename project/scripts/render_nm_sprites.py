"""
Render ho_nm name plate sprites and dump their STEX structure.
"""
import pathlib, struct, sys
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image

SPRITE_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")
OUT_DIR    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites\nm_preview")
OUT_DIR.mkdir(parents=True, exist_ok=True)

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

def render_nm(fname):
    raw = (SPRITE_DIR / fname).read_bytes()
    data = decompress_lz11(raw)
    if data[:4] != b'ospr':
        print(f"  {fname}: not ospr"); return None
    stex = data.find(b'STEX')
    if stex < 0:
        print(f"  {fname}: no STEX"); return None

    fmt     = struct.unpack_from('<I', data, stex + 0x08)[0]
    w       = struct.unpack_from('<H', data, stex + 0x0C)[0]
    h       = struct.unpack_from('<H', data, stex + 0x0E)[0]
    pix_rel = struct.unpack_from('<I', data, stex + 0x10)[0]
    pal_rel = struct.unpack_from('<I', data, stex + 0x18)[0]
    pal_sz  = struct.unpack_from('<I', data, stex + 0x1C)[0]
    pix_off = stex + pix_rel
    pal_off = stex + pal_rel

    print(f"  {fname}: {w}x{h} fmt={fmt} pix_rel=0x{pix_rel:04x} pal_rel=0x{pal_rel:04x} pal_sz={pal_sz} decomp={len(data)}")

    n = min(pal_sz // 2, 256)
    palette = [(0, 0, 0, 0)] * max(n, 16)
    for i in range(1, n):
        off = pal_off + i * 2
        if off + 2 > len(data): break
        c = struct.unpack_from('<H', data, off)[0]
        palette[i] = ((c & 0x1F) << 3, ((c >> 5) & 0x1F) << 3, ((c >> 10) & 0x1F) << 3, 255)

    img = Image.new('RGBA', (w, h))
    px = img.load()
    if fmt == 3:  # 4bpp
        pix = data[pix_off:pix_off + w * h // 2]
        for y in range(h):
            for x in range(w):
                bi = (y * w + x) // 2
                byte = pix[bi] if bi < len(pix) else 0
                idx = byte & 0xF if x % 2 == 0 else (byte >> 4) & 0xF
                px[x, y] = palette[idx] if idx < len(palette) else (255, 0, 255, 255)
    else:  # 8bpp
        pix = data[pix_off:pix_off + w * h]
        for y in range(h):
            for x in range(w):
                i = y * w + x
                idx = pix[i] if i < len(pix) else 0
                px[x, y] = palette[idx] if idx < len(palette) else (255, 0, 255, 255)

    # Scale up 4x for visibility
    scaled = img.resize((w * 4, h * 4), Image.NEAREST)
    out = OUT_DIR / fname.replace('.ospr', '.png')
    scaled.save(out)
    return img

# Render a sample of name plates
samples = [
    "ho_nm_001_sp.ospr",
    "ho_nm_002_sp.ospr",
    "ho_nm_010_sp.ospr",
    "ho_nm_100_sp.ospr",
    "ho_nm_200_sp.ospr",
    "ho_nm_999_sp.ospr",
]
for fname in samples:
    render_nm(fname)
print(f"\nPreviews in {OUT_DIR}")
