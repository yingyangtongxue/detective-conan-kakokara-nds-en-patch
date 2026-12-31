"""
Translate Nintendo DS FARC v2 UI button graphics (COMMON.bin & TITLE.bin):
  - COMMON.bin[6] & TITLE.bin[8]: Back, OK, X:Log, Give Up, Flow, Yes, No, Next, Furigana, SEL:Keyword
  - TITLE.bin[20]: Continue, Chapter Select, Keyword File, Memories, Minigames, Puzzles, Conan Quiz
  - TITLE.bin[24]: Furigana ON, Furigana OFF

Preserves exact button borders, icons (soccer ball / puzzle piece), palettes, and FARC v2 structure.
Outputs patched archives to project/output/data/{COMMON.bin, TITLE.bin}.
"""
import pathlib, struct, sys
from collections import Counter
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp
from farc_inspect import parse_farc, parse_nclr
from ncer_dump import parse_ncer, parse_ncgr_raw, render_cell

BASE    = pathlib.Path(__file__).resolve().parent.parent
DD      = BASE / "original" / "data" / "data"
OUT_DIR = BASE / "output" / "data"
PV_DIR  = BASE / "output" / "farc_preview"
FONT    = r"C:\Windows\Fonts\arialnb.ttf"


def extract_cell_indices(oams, pix, bpp, mapping_mode):
    """Return (cw, ch, min_x, min_y, grid_idx, grid_pal) for a cell."""
    min_x = min(o["x"] for o in oams)
    min_y = min(o["y"] for o in oams)
    max_x = max(o["x"] + o["w"] for o in oams)
    max_y = max(o["y"] + o["h"] for o in oams)
    cw, ch = max_x - min_x, max_y - min_y
    grid = [[0] * cw for _ in range(ch)]
    bpt = 32 if bpp == 4 else 64
    tile_mul = 1 << mapping_mode
    pal_num = oams[0]["pal"]
    for o in reversed(oams):
        byte_start = o["tile"] * 32 * tile_mul
        tw, th = o["w"] // 8, o["h"] // 8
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
                        if 0 <= gx < cw and 0 <= gy < ch:
                            grid[gy][gx] = idx
    return cw, ch, min_x, min_y, grid, pal_num


