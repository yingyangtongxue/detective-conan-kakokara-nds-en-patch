"""
Translate 7 extras/minigame/quiz/puzzle/opening FARC v2 archives (100% IN-PLACE):
  - MN_QUIZ.bin: 'Conan Quiz' header + red 'DONE' stamp
  - MN_QUIZ_ANSWER.bin: 'Try Again', 'Next Question', 'Question Select', 'Main Menu'
  - MN_PUZZLE.bin: 'Puzzle Mode', 'Select Puzzle', 'Assemble Pieces', 'Choose Puzzle', 'Preview', 'DONE'
  - PZL_COMM.bin: 'Piece Collection', 6 chapter titles, COMMON_MAP, Next/Prev/Toggle/Play Again/Quit/Rules/Rotate/Tray, 'Complete!'
  - MGSEL.bin: COMMON_MAP, 'Start Game', 'Stage 1..5', 'Next'/'Prev'
  - MGSEL_SKB.bin: 'Rules', 'Start Game'
  - OPENING.bin: Character intro names (Conan Edogawa, Shinichi Kudo, Heiji Hattori, Kaitou Kid) + opening taglines
"""
import pathlib, struct, sys
from collections import Counter
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import patch_farc_ui as pf
import patch_gameplay_ui as pg
from farc_inspect import parse_farc, parse_nclr
from ncer_dump import parse_ncer, parse_ncgr_raw

BASE    = pathlib.Path(__file__).resolve().parent.parent
DD      = BASE / "original" / "data" / "data"
OUT_DIR = BASE / "output" / "data"
PV_DIR  = BASE / "output" / "farc_preview"

FONT_BOLD  = r"C:\Windows\Fonts\arialnb.ttf"
FONT_SERIF = r"C:\Windows\Fonts\georgiab.ttf"


def render_outlined_stex(d: bytes, lines: list[str], fill_rgb=(248, 248, 248), out_rgb=(0, 0, 0),
                         max_sz=18, stroke=2, bg_transparent=True) -> bytes:
    """Replace STEX text with crisp outlined English text using untouched original palette."""
    w, h, bpp, po, ps, pal, grid = pg.decode_stex(d)
    bg_i = 0 if bg_transparent else min(range(1, len(pal)), key=lambda i: sum(pal[i]))
    fill_i = min(range(1, len(pal)), key=lambda i: pg.dist2(pal[i], fill_rgb))
    out_i  = min(range(1, len(pal)), key=lambda i: pg.dist2(pal[i], out_rgb))

    for y in range(h):
        for x in range(w):
            grid[y][x] = bg_i

    om = Image.new("L", (w, h), 0)
    fm = Image.new("L", (w, h), 0)
    od, fd = ImageDraw.Draw(om), ImageDraw.Draw(fm)

    if len(lines) == 1:
        f, bb = pg.fit_font(lines[0], max_w=w - 10, max_sz=max_sz, min_sz=9)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (w - tw) // 2 - bb[0]
        ty = (h - th) // 2 - bb[1]
        od.text((tx, ty), lines[0], font=f, fill=255, stroke_width=stroke, stroke_fill=255)
        fd.text((tx, ty), lines[0], font=f, fill=255)
    else:
        fitted = [pg.fit_font(ln, max_w=w - 10, max_sz=max_sz, min_sz=9) for ln in lines]
        gap = 4
        tot_h = sum(bb[3] - bb[1] for (_, bb) in fitted) + gap * (len(lines) - 1)
        cy = max(2, (h - tot_h) // 2)
        for ln, (f, bb) in zip(lines, fitted):
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            tx = (w - tw) // 2 - bb[0]
            ty = cy - bb[1]
            od.text((tx, ty), ln, font=f, fill=255, stroke_width=stroke, stroke_fill=255)
            fd.text((tx, ty), ln, font=f, fill=255)
            cy += th + gap

    for y in range(h):
        for x in range(w):
            if fm.getpixel((x, y)) > 110:
                grid[y][x] = fill_i
            elif om.getpixel((x, y)) > 90:
                grid[y][x] = out_i

    return pg.encode_stex(d, bpp, po, ps, grid)


def patch_mn_quiz():
    raw = (DD / "MN_QUIZ.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {
        0: render_outlined_stex(ents[0][1], ["Conan Quiz"], fill_rgb=(248, 224, 64), out_rgb=(16, 16, 48), max_sz=18),
        15: pg.patch_red_stamp_cell(ents, 14, 15, 16, 0),
    }
    pg.save_farc("MN_QUIZ.bin", raw, repl)


def patch_mn_quiz_answer():
    raw = (DD / "MN_QUIZ_ANSWER.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    btn_map = {
        0: "Try Again",       4: "Try Again",
        1: "Next Question",   5: "Next Question",
        2: "Question Select", 6: "Question Select",
        3: "Main Menu",       7: "Main Menu",
    }
    new_2, _, _, _, _, _ = pf.patch_ncgr_set(ents, 1, 2, 3, btn_map, pad_top=5, pad_bot=5, max_font=13)
    pg.save_farc("MN_QUIZ_ANSWER.bin", raw, {2: new_2})


def patch_mn_puzzle():
    raw = (DD / "MN_PUZZLE.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {
        0: render_outlined_stex(ents[0][1], ["Puzzle Mode"], fill_rgb=(248, 224, 64), out_rgb=(16, 32, 16), max_sz=18),
        1: render_outlined_stex(ents[1][1], ["Select Puzzle"], fill_rgb=(248, 224, 64), out_rgb=(16, 32, 16), max_sz=16),
    }
    # [3,4,5]: #0,#1 'Assemble Pieces', #2,#3 'Choose a Puzzle'
    # NOTE: pal=0 OAMs are shared button frames; pal=1 OAMs are transparent text overlays!
    # Only rewrite pal=1 OAM tiles so the button frames stay 100% untouched and seamless.
    mm4, cells4 = parse_ncer(ents[3][1])
    bpp4, po4, ps4, orig_pix4 = parse_ncgr_raw(ents[4][1])
    cols4 = parse_nclr(ents[5][1])
    pix_buf4 = bytearray(orig_pix4)
    for ci, txt in ((0, "Assemble Pieces"), (2, "Choose a Puzzle")):
        txt_oams = [o for o in cells4[ci] if o["pal"] == 1]
        cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(txt_oams, pix_buf4, bpp4, mm4)
        base_pal = pal_num * 16 if bpp4 == 4 else 0
        sub_cols = cols4[base_pal:base_pal + 16]
        fg_i = min(range(1, len(sub_cols)), key=lambda i: pg.dist2(sub_cols[i], (248, 248, 248)))
        # Clear overlay to transparent (index 0)
        for y in range(ch):
            for x in range(cw):
                grid[y][x] = 0
        f, bb = pg.fit_font(txt, max_w=cw - 8, max_sz=13, min_sz=9)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (cw - tw) // 2 - bb[0]
        ty = (ch - th) // 2 - bb[1]
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).text((tx, ty), txt, font=f, fill=255)
        for y in range(ch):
            for x in range(cw):
                if mask.getpixel((x, y)) > 110:
                    grid[y][x] = fg_i
        pf.write_cell_indices(txt_oams, pix_buf4, bpp4, mm4, min_x, min_y, grid)
    new_4 = bytearray(ents[4][1])
    new_4[po4:po4 + ps4] = pix_buf4
    repl[4] = bytes(new_4)

    # [11,12,13]: #0,#1 'Preview'
    new_12, _, _, _, _, _ = pf.patch_ncgr_set(ents, 11, 12, 13, {0: "Preview", 1: "Preview"}, pad_top=5, pad_bot=5, max_font=11)
    repl[12] = new_12
    # [23,24,25]: #0 red 'DONE' stamp
    repl[24] = pg.patch_red_stamp_cell(ents, 23, 24, 25, 0)
    pg.save_farc("MN_PUZZLE.bin", raw, repl)


