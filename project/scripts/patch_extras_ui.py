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
    # [3,4,5]: #0,#1 'Assemble Pieces' (dark brown button with white text!), #2,#3 'Choose a Puzzle'
    mm4, cells4 = parse_ncer(ents[3][1])
    bpp4, po4, ps4, orig_pix4 = parse_ncgr_raw(ents[4][1])
    cols4 = parse_nclr(ents[5][1])
    pix_buf4 = bytearray(orig_pix4)
    for ci, txt in ((0, "Assemble Pieces"), (1, "Assemble Pieces"), (2, "Choose a Puzzle"), (3, "Choose a Puzzle")):
        cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells4[ci], pix_buf4, bpp4, mm4)
        xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
        ix0, ix1, iy0, iy1 = bx0 + 8, bx1 - 8, by0 + 5, by1 - 5
        base_pal = pal_num * 16 if bpp4 == 4 else 0
        sub_cols = cols4[base_pal:base_pal + 16]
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
        pf.write_cell_indices(cells4[ci], pix_buf4, bpp4, mm4, min_x, min_y, grid)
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


def patch_mgsel():
    raw = (DD / "MGSEL.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {}
    # [13,14,15]: COMMON_MAP (no Furigana)
    new_14, _, _, _, _, _ = pf.patch_ncgr_set(ents, 13, 14, 15, pf.COMMON_MAP, pad_top=5, pad_bot=5, max_font=12)
    repl[14] = pf.blank_cells(new_14, ents[13][1], (16, 17))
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


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PV_DIR.mkdir(parents=True, exist_ok=True)
    patch_mn_quiz()
    patch_mn_quiz_answer()
    patch_mn_puzzle()
    patch_pzl_comm()
    patch_mgsel()
    patch_mgsel_skb()
    patch_opening()


if __name__ == "__main__":
    main()
