"""
Decode a g2pk sprite file and render the tile sheet to PNG.
g2pk structure (from analysis):
  0x0000 - 0x015F: NCER/NANR sprite cell/animation metadata
  0x0160 - 0x202F: NCGR 4bpp tile pixel data  (7888 bytes = 246 tiles)
  0x2030 - 0x218F: NCLR 16-color palette data  (352 bytes)
  0x2190 - EOF:    additional data
"""
import pathlib, struct, sys
sys.stdout.reconfigure(encoding="utf-8")

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False
    print("PIL not available — will dump raw tile data info instead")

G2PK_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\g2pk")
OUT_DIR  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def decode_g2pk(path):
    data = path.read_bytes()
    assert data[:4] == b"g2pk"

    # Section offsets from header
    tile_off   = struct.unpack_from("<I", data, 28)[0]  # NCGR start
    pal_off    = struct.unpack_from("<I", data, 32)[0]  # NCLR start
    extra_off  = struct.unpack_from("<I", data, 36)[0]  # extra section
    extra_size = struct.unpack_from("<I", data, 40)[0]  # size of extra

    # Parse NCGR (tile data)
    # NCGR header at tile_off: RGCN + BOM + version + filesize + hdr_size + sections
    ncgr_magic = data[tile_off:tile_off+4]
    ncgr_size  = struct.unpack_from("<I", data, tile_off + 8)[0]
    char_off   = tile_off + 0x10  # CHAR section starts right after 16-byte header
    # CHAR section header
    char_size  = struct.unpack_from("<I", data, char_off + 4)[0]
    tile_data  = data[char_off + 0x20 : tile_off + ncgr_size]

    # Parse NCLR (palette)
    # NCLR: RLCN + BOM + version + filesize + hdr_size + sections + TTLP section
    nclr_magic = data[pal_off:pal_off+4]
    ttlp_off   = pal_off + 0x10  # TTLP section
    n_colors   = struct.unpack_from("<I", data, ttlp_off + 8)[0]
    pal_data   = data[ttlp_off + 0x18 : ttlp_off + 0x18 + min(n_colors, 256) * 2]

    print(f"\nFile: {path.name}")
    print(f"  Tile section: 0x{tile_off:04x}, NCGR magic: {ncgr_magic}, size: {ncgr_size}")
    print(f"  Palette section: 0x{pal_off:04x}, NCLR magic: {nclr_magic}, colors: {n_colors}")
    print(f"  Tile data size: {len(tile_data)} bytes = {len(tile_data)//32} tiles at 4bpp 8x8")
    print(f"  Palette data: {len(pal_data)} bytes = {len(pal_data)//2} colors")

    if not HAS_PIL:
        # Dump first 16 palette colors as RGB
        print(f"  Palette (first 16 colors as BGR555):")
        for i in range(min(16, len(pal_data)//2)):
            rgb555 = struct.unpack_from("<H", pal_data, i*2)[0]
            r = (rgb555 & 0x1F) << 3
            g = ((rgb555 >> 5) & 0x1F) << 3
            b = ((rgb555 >> 10) & 0x1F) << 3
            print(f"    [{i:2d}] #{r:02x}{g:02x}{b:02x}")
        return None

    # Build palette
    palette = []
    for i in range(min(n_colors, 16)):
        if i * 2 + 1 < len(pal_data):
            rgb555 = struct.unpack_from("<H", pal_data, i*2)[0]
            r = (rgb555 & 0x1F) << 3
            g = ((rgb555 >> 5) & 0x1F) << 3
            b = ((rgb555 >> 10) & 0x1F) << 3
            palette.append((r, g, b))
        else:
            palette.append((0, 0, 0))

    if len(palette) == 0:
        print("  No palette!")
        return None

    # Decode 4bpp tiles into RGBA image (tile sheet: 16 tiles per row)
    n_tiles = len(tile_data) // 32
    cols = 16
    rows = (n_tiles + cols - 1) // cols
    img_w = cols * 8
    img_h = rows * 8

    img = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    pixels = img.load()

    for tile_idx in range(n_tiles):
        tx = (tile_idx % cols) * 8
        ty = (tile_idx // cols) * 8
        tile_bytes = tile_data[tile_idx*32:(tile_idx+1)*32]

        for row in range(8):
            for col in range(0, 8, 2):
                byte_idx = row * 4 + col // 2
                if byte_idx < len(tile_bytes):
                    byte = tile_bytes[byte_idx]
                    idx0 = byte & 0xF
                    idx1 = (byte >> 4) & 0xF
                    c0 = palette[idx0] if idx0 < len(palette) else (255, 0, 255)
                    c1 = palette[idx1] if idx1 < len(palette) else (255, 0, 255)
                    a0 = 0 if idx0 == 0 else 255  # index 0 = transparent
                    a1 = 0 if idx1 == 0 else 255
                    pixels[tx + col,     ty + row] = (*c0, a0)
                    pixels[tx + col + 1, ty + row] = (*c1, a1)

    return img


# Render several ho_te files (likely text/button graphics)
print("Rendering ho_te sprite files...")
rendered = 0
for i in range(min(10, 78)):
    fname = f"ho_te_{i:03d}_cl.g2pk"
    path = G2PK_DIR / fname
    if path.exists():
        img = decode_g2pk(path)
        if img:
            out_path = OUT_DIR / f"{fname}.png"
            img.save(out_path)
            print(f"  Saved: {out_path}")
            rendered += 1

# Also render a ho_ci for comparison
for fname in ["ho_ci_000_cl.g2pk", "ho_pr_000_cl.g2pk", "ho_ycu_000_cl.g2pk"]:
    path = G2PK_DIR / fname
    if path.exists():
        img = decode_g2pk(path)
        if img:
            out_path = OUT_DIR / f"{fname}.png"
            img.save(out_path)
            print(f"  Saved: {out_path}")

print(f"\nRendered {rendered} sprites to {OUT_DIR}")
