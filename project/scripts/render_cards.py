"""
Translate all 236 keyword/talk card sprites (64x128 8bpp linear ospr/STEX):
  - ho_ci_001..202 (61 character portrait cards — Talk menu & People tab)
  - ho_pr_001..098 (98 evidence cards — Proof tab)
  - ho_te_001..077 (77 testimony cards — Quotes tab)
Also translates the alternate bottom label on ho_ci_124 ('浮気相手の美人' -> 'Other Woman').
All 000 cards ('？？？') are left untouched.
"""
import pathlib, struct, sys
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp, patch_farc_ui as pf
from PIL import Image, ImageDraw, ImageFont

BASE   = pathlib.Path(__file__).resolve().parent.parent
SD     = BASE / "original" / "data" / "sprite"
G2_IN  = BASE / "original" / "data" / "g2pk"
OUT    = BASE / "output" / "sprite"
G2_OUT = BASE / "output" / "g2pk"
FONT   = r"C:\Windows\Fonts\arialnb.ttf"   # Arial Narrow Bold

# ── 1. Character cards (ho_ci_NNN_sp.ospr) ───────────────────────────────────
CI_LABELS = {
    1: "Conan Edogawa", 2: "Ran Mouri", 3: "Kogoro Mouri", 4: "Dr. Agasa",
    5: "Detective Boys", 6: "Genta Kojima", 7: "Mitsuhiko", 8: "Ayumi Yoshida",
    9: "Ai Haibara", 10: "Conan &\nKogoro", 11: "Heiji Hattori", 12: "Kazuha Toyama",
    13: "Sonoko Suzuki", 14: "Conan &\nSonoko", 15: "Juzo Megure", 16: "Wataru Takagi",
    17: "Miwako Sato", 18: "N. Shiratori", 19: "Kaitou Kid", 20: "Kamen Yaiba",
    21: "Dark Figure", 22: "Shinichi Kudo", 23: "Eri Kisaki", 24: "Ginzo Nakamori",
    100: "Mifuyu Owada", 101: "Ichiro Owada", 102: "Kenta Owada", 103: "Tetsu Sugizaki",
    104: "Chie Shimizu", 105: "S. Naruzawa", 106: "Yuto Tokoro", 107: "Yukiko Mishima",
    108: "K. Wataya", 109: "Toko Yagi", 110: "Toru Sasaki", 111: "E. Kasahara",
    112: "Kimiko Arai", 113: "M. Obata", 114: "Madam Edano", 115: "Daijiro Arai",
    116: "Soko Yamanishi", 117: "N. Yamanishi", 118: "Rin Suzumura", 119: "S. Kunimatsu",
    120: "Mamoru Meguro", 121: "Takashi Himuro", 122: "M. Takanashi", 123: "Akie Goto",
    124: "N. Makihara", 125: "Saori Ezaki", 126: "Kimie Yano", 127: "T. Kosaka",
    128: "Sayaka Kikuchi", 129: "J. Yagishita", 130: "A. Harushiro",
    150: "Azrael\nSou", 151: "M. Minegishi", 152: "Takashi Mizuno",
    200: "Y. Akamine", 201: "T. Shimura", 202: "Police Officer",
}

# Cards whose JP original had a 2-line label rising above y=70 (into y=58..69)
CI_TWO_LINE_ORIG = {10, 14, 150}

