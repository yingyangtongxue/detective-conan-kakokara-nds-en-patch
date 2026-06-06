"""Render all ho_te_* sprites and save as PNG for review."""
import pathlib, struct
from PIL import Image

G2PK_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\g2pk")
OUT_DIR  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites\ho_te")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def render_g2pk(path):
    data = path.read_bytes()
    assert data[:4] == b"g2pk"
    ncgr_off  = struct.unpack_from("<I", data, 0x1C)[0]
    nclr_off  = struct.unpack_from("<I", data, 0x24)[0]
    char_off  = ncgr_off + 0x10
    char_size = struct.unpack_from("<I", data, char_off + 4)[0]
    tile_data = data[char_off + 0x20 : char_off + char_size]
    ttlp_off  = nclr_off + 0x10
    pal_bytes = struct.unpack_from("<I", data, ttlp_off + 16)[0]
    pal_start = ttlp_off + 0x18
    palette   = [(0, 0, 0, 0)]
    for i in range(1, pal_bytes // 2):
        off = pal_start + i * 2
        if off + 2 <= len(data):
            raw = struct.unpack_from("<H", data, off)[0]
            palette.append(((raw & 0x1F) << 3, ((raw>>5)&0x1F)<<3, ((raw>>10)&0x1F)<<3, 255))
        else:
            palette.append((255,0,255,255))
    n_tiles = len(tile_data) // 64  # 8bpp
    cols = 16
    rows = max(1, (n_tiles + cols - 1) // cols)
    img = Image.new("RGBA", (cols*8, rows*8), (60,60,60,255))
    px = img.load()
    for ti in range(n_tiles):
        tx, ty = (ti % cols)*8, (ti // cols)*8
        tb = tile_data[ti*64:(ti+1)*64]
        for py in range(8):
            for pxi in range(8):
                idx = tb[py*8+pxi] if py*8+pxi < len(tb) else 0
                color = palette[idx] if idx < len(palette) else (255,0,255,255)
                px[tx+pxi, ty+py] = color
    # Scale up 3x for readability
    return img.resize((img.width*3, img.height*3), Image.NEAREST)


te_files = sorted(G2PK_DIR.glob("ho_te_*_cl.g2pk"))
print(f"Rendering {len(te_files)} ho_te files...")
for f in te_files:
    img = render_g2pk(f)
    out = OUT_DIR / f"{f.stem}.png"
    img.save(out)

print(f"Saved to {OUT_DIR}")
