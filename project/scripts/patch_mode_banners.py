"""
Translate the 6 mode/retry full-screen background sprites (256x192, dual STEX 256x128 + 256x64):
  - ho_bg_851_sp.ospr: '残念！もう一度 / 挑戦してみよう！' -> 'Too bad! / Give it another try!'
  - ho_bg_870_sp.ospr: '3択調査'           -> '3-Choice Quiz'
  - ho_bg_871_sp.ospr: '筆記調査'          -> 'Handwriting Check'
  - ho_bg_872_sp.ospr: '見取り図調査'      -> 'Floorplan Check'
  - ho_bg_873_sp.ospr: 'キーワード突きつけ' -> 'Keyword / Confrontation'
  - ho_bg_874_sp.ospr: 'キーワードミックス' -> 'Keyword / Mix'

Preserves every STEX header and 256-color palette byte-identically (maps RGB to nearest
original palette entry) and compresses via compress_lz11_fast for IN-PLACE ROM patching.
"""
import pathlib, struct, sys
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp
from patch_farc_ui import compress_lz11_fast

BASE   = pathlib.Path(__file__).resolve().parent.parent
SD     = BASE / "original" / "data" / "sprite"
OUT    = BASE / "output" / "sprite"
PV_DIR = BASE / "output" / "farc_preview"

FONT_SERIF = r"C:\Windows\Fonts\georgiab.ttf"

MODE_TITLES = {
    "ho_bg_870_sp.ospr": ("3-Choice Quiz",),
    "ho_bg_871_sp.ospr": ("Handwriting", "Check"),
    "ho_bg_872_sp.ospr": ("Floorplan", "Check"),
    "ho_bg_873_sp.ospr": ("Keyword", "Confrontation"),
    "ho_bg_874_sp.ospr": ("Keyword", "Mix"),
}