# ── 2. Proof / Evidence cards (ho_pr_NNN_sp.ospr) ────────────────────────────
PR_LABELS = {
    1: "Skylight", 2: "Coffee\nCup", 3: "Pamphlet", 4: "Kid's\nNotice",
    5: "Cell Phone", 6: "Long Rope", 7: "Time of\nDeath", 8: "Matching\nKimono",
    9: "Broken\nFlowerpot", 10: "Owada's\nWill", 11: "Blank\nFax", 12: "Laptop\nPC",
    13: "Kimono\non Rack", 14: "Sugizaki's\nGloves", 15: "Owada's\nHabit", 16: "Stained\nKimono",
    17: "Dead\nSpider", 18: "Discarded\nJoint", 19: "Ichiro's\nDummy", 20: "Kogoro's\nTryst",
    21: "Doorbell", 22: "Kogoro's\nClass", 23: "Sonoko's\nStrap", 24: "Sonoko's\nHeart?",
    25: "Kimiko's\nNotebook", 26: "Blunt\nWeapon", 27: "Yukiko's\nStrap", 28: "Yukiko's\nSocks",
    29: "Dropped\nTile", 30: "Late Husband", 31: "Blackjack", 32: "Time\nDifference",
    33: "Fallen\nKnight", 34: "Sword", 35: "Odd Bloodstain", 36: "Remote",
    37: "Luxury Bag", 38: "Time of Death", 39: "Cause of Death", 40: "Skylight",
    41: "Iron Demon", 42: "Kimiko's\nNotebook", 43: "Iron Wall", 44: "Prism\nSand",
    45: "Intact Safe", 46: "Tokoro's\nOdd Death", 47: "Oxygen Tank", 48: "Tank\nNozzle",
    49: "Store Bag", 50: "Receipt", 51: "Sixth\nO2 Tank", 52: "Spray Bottle",
    53: "Meguro's\nCall Log", 54: "Naruzawa's\nTeaching", 55: "Noriko's\nCase File", 56: "Wiretap",
    57: "Opened\nEmail", 58: "Do Not\nDisturb", 59: "Himuro's\nRadio", 60: "Homemade\nSprayer",
    61: "Safe Box Key", 62: "Cassette\nTape", 63: "Noriko &\nHimuro Photo", 64: "Long Pole",
    65: "Idea\nNotebook", 66: "Shared\nBirthday", 67: "Proof of\nIdentity", 68: "Damaged\nBody",
    69: "Mifuyu's Chart", 70: "Letter from\nRan Mouri", 71: "Letter from\nAi Haibara", 72: "Letter from\nKaitou Kid",
    73: "Letter from\nDet. Boys", 74: "Letter from\nEri Kisaki", 75: "Letter from\nSonoko", 76: "Letter from\nKazuha",
    77: "Letter from\nTakagi", 78: "Letter from\nHeiji", 79: "Letter from\nAkamine", 80: "Letter from\nAkie Goto",
    81: "Autopsy\nConsent", 82: "Nitrogen\nAsphyxia", 83: "Skate\nKing", 84: "Det. Pen",
    85: "Det. Boys'\nCode", 86: "Cassette\nTape", 87: "Naruzawa's\nFile", 88: "Portable\nPlayer",
    89: "Plastic\nBottle", 90: "Stairwell\nFootprints", 91: "Smoke\nSmell", 92: "Wobbly\nSofa",
    93: "Window &\nLock Marks", 94: "Rope Ladder", 95: "Exit Door\nKey", 96: "Large\nDuffel Bag",
    97: "Glowing Collar", 98: "Window\nEscape",
}

PR_TWO_LINE_ORIG = {
    2, 3, 4, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
    25, 26, 27, 28, 29, 31, 32, 33, 42, 44, 46, 48, 51, 53, 55, 57, 58, 59, 60,
    62, 63, 65, 66, 67, 68, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82,
    83, 85, 86, 87, 88, 89, 90, 91, 92, 93, 95, 96, 98,
}

