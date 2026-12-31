"""
Translate all 13 chapter title card sprites:
  - ho_bg_890_sp.ospr .. ho_bg_896_sp.ospr (7 full-screen chapter opening cards, 256x128 8bpp STEX)
  - ho_ui_458_sp.ospr .. ho_ui_463_sp.ospr (6 horizontal chapter header titles, 256x64 4bpp STEX)

Outputs patched LZ11-compressed .ospr files to project/output/sprite/
and contact-sheet previews to project/output/farc_preview/.
"""
import pathlib, struct, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp
from patch_farc_ui import compress_lz11_fast

BASE   = pathlib.Path(__file__).resolve().parent.parent
SD     = BASE / "original" / "data" / "sprite"
OUT    = BASE / "output" / "sprite"
PV_DIR = BASE / "output" / "farc_preview"

FONT_SERIF = r"C:\Windows\Fonts\georgiab.ttf"
FONT_NARROW = r"C:\Windows\Fonts\arialnb.ttf"

# 7 chapter opening title cards (Prologue + Ch.1..5 + Final Chapter)
BG_TITLES = {
    "ho_bg_890_sp.ospr": ("Prologue",      "The Shinichi Kudo Murder Case"),
    "ho_bg_891_sp.ospr": ("Chapter 1",     "Tower of Vanity"),
    "ho_bg_892_sp.ospr": ("Chapter 2",     "The Suspected Detective"),
    "ho_bg_893_sp.ospr": ("Chapter 3",     "The Vanishing Phantom"),
    "ho_bg_894_sp.ospr": ("Chapter 4",     "Feast of Witch and Reaper"),
    "ho_bg_895_sp.ospr": ("Chapter 5",     "Murder at the White Tower"),
    "ho_bg_896_sp.ospr": ("Final Chapter", "Prelude from the Past"),
}

# 6 horizontal chapter header titles (Ch.1..5 + Final Chapter)
UI_TITLES = {
    "ho_ui_458_sp.ospr": ("Ch. 1",  "Tower of Vanity"),
    "ho_ui_459_sp.ospr": ("Ch. 2",  "The Suspected Detective"),
    "ho_ui_460_sp.ospr": ("Ch. 3",  "The Vanishing Phantom"),
    "ho_ui_461_sp.ospr": ("Ch. 4",  "Feast of Witch and Reaper"),
    "ho_ui_462_sp.ospr": ("Ch. 5",  "Murder at the White Tower"),
    "ho_ui_463_sp.ospr": ("Final",  "Prelude from the Past"),
}


def rgb_to_bgr555(r: int, g: int, b: int) -> int:
    return ((r >> 3) & 31) | (((g >> 3) & 31) << 5) | (((b >> 3) & 31) << 10)


def fit_font(path: str, text: str, max_w: int, max_size: int, min_size: int = 10):
    for sz in range(max_size, min_size - 1, -1):
        f = ImageFont.truetype(path, sz)
        bb = f.getbbox(text)
        if (bb[2] - bb[0]) <= max_w:
            return f, bb
    f = ImageFont.truetype(path, min_size)
    return f, f.getbbox(text)


