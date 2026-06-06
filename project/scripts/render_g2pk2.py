"""
Decode g2pk sprites with corrected section offsets.
Header layout (confirmed):
  0x1C (offset 28): NCGR start = 352 (0x160)
  0x20 (offset 32): NCGR size  = 8240
  0x24 (offset 36): NCLR start = 8592 (0x2190)
  0x28 (offset 40): NCLR size  = 570
"""
import pathlib, struct, sys
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8")

G2PK_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\g2pk")
OUT_DIR  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def dump_section(data, off, label, n=64):
    print(f"  [{label} @ 0x{off:04x}]: {data[off:off+n].hex()}")


def decode_g2pk_image(path, verbose=False):
    data = path.read_bytes()
    assert data[:4] == b"g2pk"

    ncgr_off  = struct.unpack_from("<I", data, 0x1C)[0]
    ncgr_size = struct.unpack_from("<I", data, 0x20)[0]
    nclr_off  = struct.unpack_from("<I", data, 0x24)[0]
    nclr_size = struct.unpack_from("<I", data, 0x28)[0]

    if verbose:
        print(f"\n{path.name}:")
        dump_section(data, ncgr_off, "NCGR header", 32)
        dump_section(data, nclr_off, "NCLR header", 32)

    # --- Parse NCGR tile data ---
    # Standard NITRO NCGR: RGCN + BOM(FFFE) + ver + size + hdr_size + n_sections
    # Then CHAR section: RAHC + size + ? + ? + tile_data_size + ?
    ncgr_magic = data[ncgr_off:ncgr_off+4]
    if ncgr_magic != b"RGCN":
        print(f"  Unexpected NCGR magic: {ncgr_magic}")
        return None

    char_off = ncgr_off + 0x10  # CHAR section starts after 16-byte NCGR header
    char_magic = data[char_off:char_off+4]
    char_section_size = struct.unpack_from("<I", data, char_off + 4)[0]
    tile_data = data[char_off + 0x20 : char_off + char_section_size]

    if verbose:
        print(f"  CHAR magic: {char_magic}, section_size={char_section_size}")
        print(f"  Tile data: {len(tile_data)} bytes = {len(tile_data)//32} tiles")

    # --- Parse NCLR palette ---
    nclr_magic = data[nclr_off:nclr_off+4]
    if verbose:
        print(f"  NCLR magic: {nclr_magic}")

    # Try various NCLR palette offsets
    palette_colors = []
    if nclr_magic == b"RLCN":
        # Standard NCLR: RLCN + BOM + ver + size + hdr_size + sections
        ttlp_off = nclr_off + 0x10
        ttlp_magic = data[ttlp_off:ttlp_off+4]
        ttlp_size  = struct.unpack_from("<I", data, ttlp_off + 4)[0]
        bit_depth  = struct.unpack_from("<H", data, ttlp_off + 8)[0]
        pal_bytes  = struct.unpack_from("<I", data, ttlp_off + 12)[0]
        pal_start  = ttlp_off + 0x18
        if verbose:
            print(f"  TTLP: magic={ttlp_magic}, size={ttlp_size}, bit_depth={bit_depth}, pal_bytes={pal_bytes}")
        for i in range(min(pal_bytes // 2, 256)):
            raw = struct.unpack_from("<H", data, pal_start + i*2)[0]
            r = (raw & 0x1F) << 3
            g = ((raw >> 5) & 0x1F) << 3
            b = ((raw >> 10) & 0x1F) << 3
            palette_colors.append((r, g, b, 255 if i > 0 else 0))
    else:
        # Try raw palette scan in NCLR section (BGR555 values)
        if verbose:
            print(f"  Non-standard NCLR, scanning for palette data...")
        for off in range(0, min(nclr_size, 64), 2):
            abs_off = nclr_off + off
            if abs_off + 2 <= len(data):
                raw = struct.unpack_from("<H", data, abs_off)[0]
                r = (raw & 0x1F) << 3
                g = ((raw >> 5) & 0x1F) << 3
                b = ((raw >> 10) & 0x1F) << 3
                palette_colors.append((r, g, b, 255))

    if not palette_colors:
        print(f"  {path.name}: No palette found")
        return None

    # Extend palette to 16 colors if short
    while len(palette_colors) < 16:
        palette_colors.append((255, 0, 255, 255))
    palette_colors[0] = (0, 0, 0, 0)  # index 0 = transparent

    # Render tile sheet
    n_tiles = len(tile_data) // 32
    cols = 16
    rows = max(1, (n_tiles + cols - 1) // cols)
    img = Image.new("RGBA", (cols * 8, rows * 8), (0, 0, 0, 0))
    px = img.load()

    for ti in range(n_tiles):
        tx = (ti % cols) * 8
        ty = (ti // cols) * 8
        tb = tile_data[ti*32:(ti+1)*32]
        for row in range(8):
            for col in range(0, 8, 2):
                bi = row * 4 + col // 2
                if bi < len(tb):
                    byte = tb[bi]
                    i0 = byte & 0xF
                    i1 = (byte >> 4) & 0xF
                    px[tx+col,   ty+row] = palette_colors[i0 % len(palette_colors)]
                    px[tx+col+1, ty+row] = palette_colors[i1 % len(palette_colors)]

    return img


# Render ho_te files with verbose output for first one
print("Checking NCLR section...")
first = G2PK_DIR / "ho_te_000_cl.g2pk"
data = first.read_bytes()
nclr_off = struct.unpack_from("<I", data, 0x24)[0]
print(f"NCLR section at offset {nclr_off}: {data[nclr_off:nclr_off+64].hex()}")
print()

# Try rendering
for i in range(15):
    fname = f"ho_te_{i:03d}_cl.g2pk"
    path = G2PK_DIR / fname
    if not path.exists():
        continue
    img = decode_g2pk_image(path, verbose=(i == 0))
    if img:
        out = OUT_DIR / f"{fname}.png"
        img.save(out)
        print(f"Saved {out.name}")
    else:
        print(f"Failed: {fname}")

# Also render ho_ci and ho_pr for comparison
for fname in ["ho_ci_000_cl.g2pk", "ho_pr_000_cl.g2pk"]:
    path = G2PK_DIR / fname
    if path.exists():
        img = decode_g2pk_image(path, verbose=True)
        if img:
            out = OUT_DIR / f"{fname}.png"
            img.save(out)
            print(f"Saved {out.name}")