def patch_pzl_comm():
    raw = (DD / "PZL_COMM.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {}

    # 1. [23,24,25] #0: 'パズルピース収集度' -> 'Piece Collection'
    mm24, cells24 = parse_ncer(ents[23][1])
    bpp24, po24, ps24, orig_pix24 = parse_ncgr_raw(ents[24][1])
    cols24 = parse_nclr(ents[25][1])
    pix_buf24 = bytearray(orig_pix24)
    cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells24[0], pix_buf24, bpp24, mm24)
    base_pal = pal_num * 16 if bpp24 == 4 else 0
    sub_cols = cols24[base_pal:base_pal + (16 if bpp24 == 4 else len(cols24))]
    wht_i = min(range(1, len(sub_cols)), key=lambda i: pg.dist2(sub_cols[i], (248, 248, 248)))
    out_i = min(range(1, len(sub_cols)), key=lambda i: pg.dist2(sub_cols[i], (24, 48, 128)))
    for y in range(ch):
        for x in range(cw):
            grid[y][x] = 0
    f, bb = pg.fit_font("Piece Collection", max_w=cw - 8, max_sz=16, min_sz=10)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = (cw - tw) // 2 - bb[0]
    ty = (ch - th) // 2 - bb[1]
    om = Image.new("L", (cw, ch), 0)
    fm = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(om).text((tx, ty), "Piece Collection", font=f, fill=255, stroke_width=2, stroke_fill=255)
    ImageDraw.Draw(fm).text((tx, ty), "Piece Collection", font=f, fill=255)
    for y in range(ch):
        for x in range(cw):
            if fm.getpixel((x, y)) > 110:
                grid[y][x] = wht_i
            elif om.getpixel((x, y)) > 90:
                grid[y][x] = out_i
    pf.write_cell_indices(cells24[0], pix_buf24, bpp24, mm24, min_x, min_y, grid)
    new_24 = bytearray(ents[24][1])
    new_24[po24:po24 + ps24] = pix_buf24
    repl[24] = bytes(new_24)

    # 2. [27,28,29] #0..5: 6 chapter piece bars (left text before puzzle icon on right)
    ch_bars = {
        0: "Ch.1 Tower of Vanity",
        1: "Ch.2 Suspected Det.",
        2: "Ch.3 Vanishing Phantom",
        3: "Ch.4 Witch & Reaper",
        4: "Ch.5 White Tower",
        5: "Final Prelude from Past",
    }
    mm28, cells28 = parse_ncer(ents[27][1])
    bpp28, po28, ps28, orig_pix28 = parse_ncgr_raw(ents[28][1])
    cols28 = parse_nclr(ents[29][1])
    pix_buf28 = bytearray(orig_pix28)
    for ci, txt in ch_bars.items():
        cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells28[ci], pix_buf28, bpp28, mm28)
        xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
        ix0, ix1, iy0, iy1 = bx0 + 4, bx1 - 60, by0 + 3, by1 - 3
        base_pal = pal_num * 16 if bpp28 == 4 else 0
        sub_cols = cols28[base_pal:base_pal + (16 if bpp28 == 4 else len(cols28))]
        bg_i = Counter(grid[y][x] for y in range(iy0, iy1 + 1) for x in range(ix0, ix1 + 1)).most_common(1)[0][0]
        wht_i = min(range(1, len(sub_cols)), key=lambda i: pg.dist2(sub_cols[i], (248, 248, 248)))
        for y in range(iy0, iy1 + 1):
            for x in range(ix0, ix1 + 1):
                grid[y][x] = bg_i
        f, bb = pg.fit_font(txt, max_w=ix1 - ix0 - 2, max_sz=11, min_sz=8)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = ix0 + 2 - bb[0]
        ty = iy0 + (iy1 - iy0 + 1 - th) // 2 - bb[1]
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).text((tx, ty), txt, font=f, fill=255)
        for y in range(iy0, iy1 + 1):
            for x in range(ix0, ix1 + 1):
                if mask.getpixel((x, y)) > 110:
                    grid[y][x] = wht_i
        pf.write_cell_indices(cells28[ci], pix_buf28, bpp28, mm28, min_x, min_y, grid)
    new_28 = bytearray(ents[28][1])
    new_28[po28:po28 + ps28] = pix_buf28
    repl[28] = bytes(new_28)

    # 3. [31,32,33]: COMMON_MAP (no Furigana)
    new_32, _, _, _, _, _ = pf.patch_ncgr_set(ents, 31, 32, 33, pf.COMMON_MAP, pad_top=5, pad_bot=5, max_font=12)
    repl[32] = pf.blank_cells(new_32, ents[31][1], (16, 17))

    # 4. [35,36,37]: Next / Prev
    new_36, _, _, _, _, _ = pf.patch_ncgr_set(ents, 35, 36, 37, {0: "Next", 1: "Next", 2: "Prev", 3: "Prev"}, pad_top=5, pad_bot=5, max_font=12)
    repl[36] = new_36

    # 5. [39,40,41]: Toggle (#0,#1) + Play Again (#2,#3 — white text on dark brown!)
    new_40, _, _, _, _, _ = pf.patch_ncgr_set(ents, 39, 40, 41, {0: "Toggle", 1: "Toggle"}, pad_top=5, pad_bot=5, max_font=11)
    mm40, cells40 = parse_ncer(ents[39][1])
    bpp40, po40, ps40, orig_pix40 = parse_ncgr_raw(new_40)
    cols40 = parse_nclr(ents[41][1])
    pix_buf40 = bytearray(orig_pix40)
    for ci in (2, 3):
        cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells40[ci], pix_buf40, bpp40, mm40)
        xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
        ix0, ix1, iy0, iy1 = bx0 + 6, bx1 - 6, by0 + 4, by1 - 4
        base_pal = pal_num * 16 if bpp40 == 4 else 0
        sub_cols = cols40[base_pal:base_pal + 16]
        bg_i = Counter(grid[y][x] for y in range(iy0, iy1 + 1) for x in range(ix0, ix1 + 1)).most_common(1)[0][0]
        wht_i = min(range(1, len(sub_cols)), key=lambda i: pg.dist2(sub_cols[i], (248, 248, 248)))
        for y in range(iy0, iy1 + 1):
            for x in range(ix0, ix1 + 1):
                grid[y][x] = bg_i
        f, bb = pg.fit_font("Play Again", max_w=ix1 - ix0 - 2, max_sz=12, min_sz=8)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = ix0 + (ix1 - ix0 + 1 - tw) // 2 - bb[0]
        ty = iy0 + (iy1 - iy0 + 1 - th) // 2 - bb[1]
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).text((tx, ty), "Play Again", font=f, fill=255)
        for y in range(iy0, iy1 + 1):
            for x in range(ix0, ix1 + 1):
                if mask.getpixel((x, y)) > 110:
                    grid[y][x] = wht_i
        pf.write_cell_indices(cells40[ci], pix_buf40, bpp40, mm40, min_x, min_y, grid)
    b40 = bytearray(new_40)
    b40[po40:po40 + ps40] = pix_buf40
    repl[40] = bytes(b40)

    # 6. [43,44,45]: #4/#5 Quit, #6/#7 Rules, #8/#9 Rotate, #10/#11 Tray (preserve left icon!)
    mm44, cells44 = parse_ncer(ents[43][1])
    bpp44, po44, ps44, orig_pix44 = parse_ncgr_raw(ents[44][1])
    cols44 = parse_nclr(ents[45][1])
    pix_buf44 = bytearray(orig_pix44)
    pzl_btns = {
        4: ("Quit", 14, 4),   5: ("Quit", 14, 4),
        6: ("Rules", 16, 4),  7: ("Rules", 16, 4),
        8: ("Rotate", 16, 4), 9: ("Rotate", 16, 4),
        10: ("Tray", 4, 34),  11: ("Tray", 4, 34),
    }
    for ci, (txt, pl, pr) in pzl_btns.items():
        cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells44[ci], pix_buf44, bpp44, mm44)
        xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
        ix0, ix1, iy0, iy1 = bx0 + pl, bx1 - pr, by0 + 4, by1 - 4
        base_pal = pal_num * 16 if bpp44 == 4 else 0
        sub_cols = cols44[base_pal:base_pal + 16]
        bg_i = Counter(grid[y][x] for y in range(iy0, iy1 + 1) for x in range(ix0, ix1 + 1)).most_common(1)[0][0]
        # Dark bg -> white text; bright orange bg -> dark text
        bg_lum = sum(sub_cols[bg_i])
        fg_i = (min(range(1, len(sub_cols)), key=lambda i: pg.dist2(sub_cols[i], (248, 248, 248)))
                if bg_lum < 350 else min(range(1, len(sub_cols)), key=lambda i: sum(sub_cols[i])))
        for y in range(iy0, iy1 + 1):
            for x in range(ix0, ix1 + 1):
                grid[y][x] = bg_i
        f, bb = pg.fit_font(txt, max_w=ix1 - ix0 - 2, max_sz=11, min_sz=7)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = ix0 + (ix1 - ix0 + 1 - tw) // 2 - bb[0]
        ty = iy0 + (iy1 - iy0 + 1 - th) // 2 - bb[1]
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).text((tx, ty), txt, font=f, fill=255)
        for y in range(iy0, iy1 + 1):
            for x in range(ix0, ix1 + 1):
                if mask.getpixel((x, y)) > 110:
                    grid[y][x] = fg_i
        pf.write_cell_indices(cells44[ci], pix_buf44, bpp44, mm44, min_x, min_y, grid)
    new_44 = bytearray(ents[44][1])
    new_44[po44:po44 + ps44] = pix_buf44
    repl[44] = bytes(new_44)

    # 7. [50] STEX 256x64: '完成！' -> 'Complete!'
    repl[50] = render_outlined_stex(ents[50][1], ["Complete!"], fill_rgb=(248, 192, 32), out_rgb=(0, 0, 0), max_sz=28, stroke=2)

    pg.save_farc("PZL_COMM.bin", raw, repl)


