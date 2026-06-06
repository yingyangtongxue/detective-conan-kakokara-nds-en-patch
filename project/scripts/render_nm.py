"""
Translate character nameplate sprites (ho_nm_NNN_sp.ospr).
Each is an ospr/STEX: 128x16, 4bpp, 16-colour BGR555 palette, LINEAR pixels.
idx0 = transparent; the rest are the JP text gradient (dark outline -> white fill).
We re-render English into the same 128x16 canvas reusing the sprite's own palette
(brightest index = fill, darkest non-transparent = outline), then recompress.
"""
import sys, pathlib, struct
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp
from PIL import Image, ImageDraw, ImageFont

SD  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")
OUT = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\output\sprite")
FONT = r"C:\Windows\Fonts\arialnb.ttf"   # Arial Narrow Bold


def bgr555(c):
    return ((c & 0x1f) << 3, ((c >> 5) & 0x1f) << 3, ((c >> 10) & 0x1f) << 3)


def parse(dec):
    so = dec.find(b'STEX')
    w, h = struct.unpack_from('<HH', dec, so + 12)
    pixoff = so + struct.unpack_from('<I', dec, so + 16)[0]
    pixsz  = struct.unpack_from('<I', dec, so + 20)[0]
    paloff = so + struct.unpack_from('<I', dec, so + 24)[0]
    palsz  = struct.unpack_from('<I', dec, so + 28)[0]
    pal = [struct.unpack_from('<H', dec, paloff + i * 2)[0] for i in range(palsz // 2)]
    return dict(so=so, w=w, h=h, pixoff=pixoff, pixsz=pixsz, paloff=paloff, palsz=palsz, pal=pal)


def render_text_indices(text, w, h, pal):
    """Return a w*h list of palette indices for the English text."""
    # luminance of each palette colour; idx0 is transparent
    lum = [sum(bgr555(c)) for c in pal]
    order = sorted(range(1, len(pal)), key=lambda i: lum[i])
    outline_idx = order[0]                 # darkest non-transparent
    fill_idx    = order[-1]                # brightest
    # mid ramp (light->dark top to bottom) for a subtle gradient
    ramp = order[len(order) // 2:]         # brighter half, dark..light
    # fit font size to width. JP text is left-aligned at x=0, sitting on the
    # bottom (rows 5..15), so match: left margin 1px, baseline near row 15,
    # cap font height ~13 so glyphs aren't taller than the original.
    best = None
    for size in range(13, 7, -1):
        font = ImageFont.truetype(FONT, size)
        bb = font.getbbox(text)
        tw = bb[2] - bb[0]
        if tw <= w - 2:
            best = (font, bb, tw); break
    if best is None:
        font = ImageFont.truetype(FONT, 8); bb = font.getbbox(text)
        best = (font, bb, bb[2] - bb[0])
    font, bb, tw = best
    fillm = Image.new('L', (w, h), 0)
    outm  = Image.new('L', (w, h), 0)
    x = 1 - bb[0]                 # left-aligned, 1px margin
    y = (h - 1) - bb[3]           # bottom-aligned, baseline near row 15
    ImageDraw.Draw(outm).text((x, y), text, font=font, fill=255, stroke_width=1, stroke_fill=255)
    ImageDraw.Draw(fillm).text((x, y), text, font=font, fill=255)
    idx = [0] * (w * h)
    for yy in range(h):
        for xx in range(w):
            p = yy * w + xx
            if fillm.getpixel((xx, yy)) > 110:
                # vertical gradient over glyph height
                g = ramp[min(len(ramp) - 1, int((yy / h) * len(ramp)))]
                idx[p] = g
            elif outm.getpixel((xx, yy)) > 110:
                idx[p] = outline_idx
    return idx


def indices_to_4bpp(idx):
    out = bytearray()
    for i in range(0, len(idx), 2):
        out.append((idx[i] & 0xf) | ((idx[i + 1] & 0xf) << 4))
    return bytes(out)


def to_png(idx, w, h, pal, scale=3):
    img = Image.new('RGB', (w, h), (40, 40, 40))
    for y in range(h):
        for x in range(w):
            v = idx[y * w + x]
            if v:
                img.putpixel((x, y), bgr555(pal[v]))
    return img.resize((w * scale, h * scale), Image.NEAREST)


def decode_indices(dec, info):
    px = dec[info['pixoff']:info['pixoff'] + info['pixsz']]
    idx = []
    for b in px:
        idx.append(b & 0xf); idx.append(b >> 4)
    return idx


def patch_file(fn, text, preview_dir=None):
    raw = (SD / fn).read_bytes()
    dec = bytearray(extract_scp.decompress_lz11(raw))
    info = parse(dec)
    idx = render_text_indices(text, info['w'], info['h'], info['pal'])
    newpix = indices_to_4bpp(idx)
    assert len(newpix) == info['pixsz'], (len(newpix), info['pixsz'])
    dec[info['pixoff']:info['pixoff'] + info['pixsz']] = newpix
    if preview_dir:
        preview_dir = pathlib.Path(preview_dir); preview_dir.mkdir(parents=True, exist_ok=True)
        orig = decode_indices(extract_scp.decompress_lz11(raw), info)
        comp = Image.new('RGB', (info['w'] * 3, info['h'] * 3 * 2 + 6), (0, 0, 0))
        comp.paste(to_png(orig, info['w'], info['h'], info['pal']), (0, 0))
        comp.paste(to_png(idx, info['w'], info['h'], info['pal']), (0, info['h'] * 3 + 6))
        comp.save(preview_dir / f'{fn}.png')
    recomp = extract_scp.recompress(bytes(dec), raw)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / fn).write_bytes(recomp)
    return True


# ID -> English nameplate. Western order (given + surname) to match kwdata.
NAMES = {
    1: 'Conan Edogawa', 2: 'Ran Mouri', 3: 'Kogoro Mouri', 4: 'Dr. Agasa',
    5: 'Detective Boys', 6: 'Genta Kojima', 7: 'Mitsuhiko Tsuburaya',
    8: 'Ayumi Yoshida', 9: 'Ai Haibara', 10: 'Conan & Kogoro',
    11: 'Heiji Hattori', 12: 'Kazuha Toyama', 13: 'Sonoko Suzuki',
    14: 'Conan Edogawa', 15: 'Juzo Megure', 16: 'Wataru Takagi',
    17: 'Miwako Sato', 18: 'Conan Edogawa', 19: 'Kaitou Kid',
    20: 'Conan Edogawa', 21: 'Dark Figure', 22: 'Shinichi Kudo',
    23: 'Eri Kisaki', 24: 'Ginzo Nakamori',
    100: 'Mifuyu Owada', 101: 'Ichiro Owada', 102: 'Kenta Owada',
    103: 'Tetsu Sugizaki', 104: 'Chie Shimizu', 105: 'Sanpei Naruzawa',
    106: 'Yuto Tokoro', 107: 'Yukiko Mishima', 108: 'Kazunari Nishikiya',
    109: 'Toko Yagi', 110: 'Toru Sasaki', 111: 'Etsuko Kasahara',
    112: 'Kimiko Arai', 113: 'Michelle Obata', 114: 'Madam Edano',
    115: 'Daijiro Arai', 116: 'Azrael Sou', 117: 'Noriko Yamanishi',
    118: 'Ryo Suzumura', 119: 'Shogo Kunimatsu', 120: 'Ai Meguro',
    121: 'Takashi Himuro', 122: 'Masahiro Takanashi', 123: 'Akie Goto',
    124: 'Nozomi Makihara', 125: 'Saori Ezaki', 126: 'Kimie Yano',
    127: 'Tomohiko Kosaka', 128: 'Sayaka Kikuchi', 129: 'Junichiro Yagishita',
    130: 'Akiko Harushiro', 131: 'Guard (?)', 132: 'Caped Phantom',
    133: 'Mifuyu Owada', 134: 'Takashi Himuro', 149: 'Onlooker',
    152: 'Takashi Mizuno', 200: 'Yoshio Akamine', 201: 'Tomoaki Shimura',
    202: 'Police Officer', 203: 'Security Guard', 204: 'Young Man',
    205: 'Office Worker', 206: 'Middle-aged Man', 207: "Boss's Voice",
    208: "Yukiko's Husband", 209: 'Newscaster', 517: 'Miwako Sato (?)',
    523: 'Lady Lawyer', 600: 'Woman in Kimono', 602: 'Man in a Suit',
    603: 'Elderly Secretary', 604: 'Woman in Apron', 606: 'Blond Man',
    607: 'Female Receptionist', 608: 'Male Receptionist', 609: 'Office Lady',
    610: 'Uniformed Man', 612: 'Suspicious Old Woman', 614: 'Fortune Teller',
    615: 'Manager', 616: 'Soko Yamanishi', 623: 'Companion',
    624: 'Mystery Woman', 625: 'Shop Clerk', 626: 'Front Desk Lady',
    628: 'Schoolgirl', 629: 'Server', 630: 'Co-op Clerk', 632: 'Caped Man',
    633: 'Mifuyu Owada', 634: 'Takashi Himuro', 635: 'Takashi Himuro',
    700: 'Yoshio Akamine (?)', 706: 'Reporter',
    # 999: placeholder "????" — leave untouched
}

if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    preview = '--preview' in sys.argv
    pv = r'E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites\nm_preview' if preview else None
    done = 0
    for cid, txt in sorted(NAMES.items()):
        fn = f'ho_nm_{cid:03d}_sp.ospr'
        if not (SD / fn).exists():
            print('  MISSING', fn); continue
        patch_file(fn, txt, preview_dir=pv)
        done += 1
    print(f'rendered {done} nameplates -> {OUT}')