def render_bg_card(line1: str, line2: str, w: int = 256, h: int = 128) -> Image.Image:
    """
    Render a stylish metallic-silver serif title with subtle deep-purple outer glow
    and dark drop shadow on pure black background, matching the original JP cards.
    """
    img = Image.new("RGB", (w, h), (0, 0, 0))

    f1, bb1 = fit_font(FONT_SERIF, line1, max_w=228, max_size=20, min_size=13)
    f2, bb2 = fit_font(FONT_SERIF, line2, max_w=236, max_size=19, min_size=12)

    w1, h1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
    w2, h2 = bb2[2] - bb2[0], bb2[3] - bb2[1]

    gap = 14
    total_h = h1 + gap + h2
    # Center vertically around y=78 (matching JP vertical placement in top 256x128)
    top_y = max(18, (h - total_h) // 2 + 10)
    x1 = (w - w1) // 2 - bb1[0]
    y1 = top_y - bb1[1]
    x2 = (w - w2) // 2 - bb2[0]
    y2 = top_y + h1 + gap - bb2[1]

    # 1. Purple outer glow/shadow layer (offset +1, +1 with soft blur)
    glow_mask = Image.new("L", (w, h), 0)
    gd = ImageDraw.Draw(glow_mask)
    gd.text((x1 + 1, y1 + 1), line1, font=f1, fill=255, stroke_width=2, stroke_fill=255)
    gd.text((x2 + 1, y2 + 1), line2, font=f2, fill=255, stroke_width=2, stroke_fill=255)
    glow_mask = glow_mask.filter(ImageFilter.GaussianBlur(radius=1.2))

    # 2. Text fill mask
    fill_mask = Image.new("L", (w, h), 0)
    fd = ImageDraw.Draw(fill_mask)
    fd.text((x1, y1), line1, font=f1, fill=255)
    fd.text((x2, y2), line2, font=f2, fill=255)

    # Composite glow (deep violet-purple) + metallic silver-white vertical gradient per line
    px = img.load()
    gm = glow_mask.load()
    fm = fill_mask.load()
    line1_y0, line1_y1 = top_y, top_y + h1
    line2_y0, line2_y1 = top_y + h1 + gap, top_y + h1 + gap + h2

    for y in range(h):
        # Metallic silver gradient: bright white-silver at top, cool silver-gray at bottom
        if y <= line1_y1 + 4:
            t = max(0.0, min(1.0, (y - line1_y0) / max(1, h1)))
        else:
            t = max(0.0, min(1.0, (y - line2_y0) / max(1, h2)))
        # Subtle sheen: bright top, slightly darker middle-bottom
        val = int(248 - 78 * t)
        sr, sg, sb = min(255, val + 4), val, min(255, val + 6)

        for x in range(w):
            a_fill = fm[x, y] / 255.0
            a_glow = gm[x, y] / 255.0
            if a_fill > 0.0 or a_glow > 0.0:
                # Base purple glow on black
                gr = int(115 * a_glow)
                gg = int(38 * a_glow)
                gb = int(125 * a_glow)
                # Blend metallic fill over glow
                r = int(gr * (1.0 - a_fill) + sr * a_fill)
                g = int(gg * (1.0 - a_fill) + sg * a_fill)
                b = int(gb * (1.0 - a_fill) + sb * a_fill)
                px[x, y] = (r, g, b)
    return img


def patch_bg_card(fn: str, line1: str, line2: str) -> Image.Image:
    raw = (SD / fn).read_bytes()
    dec = bytearray(extract_scp.decompress_lz11(raw))
    st = dec.find(b"STEX")
    w, h = struct.unpack_from("<HH", dec, st + 12)
    pixoff = st + struct.unpack_from("<I", dec, st + 16)[0]
    pixsz  = struct.unpack_from("<I", dec, st + 20)[0]
    paloff = st + struct.unpack_from("<I", dec, st + 24)[0]
    palsz  = struct.unpack_from("<I", dec, st + 28)[0]
    assert (w, h, pixsz, palsz) == (256, 128, 32768, 512), (fn, w, h, pixsz, palsz)

    rgb_img = render_bg_card(line1, line2, w, h)

    # Read original 256-color palette untouched (keeps health check 100% happy + exact original purple/silver hues)
    pal_rgb = []
    for j in range(palsz // 2):
        c = struct.unpack_from("<H", dec, paloff + j * 2)[0]
        pal_rgb.append(((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3))

    # Find pure black index (skip index 0 = magenta transparent)
    black_idx = min(range(1, len(pal_rgb)), key=lambda i: pal_rgb[i][0]**2 + pal_rgb[i][1]**2 + pal_rgb[i][2]**2)

    # Map every RGB pixel to nearest color in original palette (index 1..255) with cache for speed
    cache = {(0, 0, 0): black_idx}
    rgb_bytes = rgb_img.tobytes()
    new_pix = bytearray(pixsz)
    mapped_prev = Image.new("RGB", (w, h), (0, 0, 0))
    mpx = mapped_prev.load()
    for i in range(pixsz):
        key = (rgb_bytes[i * 3], rgb_bytes[i * 3 + 1], rgb_bytes[i * 3 + 2])
        idx = cache.get(key)
        if idx is None:
            r, g, b = key
            best_i = black_idx
            best_d = 10**9
            for j in range(1, len(pal_rgb)):
                pr, pg, pb = pal_rgb[j]
                d = (r - pr) * (r - pr) + (g - pg) * (g - pg) + (b - pb) * (b - pb)
                if d < best_d:
                    best_d = d
                    best_i = j
            idx = best_i
            cache[key] = idx
        new_pix[i] = idx
        if idx != black_idx:
            mpx[i % w, i // w] = pal_rgb[idx]

    dec[pixoff:pixoff + pixsz] = new_pix

    # Also clear the second STEX chunk (lower 256x64 strip, y=128..191) to pure black
    # so zero leftover bottom-edge JP kanji pixels remain below the English title!
    st2 = dec.find(b"STEX", st + 4)
    if st2 != -1:
        pixoff2 = st2 + struct.unpack_from("<I", dec, st2 + 16)[0]
        pixsz2  = struct.unpack_from("<I", dec, st2 + 20)[0]
        paloff2 = st2 + struct.unpack_from("<I", dec, st2 + 24)[0]
        palsz2  = struct.unpack_from("<I", dec, st2 + 28)[0]
        pal2 = [((struct.unpack_from("<H", dec, paloff2 + j * 2)[0] & 31) << 3,
                 ((struct.unpack_from("<H", dec, paloff2 + j * 2)[0] >> 5) & 31) << 3,
                 ((struct.unpack_from("<H", dec, paloff2 + j * 2)[0] >> 10) & 31) << 3)
                for j in range(palsz2 // 2)]
        blk2 = min(range(1, len(pal2)), key=lambda i: pal2[i][0]**2 + pal2[i][1]**2 + pal2[i][2]**2)
        dec[pixoff2:pixoff2 + pixsz2] = bytes([blk2]) * pixsz2

    recomp = compress_lz11_fast(bytes(dec))
    assert extract_scp.decompress_lz11(recomp) == bytes(dec), f"LZ11 roundtrip failed for {fn}"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / fn).write_bytes(recomp)
    print(f"{fn}: {len(raw)} -> {len(recomp)} bytes ({'IN-PLACE' if len(recomp) <= len(raw) else 'APPEND'})")
    return mapped_prev


def patch_ui_header(fn: str, prefix: str, title: str) -> Image.Image:
    """
    Patch 256x64 4bpp linear STEX horizontal chapter header.
    Preserves original 16-color palette (0=transparent, 1=dark shadow, 2..15=warm-white ramp).
    """
    raw = (SD / fn).read_bytes()
    dec = bytearray(extract_scp.decompress_lz11(raw))
    st = dec.find(b"STEX")
    w, h = struct.unpack_from("<HH", dec, st + 12)
    pixoff = st + struct.unpack_from("<I", dec, st + 16)[0]
    pixsz  = struct.unpack_from("<I", dec, st + 20)[0]
    paloff = st + struct.unpack_from("<I", dec, st + 24)[0]
    palsz  = struct.unpack_from("<I", dec, st + 28)[0]
    assert (w, h, pixsz, palsz) == (256, 64, 8192, 32), (fn, w, h, pixsz, palsz)

    pal_rgb = []
    for j in range(16):
        c = struct.unpack_from("<H", dec, paloff + j * 2)[0]
        pal_rgb.append(((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3))

    full_text = f"{prefix}   {title}"
    font, bb = fit_font(FONT_SERIF, full_text, max_w=234, max_size=16, min_size=11)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    tx = (w - tw) // 2 - bb[0]
    ty = (h - th) // 2 - bb[1]

    # Soft dark outline (index 1..3) + crisp white anti-aliased text (indices 4..15)
    out_mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(out_mask).text((tx, ty), full_text, font=font, fill=255, stroke_width=1, stroke_fill=255)
    fill_mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(fill_mask).text((tx, ty), full_text, font=font, fill=255)

    om = out_mask.load()
    fm = fill_mask.load()
    new_pix = bytearray(pixsz)
    preview = Image.new("RGB", (w, h), (18, 18, 18))
    ppx = preview.load()

    for y in range(h):
        row_off = y * (w // 2)
        for x in range(w):
            fv = fm[x, y]
            ov = om[x, y]
            if fv > 24:
                # Map 25..255 -> palette indices 3..15
                idx = 3 + int((fv - 25) * 12 / 230)
                idx = max(3, min(15, idx))
            elif ov > 60:
                idx = 1
            else:
                idx = 0

            bpos = row_off + (x // 2)
            if x % 2 == 0:
                new_pix[bpos] = (new_pix[bpos] & 0xF0) | idx
            else:
                new_pix[bpos] = (new_pix[bpos] & 0x0F) | (idx << 4)

            if idx != 0:
                ppx[x, y] = pal_rgb[idx]

    dec[pixoff:pixoff + pixsz] = new_pix
    recomp = compress_lz11_fast(bytes(dec))
    assert extract_scp.decompress_lz11(recomp) == bytes(dec), f"LZ11 roundtrip failed for {fn}"
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / fn).write_bytes(recomp)
    print(f"{fn}: {len(raw)} -> {len(recomp)} bytes ({'IN-PLACE' if len(recomp) <= len(raw) else 'APPEND'})")
    return preview


def main():
    PV_DIR.mkdir(parents=True, exist_ok=True)

    bg_imgs = [patch_bg_card(fn, l1, l2) for fn, (l1, l2) in BG_TITLES.items()]
    sheet_bg = Image.new("RGB", (256, 128 * len(bg_imgs)), (0, 0, 0))
    for i, im in enumerate(bg_imgs):
        sheet_bg.paste(im, (0, i * 128))
    sheet_bg.save(PV_DIR / "en_chapter_bg_890_896.png")

    ui_imgs = [patch_ui_header(fn, p, t) for fn, (p, t) in UI_TITLES.items()]
    sheet_ui = Image.new("RGB", (256, 64 * len(ui_imgs)), (18, 18, 18))
    for i, im in enumerate(ui_imgs):
        sheet_ui.paste(im, (0, i * 64))
    sheet_ui.save(PV_DIR / "en_chapter_ui_458_463.png")
    print("Saved previews to", PV_DIR)


if __name__ == "__main__":
    main()