# ── 3. Testimony / Quotes cards (ho_te_NNN_sp.ospr) ──────────────────────────
TE_LABELS = {
    1: "Two Noises", 2: "5 PM Meeting", 3: "Sugizaki's\nStruggles", 4: "Shimizu's\nAlibi",
    5: "Call to\nKenta", 6: "Reception\nSculpture", 7: "Office\nKimono Stain", 8: "Mahjong Date",
    9: "Kogoro's\nGoal?", 10: "Kogoro's\nAlibi", 11: "Yukiko's\nAlibi", 12: "Tokoro's\nAlibi",
    13: "Wataya's\nAlibi", 14: "Kogoro &\nYukiko's Phone", 15: "Tokoro's\nMotive?", 16: "Wataya's\nMotive?",
    17: "Yukiko Gets\nCold?", 18: "Wataya's Deal", 19: "Naruzawa's ID", 20: "Treasured\nStrap",
    21: "Sleeping\nKogoro", 22: "Before He\nSlept", 23: "Peer Mastermind", 24: "Gunshot",
    25: "Kosaka's\nAlibi", 26: "Skylight Ctrl", 27: "Bag Owner", 28: "Arai's Call",
    29: "Cash Cow", 30: "Obata's Hobby", 31: "Glittering\nTrace", 32: "Path to Roof",
    33: "Sou's Trick", 34: "Edano\nBerated", 35: "Sou &\nKimiko", 36: "Edano's Motive",
    37: "Mind Trick", 38: "Why Target\nTokoro?", 39: "Tokoro's Death", 40: "Rin's Moves",
    41: "Sleepyhead\nTokoro", 42: "Meguro's Moves", 43: "A Changed\nAkamine", 44: "Suzumura &\nKunimatsu",
    45: "Kunimatsu", 46: "Meguro &\nTokoro", 47: "Suzumura &\nTokoro", 48: "Harushiro",
    49: "Hypoxia\nMechanism", 50: "Lab Noise", 51: "Why Himuro\nMoved", 52: "Himuro's Home",
    53: "Handwriting\nResult", 54: "Crash Details", 55: "Mifuyu's\nRecords", 56: "Mifuyu's\nInjuries",
    57: "Dentist &\nMifuyu", 58: "Father & Son", 59: "Sonoko's Trust", 60: "Handshake\nw/ Akamine",
    61: "Ran's Love\nFortune", 62: "Detective's\nCreed", 63: "Haibara's\nKindness", 64: "Gift for\nKazuha",
    65: "Sharp Akamine?", 66: "Skyscraper of\nVanity", 67: "Blue Jewel\nRondo", 68: "Where's\nHaibara?",
    69: "Genta's Chase", 70: "Rooftop\nWitness", 71: "Rolling\nBucket", 72: "Soundproofing",
    73: "Rushing\nIntruder", 74: "Back and\nForth", 75: "Floor Wax", 76: "Bad Singer",
    77: "Window Lock",
}

TE_TWO_LINE_ORIG = {
    3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14, 15, 16, 17, 20, 21, 22, 25, 31, 34, 35,
    38, 41, 43, 44, 46, 47, 49, 51, 53, 55, 56, 60, 61, 62, 63, 64, 66, 67, 68,
    69, 70, 71, 73, 74,
}


def bgr555(c):
    return ((c & 0x1f) << 3, ((c >> 5) & 0x1f) << 3, ((c >> 10) & 0x1f) << 3)