def _patch_mgsel_bg(ents, ncgr_i: int, nclr_i: int, nscr_i: int,
                    sub_right: str | None, col_hdr: str | None, row_labels: list[str] | None,
                    preview_name: str):
    """
    Translate 256x192 8bpp MGSEL scoreboard BG (RGCN+RCSN) by deduplicating 8x8 tiles
    back into the exact original tile budget (100% IN-PLACE, zero tile collision!).
    """
    bpp, po, ps, pix = parse_ncgr_raw(ents[ncgr_i][1])
    assert bpp == 8
    orig_tiles = ps // 64
    cols = parse_nclr(ents[nclr_i][1])
    nscr = ents[nscr_i][1]
    so = nscr.find(b"NRCS")
    w = struct.unpack_from("<H", nscr, so + 8)[0]
    h = struct.unpack_from("<H", nscr, so + 10)[0]
    map_off = so + 20
    tw, th = w // 8, h // 8

    # Decode full 256x192 palette-index canvas
    canvas = [[0] * w for _ in range(h)]
    for ty in range(th):
        for tx in range(tw):
            entry = struct.unpack_from("<H", nscr, map_off + (ty * tw + tx) * 2)[0]
            tid = entry & 0x3FF
            hf = (entry >> 10) & 1
            vf = (entry >> 11) & 1
            tb = pix[tid * 64:(tid + 1) * 64]
            for ly in range(8):
                for lx in range(8):
                    dx = (7 - lx) if hf else lx
                    dy = (7 - ly) if vf else ly
                    canvas[ty * 8 + dy][tx * 8 + dx] = tb[ly * 8 + lx]

    def nearest(rgb):
        return min(range(1, len(cols)), key=lambda i: pg.dist2(cols[i], rgb))

    c_white  = nearest((248, 248, 248))
    c_black  = nearest((8, 8, 8))
    c_blue   = nearest((56, 152, 248))
    c_yellow = nearest((248, 224, 32))
    c_orange = nearest((248, 128, 16))

    def draw_outlined(text, x0, y0, box_w, box_h, fill_i, out_i, glow_i, max_sz, align="left"):
        f, bb = pg.fit_font(text, max_w=box_w, max_sz=max_sz, min_sz=8)
        tw_p, th_p = bb[2] - bb[0], bb[3] - bb[1]
        if align == "center":
            tx = x0 + (box_w - tw_p) // 2 - bb[0]
        elif align == "right":
            tx = x0 + box_w - tw_p - bb[0]
        else:
            tx = x0 - bb[0]
        ty = y0 + (box_h - th_p) // 2 - bb[1]
        gm = Image.new("L", (w, h), 0)
        om = Image.new("L", (w, h), 0)
        fm = Image.new("L", (w, h), 0)
        if glow_i is not None:
            ImageDraw.Draw(gm).text((tx, ty), text, font=f, fill=255, stroke_width=2, stroke_fill=255)
        ImageDraw.Draw(om).text((tx, ty), text, font=f, fill=255, stroke_width=1, stroke_fill=255)
        ImageDraw.Draw(fm).text((tx, ty), text, font=f, fill=255)
        for yy in range(max(0, y0 - 2), min(h, y0 + box_h + 2)):
            for xx in range(max(0, x0 - 3), min(w, x0 + box_w + 3)):
                if fm.getpixel((xx, yy)) > 115:
                    canvas[yy][xx] = fill_i
                elif om.getpixel((xx, yy)) > 115:
                    canvas[yy][xx] = out_i
                elif glow_i is not None and gm.getpixel((xx, yy)) > 115:
                    canvas[yy][xx] = glow_i

    # 1. Clear top title bricks (y=0..35, x=0..199) by tiling clean brick patch from x=208..239 (32px wide repeat)
    for y in range(0, 36):
        for x in range(0, 204):
            canvas[y][x] = canvas[y][208 + (x % 32)]
    draw_outlined("MINIGAME SELECT", 10, 4, 210, 28, c_blue, c_black, c_white, max_sz=21, align="left")

    # 2. Clear dark subtitle band (y=38..62, x=0..255) using clean dark scanline strip from x=240..255 (or x=160..239 on bg0)
    # Use clean horizontal scanlines from x=0..10 (left margin of dark band)
    for y in range(38, 63):
        ref_val = canvas[y][4]
        for x in range(8, 252):
            canvas[y][x] = ref_val
    draw_outlined("SCOREBOARD", 12, 41, 108, 19, c_yellow, c_black, c_white, max_sz=14, align="left")
    if sub_right:
        draw_outlined(sub_right, 126, 41, 122, 19, c_orange, c_black, c_white, max_sz=14, align="right")

    # 3. Clear column header on bricks (y=64..86, x=144..255) using clean bricks from x=16..127 (mod 32)
    if col_hdr:
        for y in range(64, 86):
            for x in range(144, 256):
                canvas[y][x] = canvas[y][16 + (x % 32)]
        draw_outlined(col_hdr, 148, 67, 98, 17, c_white, c_black, None, max_sz=13, align="right")

    # 4. Clear & draw 5 scoreboard row labels (each row interior is 15px tall inside dark brown bar)
    if row_labels:
        # 5 rows start around y=92, 111, 130, 149, 168 (each ~16px tall inside horizontal gold dividers)
        row_ys = [92, 111, 130, 149, 168]
        for ry, lbl in zip(row_ys, row_labels):
            for y in range(ry, ry + 16):
                ref_val = canvas[y][140]  # clean dark brown interior at x=140
                for x in range(22, 116):
                    canvas[y][x] = ref_val
            draw_outlined(lbl, 26, ry, 88, 16, c_yellow, c_black, None, max_sz=13, align="left")

    # Repack canvas into deduplicated 8x8 tiles (<= orig_tiles)
    tile_dict = {}
    tile_list = []
    new_map = bytearray(tw * th * 2)
    for ty in range(th):
        for tx in range(tw):
            tb = bytes(canvas[ty * 8 + ly][tx * 8 + lx] for ly in range(8) for lx in range(8))
            tid = tile_dict.get(tb)
            if tid is None:
                tid = len(tile_list)
                tile_dict[tb] = tid
                tile_list.append(tb)
            struct.pack_into("<H", new_map, (ty * tw + tx) * 2, tid)
    assert len(tile_list) <= orig_tiles, f"{preview_name}: tiles {len(tile_list)} > {orig_tiles}"

    new_pix = b"".join(tile_list) + b"\x00" * ((orig_tiles - len(tile_list)) * 64)
    new_ncgr = bytearray(ents[ncgr_i][1])
    new_ncgr[po:po + ps] = new_pix
    new_nscr = bytearray(nscr)
    new_nscr[map_off:map_off + len(new_map)] = new_map

    # Save preview
    im = Image.new("RGB", (w, h))
    ipx = im.load()
    for y in range(h):
        for x in range(w):
            ipx[x, y] = cols[canvas[y][x]]
    im.save(PV_DIR / preview_name)
    return bytes(new_ncgr), bytes(new_nscr)


