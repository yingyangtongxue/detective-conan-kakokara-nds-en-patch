"""
Decompress LZ11 and render ospr sprite files as PNG.
ospr = NDS sprite container wrapping STEX (sprite texture) sections.
"""
import pathlib, struct
from PIL import Image

SPRITE_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")
OUT_DIR    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites\ospr")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def decompress_lz11(data):
    if data[0] != 0x11:
        return None
    dec_size = data[1] | (data[2] << 8) | (data[3] << 16)
    if dec_size == 0:
        dec_size = data[4] | (data[5] << 8) | (data[6] << 16) | (data[7] << 24)
        pos = 8
    else:
        pos = 4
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
                type_bits = b1 >> 4
                if type_bits == 0:
                    b2 = data[pos]; pos += 1
                    length = (b1 & 0xF) + 1
                    dist = b2 + 1
                elif type_bits == 1:
                    b2 = data[pos]; pos += 1
                    b3 = data[pos]; pos += 1
                    length = ((b1 & 0xF) << 4 | b2 >> 4) + 17
                    dist = ((b2 & 0xF) << 8 | b3) + 1
                else:
                    b2 = data[pos]; pos += 1
                    length = type_bits + 1
                    dist = ((b1 & 0xF) << 8 | b2) + 1
                for _ in range(length):
                    out.append(out[-dist] if len(out) >= dist else 0)
    return bytes(out[:dec_size])


def render_ospr(raw_data, name):
    """Decompress and render an ospr sprite file."""
    data = decompress_lz11(raw_data)
    if data is None or data[:4] != b'ospr':
        return None

    # Find STEX section
    stex_off = data.find(b'STEX')
    if stex_off < 0:
        return None

    # STEX header (after "STEX" magic)
    # Attempt to read texture dimensions and pixel data
    # Try to find embedded NCGR/palette data
    # For now: dump raw STEX section content
    stex_size = struct.unpack_from('<I', data, stex_off + 4)[0] if stex_off + 8 <= len(data) else 0

    # Try reading as raw 8bpp tiles after some header
    # Look for palette (BGR555) values - sequences of valid colors
    # Most NDS 8bpp sprite sheets: width/height in STEX header
    # Offset 8 from STEX: count?
    # Offset 12: flags?
    # The STEX pixel data usually follows after a fixed header

    # Try to find dimensions - look for power-of-2 values
    s_off = stex_off
    info = data[s_off:s_off+64]
    # Common ospr/STEX layout (game-specific):
    # 0x00: "STEX"
    # 0x04: u32 count (number of textures)
    # 0x08: u32 format flags
    # 0x0C: u32 width
    # 0x10: u32 height (or at 0x10)
    count = struct.unpack_from('<I', data, s_off+4)[0]
    fmt   = struct.unpack_from('<I', data, s_off+8)[0]
    w     = struct.unpack_from('<I', data, s_off+12)[0]
    h     = struct.unpack_from('<I', data, s_off+16)[0]
    sz    = struct.unpack_from('<I', data, s_off+20)[0]
    print(f"  STEX at 0x{stex_off:05x}: count={count} fmt=0x{fmt:08x} w={w} h={h} sz={sz}")

    # Pixel data starts somewhere after the header
    # Try: pixel data = raw bytes of size w*h (8bpp) or w*h//2 (4bpp)
    # Scan for a reasonable pixel data block
    pix_off = s_off + 0x20
    pix_size = w * h if w > 0 and h > 0 else 0

    if pix_size == 0 or pix_size > len(data) - pix_off:
        # Try treating entire ospr tile sheet as 128-wide grid of 8bpp tiles
        # Guess w=128, infer h
        w = 128
        pix_size = len(data) - pix_off
        h = pix_size // w

    if w <= 0 or h <= 0 or pix_size > 4*1024*1024:
        return None

    try:
        pix_data = data[pix_off:pix_off + pix_size]
        # Render as 8bpp grayscale (no palette) for inspection
        img = Image.new('L', (w, h), 0)
        img_data = list(pix_data[:w*h])
        if len(img_data) < w*h:
            img_data += [0] * (w*h - len(img_data))
        img.putdata(img_data)
        return img
    except Exception as e:
        print(f"  render error: {e}")
        return None


# Render all ho_ui sprites
ui_files = sorted(SPRITE_DIR.glob("ho_ui_*_sp.ospr"))
print(f"Found {len(ui_files)} ho_ui sprites")
for f in ui_files:
    raw = f.read_bytes()
    img = render_ospr(raw, f.stem)
    if img:
        out = OUT_DIR / f"{f.stem}.png"
        img.save(out)
        print(f"  Saved {f.stem}: {img.size}")
    else:
        print(f"  Failed: {f.stem}")
