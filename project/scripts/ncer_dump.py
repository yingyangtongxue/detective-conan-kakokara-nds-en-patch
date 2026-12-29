"""
Parse Nintendo DS NCER (RECN) + NCGR (RGCN) + NCLR (RLCN) inside FARC archives
to render every UI button cell cleanly (unscrambled) with its cell index.
"""
import pathlib, struct, sys
from PIL import Image, ImageDraw

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from farc_inspect import parse_farc, parse_nclr

BASE = pathlib.Path(__file__).resolve().parent.parent
DD = BASE / "original" / "data" / "data"
OUT = BASE / "output" / "farc_preview"

# NDS OAM (shape, size) -> (width, height) in pixels
OAM_SIZES = {
    (0, 0): (8, 8),   (0, 1): (16, 16), (0, 2): (32, 32), (0, 3): (64, 64),
    (1, 0): (16, 8),  (1, 1): (32, 8),  (1, 2): (32, 16), (1, 3): (64, 32),
    (2, 0): (8, 16),  (2, 1): (8, 32),  (2, 2): (16, 32), (2, 3): (32, 64),
}


def parse_ncgr_raw(data: bytes):
    rahc = data.find(b"RAHC")
    fmt = struct.unpack_from("<I", data, rahc + 12)[0]
    bpp = 4 if fmt == 3 else 8
    pix_sz = struct.unpack_from("<I", data, rahc + 24)[0]
    pix_off = rahc + 8 + struct.unpack_from("<I", data, rahc + 28)[0]
    return bpp, pix_off, pix_sz, data[pix_off:pix_off + pix_sz]


def parse_ncer(data: bytes):
    """Return (mapping_shift, cells) where each cell is a list of OAM dicts."""
    cebk = data.find(b"KBEC")
    assert cebk >= 0, "No KBEC in NCER"
    num_cells, bank_attr = struct.unpack_from("<HH", data, cebk + 8)
    cell_data_off = struct.unpack_from("<I", data, cebk + 12)[0]
    mapping_mode = struct.unpack_from("<I", data, cebk + 16)[0]
    # mapping_mode: 0 -> 32B boundary (shift 0), 1 -> 64B (shift 1), 2 -> 128B (shift 2), 3 -> 256B (shift 3)
    cell_base = cebk + 8 + cell_data_off
    entry_sz = 16 if (bank_attr & 1) else 8
    oam_base = cell_base + num_cells * entry_sz
    cells = []
    for i in range(num_cells):
        pos = cell_base + i * entry_sz
        num_oam, ro_attr, oam_off = struct.unpack_from("<HHI", data, pos)
        oams = []
        for j in range(num_oam):
            a0, a1, a2 = struct.unpack_from("<HHH", data, oam_base + oam_off + j * 6)
            y = a0 & 0xFF
            if y >= 128:
                y -= 256
            shape = (a0 >> 14) & 3
            bpp_flag = (a0 >> 13) & 1  # 0=4bpp, 1=8bpp
            x = a1 & 0x1FF
            if x >= 256:
                x -= 512
            size = (a1 >> 14) & 3
            hflip = (a1 >> 12) & 1
            vflip = (a1 >> 13) & 1
            tile = a2 & 0x3FF
            pal = (a2 >> 12) & 0xF
            w, h = OAM_SIZES[(shape, size)]
            oams.append(dict(x=x, y=y, w=w, h=h, tile=tile, pal=pal, hflip=hflip, vflip=vflip, bpp=8 if bpp_flag else 4))
        cells.append(oams)
    return mapping_mode, cells


def render_cell(oams, pix, bpp, colors, mapping_mode):
    if not oams:
        return None, (0, 0)
    min_x = min(o["x"] for o in oams)
    min_y = min(o["y"] for o in oams)
    max_x = max(o["x"] + o["w"] for o in oams)
    max_y = max(o["y"] + o["h"] for o in oams)
    cw, ch = max_x - min_x, max_y - min_y
    img = Image.new("RGBA", (cw, ch), (35, 35, 35, 255))
    px = img.load()
    bpt = 32 if bpp == 4 else 64
    tile_mul = 1 << mapping_mode  # tile index multiplier in 32-byte units
    for o in reversed(oams):
        byte_start = o["tile"] * 32 * tile_mul
        tw, th = o["w"] // 8, o["h"] // 8
        base_pal = o["pal"] * 16 if bpp == 4 else 0
        for ty in range(th):
            for tx in range(tw):
                t_off = byte_start + (ty * tw + tx) * bpt
                if t_off + bpt > len(pix):
                    continue
                tb = pix[t_off:t_off + bpt]
                for ly in range(8):
                    for lx in range(8):
                        if bpp == 4:
                            b = tb[ly * 4 + (lx // 2)]
                            idx = (b & 0xF) if (lx % 2 == 0) else (b >> 4)
                        else:
                            idx = tb[ly * 8 + lx]
                        if idx == 0:
                            continue
                        dx = tx * 8 + lx
                        dy = ty * 8 + ly
                        if o["hflip"]:
                            dx = o["w"] - 1 - dx
                        if o["vflip"]:
                            dy = o["h"] - 1 - dy
                        gx = (o["x"] - min_x) + dx
                        gy = (o["y"] - min_y) + dy
                        ci = base_pal + idx
                        if 0 <= gx < cw and 0 <= gy < ch and ci < len(colors):
                            r, g, bl = colors[ci]
                            px[gx, gy] = (r, g, bl, 255)
    return img, (min_x, min_y)


def dump_sheet(farc_name, ncer_i, ncgr_i, nclr_i, out_name):
    raw = (DD / farc_name).read_bytes()
    _, entries, _ = parse_farc(raw)
    mapping_mode, cells = parse_ncer(entries[ncer_i][1])
    bpp, _, _, pix = parse_ncgr_raw(entries[ncgr_i][1])
    colors = parse_nclr(entries[nclr_i][1])
    print(f"{farc_name}[{ncer_i},{ncgr_i},{nclr_i}]: mode={mapping_mode} bpp={bpp} cells={len(cells)}")

    rendered = []
    for ci, oams in enumerate(cells):
        im, _ = render_cell(oams, pix, bpp, colors, mapping_mode)
        if im:
            rendered.append((ci, im))

    # Pack into contact sheet
    W = 640
    x, y, row_h = 8, 8, 0
    placed = []
    for ci, im in rendered:
        bw = max(im.size[0], 36) + 12
        bh = im.size[1] + 18
        if x + bw > W:
            x = 8
            y += row_h + 6
            row_h = 0
        placed.append((ci, im, x, y))
        x += bw
        row_h = max(row_h, bh)
    H = y + row_h + 12
    sheet = Image.new("RGB", (W, H), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    for ci, im, px_, py_ in placed:
        dr.text((px_, py_), f"#{ci} ({im.size[0]}x{im.size[1]})", fill=(255, 220, 100))
        sheet.paste(im.convert("RGB"), (px_, py_ + 14))
    out_p = OUT / out_name
    sheet.save(out_p)
    print(f"  -> saved {out_p.name} ({W}x{H})")


if __name__ == "__main__":
    dump_sheet("COMMON.bin", 5, 6, 7, "cells_COMMON_buttons.png")
    dump_sheet("TITLE.bin", 19, 20, 21, "cells_TITLE_menu.png")
    dump_sheet("TITLE.bin", 23, 24, 25, "cells_TITLE_furigana.png")
