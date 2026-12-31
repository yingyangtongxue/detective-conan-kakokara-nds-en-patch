"""
Translate the entire Memories / Character Select UI (14 FARC v2 archives, all IN-PLACE):
  - MEMORY.bin: 'Memories' header, Ch. 1..5 / Final bars, Keywords / Event CG / Cut-ins tabs,
                'Not yet unlocked' Kaitou Kid placeholder.
  - SEL_CHAR_COMMON.bin: 20 common buttons (Back, OK, X:Log, etc.).
  - 12 x SEL_CHAR_*.bin: Character ribbon nameplate (STEX[4]) + character list banner (G7#0, #1)
                         with English name, bio, and 'Bond' label.
"""
import pathlib, struct, sys
from collections import Counter
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import patch_farc_ui as pf
from farc_inspect import parse_farc, parse_nclr
from ncer_dump import parse_ncer, parse_ncgr_raw

BASE    = pathlib.Path(__file__).resolve().parent.parent
DD      = BASE / "original" / "data" / "data"
OUT_DIR = BASE / "output" / "data"
PV_DIR  = BASE / "output" / "farc_preview"

FONT_BOLD   = r"C:\Windows\Fonts\arialnb.ttf"
FONT_SERIF  = r"C:\Windows\Fonts\georgiab.ttf"

SEL_CHARS = {
    "SEL_CHAR_A_GOTO.bin":    ("Akie Goto",      "Aspiring detective & student"),
    "SEL_CHAR_AI.bin":        ("Ai Haibara",     "Cool, brilliant ex-scientist"),
    "SEL_CHAR_ERI.bin":       ("Eri Kisaki",     "Top lawyer & Ran's mother"),
    "SEL_CHAR_HEIJI.bin":     ("Heiji Hattori",  "High school detective (West)"),
    "SEL_CHAR_KAZUHA.bin":    ("Kazuha Toyama",  "Heiji's spirited childhood pal"),
    "SEL_CHAR_KID.bin":       ("Kaitou Kid",     "Master thief under moonlight"),
    "SEL_CHAR_RAN.bin":       ("Ran Mouri",      "Shinichi's pal & karate ace"),
    "SEL_CHAR_SATO.bin":      ("Det. Sato",      "Sharp, talented detective"),
    "SEL_CHAR_SONOKO.bin":    ("Sonoko Suzuki",  "Wealthy heiress & Ran's BFF"),
    "SEL_CHAR_TAKAGI.bin":    ("Det. Takagi",    "Kind-hearted junior detective"),
    "SEL_CHAR_TANTEIDAN.bin": ("Detective Boys", "Lively first-grade trio"),
    "SEL_CHAR_Y_AKAMINE.bin": ("Det. Akamine",   "Tokusatsu-loving detective"),
}