def dist2(c1, c2):
    return (c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2 + (c1[2] - c2[2]) ** 2


def render_strip(px: bytearray, w: int, pal_rgb: list, label: str, y0: int, y1: int, x0: int = 4, x1: int = 59):
    """Fill [x0..x1, y0..y1] with dark brown bar color and draw crisp white centered text."""
    # Find darkest non-zero color (bar bg) and brightest color (white text) in palette
    bg_i = min(range(1, len(pal_rgb)), key=lambda i: dist2(pal_rgb[i], (24, 8, 0)))
    fg_i = max(range(1, len(pal_rgb)), key=lambda i: sum(pal_rgb[i]))

    for y in range(y0, y1 + 1):
        row = y * w
        for x in range(x0, x1 + 1):
            px[row + x] = bg_i

    lines = label.split("\n")
    avail_w = (x1 - x0 + 1) - 2
    avail_h = (y1 - y0 + 1)

    if len(lines) == 1:
        text = lines[0]
        for fsz in (11, 10, 9, 8, 7):
            font = ImageFont.truetype(FONT, fsz)
            bb = font.getbbox(text)
            if (bb[2] - bb[0]) <= avail_w and (bb[3] - bb[1]) <= avail_h - 1:
                break
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = x0 + ((x1 - x0 + 1) - tw) // 2 - bb[0]
        ty = y0 + (avail_h - th) // 2 - bb[1]
        mask = Image.new("L", (w, 128), 0)
        ImageDraw.Draw(mask).text((tx, ty), text, font=font, fill=255)
    else:
        # 2 lines
        for fsz in (10, 9, 8, 7):
            font = ImageFont.truetype(FONT, fsz)
            bbs = [font.getbbox(ln) for ln in lines]
            max_w = max(b[2] - b[0] for b in bbs)
            tot_h = sum(b[3] - b[1] for b in bbs) + 2
            if max_w <= avail_w and tot_h <= avail_h:
                break
        mask = Image.new("L", (w, 128), 0)
        draw = ImageDraw.Draw(mask)
        cur_y = y0 + max(0, (avail_h - tot_h) // 2)
        for ln, bb in zip(lines, bbs):
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            tx = x0 + ((x1 - x0 + 1) - tw) // 2 - bb[0]
            draw.text((tx, cur_y - bb[1]), ln, font=font, fill=255)
            cur_y += th + 2

    for y in range(y0, y1 + 1):
        row = y * w
        for x in range(x0, x1 + 1):
            if mask.getpixel((x, y)) > 110:
                px[row + x] = fg_i


def patch_card(fn: str, label: str, two_line_orig: bool, bottom_label: str = None):
    raw = (SD / fn).read_bytes()
    dec = bytearray(extract_scp.decompress_lz11(raw))
    so = dec.find(b"STEX")
    w, h = struct.unpack_from("<HH", dec, so + 12)
    pixoff = so + struct.unpack_from("<I", dec, so + 16)[0]
    pixsz  = struct.unpack_from("<I", dec, so + 20)[0]
    paloff = so + struct.unpack_from("<I", dec, so + 24)[0]
    palsz  = struct.unpack_from("<I", dec, so + 28)[0]
    assert w == 64 and h == 128 and pixsz == 8192, (fn, w, h, pixsz)
    pal_rgb = [bgr555(struct.unpack_from("<H", dec, paloff + j * 2)[0]) for j in range(palsz // 2)]
    px = bytearray(dec[pixoff:pixoff + pixsz])

    # Main label bar: y=70..82 for 1-line originals; y=58..82 when JP rose above y=70
    y0 = 58 if (two_line_orig or "\n" in label) else 70
    render_strip(px, w, pal_rgb, label, y0=y0, y1=82, x0=4, x1=59)

    if bottom_label:
        # ho_ci_124 alternate label at y=96..114
        render_strip(px, w, pal_rgb, bottom_label, y0=96, y1=114, x0=4, x1=59)

    dec[pixoff:pixoff + pixsz] = px
    recomp = extract_scp.recompress(bytes(dec), raw)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / fn).write_bytes(recomp)


def render_strip_grid(grid: list, cw: int, ch: int, pal_rgb: list, label: str, y0: int, y1: int, x0: int = 5, x1: int = 58):
    """Fill [x0..x1, y0..y1] in a 2D index grid with dark brown bar color and crisp white text."""
    bg_i = min(range(1, len(pal_rgb)), key=lambda i: dist2(pal_rgb[i], (24, 16, 8)))
    fg_i = max(range(1, len(pal_rgb)), key=lambda i: sum(pal_rgb[i]))

    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            grid[y][x] = bg_i

    lines = label.split("\n")
    avail_w = (x1 - x0 + 1) - 2
    avail_h = (y1 - y0 + 1)

    if len(lines) == 1:
        text = lines[0]
        for fsz in (11, 10, 9, 8, 7):
            font = ImageFont.truetype(FONT, fsz)
            bb = font.getbbox(text)
            if (bb[2] - bb[0]) <= avail_w and (bb[3] - bb[1]) <= avail_h - 1:
                break
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = x0 + ((x1 - x0 + 1) - tw) // 2 - bb[0]
        ty = y0 + (avail_h - th) // 2 - bb[1]
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).text((tx, ty), text, font=font, fill=255)
    else:
        for fsz in (10, 9, 8, 7):
            font = ImageFont.truetype(FONT, fsz)
            bbs = [font.getbbox(ln) for ln in lines]
            max_w = max(b[2] - b[0] for b in bbs)
            tot_h = sum(b[3] - b[1] for b in bbs) + 2
            if max_w <= avail_w and tot_h <= avail_h:
                break
        mask = Image.new("L", (cw, ch), 0)
        draw = ImageDraw.Draw(mask)
        cur_y = y0 + max(0, (avail_h - tot_h) // 2)
        for ln, bb in zip(lines, bbs):
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            tx = x0 + ((x1 - x0 + 1) - tw) // 2 - bb[0]
            draw.text((tx, cur_y - bb[1]), ln, font=font, fill=255)
            cur_y += th + 2

    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            if mask.getpixel((x, y)) > 110:
                grid[y][x] = fg_i


def patch_g2pk_card(fn: str, label: str, two_line_orig: bool, compact: bool = False, bottom_label: str = None):
    """Patch a .g2pk card (9162B 64x96 or 4976B 64x64) in-place (exact same byte size)."""
    path = G2_IN / fn
    if not path.exists():
        return False
    buf = bytearray(path.read_bytes())
    offs = struct.unpack_from("<8I", buf, 12)
    recn = bytes(buf[offs[2]:offs[2] + offs[3]])
    rgcn = bytearray(buf[offs[4]:offs[4] + offs[5]])
    rlcn = bytes(buf[offs[6]:offs[6] + offs[7]])
    mm, cells = pf.parse_ncer(recn)
    bpp, poff, psz, orig_pix = pf.parse_ncgr_raw(bytes(rgcn))
    cols = pf.parse_nclr(rlcn)
    pix_buf = bytearray(orig_pix)

    # Cell 0 = main named card
    cw, ch, mx, my, grid, _ = pf.extract_cell_indices(cells[0], pix_buf, bpp, mm)
    if compact:
        # 64x64 flowchart/cut-in card (ho_fci/ho_fpr/ho_fte): bar sits at y=46..54 (x=8..55)
        y0 = 36 if (two_line_orig or "\n" in label) else 46
        render_strip_grid(grid, cw, ch, cols, label, y0=y0, y1=54, x0=8, x1=55)
    else:
        # 64x96 full card (ho_ci/ho_pr/ho_te): bar sits at y=70..81 (x=5..58)
        y0 = 58 if (two_line_orig or "\n" in label) else 70
        render_strip_grid(grid, cw, ch, cols, label, y0=y0, y1=81, x0=5, x1=58)
    pf.write_cell_indices(cells[0], pix_buf, bpp, mm, mx, my, grid)

    if bottom_label and len(cells) > 1:
        cw2, ch2, mx2, my2, grid2, _ = pf.extract_cell_indices(cells[1], pix_buf, bpp, mm)
        render_strip_grid(grid2, cw2, ch2, cols, bottom_label, y0=58, y1=81, x0=5, x1=58)
        pf.write_cell_indices(cells[1], pix_buf, bpp, mm, mx2, my2, grid2)

    rgcn[poff:poff + psz] = pix_buf
    buf[offs[4]:offs[4] + offs[5]] = rgcn
    G2_OUT.mkdir(parents=True, exist_ok=True)
    (G2_OUT / fn).write_bytes(bytes(buf))
    return True


def main():
    count_ospr = 0
    count_g2pk = 0
    for cid, lbl in sorted(CI_LABELS.items()):
        bl = "Other\nWoman" if cid == 124 else None
        patch_card(f"ho_ci_{cid:03d}_sp.ospr", lbl, cid in CI_TWO_LINE_ORIG, bottom_label=bl)
        count_ospr += 1
        if patch_g2pk_card(f"ho_ci_{cid:03d}_cl.g2pk", lbl, cid in CI_TWO_LINE_ORIG, compact=False, bottom_label=bl):
            count_g2pk += 1
        if patch_g2pk_card(f"ho_fci_{cid:03d}_cl.g2pk", lbl, cid in CI_TWO_LINE_ORIG, compact=True):
            count_g2pk += 1
    for pid, lbl in sorted(PR_LABELS.items()):
        patch_card(f"ho_pr_{pid:03d}_sp.ospr", lbl, pid in PR_TWO_LINE_ORIG)
        count_ospr += 1
        if patch_g2pk_card(f"ho_pr_{pid:03d}_cl.g2pk", lbl, pid in PR_TWO_LINE_ORIG, compact=False):
            count_g2pk += 1
        if patch_g2pk_card(f"ho_fpr_{pid:03d}_cl.g2pk", lbl, pid in PR_TWO_LINE_ORIG, compact=True):
            count_g2pk += 1
    for tid, lbl in sorted(TE_LABELS.items()):
        patch_card(f"ho_te_{tid:03d}_sp.ospr", lbl, tid in TE_TWO_LINE_ORIG)
        count_ospr += 1
        if patch_g2pk_card(f"ho_te_{tid:03d}_cl.g2pk", lbl, tid in TE_TWO_LINE_ORIG, compact=False):
            count_g2pk += 1
        if patch_g2pk_card(f"ho_fte_{tid:03d}_cl.g2pk", lbl, tid in TE_TWO_LINE_ORIG, compact=True):
            count_g2pk += 1
    print(f"Rendered {count_ospr} ospr + {count_g2pk} g2pk keyword/talk card sprites")


if __name__ == "__main__":
    main()