def decode_dual_stex(dec: bytes):
    """Return (img_256x192_RGB, stex_infos) where each stex_info is (st_off, w, h, pixoff, pixsz, pal_rgb)."""
    infos = []
    img = Image.new("RGB", (256, 192))
    pos = 0
    y_off = 0
    while True:
        st = dec.find(b"STEX", pos)
        if st == -1:
            break
        w, h = struct.unpack_from("<HH", dec, st + 12)
        pixoff = st + struct.unpack_from("<I", dec, st + 16)[0]
        pixsz  = struct.unpack_from("<I", dec, st + 20)[0]
        paloff = st + struct.unpack_from("<I", dec, st + 24)[0]
        palsz  = struct.unpack_from("<I", dec, st + 28)[0]
        pal = [((struct.unpack_from("<H", dec, paloff + j * 2)[0] & 31) << 3,
                ((struct.unpack_from("<H", dec, paloff + j * 2)[0] >> 5) & 31) << 3,
                ((struct.unpack_from("<H", dec, paloff + j * 2)[0] >> 10) & 31) << 3)
               for j in range(palsz // 2)]
        sub = Image.new("RGB", (w, h))
        spx = sub.load()
        data = dec[pixoff:pixoff + pixsz]
        for k, v in enumerate(data):
            spx[k % w, k // w] = pal[v]
        img.paste(sub, (0, y_off))
        infos.append((st, w, h, pixoff, pixsz, pal, y_off))
        y_off += h
        pos = st + 4
    return img, infos


def encode_dual_stex(dec: bytearray, img: Image.Image, infos: list, dirty_rect=None):
    """Map modified pixels inside dirty_rect (or whole image) back to each STEX's untouched palette."""
    px = img.load()
    for (st, w, h, pixoff, pixsz, pal, y_off) in infos:
        cache = {}
        buf = bytearray(dec[pixoff:pixoff + pixsz])
        for ly in range(h):
            gy = y_off + ly
            if dirty_rect and not (dirty_rect[1] <= gy <= dirty_rect[3]):
                continue
            row = ly * w
            x0 = dirty_rect[0] if dirty_rect else 0
            x1 = dirty_rect[2] if dirty_rect else (w - 1)
            for lx in range(x0, x1 + 1):
                key = px[lx, gy]
                idx = cache.get(key)
                if idx is None:
                    r, g, b = key
                    best_i = 1
                    best_d = 10**9
                    for j in range(1, len(pal)):
                        pr, pg, pb = pal[j]
                        d = (r - pr) * (r - pr) + (g - pg) * (g - pg) + (b - pb) * (b - pb)
                        if d < best_d:
                            best_d = d
                            best_i = j
                    idx = best_i
                    cache[key] = idx
                buf[row + lx] = idx
        dec[pixoff:pixoff + pixsz] = buf


def fit_font(text: str, max_w: int, max_sz: int, min_sz: int = 12):
    for sz in range(max_sz, min_sz - 1, -1):
        f = ImageFont.truetype(FONT_SERIF, sz)
        bb = f.getbbox(text)
        if (bb[2] - bb[0]) <= max_w:
            return f, bb
    f = ImageFont.truetype(FONT_SERIF, min_sz)
    return f, f.getbbox(text)


def patch_ho_bg_851() -> Image.Image:
    """Restore brick wall + translucent white band from ho_bg_850, draw 'Too bad! / Give it another try!'."""
    raw850 = (SD / "ho_bg_850_sp.ospr").read_bytes()
    dec850 = extract_scp.decompress_lz11(raw850)
    brick_img, _ = decode_dual_stex(dec850)
    bpx = brick_img.load()

    raw = (SD / "ho_bg_851_sp.ospr").read_bytes()
    dec = bytearray(extract_scp.decompress_lz11(raw))
    img, infos = decode_dual_stex(bytes(dec))
    px = img.load()

    # Restore clean translucent white band over brick wall in x=106..255, y=74..132 (keeps Conan untouched!)
    for y in range(74, 133):
        for x in range(106, 256):
            br, bg, bb = bpx[x, y]
            # Exact translucent warm-white overlay matching the left side of the band
            r = int(br * 0.30 + 240 * 0.70)
            g = int(bg * 0.30 + 232 * 0.70)
            b = int(bb * 0.30 + 216 * 0.70)
            px[x, y] = (r, g, b)

    # Render 'Too bad!' / 'Give it another try!' in white with warm dark-brown outline (matching JP style)
    lines = ["Too bad!", "Give it another try!"]
    fonts = [fit_font(lines[0], 140, 17, 12), fit_font(lines[1], 142, 14, 11)]
    tot_h = (fonts[0][1][3] - fonts[0][1][1]) + 10 + (fonts[1][1][3] - fonts[1][1][1])
    cy = 74 + (59 - tot_h) // 2

    om = Image.new("L", (256, 192), 0)
    fm = Image.new("L", (256, 192), 0)
    od, fd = ImageDraw.Draw(om), ImageDraw.Draw(fm)
    cur_y = cy
    for ln, (f, bb) in zip(lines, fonts):
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = 106 + (150 - tw) // 2 - bb[0]
        ty = cur_y - bb[1]
        od.text((tx, ty), ln, font=f, fill=255, stroke_width=2, stroke_fill=255)
        fd.text((tx, ty), ln, font=f, fill=255)
        cur_y += th + 10

    for y in range(74, 133):
        for x in range(106, 256):
            if fm.getpixel((x, y)) > 120:
                px[x, y] = (248, 248, 248)
            elif om.getpixel((x, y)) > 100:
                px[x, y] = (120, 48, 24)

    encode_dual_stex(dec, img, infos, dirty_rect=(106, 74, 255, 132))
    recomp = compress_lz11_fast(bytes(dec))
    assert extract_scp.decompress_lz11(recomp) == bytes(dec)
    (OUT / "ho_bg_851_sp.ospr").write_bytes(recomp)
    print(f"ho_bg_851_sp.ospr: {len(raw)} -> {len(recomp)} bytes ({'IN-PLACE' if len(recomp) <= len(raw) else 'APPEND'})")
    return img


def patch_mode_card(fn: str, lines: tuple) -> Image.Image:
    """
    Replace JP mode title on ho_bg_870..874 with a sleek dark-mahogany ribbon band
    bordered in gold + white-to-gold gradient serif English title over the dossier artwork.
    """
    raw = (SD / fn).read_bytes()
    dec = bytearray(extract_scp.decompress_lz11(raw))
    img, infos = decode_dual_stex(bytes(dec))
    px = img.load()

    # Clean JP text region:
    # 870..872 have 1-line text in y=64..126; 873..874 have 2-line text in y=34..158
    is_tall = fn in ("ho_bg_873_sp.ospr", "ho_bg_874_sp.ospr")
    # If tall, first restore top/bottom dossier area from ho_bg_870 (which has NO text in y=0..63 & y=128..191!)
    if is_tall:
        dec870 = extract_scp.decompress_lz11((SD / "ho_bg_870_sp.ospr").read_bytes())
        ref870, _ = decode_dual_stex(dec870)
        rpx = ref870.load()
        for y in list(range(30, 64)) + list(range(128, 162)):
            for x in range(256):
                px[x, y] = rpx[x, y]

    # Now ALL 5 cards only have JP text inside y=64..127!
    # Paint a stylish dark mahogany-sepia banner across y=62..130 with gold accent lines at y=63 & y=129
    band_y0, band_y1 = 62, 130
    for y in range(band_y0, band_y1 + 1):
        for x in range(256):
            if y in (band_y0, band_y1):
                px[x, y] = (32, 16, 8)
            elif y in (band_y0 + 1, band_y1 - 1):
                px[x, y] = (232, 192, 72)
            else:
                # Subtle dark vertical vignette
                t = abs(y - (band_y0 + band_y1) / 2.0) / ((band_y1 - band_y0) / 2.0)
                r = int(48 - 20 * t)
                g = int(28 - 12 * t)
                b = int(16 - 8 * t)
                px[x, y] = (r, g, b)

    # Render bold white->gold serif title centered inside band_y0+4 .. band_y1-4
    if len(lines) == 1:
        f, bb = fit_font(lines[0], max_w=236, max_sz=26, min_sz=16)
        rendered_lines = [(lines[0], f, bb)]
    else:
        rendered_lines = [(ln, *fit_font(ln, max_w=236, max_sz=22, min_sz=14)) for ln in lines]

    gap = 6
    tot_h = sum(bb[3] - bb[1] for (_, _, bb) in rendered_lines) + gap * (len(rendered_lines) - 1)
    cur_y = (band_y0 + band_y1 - tot_h) // 2

    om = Image.new("L", (256, 192), 0)
    fm = Image.new("L", (256, 192), 0)
    od, fd = ImageDraw.Draw(om), ImageDraw.Draw(fm)
    line_spans = []
    for ln, f, bb in rendered_lines:
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (256 - tw) // 2 - bb[0]
        ty = cur_y - bb[1]
        od.text((tx + 1, ty + 1), ln, font=f, fill=255, stroke_width=2, stroke_fill=255)
        fd.text((tx, ty), ln, font=f, fill=255)
        line_spans.append((cur_y, cur_y + th))
        cur_y += th + gap

    for y in range(band_y0 + 2, band_y1 - 1):
        # Compute vertical gradient fraction within current line (white top -> rich gold bottom)
        frac = 0.0
        for ly0, ly1 in line_spans:
            if ly0 - 2 <= y <= ly1 + 2:
                frac = max(0.0, min(1.0, (y - ly0) / max(1, ly1 - ly0)))
                break
        gr = 248
        gg = int(248 - 40 * frac)
        gb = int(240 - 190 * frac)
        for x in range(256):
            if fm.getpixel((x, y)) > 115:
                px[x, y] = (gr, gg, gb)
            elif om.getpixel((x, y)) > 100:
                px[x, y] = (24, 12, 4)

    dirty = (0, 30, 255, 162) if is_tall else (0, band_y0, 255, band_y1)
    encode_dual_stex(dec, img, infos, dirty_rect=dirty)
    recomp = compress_lz11_fast(bytes(dec))
    assert extract_scp.decompress_lz11(recomp) == bytes(dec)
    (OUT / fn).write_bytes(recomp)
    print(f"{fn}: {len(raw)} -> {len(recomp)} bytes ({'IN-PLACE' if len(recomp) <= len(raw) else 'APPEND'})")
    return img


def patch_result_and_kw_ui():
    """
    Translate the last 3 remaining ho_ui_*.ospr sprites (100% IN-PLACE):
      - ho_ui_450_sp.ospr (256x192 dual STEX): Chapter Result screen ('Keywords Found' / 'Puzzle Pieces')
      - ho_ui_601_sp.ospr (128x16 8bpp): 'Keyword Search'
      - ho_ui_602_sp.ospr (128x16 8bpp): 'Collection Rate'
    """
    # 1. ho_ui_450_sp.ospr
    raw = (SD / "ho_ui_450_sp.ospr").read_bytes()
    dec = bytearray(extract_scp.decompress_lz11(raw))
    img, infos = decode_dual_stex(bytes(dec))
    px = img.load()
    f_lbl = ImageFont.truetype(r"C:\Windows\Fonts\arialnb.ttf", 13)
    for (y0, y1, text) in [(64, 79, "Keywords Found"), (120, 135, "Puzzle Pieces")]:
        # Fill steel-blue pill interior (x=6..129, y=y0..y1) cleanly
        for y in range(y0, y1 + 1):
            t = (y - y0) / max(1, y1 - y0)
            r = int(128 - 28 * t)
            g = int(144 - 28 * t)
            b = int(168 - 24 * t)
            for x in range(6, 130):
                px[x, y] = (r, g, b)
        bb = f_lbl.getbbox(text)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = 6 + (124 - tw) // 2 - bb[0]
        ty = y0 + (y1 - y0 + 1 - th) // 2 - bb[1]
        om = Image.new("L", (256, 192), 0)
        fm = Image.new("L", (256, 192), 0)
        ImageDraw.Draw(om).text((tx, ty), text, font=f_lbl, fill=255, stroke_width=1, stroke_fill=255)
        ImageDraw.Draw(fm).text((tx, ty), text, font=f_lbl, fill=255)
        for y in range(y0, y1 + 1):
            for x in range(6, 130):
                if fm.getpixel((x, y)) > 110:
                    px[x, y] = (248, 248, 248)
                elif om.getpixel((x, y)) > 90:
                    px[x, y] = (16, 24, 40)
    encode_dual_stex(dec, img, infos, dirty_rect=(6, 64, 130, 135))
    recomp = compress_lz11_fast(bytes(dec))
    assert extract_scp.decompress_lz11(recomp) == bytes(dec)
    (OUT / "ho_ui_450_sp.ospr").write_bytes(recomp)
    print(f"ho_ui_450_sp.ospr: {len(raw)} -> {len(recomp)} bytes ({'IN-PLACE' if len(recomp) <= len(raw) else 'APPEND'})")
    img.save(PV_DIR / "en_ho_ui_450.png")

    # 2. ho_ui_601_sp.ospr ('Keyword Search') & ho_ui_602_sp.ospr ('Collection Rate')
    f_bar = ImageFont.truetype(r"C:\Windows\Fonts\arialnb.ttf", 12)
    for fn, text in [("ho_ui_601_sp.ospr", "Keyword Search"), ("ho_ui_602_sp.ospr", "Collection Rate")]:
        raw = (SD / fn).read_bytes()
        dec = bytearray(extract_scp.decompress_lz11(raw))
        st = dec.find(b"STEX")
        w, h = struct.unpack_from("<HH", dec, st + 12)
        po = st + struct.unpack_from("<I", dec, st + 16)[0]
        ps = struct.unpack_from("<I", dec, st + 20)[0]
        palo = st + struct.unpack_from("<I", dec, st + 24)[0]
        pals = struct.unpack_from("<I", dec, st + 28)[0]
        pal = [((struct.unpack_from("<H", dec, palo + j * 2)[0] & 31) << 3,
                ((struct.unpack_from("<H", dec, palo + j * 2)[0] >> 5) & 31) << 3,
                ((struct.unpack_from("<H", dec, palo + j * 2)[0] >> 10) & 31) << 3)
               for j in range(pals // 2)]
        buf = bytearray(dec[po:po + ps])
        # Top dark bar is y=0..12 (bottom green border y=13..15 stays untouched!)
        bg_i = buf[2 * w + 2]
        fg_i = max(range(1, len(pal)), key=lambda i: pal[i][1] + pal[i][2])
        for y in range(0, 13):
            for x in range(w):
                buf[y * w + x] = bg_i
        bb = f_bar.getbbox(text)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        tx = (w - tw) // 2 - bb[0]
        ty = (13 - th) // 2 - bb[1]
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).text((tx, ty), text, font=f_bar, fill=255)
        for y in range(0, 13):
            for x in range(w):
                if mask.getpixel((x, y)) > 110:
                    buf[y * w + x] = fg_i
        dec[po:po + ps] = buf
        recomp = compress_lz11_fast(bytes(dec))
        assert extract_scp.decompress_lz11(recomp) == bytes(dec)
        (OUT / fn).write_bytes(recomp)
        print(f"{fn}: {len(raw)} -> {len(recomp)} bytes ({'IN-PLACE' if len(recomp) <= len(raw) else 'APPEND'})")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    PV_DIR.mkdir(parents=True, exist_ok=True)
    imgs = [patch_ho_bg_851()]
    for fn, lines in MODE_TITLES.items():
        imgs.append(patch_mode_card(fn, lines))

    sheet = Image.new("RGB", (256 * 3, 192 * 2), (0, 0, 0))
    for i, im in enumerate(imgs):
        sheet.paste(im, ((i % 3) * 256, (i // 3) * 192))
    sheet.save(PV_DIR / "en_mode_banners_851_874.png")
    print("Saved preview:", PV_DIR / "en_mode_banners_851_874.png")
    patch_result_and_kw_ui()


if __name__ == "__main__":
    main()