def decode_stex4(d: bytes):
    w, h = struct.unpack_from("<HH", d, 12)
    po = struct.unpack_from("<I", d, 16)[0]
    ps = struct.unpack_from("<I", d, 20)[0]
    palo = struct.unpack_from("<I", d, 24)[0]
    pals = struct.unpack_from("<I", d, 28)[0]
    pal = [((struct.unpack_from("<H", d, palo + j * 2)[0] & 31) << 3,
            ((struct.unpack_from("<H", d, palo + j * 2)[0] >> 5) & 31) << 3,
            ((struct.unpack_from("<H", d, palo + j * 2)[0] >> 10) & 31) << 3)
           for j in range(pals // 2)]
    grid = [[0] * w for _ in range(h)]
    pix = d[po:po + ps]
    for y in range(h):
        row = y * (w // 2)
        for x in range(w):
            b = pix[row + (x // 2)]
            grid[y][x] = (b & 0xF) if (x % 2 == 0) else (b >> 4)
    return w, h, po, ps, pal, grid


def encode_stex4(orig: bytes, po: int, ps: int, grid: list) -> bytes:
    h, w = len(grid), len(grid[0])
    new_pix = bytearray(ps)
    for y in range(h):
        row = y * (w // 2)
        for x in range(w):
            v = grid[y][x] & 0xF
            pos = row + (x // 2)
            if x % 2 == 0:
                new_pix[pos] = (new_pix[pos] & 0xF0) | v
            else:
                new_pix[pos] = (new_pix[pos] & 0x0F) | (v << 4)
    out = bytearray(orig)
    out[po:po + ps] = new_pix
    return bytes(out)


def dist2(c1, c2):
    return (c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2 + (c1[2] - c2[2]) ** 2


def fit_font(path, text, max_w, max_sz, min_sz=8):
    for sz in range(max_sz, min_sz - 1, -1):
        f = ImageFont.truetype(path, sz)
        bb = f.getbbox(text)
        if (bb[2] - bb[0]) <= max_w:
            return f, bb
    f = ImageFont.truetype(path, min_sz)
    return f, f.getbbox(text)


def patch_memory_bin():
    raw = (DD / "MEMORY.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {}

    # 1. STEX[1] (128x32 4bpp): '思い出' -> 'Memories'
    w, h, po, ps, pal, grid = decode_stex4(ents[1][1])
    # Interior cream box is x=14..108, y=7..31
    bg_i = Counter(grid[y][x] for y in range(8, 30) for x in range(16, 106)).most_common(1)[0][0]
    # Pink text color: highest red-green diff among interior used colors
    used = set(grid[y][x] for y in range(8, 30) for x in range(16, 106)) - {bg_i}
    pink_i = max(used, key=lambda i: pal[i][0] - pal[i][1]) if used else 1
    for y in range(8, 30):
        for x in range(16, 106):
            grid[y][x] = bg_i
    f, bb = fit_font(FONT_SERIF, "Memories", max_w=82, max_sz=15, min_sz=11)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = 18 + (90 - tw) // 2 - bb[0]
    ty = 8 + (22 - th) // 2 - bb[1]
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((tx, ty), "Memories", font=f, fill=255)
    for y in range(8, 30):
        for x in range(16, 106):
            if mask.getpixel((x, y)) > 110:
                grid[y][x] = pink_i
    repl[1] = encode_stex4(ents[1][1], po, ps, grid)

    # 2. STEX[4..9] (128x16 4bpp): '第1章..最終章' -> 'Ch. 1'..'Ch. 5', 'Final'
    ch_labels = {4: "Ch. 1", 5: "Ch. 2", 6: "Ch. 3", 7: "Ch. 4", 8: "Ch. 5", 9: "Final"}
    for idx, lbl in ch_labels.items():
        w, h, po, ps, pal, grid = decode_stex4(ents[idx][1])
        # Find where the purple bar starts (first x with dark purple/magenta pixel in y=5..10)
        bg_i = grid[2][6]
        bar_x = 40
        for x in range(20, 65):
            # Purple bar has dark border or purple fill across y=4..11
            if sum(1 for y in range(4, 12) if pal[grid[y][x]][0] > 90 and pal[grid[y][x]][1] < 80) >= 5:
                bar_x = x - 1
                break
        # Pink/purple text color in x=4..bar_x-1
        text_area = [grid[y][x] for y in range(2, 14) for x in range(4, bar_x)]
        fg_i = max(set(text_area) - {bg_i}, key=lambda i: pal[i][0] - pal[i][1]) if len(set(text_area)) > 1 else 1
        for y in range(2, 14):
            for x in range(4, bar_x):
                grid[y][x] = bg_i
        f, bb = fit_font(FONT_BOLD, lbl, max_w=bar_x - 6, max_sz=11, min_sz=8)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = 4 + (bar_x - 4 - tw) // 2 - bb[0]
        ty = 2 + (12 - th) // 2 - bb[1]
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).text((tx, ty), lbl, font=f, fill=255)
        for y in range(2, 14):
            for x in range(4, bar_x):
                if mask.getpixel((x, y)) > 110:
                    grid[y][x] = fg_i
        repl[idx] = encode_stex4(ents[idx][1], po, ps, grid)

    # 3. G24 (ents[23,24,25], 9 cells 88x48 4bpp): Keywords / Event CG / Cut-ins
    tab_map = {
        0: "Keywords", 1: "Event CG", 2: "Cut-ins",
        3: "Keywords", 4: "Event CG", 5: "Cut-ins",
        6: "Keywords", 7: "Event CG", 8: "Cut-ins",
    }
    new_24, mm24, cells24, bpp24, col24, pix24 = pf.patch_ncgr_set(
        ents, 23, 24, 25, tab_map, pad_top=8, pad_bot=8, max_font=14
    )
    pf.save_preview(cells24, pix24, bpp24, col24, mm24, "en_MEMORY_tabs.png")
    repl[24] = new_24

    # 4. G32#0 (ents[31,32,33], 1 cell 96x72 8bpp): 'まだ見ていない / イベントです' -> 'Not yet / unlocked'
    mm32, cells32 = parse_ncer(ents[31][1])
    bpp32, po32, ps32, orig_pix32 = parse_ncgr_raw(ents[32][1])
    cols32 = parse_nclr(ents[33][1])
    pix_buf32 = bytearray(orig_pix32)
    cw, ch, min_x, min_y, grid32, _ = pf.extract_cell_indices(cells32[0], pix_buf32, bpp32, mm32)
    # Identify dark gray bg index (Kid silhouette is pure black, bg is mid-gray ~(96,96,96))
    # Remove bright white/light-gray text pixels (lum > 340) by replacing with nearest dark neighbor (bg or black)
    bg_gray = Counter(grid32[y][x] for y in range(2, 12) for x in range(2, 16) if grid32[y][x] != 0).most_common(1)[0][0]
    bg_lum = sum(cols32[bg_gray])
    black_i = min(range(1, len(cols32)), key=lambda i: sum(cols32[i]))
    white_i = max(range(1, len(cols32)), key=lambda i: sum(cols32[i]))
    for y in range(14, 62):
        for x in range(4, cw - 4):
            idx = grid32[y][x]
            if idx != 0 and sum(cols32[idx]) > bg_lum + 20:
                blk_n = 0
                gry_n = 0
                for dy in (-4, -3, 3, 4):
                    for dx in (-4, 0, 4):
                        yy, xx = y + dy, x + dx
                        if 0 <= yy < ch and 0 <= xx < cw:
                            c = grid32[yy][xx]
                            if sum(cols32[c]) < 120:
                                blk_n += 1
                            elif sum(cols32[c]) <= bg_lum + 20:
                                gry_n += 1
                grid32[y][x] = black_i if blk_n >= gry_n else bg_gray
    # Render crisp centered 2-line white text 'Not yet' / 'unlocked'
    f = ImageFont.truetype(FONT_BOLD, 12)
    lines = ["Not yet", "unlocked"]
    mask = Image.new("L", (cw, ch), 0)
    dr = ImageDraw.Draw(mask)
    for li, ln in enumerate(lines):
        bb = f.getbbox(ln)
        tw = bb[2] - bb[0]
        tx = (cw - tw) // 2 - bb[0]
        ty = 20 + li * 17 - bb[1]
        dr.text((tx, ty), ln, font=f, fill=255)
    for y in range(ch):
        for x in range(cw):
            if mask.getpixel((x, y)) > 115:
                grid32[y][x] = white_i
    pf.write_cell_indices(cells32[0], pix_buf32, bpp32, mm32, min_x, min_y, grid32)
    pf.save_preview(cells32, bytes(pix_buf32), bpp32, cols32, mm32, "en_MEMORY_locked.png")
    new_32 = bytearray(ents[32][1])
    new_32[po32:po32 + ps32] = pix_buf32
    repl[32] = bytes(new_32)

    out = pf.rebuild_farc(raw, repl)
    (OUT_DIR / "MEMORY.bin").write_bytes(out)
    print(f"MEMORY.bin: {len(raw)} -> {len(out)} bytes ({'IN-PLACE' if len(out) <= len(raw) else 'APPEND'})")


def patch_sel_char_common():
    raw = (DD / "SEL_CHAR_COMMON.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    new_6, _, _, _, _, _ = pf.patch_ncgr_set(ents, 5, 6, 7, pf.COMMON_MAP, pad_top=5, pad_bot=5, max_font=12)
    out = pf.rebuild_farc(raw, {6: new_6})
    (OUT_DIR / "SEL_CHAR_COMMON.bin").write_bytes(out)
    print(f"SEL_CHAR_COMMON.bin: {len(raw)} -> {len(out)} bytes ({'IN-PLACE' if len(out) <= len(raw) else 'APPEND'})")


def patch_sel_char_one(fn: str, name: str, bio: str):
    raw = (DD / fn).read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {}

    # 1. STEX[4] (128x32 4bpp): character name centered inside the slanted pink ribbon (x=24..122, y=10..30)
    w, h, po, ps, pal, grid = decode_stex4(ents[4][1])
    black_i = min(range(1, len(pal)), key=lambda i: dist2(pal[i], (0, 0, 0)))
    white_i = min(range(1, len(pal)), key=lambda i: dist2(pal[i], (248, 248, 248)))
    for y in range(h):
        for x in range(w):
            grid[y][x] = 0
    f, bb = fit_font(FONT_BOLD, name, max_w=92, max_sz=14, min_sz=9)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = 24 + (98 - tw) // 2 - bb[0]
    ty = 11 + (18 - th) // 2 - bb[1]
    om = Image.new("L", (w, h), 0)
    fm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(om).text((tx, ty), name, font=f, fill=255, stroke_width=1, stroke_fill=255)
    ImageDraw.Draw(fm).text((tx, ty), name, font=f, fill=255)
    for y in range(h):
        for x in range(w):
            if fm.getpixel((x, y)) > 115:
                grid[y][x] = white_i
            elif om.getpixel((x, y)) > 90:
                grid[y][x] = black_i
    repl[4] = encode_stex4(ents[4][1], po, ps, grid)

    # 2. G7#0 (unselected) & G7#1 (selected), 4bpp: Name + Bio on row 1, 'Bond' on row 2
    mm, cells = parse_ncer(ents[6][1])
    bpp, po7, ps7, orig_pix7 = parse_ncgr_raw(ents[7][1])
    cols = parse_nclr(ents[8][1])
    pix_buf = bytearray(orig_pix7)

    for ci in (0, 1):
        cw, ch, min_x, min_y, grid7, pal_num = pf.extract_cell_indices(cells[ci], pix_buf, bpp, mm)
        base_pal = pal_num * 16
        xs = [x for y in range(ch) for x in range(cw) if grid7[y][x] != 0]
        ys = [y for y in range(ch) for x in range(cw) if grid7[y][x] != 0]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)

        # Text box starts right after the portrait frame (~bx0+60) and ends before right border (~bx1-6)
        tx0, tx1 = bx0 + 60, bx1 - 6
        # Row 1: by0+6 .. by0+19; Horizontal divider at by0+20..21; Row 2: by0+22 .. by1-6
        r1y0, r1y1 = by0 + 6, by0 + 19
        r2y0, r2y1 = by0 + 22, by1 - 6

        r1_bg = Counter(grid7[y][x] for y in range(r1y0, r1y1 + 1) for x in range(tx0, tx1 + 1)).most_common(1)[0][0]
        r2_bg = Counter(grid7[y][x] for y in range(r2y0, r2y1 + 1) for x in range(tx0, tx0 + 48)).most_common(1)[0][0]
        used1 = set(grid7[y][x] for y in range(r1y0, r1y1 + 1) for x in range(tx0, tx1 + 1))
        fg_i = min(used1, key=lambda i: sum(cols[base_pal + i]) if base_pal + i < len(cols) else 999)

        # Clear Row 1 text area & Row 2 '好感度' area
        for y in range(r1y0, r1y1 + 1):
            for x in range(tx0, tx1 + 1):
                grid7[y][x] = r1_bg
        for y in range(r2y0, r2y1 + 1):
            for x in range(tx0, tx0 + 44):
                grid7[y][x] = r2_bg

        mask = Image.new("L", (cw, ch), 0)
        dr = ImageDraw.Draw(mask)
        # Name on Row 1 left
        fn_f, fn_bb = fit_font(FONT_BOLD, name, max_w=64, max_sz=11, min_sz=8)
        ty1 = r1y0 + (r1y1 - r1y0 + 1 - (fn_bb[3] - fn_bb[1])) // 2 - fn_bb[1]
        dr.text((tx0 + 2 - fn_bb[0], ty1), name, font=fn_f, fill=255)
        # Bio on Row 1 right
        fb_f, fb_bb = fit_font(FONT_BOLD, bio, max_w=tx1 - (tx0 + 70), max_sz=10, min_sz=8)
        tyb = r1y0 + (r1y1 - r1y0 + 1 - (fb_bb[3] - fb_bb[1])) // 2 - fb_bb[1]
        dr.text((tx0 + 70 - fb_bb[0], tyb), bio, font=fb_f, fill=255)
        # 'Bond' on Row 2 left
        fl_f, fl_bb = fit_font(FONT_BOLD, "Bond", max_w=38, max_sz=11, min_sz=9)
        ty2 = r2y0 + (r2y1 - r2y0 + 1 - (fl_bb[3] - fl_bb[1])) // 2 - fl_bb[1]
        dr.text((tx0 + 2 - fl_bb[0], ty2), "Bond", font=fl_f, fill=255)

        for y in range(r1y0, r2y1 + 1):
            for x in range(tx0, tx1 + 1):
                if mask.getpixel((x, y)) > 115:
                    grid7[y][x] = fg_i

        pf.write_cell_indices(cells[ci], pix_buf, bpp, mm, min_x, min_y, grid7)

    if fn == "SEL_CHAR_RAN.bin":
        pf.save_preview(cells, bytes(pix_buf), bpp, cols, mm, "en_SEL_CHAR_RAN.png")

    new_7 = bytearray(ents[7][1])
    new_7[po7:po7 + ps7] = pix_buf
    repl[7] = bytes(new_7)

    out = pf.rebuild_farc(raw, repl)
    (OUT_DIR / fn).write_bytes(out)
    print(f"{fn:25s}: {len(raw):>6d} -> {len(out):>6d} bytes ({'IN-PLACE' if len(out) <= len(raw) else 'APPEND'})")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PV_DIR.mkdir(parents=True, exist_ok=True)
    patch_memory_bin()
    patch_sel_char_common()
    for fn, (name, bio) in SEL_CHARS.items():
        patch_sel_char_one(fn, name, bio)


if __name__ == "__main__":
    main()
