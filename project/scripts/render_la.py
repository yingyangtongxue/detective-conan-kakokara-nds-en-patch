"""
Translate ho_la_NNN_sp.ospr location-banner sprites to English.
These are 128x16 ospr/STEX banners: a gold frame + horizontal-striped blue
background with centred white JP text overlaid. We rebuild the background
per-row (it's column-invariant stripes) to erase the JP text without losing
the frame/stripes, then draw centred English text (white fill + dark outline).
"""
import sys, pathlib, struct
from collections import Counter
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp
from PIL import Image, ImageDraw, ImageFont

SD  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")
OUT = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\output\sprite")
PV  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites\la_preview")
FONT = r"C:\Windows\Fonts\arialnb.ttf"
IL, IR = 10, 117          # interior band (between the gold corner brackets)

LOC = {
    '000': 'Hot Spring Lounge', '100': '1F Reception', '101': 'East Tower 1F',
    '102': 'Party Hall (Stage)', '103': '53F Pres. Office', '104': 'Base Tower Roof',
    '105': 'Pres. Office Balcony', '106': '48F Observatory', '107': '48F Trash Room',
    '108': '53F Hallway', '109': '53F Pres. Office', '110': 'Pres. Office Balcony',
    '111': 'Party Hall (Stage)', '112': 'Party Hall (Window)', '113': 'Party Hall (Stage)',
    '114': 'East Tower 53F', '200': 'Naruzawa Agency', '201': 'Naruzawa Agency',
    '202': 'Office Reception', '203': 'Office', '204': 'Reception Room',
    '205': 'Archive Room', '206': 'Recreation Room', '207': 'Recreation Room',
    '208': 'Classroom', '209': 'Classroom', '211': "3F Naruzawa's Room",
    '212': "3F Naruzawa's Room", '300': 'Pediatric Ward', '301': 'Street',
    '302': 'Karaoke Izumi (Front)', '303': 'Karaoke Izumi (Desk)', '304': 'Karaoke Izumi 4F',
    '305': '402 Club Room', '306': 'Stair Hall', '307': 'Emergency Stairs',
    '308': 'Rooftop', '309': 'Storeroom', '310': 'Karaoke Izumi 2F',
    '311': 'Karaoke Izumi 2F', '312': 'Karaoke Izumi 3F', '314': '301 Small Room',
    '315': 'Karaoke Izumi (Out)', '316': "401 Kinutani's Room", '317': 'Karaoke Izumi 3F',
    '318': "201 Kasahara's Room", '400': 'Fortune House (Front)', '401': 'Fortune House (Yard)',
    '402': "Kimiko's Room", '403': "Outside Kimiko's Room", '404': 'Lounge',
    '405': 'On Stage', '406': 'On the Roof', '407': "Kimiko's Room", '408': 'Lobby',
    '409': "Azrael's Room", '410': "Michelle's Room", '411': "Madam Edano's Room",
    '500': 'Campus Front', '501': 'Kunimatsu Lab', '502': "Prof. Kunimatsu's Office",
    '503': 'Hallway', '504': 'Cafeteria', '505': 'Student Co-op', '506': 'Waiting Room',
    '507': 'Campus Front', '508': "Tokoro's Desk", '600': "Tokoro's Room",
    '601': 'Owada Villa', '602': 'Owada Villa (Garden)', '604': "Himuro's Home",
    '605': "Himuro's Room", '606': 'Base Tower Roof', '607': 'Police Reception',
    '900': 'Mouri Agency', '901': 'Mouri Agency', '902': "Dr. Agasa's House",
    '903': 'Street', '905': 'Street', '914': 'Patrol Route',
}


def bgr(c):
    return ((c & 0x1f) << 3, ((c >> 5) & 0x1f) << 3, ((c >> 10) & 0x1f) << 3)


def load(fn):
    dec = bytearray(extract_scp.decompress_lz11((SD / fn).read_bytes()))
    so = dec.find(b'STEX')
    w, h = struct.unpack_from('<HH', dec, so + 12)
    po = so + struct.unpack_from('<I', dec, so + 16)[0]
    ps = struct.unpack_from('<I', dec, so + 20)[0]
    pao = so + struct.unpack_from('<I', dec, so + 24)[0]
    pas = struct.unpack_from('<I', dec, so + 28)[0]
    pal = [struct.unpack_from('<H', dec, pao + i * 2)[0] for i in range(pas // 2)]
    m = [[0] * w for _ in range(h)]
    i = 0
    for y in range(h):
        for x in range(0, w, 2):
            b = dec[po + i]; i += 1
            m[y][x] = b & 0xf; m[y][x + 1] = b >> 4
    return dec, po, ps, w, h, pal, m


def save_idx(dec, po, ps, w, h, m):
    out = bytearray()
    for y in range(h):
        for x in range(0, w, 2):
            out.append((m[y][x] & 0xf) | ((m[y][x + 1] & 0xf) << 4))
    assert len(out) == ps
    dec[po:po + ps] = out


def topng(m, w, h, pal, path, scale=4):
    img = Image.new('RGB', (w, h), (255, 0, 255))
    for y in range(h):
        for x in range(w):
            img.putpixel((x, y), bgr(pal[m[y][x]]))
    img.resize((w * scale, h * scale), Image.NEAREST).save(path)


def patch(fn, text, preview=False):
    raw = (SD / fn).read_bytes()
    dec, po, ps, w, h, pal, m = load(fn)
    lum = [sum(bgr(c)) for c in pal]
    fill_idx = max(range(1, len(pal)), key=lambda i: lum[i])
    out_idx  = min(range(1, len(pal)), key=lambda i: lum[i])
    # per-row background colour from text-free interior edge columns
    bgrow = [Counter([m[y][x] for x in list(range(13, 21)) + list(range(106, 114))]
                     ).most_common(1)[0][0] for y in range(h)]
    for y in range(1, h - 1):
        for x in range(IL, IR + 1):
            m[y][x] = bgrow[y]
    # fit + centre English in interior band
    for size in range(13, 7, -1):
        f = ImageFont.truetype(FONT, size); bb = f.getbbox(text)
        if bb[2] - bb[0] <= (IR - IL) - 2:
            break
    fm = Image.new('L', (w, h), 0); om = Image.new('L', (w, h), 0)
    x = (IL + IR) // 2 - (bb[2] - bb[0]) // 2 - bb[0]
    y = (h - 1) - bb[3]
    ImageDraw.Draw(om).text((x, y), text, font=f, fill=255, stroke_width=1, stroke_fill=255)
    ImageDraw.Draw(fm).text((x, y), text, font=f, fill=255)
    for yy in range(h):
        for xx in range(w):
            if fm.getpixel((xx, yy)) > 110:
                m[yy][xx] = fill_idx
            elif om.getpixel((xx, yy)) > 110:
                m[yy][xx] = out_idx
    if preview:
        PV.mkdir(parents=True, exist_ok=True)
        topng(m, w, h, pal, PV / f'{fn}.png')
    save_idx(dec, po, ps, w, h, m)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / fn).write_bytes(extract_scp.recompress(bytes(dec), raw))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    preview = '--preview' in sys.argv
    done = 0
    for cid, txt in sorted(LOC.items()):
        fn = f'ho_la_{cid}_sp.ospr'
        if not (SD / fn).exists():
            print('  MISSING', fn); continue
        patch(fn, txt, preview=preview)
        done += 1
    print(f'rendered {done} location banners -> {OUT}')