def _patch_mgsel_card(ents, ncer_i: int, ncgr_i: int, nclr_i: int, lines: list[str], y_start: int):
    """Replace bottom JP title on 128x168 minigame card (MGSEL[18]=Soccer, MGSEL[22]=Skateboard)."""
    mm, cells = parse_ncer(ents[ncer_i][1])
    bpp, po, ps, orig_pix = parse_ncgr_raw(ents[ncgr_i][1])
    cols = parse_nclr(ents[nclr_i][1])
    pix_buf = bytearray(orig_pix)
    for ci in range(len(cells)):
        cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells[ci], pix_buf, bpp, mm)
        sub_cols = cols[pal_num * 16:pal_num * 16 + 16] if bpp == 4 else cols
        def nearest(rgb):
            return min(range(1, len(sub_cols)), key=lambda i: pg.dist2(sub_cols[i], rgb))
        # Sample solid orange card background from top-left interior (x=14, y=14)
        bg_i = grid[14][14]
        fill_i = nearest((248, 208, 32))
        out_i  = nearest((8, 8, 8))
        wht_i  = nearest((248, 248, 248))
        # Clear bottom label zone inside card frame (x=10..117, y=y_start..157)
        for y in range(y_start, 158):
            for x in range(10, 118):
                grid[y][x] = bg_i
        # Draw crisp multi-line or single-line title
        box_h = 158 - y_start
        gm = Image.new("L", (cw, ch), 0)
        om = Image.new("L", (cw, ch), 0)
        fm = Image.new("L", (cw, ch), 0)
        if len(lines) == 1:
            f, bb = pg.fit_font(lines[0], max_w=100, max_sz=24, min_sz=12)
            tw_p, th_p = bb[2] - bb[0], bb[3] - bb[1]
            tx = 10 + (108 - tw_p) // 2 - bb[0]
            ty = y_start + (box_h - th_p) // 2 - bb[1]
            ImageDraw.Draw(gm).text((tx, ty), lines[0], font=f, fill=255, stroke_width=3, stroke_fill=255)
            ImageDraw.Draw(om).text((tx, ty), lines[0], font=f, fill=255, stroke_width=2, stroke_fill=255)
            ImageDraw.Draw(fm).text((tx, ty), lines[0], font=f, fill=255)
        else:
            fitted = [pg.fit_font(ln, max_w=100, max_sz=21, min_sz=11) for ln in lines]
            gap = 4
            tot_h = sum(bb[3] - bb[1] for (_, bb) in fitted) + gap * (len(lines) - 1)
            cy = y_start + max(2, (box_h - tot_h) // 2)
            for ln, (f, bb) in zip(lines, fitted):
                tw_p, th_p = bb[2] - bb[0], bb[3] - bb[1]
                tx = 10 + (108 - tw_p) // 2 - bb[0]
                ty = cy - bb[1]
                ImageDraw.Draw(gm).text((tx, ty), ln, font=f, fill=255, stroke_width=3, stroke_fill=255)
                ImageDraw.Draw(om).text((tx, ty), ln, font=f, fill=255, stroke_width=2, stroke_fill=255)
                ImageDraw.Draw(fm).text((tx, ty), ln, font=f, fill=255)
                cy += th_p + gap
        for y in range(y_start, 158):
            for x in range(10, 118):
                if fm.getpixel((x, y)) > 115:
                    grid[y][x] = fill_i
                elif om.getpixel((x, y)) > 115:
                    grid[y][x] = out_i
                elif gm.getpixel((x, y)) > 115:
                    grid[y][x] = wht_i
        pf.write_cell_indices(cells[ci], pix_buf, bpp, mm, min_x, min_y, grid)
    ng = bytearray(ents[ncgr_i][1])
    ng[po:po + ps] = pix_buf
    return bytes(ng)


def patch_mgsel():
    raw = (DD / "MGSEL.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {}
    # [0..8]: 3 top-screen scoreboard BGs (blank, Soccer, Skateboard)
    repl[0], repl[2] = _patch_mgsel_bg(ents, 0, 1, 2, None, None, None, "en_MGSEL_bg0.png")
    repl[3], repl[5] = _patch_mgsel_bg(ents, 3, 4, 5, "SOCCER GAME", "BEST SCORE",
                                       ["1st", "2nd", "3rd", "4th", "5th"], "en_MGSEL_bg3.png")
    repl[6], repl[8] = _patch_mgsel_bg(ents, 6, 7, 8, "SKATEBOARD", "BEST TIME",
                                       ["Stage 1", "Stage 2", "Stage 3", "Stage 4", "Stage 5"], "en_MGSEL_bg6.png")
    # [13,14,15]: COMMON_MAP (no Furigana)
    new_14, _, _, _, _, _ = pf.patch_ncgr_set(ents, 13, 14, 15, pf.COMMON_MAP, pad_top=5, pad_bot=5, max_font=12)
    repl[14] = pf.blank_cells(new_14, ents[13][1], (16, 17))
    # [17..23]: Bottom-screen game selection cards (SOCCER / SKATEBOARD)
    repl[18] = _patch_mgsel_card(ents, 17, 18, 19, ["SOCCER"], y_start=124)
    repl[22] = _patch_mgsel_card(ents, 21, 22, 23, ["SKATE", "BOARD"], y_start=106)
    # [25,26,27]: Start Game (white text on dark/gold button)
    for ncer_i, ncgr_i, nclr_i, cmap in [
        (25, 26, 27, {0: "Start Game", 1: "Start Game"}),
        (29, 30, 31, {0: "Stage 1", 1: "Stage 1", 2: "Stage 2", 3: "Stage 2", 4: "Stage 3", 5: "Stage 3",
                      6: "Stage 4", 7: "Stage 4", 8: "Stage 5", 9: "Stage 5"}),
    ]:
        mm, cells = parse_ncer(ents[ncer_i][1])
        bpp, po, ps, orig_pix = parse_ncgr_raw(ents[ncgr_i][1])
        cols = parse_nclr(ents[nclr_i][1])
        pix_buf = bytearray(orig_pix)
        for ci, txt in cmap.items():
            cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells[ci], pix_buf, bpp, mm)
            xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
            ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
            bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
            ix0, ix1, iy0, iy1 = bx0 + 8, bx1 - 8, by0 + 5, by1 - 5
            base_pal = pal_num * 16 if bpp == 4 else 0
            sub_cols = cols[base_pal:base_pal + 16]
            bg_i = Counter(grid[y][x] for y in range(iy0, iy1 + 1) for x in range(ix0, ix1 + 1)).most_common(1)[0][0]
            wht_i = min(range(1, len(sub_cols)), key=lambda i: pg.dist2(sub_cols[i], (248, 248, 248)))
            for y in range(iy0, iy1 + 1):
                for x in range(ix0, ix1 + 1):
                    grid[y][x] = bg_i
            f, bb = pg.fit_font(txt, max_w=ix1 - ix0 - 4, max_sz=13, min_sz=9)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            tx = ix0 + (ix1 - ix0 + 1 - tw) // 2 - bb[0]
            ty = iy0 + (iy1 - iy0 + 1 - th) // 2 - bb[1]
            mask = Image.new("L", (cw, ch), 0)
            ImageDraw.Draw(mask).text((tx, ty), txt, font=f, fill=255)
            for y in range(iy0, iy1 + 1):
                for x in range(ix0, ix1 + 1):
                    if mask.getpixel((x, y)) > 110:
                        grid[y][x] = wht_i
            pf.write_cell_indices(cells[ci], pix_buf, bpp, mm, min_x, min_y, grid)
        ng = bytearray(ents[ncgr_i][1])
        ng[po:po + ps] = pix_buf
        repl[ncgr_i] = bytes(ng)

    # [33,34,35]: Next / Prev
    new_34, _, _, _, _, _ = pf.patch_ncgr_set(ents, 33, 34, 35, {0: "Next", 1: "Next", 2: "Prev", 3: "Prev"}, pad_top=5, pad_bot=5, max_font=12)
    repl[34] = new_34
    pg.save_farc("MGSEL.bin", raw, repl)


def patch_mgsel_skb():
    raw = (DD / "MGSEL_SKB.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    new_2, _, _, _, _, _ = pf.patch_ncgr_set(ents, 1, 2, 3, {0: "Rules", 1: "Rules", 2: "Start Game", 3: "Start Game"}, pad_top=5, pad_bot=5, max_font=12)
    pg.save_farc("MGSEL_SKB.bin", raw, {2: new_2})


def patch_opening():
    """Translate OPENING.bin character intro names [12..15] and opening taglines [16..17]."""
    raw = (DD / "OPENING.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {
        12: render_outlined_stex(ents[12][1], ["Conan Edogawa"], fill_rgb=(248, 224, 64), out_rgb=(160, 24, 24), max_sz=16, stroke=2),
        13: render_outlined_stex(ents[13][1], ["Shinichi Kudo"], fill_rgb=(248, 224, 64), out_rgb=(160, 24, 24), max_sz=16, stroke=2),
        14: render_outlined_stex(ents[14][1], ["Heiji Hattori"], fill_rgb=(248, 224, 64), out_rgb=(160, 24, 24), max_sz=16, stroke=2),
        15: render_outlined_stex(ents[15][1], ["Kaitou Kid"],    fill_rgb=(248, 224, 64), out_rgb=(160, 24, 24), max_sz=18, stroke=2),
        16: render_outlined_stex(ents[16][1], ["A story played from", "the past to the present..."], fill_rgb=(248, 224, 64), out_rgb=(160, 24, 24), max_sz=16, stroke=2),
        17: render_outlined_stex(ents[17][1], ["A bizarre case linking", "two moments in time"],       fill_rgb=(248, 224, 64), out_rgb=(160, 24, 24), max_sz=16, stroke=2),
    }
    pg.save_farc("OPENING.bin", raw, repl)


def patch_mn_quiz_telop():
    """Replace '第'/'問' in MN_QUIZ_TELOP.bin[0] (128x64 4bpp STEX) with 'Q' + blank so '第X問' -> 'Q X'."""
    raw = (DD / "MN_QUIZ_TELOP.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    w, h, bpp, po, ps, pal, grid = pg.decode_stex(ents[0][1])
    dark_i = min(range(1, len(pal)), key=lambda i: sum(pal[i]))
    # Clear '第' at x=78..105, y=0..31 and '問' at x=78..105, y=32..63
    for y in range(0, 64):
        for x in range(78, 108):
            grid[y][x] = 0
    # Draw crisp serif 'Q' in x=78..104, y=0..31
    f = ImageFont.truetype(FONT_SERIF, 24)
    bb = f.getbbox("Q")
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = 78 + (26 - tw) // 2 - bb[0]
    ty = (30 - th) // 2 - bb[1]
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((tx, ty), "Q", font=f, fill=255)
    for y in range(0, 31):
        for x in range(78, 106):
            if mask.getpixel((x, y)) > 110:
                grid[y][x] = dark_i
    new_0 = pg.encode_stex(ents[0][1], bpp, po, ps, grid)
    pg.save_farc("MN_QUIZ_TELOP.bin", raw, {0: new_0})


MG_PAUSE_MAP = {
    0: "Resume Game",     1: "Resume Game",
    2: "Restart",         3: "Restart",
    4: "Minigame Select", 5: "Minigame Select",
    6: "Main Menu",       7: "Main Menu",
    8: "Play Again",      9: "Play Again",
    10: "Next Stage",     11: "Next Stage",
}


def patch_mg001():
    """Translate Soccer minigame pause menu buttons in MG001.bin[31]."""
    raw = (DD / "MG001.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    new_31, _, _, _, _, _ = pf.patch_ncgr_set(ents, 30, 31, 32, MG_PAUSE_MAP, pad_top=5, pad_bot=5, max_font=13)
    pg.save_farc("MG001.bin", raw, {31: new_31})


def patch_mg002():
    """Translate Skateboard minigame pause/confirm/best-time UI in MG002.bin."""
    raw = (DD / "MG002.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {}
    # [11,12,13]: Yes / No
    new_12, _, _, _, _, _ = pf.patch_ncgr_set(ents, 11, 12, 13, {0: "Yes", 1: "Yes", 2: "No", 3: "No"}, pad_top=4, pad_bot=4, max_font=12)
    repl[12] = new_12
    # [15,16,17]: 'ゲームを終了しますか？' -> 'Quit the game?' (transparent dark text)
    mm16, cells16 = parse_ncer(ents[15][1])
    bpp16, po16, ps16, orig_pix16 = parse_ncgr_raw(ents[16][1])
    cols16 = parse_nclr(ents[17][1])
    pix_buf16 = bytearray(orig_pix16)
    cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells16[0], pix_buf16, bpp16, mm16)
    sub_cols = cols16[pal_num * 16:pal_num * 16 + 16] if bpp16 == 4 else cols16
    fg_i = min(range(1, len(sub_cols)), key=lambda i: sum(sub_cols[i]))
    for y in range(ch):
        for x in range(cw):
            grid[y][x] = 0
    f, bb = pg.fit_font("Quit the game?", max_w=cw - 8, max_sz=13, min_sz=9)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = (cw - tw) // 2 - bb[0]
    ty = (ch - th) // 2 - bb[1]
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).text((tx, ty), "Quit the game?", font=f, fill=255)
    for y in range(ch):
        for x in range(cw):
            if mask.getpixel((x, y)) > 110:
                grid[y][x] = fg_i
    pf.write_cell_indices(cells16[0], pix_buf16, bpp16, mm16, min_x, min_y, grid)
    ng16 = bytearray(ents[16][1])
    ng16[po16:po16 + ps16] = pix_buf16
    repl[16] = bytes(ng16)

    # [36,37,38]: Pause menu (12 buttons)
    new_37, _, _, _, _, _ = pf.patch_ncgr_set(ents, 36, 37, 38, MG_PAUSE_MAP, pad_top=5, pad_bot=5, max_font=13)
    repl[37] = new_37
    # [40,41,42]: Quit
    new_41, _, _, _, _, _ = pf.patch_ncgr_set(ents, 40, 41, 42, {0: "Quit", 1: "Quit"}, pad_top=5, pad_bot=5, max_font=13)
    repl[41] = new_41
    # [52,53,54]: Stage 1..5 Best Time (outlined dark text with white/cream stroke)
    mm53, cells53 = parse_ncer(ents[52][1])
    bpp53, po53, ps53, orig_pix53 = parse_ncgr_raw(ents[53][1])
    cols53 = parse_nclr(ents[54][1])
    pix_buf53 = bytearray(orig_pix53)
    for ci in range(5):
        cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells53[ci], pix_buf53, bpp53, mm53)
        sub_cols = cols53[pal_num * 16:pal_num * 16 + 16] if bpp53 == 4 else cols53
        wht_i = min(range(1, len(sub_cols)), key=lambda i: pg.dist2(sub_cols[i], (248, 248, 248)))
        blk_i = min(range(1, len(sub_cols)), key=lambda i: sum(sub_cols[i]))
        for y in range(ch):
            for x in range(cw):
                grid[y][x] = 0
        txt = f"Stage {ci + 1} Best Time"
        f, bb = pg.fit_font(txt, max_w=cw - 8, max_sz=15, min_sz=10)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (cw - tw) // 2 - bb[0]
        ty = (ch - th) // 2 - bb[1]
        om = Image.new("L", (cw, ch), 0)
        fm = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(om).text((tx, ty), txt, font=f, fill=255, stroke_width=2, stroke_fill=255)
        ImageDraw.Draw(fm).text((tx, ty), txt, font=f, fill=255)
        for y in range(ch):
            for x in range(cw):
                if fm.getpixel((x, y)) > 115:
                    grid[y][x] = blk_i
                elif om.getpixel((x, y)) > 100:
                    grid[y][x] = wht_i
        pf.write_cell_indices(cells53[ci], pix_buf53, bpp53, mm53, min_x, min_y, grid)
    ng53 = bytearray(ents[53][1])
    ng53[po53:po53 + ps53] = pix_buf53
    repl[53] = bytes(ng53)
    pg.save_farc("MG002.bin", raw, repl)


def patch_staff_roll():
    """Replace STAFF_ROLL.bin ending logo [48,49] with English 'Detective Conan: Prelude from the Past' + copyright."""
    raw = (DD / "STAFF_ROLL.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    bpp, po, ps, _ = parse_ncgr_raw(ents[48][1])
    assert bpp == 8 and ps == 49152
    w, h = 256, 192
    # Compose clean black background with our localized title logo + English copyright
    art = Image.open(BASE / "translation" / "assets" / "title_en_top.png").convert("RGB").resize((w, h), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (w, h), (0, 0, 0))
    # Crop logo area (y=18..134) from title_en_top and mask dark-blue starry sky pixels to pure black
    # Actually better: keep bright logo pixels, or render crisp centered title banner + copyright on black!
    # Wait: let's render crisp centered Detective Conan / Prelude from the Past + English copyright cleanly!
    dr = ImageDraw.Draw(canvas)
    f_sm = ImageFont.truetype(FONT_BOLD, 11)
    f_big = ImageFont.truetype(FONT_BOLD, 34)
    f_sub = ImageFont.truetype(FONT_SERIF, 16)
    f_cp = ImageFont.truetype(FONT_BOLD, 10)

    def centered(text, y, font, fill, stroke=None, sw=2):
        bb = font.getbbox(text)
        tw = bb[2] - bb[0]
        x = (w - tw) // 2 - bb[0]
        if stroke:
            dr.text((x, y), text, font=font, fill=fill, stroke_width=sw, stroke_fill=stroke)
        else:
            dr.text((x, y), text, font=font, fill=fill)

    centered("DETECTIVE", 30, f_sm, (255, 224, 64), (180, 40, 20), 1)
    centered("CONAN", 44, f_big, (232, 32, 32), (255, 216, 64), 2)
    centered("Prelude from the Past", 94, f_sub, (248, 216, 104), (80, 40, 16), 2)
    centered("© Gosho Aoyama / Shogakukan · YTV · TMS 1996", 150, f_cp, (216, 224, 240))
    centered("© 2012 NBGI", 166, f_cp, (216, 224, 240))

    q = canvas.quantize(colors=180, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    qpal = q.getpalette()[:180 * 3]
    qpx = q.tobytes()

    new_nclr = bytearray(ents[49][1])
    pal_off = 0x28
    struct.pack_into("<H", new_nclr, pal_off, 0)
    for i in range(180):
        r, g, b = qpal[i * 3], qpal[i * 3 + 1], qpal[i * 3 + 2]
        c555 = ((r >> 3) & 31) | (((g >> 3) & 31) << 5) | (((b >> 3) & 31) << 10)
        struct.pack_into("<H", new_nclr, pal_off + (i + 1) * 2, c555)

    new_pix = bytearray(ps)
    for t in range(768):
        tx, ty = (t % 32) * 8, (t // 32) * 8
        base = t * 64
        for ly in range(8):
            row = (ty + ly) * 256 + tx
            for lx in range(8):
                new_pix[base + ly * 8 + lx] = qpx[row + lx] + 1
    new_ncgr = bytearray(ents[48][1])
    new_ncgr[po:po + ps] = new_pix
    canvas.save(PV_DIR / "en_STAFF_ROLL_logo.png")
    pg.save_farc("STAFF_ROLL.bin", raw, {48: bytes(new_ncgr), 49: bytes(new_nclr)})


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PV_DIR.mkdir(parents=True, exist_ok=True)
    patch_mn_quiz()
    patch_mn_quiz_answer()
    patch_mn_quiz_telop()
    patch_mn_puzzle()
    patch_pzl_comm()
    patch_mgsel()
    patch_mgsel_skb()
    patch_mg001()
    patch_mg002()
    patch_opening()
    patch_staff_roll()


if __name__ == "__main__":
    main()
