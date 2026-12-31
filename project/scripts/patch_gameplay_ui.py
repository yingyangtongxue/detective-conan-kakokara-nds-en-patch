"""
Translate 16 core gameplay UI FARC v2 archives (100% IN-PLACE):
  - MN_ETC.bin: 7 Conan gadgets + Heiji/Shinichi deduction banners
  - MN_FOUT_SPEAK.bin: 'SPEAKING' ticker + 'Right here!' / 'Gotcha!'
  - MN_HWR.bin: Hiragana/Katakana/ABC/123 tabs + COMMON_MAP (no Furigana)
  - MN_RESULT.bin: 'Detective Rank' header + 'Next' button
  - MN_TELEPHONE.bin: 'Call Mode' header + 'CALLING...' animated bars
  - MN_FLOW_COMMON.bin: 'Done' button
  - MN_FLOW_1.bin .. MN_FLOW_6.bin: All deduction flowchart connectors (Chapters 1-6)
  - MN_PIECE.bin: 'Puzzle Piece Found!' banner
  - MN_PTN_SEL.bin: COMMON_MAP (no Furigana)
  - OUTLINE.bin: COMMON_MAP (no Furigana)
  - MN_READ_QUERY.bin: Red 'DONE' stamp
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

FONT_BOLD = r"C:\Windows\Fonts\arialnb.ttf"


def dist2(c1, c2):
    return (c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2 + (c1[2] - c2[2]) ** 2


def fit_font(text, max_w, max_sz, min_sz=7):
    for sz in range(max_sz, min_sz - 1, -1):
        f = ImageFont.truetype(FONT_BOLD, sz)
        bb = f.getbbox(text)
        if (bb[2] - bb[0]) <= max_w:
            return f, bb
    f = ImageFont.truetype(FONT_BOLD, min_sz)
    return f, f.getbbox(text)


def decode_stex(d: bytes):
    w, h = struct.unpack_from("<HH", d, 12)
    po = struct.unpack_from("<I", d, 16)[0]
    ps = struct.unpack_from("<I", d, 20)[0]
    palo = struct.unpack_from("<I", d, 24)[0]
    pals = struct.unpack_from("<I", d, 28)[0]
    pal = [((struct.unpack_from("<H", d, palo + j * 2)[0] & 31) << 3,
            ((struct.unpack_from("<H", d, palo + j * 2)[0] >> 5) & 31) << 3,
            ((struct.unpack_from("<H", d, palo + j * 2)[0] >> 10) & 31) << 3)
           for j in range(pals // 2)]
    bpp = 8 if ps == w * h else 4
    grid = [[0] * w for _ in range(h)]
    pix = d[po:po + ps]
    if bpp == 8:
        for y in range(h):
            row = y * w
            for x in range(w):
                grid[y][x] = pix[row + x]
    else:
        for y in range(h):
            row = y * (w // 2)
            for x in range(w):
                b = pix[row + (x // 2)]
                grid[y][x] = (b & 0xF) if (x % 2 == 0) else (b >> 4)
    return w, h, bpp, po, ps, pal, grid


def encode_stex(orig: bytes, bpp: int, po: int, ps: int, grid: list) -> bytes:
    h, w = len(grid), len(grid[0])
    new_pix = bytearray(ps)
    if bpp == 8:
        for y in range(h):
            row = y * w
            for x in range(w):
                new_pix[row + x] = grid[y][x] & 0xFF
    else:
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


def save_farc(name: str, orig_raw: bytes, repl: dict):
    out = pf.rebuild_farc(orig_raw, repl)
    (OUT_DIR / name).write_bytes(out)
    status = "IN-PLACE" if len(out) <= len(orig_raw) else "APPEND"
    print(f"{name:22s}: {len(orig_raw):>6d} -> {len(out):>6d} bytes ({status})")
    assert len(out) <= len(orig_raw), f"{name} exceeded original size!"


def patch_common_only(name: str, ncer_i: int, ncgr_i: int, nclr_i: int):
    raw = (DD / name).read_bytes()
    _, ents, _ = parse_farc(raw)
    new_g, _, _, _, _, _ = pf.patch_ncgr_set(ents, ncer_i, ncgr_i, nclr_i, pf.COMMON_MAP, pad_top=5, pad_bot=5, max_font=12)
    new_g = pf.blank_cells(new_g, ents[ncer_i][1], (16, 17))
    save_farc(name, raw, {ncgr_i: new_g})


def patch_mn_etc():
    """Translate 7 Conan gadgets + Heiji/Shinichi deduction cards in MN_ETC.bin."""
    raw = (DD / "MN_ETC.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    CARDS = {
        (4, 5, 6):   "Stun-Gun Watch",
        (8, 9, 10):  "Turbo Skateboard",
        (12, 13, 14): "Elastic Suspenders",
        (16, 17, 18): "Tracking Glasses",
        (20, 21, 22): "Voice Bowtie",
        (24, 25, 26): "Detective Badge",
        (28, 29, 30): "Cell Phone",
        (32, 33, 34): "I've got it all!",
        (36, 37, 38): "No doubt about it!",
    }
    repl = {}
    for (ncer_i, ncgr_i, nclr_i), label in CARDS.items():
        mm, cells = parse_ncer(ents[ncer_i][1])
        bpp, po, ps, orig_pix = parse_ncgr_raw(ents[ncgr_i][1])
        cols = parse_nclr(ents[nclr_i][1])
        pix_buf = bytearray(orig_pix)
        cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells[0], pix_buf, bpp, mm)
        xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)

        # Bottom black label strip: y = by1-19 .. by1-5 (inside the border frame)
        sy0 = by1 - 24 if ncgr_i == 9 else by1 - 18
        sy1 = by1 - 5
        sx0, sx1 = bx0 + 5, bx1 - 5

        base_pal = pal_num * 16 if bpp == 4 else 0
        pal_len = 16 if bpp == 4 else len(cols)
        sub_cols = cols[base_pal:base_pal + pal_len]
        blk_i = min(range(1, len(sub_cols)), key=lambda i: sum(sub_cols[i]))
        wht_i = min(range(1, len(sub_cols)), key=lambda i: dist2(sub_cols[i], (248, 248, 248)))

        for y in range(sy0, sy1 + 1):
            for x in range(sx0, sx1 + 1):
                grid[y][x] = blk_i

        f, bb = fit_font(label, max_w=(sx1 - sx0 - 4), max_sz=12, min_sz=8)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = sx0 + (sx1 - sx0 + 1 - tw) // 2 - bb[0]
        ty = sy0 + (sy1 - sy0 + 1 - th) // 2 - bb[1]
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).text((tx, ty), label, font=f, fill=255)
        for y in range(sy0, sy1 + 1):
            for x in range(sx0, sx1 + 1):
                if mask.getpixel((x, y)) > 110:
                    grid[y][x] = wht_i

        pf.write_cell_indices(cells[0], pix_buf, bpp, mm, min_x, min_y, grid)
        if ncgr_i == 5:
            pf.save_preview(cells, bytes(pix_buf), bpp, cols, mm, "en_MN_ETC_watch.png")
        new_g = bytearray(ents[ncgr_i][1])
        new_g[po:po + ps] = pix_buf
        repl[ncgr_i] = bytes(new_g)
    save_farc("MN_ETC.bin", raw, repl)


def patch_mn_fout_speak():
    """Translate '発言中' ticker + 'ここだ！' / 'ここや！' in MN_FOUT_SPEAK.bin."""
    raw = (DD / "MN_FOUT_SPEAK.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {}

    # 1. [1,2,3] cell #0: '発言中' scrolling blue banner -> 'SPEAKING   SPEAKING   SPEAKING'
    mm, cells = parse_ncer(ents[1][1])
    bpp, po, ps, orig_pix = parse_ncgr_raw(ents[2][1])
    cols = parse_nclr(ents[3][1])
    pix_buf = bytearray(orig_pix)
    cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells[0], pix_buf, bpp, mm)
    base_pal = pal_num * 16 if bpp == 4 else 0
    sub_cols = cols[base_pal:base_pal + (16 if bpp == 4 else len(cols))]
    # Clear bright cyan/white text pixels inside the middle horizontal strip
    bg_i = Counter(grid[ch // 2][x] for x in range(cw) if grid[ch // 2][x] != 0).most_common(1)[0][0]
    wht_i = min(range(1, len(sub_cols)), key=lambda i: dist2(sub_cols[i], (248, 248, 248)))
    for y in range(2, ch - 2):
        for x in range(cw):
            if grid[y][x] != 0:
                grid[y][x] = bg_i
    txt = "SPEAKING      SPEAKING      SPEAKING"
    f, bb = fit_font(txt, max_w=cw - 8, max_sz=10, min_sz=7)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = (cw - tw) // 2 - bb[0]
    ty = (ch - th) // 2 - bb[1]
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).text((tx, ty), txt, font=f, fill=255)
    for y in range(2, ch - 2):
        for x in range(cw):
            if mask.getpixel((x, y)) > 110:
                grid[y][x] = wht_i
    pf.write_cell_indices(cells[0], pix_buf, bpp, mm, min_x, min_y, grid)
    new_2 = bytearray(ents[2][1])
    new_2[po:po + ps] = pix_buf
    repl[2] = bytes(new_2)

    # 2. [13,14,15] cells #0 ('ここだ！') & #1 ('ここや！') share left-half OAM tiles -> use 'Gotcha!' on both
    mm14, cells14 = parse_ncer(ents[13][1])
    bpp14, po14, ps14, orig_pix14 = parse_ncgr_raw(ents[14][1])
    cols14 = parse_nclr(ents[15][1])
    pix_buf14 = bytearray(orig_pix14)
    for ci, lbl in ((0, "Gotcha!"), (1, "Gotcha!")):
        cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells14[ci], pix_buf14, bpp14, mm14)
        base_pal = pal_num * 16 if bpp14 == 4 else 0
        sub_cols = cols14[base_pal:base_pal + (16 if bpp14 == 4 else len(cols14))]
        blk_i = min(range(1, len(sub_cols)), key=lambda i: sum(sub_cols[i]))
        wht_i = min(range(1, len(sub_cols)), key=lambda i: dist2(sub_cols[i], (248, 248, 248)))
        # Clear bright text pixels inside burst (replace with black burst interior)
        for y in range(ch):
            for x in range(cw):
                idx = grid[y][x]
                if idx != 0 and sum(sub_cols[idx]) > 180:
                    grid[y][x] = blk_i
        f, bb = fit_font(lbl, max_w=cw - 24, max_sz=16, min_sz=10)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (cw - tw) // 2 - bb[0]
        ty = (ch - th) // 2 - bb[1]
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).text((tx, ty), lbl, font=f, fill=255)
        for y in range(ch):
            for x in range(cw):
                if mask.getpixel((x, y)) > 110:
                    grid[y][x] = wht_i
        pf.write_cell_indices(cells14[ci], pix_buf14, bpp14, mm14, min_x, min_y, grid)
    pf.save_preview(cells14, bytes(pix_buf14), bpp14, cols14, mm14, "en_MN_FOUT_SPEAK.png")
    new_14 = bytearray(ents[14][1])
    new_14[po14:po14 + ps14] = pix_buf14
    repl[14] = bytes(new_14)

    save_farc("MN_FOUT_SPEAK.bin", raw, repl)


def patch_mn_hwr():
    """Translate MN_HWR.bin: Hiragana/Katakana/ABC/123 tabs + COMMON_MAP (no Furigana)."""
    raw = (DD / "MN_HWR.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    tab_map = {0: "Hiragana", 1: "Katakana", 2: "ABC", 3: "123"}
    new_10, _, _, _, _, _ = pf.patch_ncgr_set(ents, 9, 10, 11, tab_map, pad_top=4, pad_bot=8, max_font=11)
    new_18, _, _, _, _, _ = pf.patch_ncgr_set(ents, 17, 18, 19, pf.COMMON_MAP, pad_top=5, pad_bot=5, max_font=12)
    new_18 = pf.blank_cells(new_18, ents[17][1], (16, 17))
    save_farc("MN_HWR.bin", raw, {10: new_10, 18: new_18})


def patch_mn_result():
    """Translate MN_RESULT.bin: '探偵ランク' -> 'Detective Rank', 'すすむ' -> 'Next'."""
    raw = (DD / "MN_RESULT.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {}

    # [0] STEX 256x32: '探偵ランク' in top-left blue header bar (x=4..120, y=2..18)
    w, h, bpp, po, ps, pal, grid = decode_stex(ents[0][1])
    # Find bar background (mid blue-gray) and white/black text colors
    bg_i = Counter(grid[y][x] for y in range(4, 15) for x in range(85, 118)).most_common(1)[0][0]
    wht_i = min(range(1, len(pal)), key=lambda i: dist2(pal[i], (248, 248, 248)))
    blk_i = min(range(1, len(pal)), key=lambda i: dist2(pal[i], (0, 0, 0)))
    for y in range(3, 16):
        for x in range(4, 118):
            grid[y][x] = bg_i
    f, bb = fit_font("Detective Rank", max_w=108, max_sz=12, min_sz=9)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = 8 - bb[0]
    ty = 3 + (13 - th) // 2 - bb[1]
    om = Image.new("L", (w, h), 0)
    fm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(om).text((tx, ty), "Detective Rank", font=f, fill=255, stroke_width=1, stroke_fill=255)
    ImageDraw.Draw(fm).text((tx, ty), "Detective Rank", font=f, fill=255)
    for y in range(3, 16):
        for x in range(4, 118):
            if fm.getpixel((x, y)) > 110:
                grid[y][x] = wht_i
            elif om.getpixel((x, y)) > 90:
                grid[y][x] = blk_i
    repl[0] = encode_stex(ents[0][1], bpp, po, ps, grid)

    # [8,9,10] cells #0, #1: 'すすむ' -> 'Next'
    new_9, _, _, _, _, _ = pf.patch_ncgr_set(ents, 8, 9, 10, {0: "Next", 1: "Next"}, pad_top=5, pad_bot=5, max_font=12)
    repl[9] = new_9
    save_farc("MN_RESULT.bin", raw, repl)


def patch_mn_telephone():
    """Translate MN_TELEPHONE.bin: '通信モード' -> 'Call Mode' and 'ツウシンチュウ...' -> 'CALLING...'."""
    raw = (DD / "MN_TELEPHONE.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    repl = {}

    # 1. [1,2,3] cell #0: '通信モード' -> 'Call Mode'
    mm2, cells2 = parse_ncer(ents[1][1])
    bpp2, po2, ps2, orig_pix2 = parse_ncgr_raw(ents[2][1])
    cols2 = parse_nclr(ents[3][1])
    pix_buf2 = bytearray(orig_pix2)
    cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells2[0], pix_buf2, bpp2, mm2)
    base_pal = pal_num * 16 if bpp2 == 4 else 0
    sub_cols = cols2[base_pal:base_pal + (16 if bpp2 == 4 else len(cols2))]
    # Center pill box is roughly x=60..196, y=4..18
    bg_i = Counter(grid[y][x] for y in range(6, 16) for x in range(70, 90)).most_common(1)[0][0]
    fg_i = max(range(1, len(sub_cols)), key=lambda i: sub_cols[i][1])  # bright mint green
    for y in range(5, 17):
        for x in range(68, 188):
            grid[y][x] = bg_i
    f, bb = fit_font("Call Mode", max_w=110, max_sz=12, min_sz=9)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = 68 + (120 - tw) // 2 - bb[0]
    ty = 5 + (12 - th) // 2 - bb[1]
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).text((tx, ty), "Call Mode", font=f, fill=255)
    for y in range(5, 17):
        for x in range(68, 188):
            if mask.getpixel((x, y)) > 110:
                grid[y][x] = fg_i
    pf.write_cell_indices(cells2[0], pix_buf2, bpp2, mm2, min_x, min_y, grid)
    new_2 = bytearray(ents[2][1])
    new_2[po2:po2 + ps2] = pix_buf2
    repl[2] = bytes(new_2)

    # 2. [9,10,11] cells #1..4 (orange) and #7..10 (yellow): 'CALLING' .. 'CALLING...'
    call_map = {
        1: ("CALLING", 46, 46), 2: ("CALLING.", 46, 46), 3: ("CALLING..", 46, 46), 4: ("CALLING...", 46, 46),
        7: ("CALLING", 46, 46), 8: ("CALLING.", 46, 46), 9: ("CALLING..", 46, 46), 10: ("CALLING...", 46, 46),
    }
    mm10, cells10 = parse_ncer(ents[9][1])
    bpp10, po10, ps10, orig_pix10 = parse_ncgr_raw(ents[10][1])
    cols10 = parse_nclr(ents[11][1])
    pix_buf10 = bytearray(orig_pix10)
    for ci, (txt, pl, pr) in call_map.items():
        cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells10[ci], pix_buf10, bpp10, mm10)
        base_pal = pal_num * 16 if bpp10 == 4 else 0
        sub_cols = cols10[base_pal:base_pal + (16 if bpp10 == 4 else len(cols10))]
        xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
        bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
        ix0, ix1, iy0, iy1 = bx0 + pl, bx1 - pr, by0 + 4, by1 - 4
        bg_i = Counter(grid[y][x] for y in range(iy0, iy1 + 1) for x in range(ix0, ix1 + 1)).most_common(1)[0][0]
        # Brightest color in palette for crisp glowing text
        fg_i = max(range(1, len(sub_cols)), key=lambda i: sum(sub_cols[i]))
        for y in range(iy0, iy1 + 1):
            for x in range(ix0, ix1 + 1):
                grid[y][x] = bg_i
        f, bb = fit_font(txt, max_w=ix1 - ix0 - 4, max_sz=12, min_sz=8)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = ix0 + (ix1 - ix0 + 1 - tw) // 2 - bb[0]
        ty = iy0 + (iy1 - iy0 + 1 - th) // 2 - bb[1]
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).text((tx, ty), txt, font=f, fill=255)
        for y in range(iy0, iy1 + 1):
            for x in range(ix0, ix1 + 1):
                if mask.getpixel((x, y)) > 110:
                    grid[y][x] = fg_i
        pf.write_cell_indices(cells10[ci], pix_buf10, bpp10, mm10, min_x, min_y, grid)
    new_10 = bytearray(ents[10][1])
    new_10[po10:po10 + ps10] = pix_buf10
    repl[10] = bytes(new_10)

    save_farc("MN_TELEPHONE.bin", raw, repl)


def patch_mn_flows():
    """Translate MN_FLOW_COMMON.bin ('Done') and all 6 chapter flowcharts MN_FLOW_1..6.bin."""
    # MN_FLOW_COMMON.bin [13,14,15] #0,#1: '終わる' -> 'Done'
    raw_c = (DD / "MN_FLOW_COMMON.bin").read_bytes()
    _, ents_c, _ = parse_farc(raw_c)
    new_14, _, _, _, _, _ = pf.patch_ncgr_set(ents_c, 13, 14, 15, {0: "Done", 1: "Done"}, pad_top=5, pad_bot=5, max_font=12)
    save_farc("MN_FLOW_COMMON.bin", raw_c, {14: new_14})

    # Chapter flowcharts [1,2,3] — horizontal brown pills & a few vertical pills
    FLOW_MAPS = {
        "MN_FLOW_1.bin": {
            0: "Witness", 1: "Tamper", 2: "Alibi", 3: "Trick",
            4: "Murder", 5: "Weakness", 7: "Suspect",
        },
        "MN_FLOW_2.bin": {
            0: "Alibi", 1: "Drugged", 2: "Fake Alibi", 3: "Motive", 4: "Murder",
        },
        "MN_FLOW_3.bin": {
            0: "Abduct", 1: "Planned", 2: "Cover-up", 3: "Escape",
            4: "Suspect", 5: "Culprit", 7: "Tamper", 8: "Spray",
            9: ("SAME", True),   # vertical bar: 同一人物
        },
        "MN_FLOW_4.bin": {
            1: "Suspect", 2: "Combine", 3: "Trick", 4: "Used",
            5: "Escape", 6: "Lock",
            8: ("KILL", True),   # vertical bar: 殺害
            9: ("CTRL", True),   # vertical bar: 操作
        },
        "MN_FLOW_5.bin": {
            0: "Inhale", 1: "No Chance", 2: "Tamper", 3: "Setup",
            4: "Murder", 5: "Motive",
        },
        "MN_FLOW_6.bin": {
            0: "Same One", 1: "Swap", 2: "Control", 3: "Proof",
            4: "Killed", 5: "Obtain",
        },
    }

    for fn, cmap in FLOW_MAPS.items():
        raw = (DD / fn).read_bytes()
        _, ents, _ = parse_farc(raw)
        mm, cells = parse_ncer(ents[1][1])
        bpp, po, ps, orig_pix = parse_ncgr_raw(ents[2][1])
        cols = parse_nclr(ents[3][1])
        pix_buf = bytearray(orig_pix)

        for ci, spec in cmap.items():
            is_vert = isinstance(spec, tuple)
            txt = spec[0] if is_vert else spec
            cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells[ci], pix_buf, bpp, mm)
            xs = [x for y in range(ch) for x in range(cw) if grid[y][x] != 0]
            ys = [y for y in range(ch) for x in range(cw) if grid[y][x] != 0]
            bx0, bx1, by0, by1 = min(xs), max(xs), min(ys), max(ys)
            ix0, ix1, iy0, iy1 = bx0 + 2, bx1 - 2, by0 + 2, by1 - 2
            base_pal = pal_num * 16 if bpp == 4 else 0
            sub_cols = cols[base_pal:base_pal + (16 if bpp == 4 else len(cols))]
            bg_i = Counter(grid[y][x] for y in range(iy0, iy1 + 1) for x in range(ix0, ix1 + 1)).most_common(1)[0][0]
            wht_i = min(range(1, len(sub_cols)), key=lambda i: dist2(sub_cols[i], (248, 248, 248)))
            for y in range(iy0, iy1 + 1):
                for x in range(ix0, ix1 + 1):
                    grid[y][x] = bg_i

            mask = Image.new("L", (cw, ch), 0)
            dr = ImageDraw.Draw(mask)
            if is_vert:
                # Stack letters vertically inside narrow tall bar
                f = ImageFont.truetype(FONT_BOLD, 10)
                step_y = (iy1 - iy0 + 1) // len(txt)
                for k, ch_ in enumerate(txt):
                    bb = f.getbbox(ch_)
                    tw, th = bb[2] - bb[0], bb[3] - bb[1]
                    tx = ix0 + (ix1 - ix0 + 1 - tw) // 2 - bb[0]
                    ty = iy0 + k * step_y + (step_y - th) // 2 - bb[1]
                    dr.text((tx, ty), ch_, font=f, fill=255)
            else:
                f, bb = fit_font(txt, max_w=ix1 - ix0 - 2, max_sz=11, min_sz=7)
                tw, th = bb[2] - bb[0], bb[3] - bb[1]
                tx = ix0 + (ix1 - ix0 + 1 - tw) // 2 - bb[0]
                ty = iy0 + (iy1 - iy0 + 1 - th) // 2 - bb[1]
                dr.text((tx, ty), txt, font=f, fill=255)

            for y in range(iy0, iy1 + 1):
                for x in range(ix0, ix1 + 1):
                    if mask.getpixel((x, y)) > 110:
                        grid[y][x] = wht_i
            pf.write_cell_indices(cells[ci], pix_buf, bpp, mm, min_x, min_y, grid)

        if fn == "MN_FLOW_1.bin":
            pf.save_preview(cells, bytes(pix_buf), bpp, cols, mm, "en_MN_FLOW_1.png")
        new_2 = bytearray(ents[2][1])
        new_2[po:po + ps] = pix_buf
        save_farc(fn, raw, {2: bytes(new_2)})


def patch_mn_piece():
    """Translate MN_PIECE.bin[0] STEX 256x32: 'パズルピースゲット！' -> 'Puzzle Piece Found!'."""
    raw = (DD / "MN_PIECE.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    w, h, bpp, po, ps, pal, grid = decode_stex(ents[0][1])
    # Text sits at x=46..182, y=6..20 (after puzzle piece icon on left, before counter on right)
    bg_i = Counter(grid[y][x] for y in range(6, 20) for x in range(180, 204)).most_common(1)[0][0]
    ylw_i = min(range(1, len(pal)), key=lambda i: dist2(pal[i], (248, 224, 32)))
    for y in range(5, 20):
        for x in range(46, 184):
            grid[y][x] = bg_i
    f, bb = fit_font("Puzzle Piece Found!", max_w=134, max_sz=13, min_sz=9)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = 48 + (134 - tw) // 2 - bb[0]
    ty = 5 + (15 - th) // 2 - bb[1]
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).text((tx, ty), "Puzzle Piece Found!", font=f, fill=255)
    for y in range(5, 20):
        for x in range(46, 184):
            if mask.getpixel((x, y)) > 110:
                grid[y][x] = ylw_i
    save_farc("MN_PIECE.bin", raw, {0: encode_stex(ents[0][1], bpp, po, ps, grid)})


def patch_red_stamp_cell(ents, ncer_i, ncgr_i, nclr_i, cell_i):
    """Replace Japanese red '済' stamp with crisp red 'DONE' stamp."""
    mm, cells = parse_ncer(ents[ncer_i][1])
    bpp, po, ps, orig_pix = parse_ncgr_raw(ents[ncgr_i][1])
    cols = parse_nclr(ents[nclr_i][1])
    pix_buf = bytearray(orig_pix)
    cw, ch, min_x, min_y, grid, pal_num = pf.extract_cell_indices(cells[cell_i], pix_buf, bpp, mm)
    base_pal = pal_num * 16 if bpp == 4 else 0
    sub_cols = cols[base_pal:base_pal + (16 if bpp == 4 else len(cols))]
    red_i = max(range(1, len(sub_cols)), key=lambda i: sub_cols[i][0] - sub_cols[i][1])
    for y in range(ch):
        for x in range(cw):
            grid[y][x] = 0
    f, bb = fit_font("DONE", max_w=cw - 4, max_sz=11, min_sz=7)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = (cw - tw) // 2 - bb[0]
    ty = (ch - th) // 2 - bb[1]
    mask = Image.new("L", (cw, ch), 0)
    ImageDraw.Draw(mask).text((tx, ty), "DONE", font=f, fill=255)
    for y in range(ch):
        for x in range(cw):
            if mask.getpixel((x, y)) > 110:
                grid[y][x] = red_i
    pf.write_cell_indices(cells[cell_i], pix_buf, bpp, mm, min_x, min_y, grid)
    new_g = bytearray(ents[ncgr_i][1])
    new_g[po:po + ps] = pix_buf
    return bytes(new_g)


def patch_mn_read_query():
    raw = (DD / "MN_READ_QUERY.bin").read_bytes()
    _, ents, _ = parse_farc(raw)
    new_5 = patch_red_stamp_cell(ents, 4, 5, 6, 2)
    save_farc("MN_READ_QUERY.bin", raw, {5: new_5})


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PV_DIR.mkdir(parents=True, exist_ok=True)
    patch_mn_etc()
    patch_mn_fout_speak()
    patch_mn_hwr()
    patch_mn_result()
    patch_mn_telephone()
    patch_mn_flows()
    patch_mn_piece()
    patch_common_only("MN_PTN_SEL.bin", 1, 2, 3)
    patch_common_only("OUTLINE.bin", 16, 17, 18)
    patch_mn_read_query()


if __name__ == "__main__":
    main()