def write_cell_indices(oams, pix_buf: bytearray, bpp, mapping_mode, min_x, min_y, grid):
    """Write modified palette indices back into NCGR pixel buffer for this cell's OAM tiles."""
    ch = len(grid)
    cw = len(grid[0])
    bpt = 32 if bpp == 4 else 64
    tile_mul = 1 << mapping_mode
    for o in oams:
        byte_start = o["tile"] * 32 * tile_mul
        tw, th = o["w"] // 8, o["h"] // 8
        for ty in range(th):
            for tx in range(tw):
                t_off = byte_start + (ty * tw + tx) * bpt
                if t_off + bpt > len(pix_buf):
                    continue
                for ly in range(8):
                    for lx in range(8):
                        dx = tx * 8 + lx
                        dy = ty * 8 + ly
                        if o["hflip"]:
                            dx = o["w"] - 1 - dx
                        if o["vflip"]:
                            dy = o["h"] - 1 - dy
                        gx = (o["x"] - min_x) + dx
                        gy = (o["y"] - min_y) + dy
                        if 0 <= gx < cw and 0 <= gy < ch:
                            val = grid[gy][gx] & 0xF
                            if bpp == 4:
                                pos = t_off + ly * 4 + (lx // 2)
                                if lx % 2 == 0:
                                    pix_buf[pos] = (pix_buf[pos] & 0xF0) | val
                                else:
                                    pix_buf[pos] = (pix_buf[pos] & 0x0F) | (val << 4)
                            else:
                                pix_buf[t_off + ly * 8 + lx] = grid[gy][gx] & 0xFF


def patch_button_cell(oams, pix_buf, bpp, colors, mapping_mode, text, pad_left=7, pad_right=7, pad_top=5, pad_bot=5, max_font=13):
    cw, ch, min_x, min_y, grid, pal_num = extract_cell_indices(oams, pix_buf, bpp, mapping_mode)
    # Find bounding box of actual non-transparent button pixels
    xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
    ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
    if not xs:
        return
    bx0, bx1 = min(xs), max(xs)
    by0, by1 = min(ys), max(ys)

    ix0 = bx0 + pad_left
    ix1 = bx1 - pad_right
    iy0 = by0 + pad_top
    iy1 = by1 - pad_bot
    if ix1 <= ix0 or iy1 <= iy0:
        return

    # Determine interior background color (most common index in interior) and darkest text color
    interior = [grid[y][x] for y in range(iy0, iy1 + 1) for x in range(ix0, ix1 + 1) if grid[y][x] != 0]
    bg_idx = Counter(interior).most_common(1)[0][0]
    base_pal = pal_num * 16 if bpp == 4 else 0
    used_indices = sorted(set(interior))
    def lum(idx):
        ci = base_pal + idx
        if ci < len(colors):
            r, g, b = colors[ci]
            return r + g + b
        return 999
    fg_idx = min(used_indices, key=lum)
    # If there is a mid-tone anti-alias color between fg and bg, use it for soft edges
    mid_cands = [i for i in used_indices if i != bg_idx and i != fg_idx and lum(fg_idx) < lum(i) < lum(bg_idx)]
    aa_idx = min(mid_cands, key=lambda i: abs(lum(i) - (lum(fg_idx) + lum(bg_idx)) / 2)) if mid_cands else fg_idx

    # Clear interior text area with bg_idx
    for y in range(iy0, iy1 + 1):
        for x in range(ix0, ix1 + 1):
            grid[y][x] = bg_idx

    # Fit English text inside [ix0..ix1, iy0..iy1]
    avail_w = ix1 - ix0 + 1
    avail_h = iy1 - iy0 + 1
    best = None
    for size in range(max_font, 7, -1):
        f = ImageFont.truetype(FONT, size)
        bb = f.getbbox(text)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        if tw <= avail_w - 2 and th <= avail_h:
            best = (f, bb, tw, th)
            break
    if best is None:
        f = ImageFont.truetype(FONT, 8)
        bb = f.getbbox(text)
        best = (f, bb, bb[2] - bb[0], bb[3] - bb[1])
    f, bb, tw, th = best

    mask = Image.new("L", (cw, ch), 0)
    tx = ix0 + (avail_w - tw) // 2 - bb[0]
    ty = iy0 + (avail_h - th) // 2 - bb[1]
    ImageDraw.Draw(mask).text((tx, ty), text, font=f, fill=255)

    for y in range(iy0, iy1 + 1):
        for x in range(ix0, ix1 + 1):
            v = mask.getpixel((x, y))
            if v >= 135:
                grid[y][x] = fg_idx
            elif v >= 75:
                grid[y][x] = aa_idx

    write_cell_indices(oams, pix_buf, bpp, mapping_mode, min_x, min_y, grid)


def compress_lz11_fast(data: bytes) -> bytes:
    """Fast hash-chain Nintendo LZ11 compressor (keeps FARC archives small enough for DS RAM)."""
    n = len(data)
    out = bytearray()
    if n < 0x1000000:
        out += bytes([0x11, n & 0xFF, (n >> 8) & 0xFF, (n >> 16) & 0xFF])
    else:
        out += bytes([0x11, 0, 0, 0]) + struct.pack("<I", n)

    head = {}
    prev = [-1] * n
    src = 0

    def insert(pos):
        if pos + 2 < n:
            key = (data[pos] << 16) | (data[pos + 1] << 8) | data[pos + 2]
            prev[pos] = head.get(key, -1)
            head[key] = pos

    while src < n:
        flag_pos = len(out)
        out.append(0)
        flag = 0
        for bit in range(7, -1, -1):
            if src >= n:
                break
            best_len = 0
            best_dist = 0
            if src + 2 < n:
                key = (data[src] << 16) | (data[src + 1] << 8) | data[src + 2]
                cand = head.get(key, -1)
                steps = 0
                min_pos = max(0, src - 4096)
                while cand >= min_pos and steps < 64:
                    dist = src - cand
                    # Quick check at best_len before full scan
                    if best_len == 0 or (src + best_len < n and data[cand + (best_len % dist)] == data[src + best_len]):
                        ml = 0
                        max_ml = min(n - src, 0x10110)
                        while ml < max_ml and data[cand + (ml % dist)] == data[src + ml]:
                            ml += 1
                        if ml > best_len and ml >= 3:
                            best_len = ml
                            best_dist = dist
                            if best_len >= 272:
                                break
                    cand = prev[cand]
                    steps += 1

            if best_len >= 3:
                flag |= (1 << bit)
                d1 = best_dist - 1
                if best_len <= 16:
                    out.append(((best_len - 1) << 4) | (d1 >> 8))
                    out.append(d1 & 0xFF)
                elif best_len <= 0x110:
                    lf = best_len - 0x11
                    out.append(lf >> 4)
                    out.append(((lf & 0xF) << 4) | (d1 >> 8))
                    out.append(d1 & 0xFF)
                else:
                    lf = best_len - 0x111
                    out.append(0x10 | (lf >> 12))
                    out.append((lf >> 4) & 0xFF)
                    out.append(((lf & 0xF) << 4) | (d1 >> 8))
                    out.append(d1 & 0xFF)
                for k in range(src, src + best_len):
                    insert(k)
                src += best_len
            else:
                insert(src)
                out.append(data[src])
                src += 1
        out[flag_pos] = flag
    return bytes(out)


def rebuild_farc(orig_raw: bytes, entry_replacements: dict[int, bytes]) -> bytes:
    """Rebuild FARC v2 archive replacing specific entries (same size) in the data blob."""
    ver, flags, count, dsz, eoff, doff, noff = struct.unpack_from("<IHHIIII", orig_raw, 4)
    if flags == 1:
        blob = bytearray(extract_scp.decompress_lz11(orig_raw[doff:]))
    else:
        blob = bytearray(orig_raw[doff:])
    for idx, new_data in entry_replacements.items():
        foff, fsz, _ = struct.unpack_from("<III", orig_raw, 0x1C + idx * 12)
        assert len(new_data) == fsz, f"Entry {idx} size changed: {len(new_data)} != {fsz}"
        blob[foff:foff + fsz] = new_data
    header = orig_raw[:doff]
    if flags == 1:
        body = compress_lz11_fast(bytes(blob))
        assert extract_scp.decompress_lz11(body) == bytes(blob), "LZ11 round-trip FAILED!"
    else:
        body = bytes(blob)
    return header + body


COMMON_MAP = {
    0: "Back",        1: "Back",
    2: "OK",          3: "OK",
    4: "X:Log",       5: "X:Log",
    6: "Give Up",     7: "Give Up",
    8: "Flow",        9: "Flow",
    10: "Yes",        11: "Yes",
    12: "No",         13: "No",
    14: "Next",       15: "Next",
    16: "Furigana",   17: "Furigana",
    18: "SEL:Keyword", 19: "SEL:Keyword",
}

TITLE_MENU_MAP = {
    0: ("Continue",       10, 10),
    1: ("Continue",       10, 10),
    2: ("Chapter Select", 10, 10),
    3: ("Chapter Select", 10, 10),
    4: ("Keyword File",   10, 10),
    5: ("Keyword File",   10, 10),
    6: ("Memories",       10, 10),
    7: ("Memories",       10, 10),
    8: ("Minigames",      26, 8),   # preserve soccer ball icon on left!
    9: ("Minigames",      26, 8),
    10: ("Puzzles",       26, 8),   # preserve puzzle piece icon on left!
    11: ("Puzzles",       26, 8),
    12: ("Conan Quiz",    10, 10),
    13: ("Conan Quiz",    10, 10),
}

TITLE_CHAPTER_MAP = {
    0:  ("Ch. 1 Tower of Vanity",       8, 64),
    1:  ("Ch. 1 Tower of Vanity",       8, 64),
    2:  ("Ch. 2 Suspected Detective",   8, 64),
    3:  ("Ch. 2 Suspected Detective",   8, 64),
    4:  ("Ch. 3 Vanishing Phantom",     8, 64),
    5:  ("Ch. 3 Vanishing Phantom",     8, 64),
    6:  ("Ch. 4 Witch & the Reaper",    8, 64),
    7:  ("Ch. 4 Witch & the Reaper",    8, 64),
    8:  ("Ch. 5 The White Tower",       8, 64),
    9:  ("Ch. 5 The White Tower",       8, 64),
    10: ("Final Prelude from the Past", 8, 64),
    11: ("Final Prelude from the Past", 8, 64),
}

TITLE_FURI_MAP = {
    0: "Furigana ON",
    1: "Furigana ON",
    2: "Furigana OFF",
    3: "Furigana OFF",
}


def blank_cells(ncgr_bytes: bytes, ncer_bytes: bytes, cell_indices: tuple[int, ...]) -> bytes:
    """Zero out all pixels of specific exclusive cells (e.g. remove Furigana button from TITLE.bin)."""
    mm, cells = parse_ncer(ncer_bytes)
    bpp, pix_off, pix_sz, orig_pix = parse_ncgr_raw(ncgr_bytes)
    pix_buf = bytearray(orig_pix)
    for ci in cell_indices:
        cw, ch, min_x, min_y, grid, _ = extract_cell_indices(cells[ci], pix_buf, bpp, mm)
        zero_grid = [[0] * cw for _ in range(ch)]
        write_cell_indices(cells[ci], pix_buf, bpp, mm, min_x, min_y, zero_grid)
    new_ncgr = bytearray(ncgr_bytes)
    new_ncgr[pix_off:pix_off + pix_sz] = pix_buf
    return bytes(new_ncgr)


def patch_ncgr_set(entries, ncer_i, ncgr_i, nclr_i, cell_spec, pad_top=5, pad_bot=5, max_font=13):
    mapping_mode, cells = parse_ncer(entries[ncer_i][1])
    bpp, pix_off, pix_sz, orig_pix = parse_ncgr_raw(entries[ncgr_i][1])
    colors = parse_nclr(entries[nclr_i][1])
    pix_buf = bytearray(orig_pix)
    for ci, spec in cell_spec.items():
        if isinstance(spec, tuple):
            text, pl, pr = spec
        else:
            text, pl, pr = spec, 6, 6
        patch_button_cell(cells[ci], pix_buf, bpp, colors, mapping_mode, text,
                          pad_left=pl, pad_right=pr, pad_top=pad_top, pad_bot=pad_bot, max_font=max_font)
    new_ncgr = bytearray(entries[ncgr_i][1])
    new_ncgr[pix_off:pix_off + pix_sz] = pix_buf
    return bytes(new_ncgr), mapping_mode, cells, bpp, colors, bytes(pix_buf)


def save_preview(cells, pix, bpp, colors, mapping_mode, out_name):
    rendered = []
    for ci, oams in enumerate(cells):
        im, _ = render_cell(oams, pix, bpp, colors, mapping_mode)
        if im:
            rendered.append((ci, im))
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
    sheet = Image.new("RGB", (W, y + row_h + 12), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    for ci, im, px_, py_ in placed:
        dr.text((px_, py_), f"#{ci}", fill=(255, 220, 100))
        sheet.paste(im.convert("RGB"), (px_, py_ + 14))
    sheet.save(PV_DIR / out_name)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PV_DIR.mkdir(parents=True, exist_ok=True)

    # 1. COMMON.bin
    raw_c = (DD / "COMMON.bin").read_bytes()
    _, ent_c, _ = parse_farc(raw_c)
    new_c6, mm, cells, bpp, colors, pix = patch_ncgr_set(ent_c, 5, 6, 7, COMMON_MAP, pad_top=5, pad_bot=5, max_font=12)
    new_c6 = blank_cells(new_c6, ent_c[5][1], (16, 17))  # Remove Furigana button everywhere
    save_preview(cells, pix, bpp, colors, mm, "en_COMMON_buttons.png")
    out_c = rebuild_farc(raw_c, {6: new_c6})
    (OUT_DIR / "COMMON.bin").write_bytes(out_c)
    print(f"COMMON.bin: {len(raw_c)} -> {len(out_c)} bytes")

    # 2. TITLE.bin (0,1 = English title logo BG0, 8 = common buttons, 16 = Press Start, 20 = main menu, 24 = furigana, 44 = Recap)
    raw_t = (DD / "TITLE.bin").read_bytes()
    _, ent_t, _ = parse_farc(raw_t)
    new_t0, new_t1 = patch_title_logo_bg(ent_t)
    new_t8, _, _, _, _, _ = patch_ncgr_set(ent_t, 7, 8, 9, COMMON_MAP, pad_top=5, pad_bot=5, max_font=12)
    new_t8 = blank_cells(new_t8, ent_t[7][1], (16, 17))  # Remove Furigana button from Main Menu
    new_t16 = patch_title_press_start(ent_t)
    new_t20, mm20, cells20, bpp20, col20, pix20 = patch_ncgr_set(ent_t, 19, 20, 21, TITLE_MENU_MAP, pad_top=4, pad_bot=4, max_font=13)
    save_preview(cells20, pix20, bpp20, col20, mm20, "en_TITLE_menu.png")
    new_t24, mm24, cells24, bpp24, col24, pix24 = patch_ncgr_set(ent_t, 23, 24, 25, TITLE_FURI_MAP, pad_top=6, pad_bot=6, max_font=13)
    save_preview(cells24, pix24, bpp24, col24, mm24, "en_TITLE_furigana.png")
    new_t32, mm32, cells32, bpp32, col32, pix32 = patch_ncgr_set(ent_t, 31, 32, 33, TITLE_CHAPTER_MAP, pad_top=4, pad_bot=4, max_font=11)
    save_preview(cells32, pix32, bpp32, col32, mm32, "en_TITLE_chapters.png")
    new_t44, _, _, _, _, _ = patch_ncgr_set(ent_t, 43, 44, 45, {0: "Recap", 1: "Recap"}, pad_top=5, pad_bot=5, max_font=12)
    out_t = rebuild_farc(raw_t, {0: new_t0, 1: new_t1, 8: new_t8, 16: new_t16, 20: new_t20, 24: new_t24, 32: new_t32, 44: new_t44})
    (OUT_DIR / "TITLE.bin").write_bytes(out_t)
    print(f"TITLE.bin: {len(raw_t)} -> {len(out_t)} bytes")

    # 3. LOGO.bin (entry 9 = boot anti-piracy warning screen with Conan on the left)
    patch_logo_notice()

    # 4. MN_KEYWORD.bin (Keyword Confrontation / Keyword File UI buttons)
    patch_mn_keyword()

    # 5. CUTIN_SP_TAO.bin & CUTIN_SP_TAO_HEIJI.bin ('真実は いつもひとつ' -> 'There is only ONE truth!')
    patch_cutin_tao("CUTIN_SP_TAO.bin")
    patch_cutin_tao("CUTIN_SP_TAO_HEIJI.bin")

    # 6. MN_FINISH.bin (All 7 Finishing Blow coin wheels + 'Erase' button)
    patch_mn_finish()

    # 7. RETRY.bin ('Load Last Save' / 'Quit to Title')
    patch_retry()

    # 8. MN_ICON.bin (14 Investigation & Gadget menu icons)
    patch_mn_icon()

    # 9. MN_PAUSE.bin (Pause / Save menu buttons)
    patch_mn_pause()


def patch_mn_icon():
    """
    Translate bottom label strip of all 14 icons in MN_ICON.bin while preserving
    100% of the icon artwork above the label strip!
    """
    raw_i = (DD / "MN_ICON.bin").read_bytes()
    _, ent_i, _ = parse_farc(raw_i)
    ICONS = {
        (1, 2, 3):    "Talk",
        (5, 6, 7):    "Move",
        (9, 10, 11):  "Check",
        (13, 14, 15): "Keywd",
        (17, 18, 19): "Other",
        (21, 22, 23): "Stun",
        (25, 26, 27): "Board",
        (29, 30, 31): "Belt",
        (33, 34, 35): "Glass",
        (37, 38, 39): "Voice",
        (41, 42, 43): "Badge",
        (45, 46, 47): "Phone",
        (49, 50, 51): "Solved!",
        (53, 54, 55): "Sure!",
    }
    updates = {}
    for (ncer_i, ncgr_i, nclr_i), label in ICONS.items():
        mm, cells = parse_ncer(ent_i[ncer_i][1])
        bpp, pix_off, pix_sz, orig_pix = parse_ncgr_raw(ent_i[ncgr_i][1])
        colors = parse_nclr(ent_i[nclr_i][1])
        pix_buf = bytearray(orig_pix)
        for ci, oams in enumerate(cells):
            if not oams:
                continue
            cw, ch, min_x, min_y, grid, pal_num = extract_cell_indices(oams, pix_buf, bpp, mm)
            # Find actual icon bounding box
            xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
            ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
            if not xs:
                continue
            bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
            # Label strip sits in bottom 18px inside the dark frame (by1-20 .. by1-3)
            # Covers 100% of original JP kana/kanji (y=25..40) while preserving outer frame.
            # "Solved!" (ncgr 50) has taller two-line JP kanji rising to by1-24.
            strip_h = 24 if ncgr_i == 50 else 20
            sy0, sy1 = max(by0 + 2, by1 - strip_h), max(by0 + 3, by1 - 3)
            sx0, sx1 = bx0 + 3, bx1 - 3
            pal_base = 0 if bpp == 8 else pal_num * 16
            pal_len = len(colors) if bpp == 8 else min(16, len(colors) - pal_base)
            # Pick darkest color in strip as bg and brightest as white text
            strip_idxs = [grid[y][x] for y in range(sy0, sy1 + 1) for x in range(sx0, sx1 + 1) if grid[y][x] != 0]
            if not strip_idxs:
                continue
            bg_i = min(set(strip_idxs), key=lambda i: sum(colors[pal_base + i]))
            fg_i = max(range(1, pal_len), key=lambda i: sum(colors[pal_base + i]))

            for y in range(sy0, sy1 + 1):
                for x in range(sx0, sx1 + 1):
                    if grid[y][x] != 0:
                        grid[y][x] = bg_i

            # Fit label cleanly inside strip width (sx1 - sx0)
            avail_w = sx1 - sx0 - 1
            for fsz in (11, 10, 9, 8):
                font = ImageFont.truetype(FONT, fsz)
                bb = font.getbbox(label)
                if (bb[2] - bb[0]) <= avail_w:
                    break
            tw_px, th_px = bb[2] - bb[0], bb[3] - bb[1]
            tx = sx0 + (sx1 - sx0 - tw_px) // 2 - bb[0]
            ty = sy0 + (sy1 - sy0 - th_px) // 2 - bb[1]
            mask = Image.new("L", (cw, ch), 0)
            ImageDraw.Draw(mask).text((tx, ty), label, font=font, fill=255)
            for y in range(sy0, sy1 + 1):
                for x in range(sx0, sx1 + 1):
                    if mask.getpixel((x, y)) > 110:
                        grid[y][x] = fg_i
            write_cell_indices(oams, pix_buf, bpp, mm, min_x, min_y, grid)
        new_ncgr = bytearray(ent_i[ncgr_i][1])
        new_ncgr[pix_off:pix_off + pix_sz] = pix_buf
        updates[ncgr_i] = bytes(new_ncgr)
    out_i = rebuild_farc(raw_i, updates)
    (OUT_DIR / "MN_ICON.bin").write_bytes(out_i)
    print(f"MN_ICON.bin: {len(raw_i)} -> {len(out_i)} bytes")


def patch_mn_pause():
    raw_p = (DD / "MN_PAUSE.bin").read_bytes()
    _, ent_p, _ = parse_farc(raw_p)
    # Cells 4/5 have a 64px-wide exclusive text OAM (x=-32..+32); side OAMs share tiles with cells 0..3.
    # "Title Screen" at max_font=11 fits strictly inside the 64px exclusive OAM with zero clipping.
    new_2, _, _, _, _, _ = patch_ncgr_set(
        ent_p, 1, 2, 3,
        {0: "Resume Game", 1: "Resume Game", 2: "Save Game", 3: "Save Game", 4: "Title Screen", 5: "Title Screen"},
        pad_top=5, pad_bot=5, max_font=11,
    )
    new_21, _, _, _, _, _ = patch_ncgr_set(
        ent_p, 20, 21, 22,
        {0: "Delete", 1: "Delete"},
        pad_top=4, pad_bot=4, max_font=12,
    )
    out_p = rebuild_farc(raw_p, {2: new_2, 21: new_21})
    (OUT_DIR / "MN_PAUSE.bin").write_bytes(out_p)
    print(f"MN_PAUSE.bin: {len(raw_p)} -> {len(out_p)} bytes")


def patch_mn_finish():
    """
    Translate MN_FINISH.bin:
      - (20,21,22): '消す' -> 'Erase'
      - 7 chapter coin wheels (28..54), each has 16 cells = 8 pairs (active gold, used gray).
        Each coin's black inner circle is cleared and redrawn with crisp English chunks so
        all 7 Finishing Blows are 100% playable in English with zero ARM9 changes!
    """
    raw_f = (DD / "MN_FINISH.bin").read_bytes()
    _, ent_f, _ = parse_farc(raw_f)
    updates = {}

    # Erase button (20,21,22)
    new_21, _, _, _, _, _ = patch_ncgr_set(ent_f, 20, 21, 22, {0: "Erase", 1: "Erase"}, pad_top=4, pad_bot=4, max_font=11)
    updates[21] = new_21

    # 8 coins per chapter wheel (answer coins are ALWAYS c0/c1, c2/c3, ... in order!)
    WHEELS = {
        (28, 29, 30): ["CH", "AIR", "TA", "BL", "CU", "KE", "DO", "OR"],        # Prologue: CHAIR (2)
        (32, 33, 34): ["GL", "O", "VE", "S", "RO", "PE", "KE", "YS"],           # Ch1: GLOVES (4)
        (36, 37, 38): ["S", "O", "CK", "S", "SH", "OE", "HA", "TS"],            # Ch2: SOCKS (4)
        (40, 41, 42): ["U", "V", "R", "A", "Y", "X", "L", "Z"],                 # Ch3: UVRAY (5)
        (44, 45, 46): ["MO", "DE", "L", "G", "UN", "KN", "IF", "TO"],           # Ch4: MODELGUN (5)
        (48, 49, 50): ["RA", "DI", "O", "PH", "ON", "TA", "PE", "TV"],          # Ch5: RADIO (3)
        (52, 53, 54): ["T", "A", "PE", "DI", "SC", "NO", "TE", "CD"],           # Ch6: TAPE (3)
    }

    for (ncer_i, ncgr_i, nclr_i), labels in WHEELS.items():
        mm, cells = parse_ncer(ent_f[ncer_i][1])
        bpp, pix_off, pix_sz, orig_pix = parse_ncgr_raw(ent_f[ncgr_i][1])
        colors = parse_nclr(ent_f[nclr_i][1])
        pix_buf = bytearray(orig_pix)
        for ci, oams in enumerate(cells):
            if not oams or (ci // 2) >= len(labels):
                continue
            label = labels[ci // 2]
            cw, ch, min_x, min_y, grid, pal_num = extract_cell_indices(oams, pix_buf, bpp, mm)
            # Find coin center and palette indices inside inner black circle (radius ~14px)
            cx, cy = cw // 2, ch // 2
            pal_base = pal_num * 16
            # Darkest non-zero color in this subpalette = black circle bg; brightest = white/gray letter fill
            sub = [(i, colors[pal_base + i]) for i in range(1, 16) if pal_base + i < len(colors)]
            bg_i = min(sub, key=lambda t: sum(t[1]))[0]
            fg_i = max(sub, key=lambda t: sum(t[1]))[0]

            # Clear inner circle (radius 13.5px) to bg_i (preserves outer gold/gray "conan" coin rim!)
            for y in range(ch):
                for x in range(cw):
                    if (x - cx) ** 2 + (y - cy) ** 2 <= 13.5 ** 2 and grid[y][x] != 0:
                        grid[y][x] = bg_i

            # Render label centered in the inner circle
            fsize = 18 if len(label) == 1 else (14 if len(label) == 2 else 11)
            font = ImageFont.truetype(FONT, fsize)
            bb = font.getbbox(label)
            tw_px, th_px = bb[2] - bb[0], bb[3] - bb[1]
            tx = cx - tw_px // 2 - bb[0]
            ty = cy - th_px // 2 - bb[1]
            mask = Image.new("L", (cw, ch), 0)
            ImageDraw.Draw(mask).text((tx, ty), label, font=font, fill=255)
            for y in range(max(0, cy - 13), min(ch, cy + 14)):
                for x in range(max(0, cx - 13), min(cw, cx + 14)):
                    if mask.getpixel((x, y)) > 110:
                        grid[y][x] = fg_i

            write_cell_indices(oams, pix_buf, bpp, mm, min_x, min_y, grid)
        if ncgr_i == 29:
            save_preview(cells[:8], bytes(pix_buf), bpp, colors, mm, "en_MN_FINISH_p0.png")
        new_ncgr = bytearray(ent_f[ncgr_i][1])
        new_ncgr[pix_off:pix_off + pix_sz] = pix_buf
        updates[ncgr_i] = bytes(new_ncgr)

    out_f = rebuild_farc(raw_f, updates)
    (OUT_DIR / "MN_FINISH.bin").write_bytes(out_f)
    print(f"MN_FINISH.bin: {len(raw_f)} -> {len(out_f)} bytes")


def patch_retry():
    raw_r = (DD / "RETRY.bin").read_bytes()
    _, ent_r, _ = parse_farc(raw_r)
    new_8, _, _, _, _, _ = patch_ncgr_set(
        ent_r, 7, 8, 9,
        {0: "Load Last Save", 1: "Load Last Save", 2: "Quit to Title", 3: "Quit to Title"},
        pad_top=5, pad_bot=5, max_font=13,
    )
    out_r = rebuild_farc(raw_r, {8: new_8})
    (OUT_DIR / "RETRY.bin").write_bytes(out_r)
    print(f"RETRY.bin: {len(raw_r)} -> {len(out_r)} bytes")


def patch_mn_keyword():
    raw_k = (DD / "MN_KEYWORD.bin").read_bytes()
    _, ent_k, _ = parse_farc(raw_k)
    new_13, _, _, _, _, _ = patch_ncgr_set(ent_k, 12, 13, 14, {0: "Back", 1: "Back", 2: "OK", 3: "OK"}, pad_top=4, pad_bot=4, max_font=12)
    # (16,17,18): bright mint-green text (idx 1) on dark green bg (idx 14)
    mm16, cells16 = parse_ncer(ent_k[16][1])
    bpp16, poff16, psz16, opix16 = parse_ncgr_raw(ent_k[17][1])
    pix16 = bytearray(opix16)
    for ci, label in ((0, "People"), (1, "Quotes"), (2, "Proof")):
        oams = cells16[ci]
        cw, ch, min_x, min_y, grid, _ = extract_cell_indices(oams, pix16, bpp16, mm16)
        xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
        for y in range(by0, by1 + 1):
            for x in range(bx0, bx1 + 1):
                if grid[y][x] != 0:
                    grid[y][x] = 14
        for fsz in (11, 10, 9):
            font = ImageFont.truetype(FONT, fsz)
            bb = font.getbbox(label)
            if (bb[2] - bb[0]) <= (bx1 - bx0):
                break
        tx = bx0 + ((bx1 - bx0) - (bb[2] - bb[0])) // 2 - bb[0]
        ty = by0 + ((by1 - by0) - (bb[3] - bb[1])) // 2 - bb[1]
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).text((tx, ty), label, font=font, fill=255)
        for y in range(by0, by1 + 1):
            for x in range(bx0, bx1 + 1):
                if mask.getpixel((x, y)) > 110:
                    grid[y][x] = 1
        write_cell_indices(oams, pix16, bpp16, mm16, min_x, min_y, grid)
    new_17 = bytearray(ent_k[17][1])
    new_17[poff16:poff16 + psz16] = pix16
    new_29, _, _, _, _, _ = patch_ncgr_set(ent_k, 28, 29, 30, {0: "X:Log"}, pad_top=3, pad_bot=3, max_font=11)

    # Also translate the disabled '戻る' (Back) and '決定' (OK) buttons baked into BG (0,1,2)
    bpp0, poff0, psz0, opix0 = parse_ncgr_raw(ent_k[0][1])
    cols0 = parse_nclr(ent_k[1][1])
    scr0 = ent_k[2][1]
    sw, sh = struct.unpack_from("<HH", scr0, 0x18)
    ty_n = sh // 8
    pix0 = bytearray(opix0)
    # Render right screen (x=256..511) bottom buttons: Back at x=256..303, y=172..189; OK at x=464..511, y=172..189
    def patch_bg_btn(bx0, bx1, by0, by1, text):
        # Collect unique tiles inside button text area and fill gray bg + white text
        t_coords = {}
        for ty in range(by0 // 8, (by1 + 7) // 8):
            for tx in range(bx0 // 8, (bx1 + 7) // 8):
                sb = (tx // 32) * (32 * ty_n) + ty * 32 + (tx % 32)
                ent_w = struct.unpack_from("<H", scr0, 0x24 + sb * 2)[0]
                t_coords[(tx, ty)] = (ent_w & 0x3FF, (ent_w >> 10) & 1, (ent_w >> 11) & 1)
        # Find gray button fill color (median luminance around 110..150) & bright white & dark outline
        bg_i = min(range(1, len(cols0)), key=lambda i: (cols0[i][0]-128)**2+(cols0[i][1]-128)**2+(cols0[i][2]-128)**2)
        fg_i = max(range(1, len(cols0)), key=lambda i: sum(cols0[i]))
        out_i = min(range(1, len(cols0)), key=lambda i: sum(cols0[i]))
        font = ImageFont.truetype(FONT, 12)
        bb = font.getbbox(text)
        tw_p, th_p = bb[2] - bb[0], bb[3] - bb[1]
        tx_p = bx0 + ((bx1 - bx0) - tw_p) // 2 - bb[0]
        ty_p = by0 + ((by1 - by0) - th_p) // 2 - bb[1]
        fm = Image.new("L", (sw, sh), 0)
        om = Image.new("L", (sw, sh), 0)
        ImageDraw.Draw(om).text((tx_p, ty_p), text, font=font, fill=255, stroke_width=1, stroke_fill=255)
        ImageDraw.Draw(fm).text((tx_p, ty_p), text, font=font, fill=255)
        for y in range(by0, by1):
            for x in range(bx0, bx1):
                tid, hf, vf = t_coords[(x // 8, y // 8)]
                lx = 7 - (x % 8) if hf else (x % 8)
                ly = 7 - (y % 8) if vf else (y % 8)
                off = tid * 64 + ly * 8 + lx
                if fm.getpixel((x, y)) > 110:
                    pix0[off] = fg_i
                elif om.getpixel((x, y)) > 110:
                    pix0[off] = out_i
                else:
                    pix0[off] = bg_i

    patch_bg_btn(260, 296, 174, 189, "Back")
    patch_bg_btn(472, 508, 174, 189, "OK")
    new_0 = bytearray(ent_k[0][1])
    new_0[poff0:poff0 + psz0] = pix0

    out_k = rebuild_farc(raw_k, {0: bytes(new_0), 13: new_13, 17: bytes(new_17), 29: new_29})
    (OUT_DIR / "MN_KEYWORD.bin").write_bytes(out_k)
    print(f"MN_KEYWORD.bin: {len(raw_k)} -> {len(out_k)} bytes")


def patch_cutin_tao(fname: str):
    """Translate 256x64 4bpp linear STEX ('真実は いつもひとつ') to 'There is only / ONE truth!'."""
    raw = (DD / fname).read_bytes()
    _, ent, _ = parse_farc(raw)
    stex = bytearray(ent[0][1])
    w, h = struct.unpack_from("<HH", stex, 0x0C)
    pix_off, pix_sz, pal_off = struct.unpack_from("<III", stex, 0x10)
    assert w == 256 and h == 64 and pix_sz == 8192

    # Render two bold lines with fiery red->gold gradient (6,8,10,12,14), maroon border (2), yellow outer glow (1)
    f1 = ImageFont.truetype(FONT, 22)
    f2 = ImageFont.truetype(FONT, 26)
    glow = Image.new("L", (w, h), 0)
    bord = Image.new("L", (w, h), 0)
    fill = Image.new("L", (w, h), 0)
    line_y = []
    for text, font, y in (("THERE IS ONLY", f1, 4), ("ONE TRUTH!", f2, 31)):
        bb = font.getbbox(text)
        tw_px, th_px = bb[2] - bb[0], bb[3] - bb[1]
        x = (w - tw_px) // 2 - bb[0]
        ImageDraw.Draw(glow).text((x, y), text, font=font, fill=255, stroke_width=4, stroke_fill=255)
        ImageDraw.Draw(bord).text((x, y), text, font=font, fill=255, stroke_width=2, stroke_fill=255)
        ImageDraw.Draw(fill).text((x, y), text, font=font, fill=255)
        line_y.append((y + bb[1], y + bb[3]))

    grad = [6, 8, 10, 12, 14]
    new_pix = bytearray(pix_sz)
    for y in range(h):
        # Compute vertical gradient within whichever line y belongs to
        y0, y1 = line_y[0] if y < 30 else line_y[1]
        frac = max(0.0, min(0.999, (y - y0) / max(1, y1 - y0)))
        gi = grad[int(frac * len(grad))]
        row_off = y * (w // 2)
        for x in range(0, w, 2):
            vals = []
            for xx in (x, x + 1):
                if fill.getpixel((xx, y)) > 120:
                    vals.append(gi)
                elif bord.getpixel((xx, y)) > 120:
                    vals.append(2)
                elif glow.getpixel((xx, y)) > 120:
                    vals.append(1)
                else:
                    vals.append(0)
            new_pix[row_off + (x // 2)] = (vals[0] & 0xF) | ((vals[1] & 0xF) << 4)

    stex[pix_off:pix_off + pix_sz] = new_pix
    out = rebuild_farc(raw, {0: bytes(stex)})
    (OUT_DIR / fname).write_bytes(out)
    print(f"{fname}: {len(raw)} -> {len(out)} bytes")


def patch_title_press_start(ent_t):
    """Replace TITLE.bin[16] ('ゲームをスタートしてください。') with 'Press Start to Play'."""
    mm, cells = parse_ncer(ent_t[15][1])
    bpp, pix_off, pix_sz, orig_pix = parse_ncgr_raw(ent_t[16][1])
    colors = parse_nclr(ent_t[17][1])
    oams = cells[0]
    cw, ch, min_x, min_y, _, _ = extract_cell_indices(oams, orig_pix, bpp, mm)
    grid = [[0] * cw for _ in range(ch)]

    font = ImageFont.truetype(FONT, 17)
    text = "Press Start to Play"
    bb = font.getbbox(text)
    tw_px, th_px = bb[2] - bb[0], bb[3] - bb[1]
    tx = (cw - tw_px) // 2 - bb[0]
    ty = (ch - th_px) // 2 - bb[1]

    glow = Image.new("L", (cw, ch), 0)
    edge = Image.new("L", (cw, ch), 0)
    fill = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(glow).text((tx, ty), text, font=font, fill=255, stroke_width=2, stroke_fill=255)
    ImageDraw.Draw(edge).text((tx, ty), text, font=font, fill=255, stroke_width=1, stroke_fill=255)
    ImageDraw.Draw(fill).text((tx, ty), text, font=font, fill=255)

    # Vertical gold->orange gradient (indices 15, 14, 13, 12) + maroon inner edge (6) + teal outer glow (10)
    y0 = ty + bb[1]
    for y in range(ch):
        frac = max(0.0, min(1.0, (y - y0) / max(1, th_px)))
        grad_idx = 15 if frac < 0.25 else (14 if frac < 0.55 else (13 if frac < 0.80 else 12))
        for x in range(cw):
            if fill.getpixel((x, y)) > 120:
                grid[y][x] = grad_idx
            elif edge.getpixel((x, y)) > 120:
                grid[y][x] = 6
            elif glow.getpixel((x, y)) > 120:
                grid[y][x] = 10

    pix_buf = bytearray(orig_pix)
    write_cell_indices(oams, pix_buf, bpp, mm, min_x, min_y, grid)
    save_preview(cells, bytes(pix_buf), bpp, colors, mm, "en_TITLE_press_start.png")
    new_ncgr = bytearray(ent_t[16][1])
    new_ncgr[pix_off:pix_off + pix_sz] = pix_buf
    return bytes(new_ncgr)


def patch_title_logo_bg(ent_t):
    """
    Replace TITLE.bin BG 0 (ent[0] RGCN 256x192 8bpp linear 768 tiles + ent[1] RLCN 256-color RGB555)
    with the localized 'Detective Conan: Prelude from the Past' title screen artwork.
    """
    art_path = BASE / "translation" / "assets" / "title_en_top.png"
    im = Image.open(art_path).convert("RGB").resize((256, 192), Image.Resampling.LANCZOS)
    # Quantize to 180 colors without dithering (crisper on DS + keeps TITLE.bin <= 95,012B in-place!)
    q = im.quantize(colors=180, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    qpal = q.getpalette()[:180 * 3]
    qpx = q.tobytes()

    # Build 256-color RGB555 palette (index 0 = black, indices 1..180 = quantized colors)
    new_nclr = bytearray(ent_t[1][1])
    pal_off = 0x28  # RLCN TTLP color data starts at 0x28 (512 bytes)
    struct.pack_into("<H", new_nclr, pal_off, 0)
    rgb_preview_pal = [(0, 0, 0)]
    for i in range(180):
        r, g, b = qpal[i * 3], qpal[i * 3 + 1], qpal[i * 3 + 2]
        c555 = ((r >> 3) & 31) | (((g >> 3) & 31) << 5) | (((b >> 3) & 31) << 10)
        struct.pack_into("<H", new_nclr, pal_off + (i + 1) * 2, c555)
        rgb_preview_pal.append(((r >> 3) << 3, (g >> 3) << 3, (b >> 3) << 3))

    # Encode 256x192 into 8x8 tiled 8bpp (768 tiles = 49,152 bytes; RCSN[2] is 100% linear 0..767)
    bpp, pix_off, pix_sz, _ = parse_ncgr_raw(ent_t[0][1])
    assert bpp == 8 and pix_sz == 49152
    new_pix = bytearray(pix_sz)
    tw, th = 32, 24
    for t in range(tw * th):
        tx, ty = (t % tw) * 8, (t // tw) * 8
        base = t * 64
        for ly in range(8):
            row = (ty + ly) * 256 + tx
            for lx in range(8):
                new_pix[base + ly * 8 + lx] = qpx[row + lx] + 1

    new_ncgr = bytearray(ent_t[0][1])
    new_ncgr[pix_off:pix_off + pix_sz] = new_pix

    # Save 1:1 DS-palette RGB555 preview
    prev = Image.new("RGB", (256, 192))
    ppx = prev.load()
    for y in range(192):
        for x in range(256):
            ppx[x, y] = rgb_preview_pal[qpx[y * 256 + x] + 1]
    prev.save(PV_DIR / "en_TITLE_logo_bg.png")
    return bytes(new_ncgr), bytes(new_nclr)


def patch_logo_notice():
    """
    Replace LOGO.bin[9] (RGCN 256x192 8bpp tiled) and LOGO.bin[10] (RLCN 256-color RGB555)
    with the cleanly restored Conan artwork + crisp pixel-sharp English NOTICE text.
    """
    raw_l = (DD / "LOGO.bin").read_bytes()
    _, ent_l, _ = parse_farc(raw_l)
    bpp, pix_off, pix_sz, _ = parse_ncgr_raw(ent_l[9][1])
    assert bpp == 8 and pix_sz == 49152
    w, h = 256, 192

    art_path = BASE / "translation" / "assets" / "logo_notice_bg.png"
    img = Image.open(art_path).convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    px = img.load()

    # Render crisp English NOTICE text on the right side (x=74..248)
    f_hdr = ImageFont.truetype(FONT, 15)
    f_body = ImageFont.truetype(FONT, 11)
    lines = [
        ("NOTICE", f_hdr, (224, 24, 24), 46),
        ("Unauthorized distribution or", f_body, (248, 248, 248), 70),
        ("sharing of game software over", f_body, (248, 248, 248), 85),
        ("the internet, or knowingly", f_body, (248, 248, 248), 100),
        ("downloading illegal copies,", f_body, (248, 248, 248), 115),
        ("is strictly prohibited by law.", f_body, (248, 248, 248), 130),
        ("Thank you for your cooperation.", f_body, (248, 248, 248), 150),
    ]
    cx = (74 + 248) // 2
    out_col = (24, 24, 80)
    for text, font, fill_rgb, y in lines:
        bb = font.getbbox(text)
        tw_px = bb[2] - bb[0]
        x = cx - tw_px // 2 - bb[0]
        om = Image.new("L", (w, h), 0)
        fm = Image.new("L", (w, h), 0)
        ImageDraw.Draw(om).text((x, y), text, font=font, fill=255, stroke_width=1, stroke_fill=255)
        ImageDraw.Draw(fm).text((x, y), text, font=font, fill=255)
        for yy in range(max(0, y - 2), min(h, y + 20)):
            for xx in range(70, 254):
                if fm.getpixel((xx, yy)) > 120:
                    px[xx, yy] = fill_rgb
                elif om.getpixel((xx, yy)) > 120:
                    px[xx, yy] = out_col

    # Quantize to 180 colors (index 0 = black, indices 1..180 = quantized RGB555)
    q = img.quantize(colors=180, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    qpal = q.getpalette()[:180 * 3]
    qpx = q.tobytes()

    new_nclr = bytearray(ent_l[10][1])
    pal_off = 0x28
    struct.pack_into("<H", new_nclr, pal_off, 0)
    rgb_preview_pal = [(0, 0, 0)]
    for i in range(180):
        r, g, b = qpal[i * 3], qpal[i * 3 + 1], qpal[i * 3 + 2]
        c555 = ((r >> 3) & 31) | (((g >> 3) & 31) << 5) | (((b >> 3) & 31) << 10)
        struct.pack_into("<H", new_nclr, pal_off + (i + 1) * 2, c555)
        rgb_preview_pal.append(((r >> 3) << 3, (g >> 3) << 3, (b >> 3) << 3))

    # Encode 256x192 into 8x8 tiled 8bpp
    tw, th = w // 8, h // 8
    new_pix = bytearray(pix_sz)
    for t in range(tw * th):
        tx, ty = (t % tw) * 8, (t // tw) * 8
        base = t * 64
        for ly in range(8):
            row = (ty + ly) * w + tx
            for lx in range(8):
                new_pix[base + ly * 8 + lx] = qpx[row + lx] + 1

    new_ncgr = bytearray(ent_l[9][1])
    new_ncgr[pix_off:pix_off + pix_sz] = new_pix
    out_l = rebuild_farc(raw_l, {9: bytes(new_ncgr), 10: bytes(new_nclr)})
    (OUT_DIR / "LOGO.bin").write_bytes(out_l)
    print(f"LOGO.bin: {len(raw_l)} -> {len(out_l)} bytes")

    prev = Image.new("RGB", (w, h))
    ppx = prev.load()
    for yy in range(h):
        for xx in range(w):
            ppx[xx, yy] = rgb_preview_pal[qpx[yy * w + xx] + 1]
    prev.save(PV_DIR / "en_LOGO_notice.png")


if __name__ == "__main__":
    main()
