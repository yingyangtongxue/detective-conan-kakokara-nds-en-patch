"""
g2pk renderer — corrected for 8bpp tiles and 256-color NCLR palette.

TTLP layout (verified from hex):
  offset 0:  "TTLP" magic
  offset 4:  section size = 536
  offset 8:  bit_depth = 4 (means 8bpp, 256 colors)
  offset 12: palette count = 1
  offset 16: palette data size = 512 bytes
  offset 20: something = 16
  offset 24: palette data (256 × BGR555 = 512 bytes)

CHAR tile data:  8192 bytes ÷ 64 bytes/tile = 128 tiles (8bpp)
"""
import pathlib, struct
from PIL import Image

G2PK_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\g2pk")
OUT_DIR  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def render_g2pk(path, bpp=8):
    data = path.read_bytes()
    assert data[:4] == b"g2pk"

    ncgr_off  = struct.unpack_from("<I", data, 0x1C)[0]
    nclr_off  = struct.unpack_from("<I", data, 0x24)[0]

    # NCGR tile data
    char_off   = ncgr_off + 0x10              # CHAR section
    char_size  = struct.unpack_from("<I", data, char_off + 4)[0]
    tile_data  = data[char_off + 0x20 : char_off + char_size]

    # NCLR palette
    ttlp_off   = nclr_off + 0x10              # TTLP section
    pal_bytes  = struct.unpack_from("<I", data, ttlp_off + 16)[0]  # = 512
    pal_start  = ttlp_off + 0x18              # palette data starts here
    pal_end    = pal_start + pal_bytes

    palette = [(0, 0, 0, 0)]  # index 0 = transparent
    for i in range(1, pal_bytes // 2):
        off = pal_start + i * 2
        if off + 2 <= len(data):
            raw = struct.unpack_from("<H", data, off)[0]
            r = (raw & 0x1F) << 3
            g = ((raw >> 5) & 0x1F) << 3
            b = ((raw >> 10) & 0x1F) << 3
            palette.append((r, g, b, 255))
        else:
            palette.append((255, 0, 255, 255))

    bytes_per_tile = 8 * 8 * bpp // 8  # 64 for 8bpp, 32 for 4bpp
    n_tiles = len(tile_data) // bytes_per_tile

    # Layout: 16 tiles per row
    cols = 16
    rows = max(1, (n_tiles + cols - 1) // cols)
    img = Image.new("RGBA", (cols * 8, rows * 8), (0, 0, 0, 255))
    px  = img.load()

    for ti in range(n_tiles):
        tx = (ti % cols) * 8
        ty = (ti // cols) * 8
        tb = tile_data[ti*bytes_per_tile : (ti+1)*bytes_per_tile]

        for py in range(8):
            for pxi in range(8):
                if bpp == 8:
                    bi = py * 8 + pxi
                    idx = tb[bi] if bi < len(tb) else 0
                else:  # 4bpp
                    bi = py * 4 + pxi // 2
                    byte = tb[bi] if bi < len(tb) else 0
                    idx = (byte & 0xF) if pxi % 2 == 0 else (byte >> 4)
                color = palette[idx] if idx < len(palette) else (255, 0, 255, 255)
                px[tx + pxi, ty + py] = color

    return img


# Render a batch of each sprite type
sprite_types = [
    ("ho_te", 78, "text/button"),
    ("ho_ci", 62, "char-icon"),
    ("ho_pr", 99, "portrait"),
    ("ho_fci", 26, "face-icon"),
]

for prefix, count, label in sprite_types:
    # Render first 5 of each type
    for i in range(min(5, count)):
        fname = f"{prefix}_{i:03d}_cl.g2pk"
        path  = G2PK_DIR / fname
        if not path.exists():
            continue
        for bpp in (8, 4):
            img = render_g2pk(path, bpp=bpp)
            out = OUT_DIR / f"{fname}_{bpp}bpp.png"
            img.save(out)

print("Rendered sprites to", OUT_DIR)
print("Files:")
for f in sorted(OUT_DIR.iterdir()):
    print(f"  {f.name}")
