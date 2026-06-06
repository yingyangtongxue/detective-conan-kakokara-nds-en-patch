"""
Extract character name from kwPerson files (first meaningful string is usually the title/name).
Also: render ALL nm sprites into a grid for visual inspection.
"""
import pathlib, struct, sys
sys.stdout.reconfigure(encoding="utf-8")
from PIL import Image, ImageDraw

ORIG = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\kwdata")
SPRITE_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")
OUT_DIR    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites\nm_preview")

# Read strings from a kwdata binary file
def read_kwdata_strings(data):
    n = struct.unpack_from('<I', data, 0)[0]
    strings = []
    for i in range(n):
        char_count = struct.unpack_from('<I', data, 4 + i*8)[0]
        byte_offset = struct.unpack_from('<I', data, 4 + i*8 + 4)[0]
        text_bytes = data[byte_offset:byte_offset + char_count * 2]
        text = text_bytes.decode('utf-16-le').rstrip('\x00')
        strings.append(text)
    return strings

# List all kwPerson files
person_files = sorted(ORIG.glob("kwPerson*.dat"))
print("Character names (first short string from kwPerson files):\n")
for f in person_files[:50]:  # first 50
    try:
        data = f.read_bytes()
        strings = read_kwdata_strings(data)
        # Find a short string that looks like a name (2-15 chars, no newlines)
        for s in strings:
            s = s.strip()
            if 2 <= len(s) <= 15 and '\n' not in s and '未取得' not in s:
                print(f"  {f.name}: {s!r}")
                break
        else:
            print(f"  {f.name}: (no short name found)")
    except Exception as e:
        print(f"  {f.name}: ERROR {e}")

print("\n")

# Now decompress and render ALL nm sprites to a grid
def decomp(data):
    if data[0] != 0x11: return data
    dec_size = data[1]|(data[2]<<8)|(data[3]<<16)
    pos = 4 if dec_size else 8
    if not dec_size: dec_size = data[4]|(data[5]<<8)|(data[6]<<16)|(data[7]<<24)
    out = bytearray()
    while len(out)<dec_size and pos<len(data):
        flags = data[pos]; pos+=1
        for bit in range(7,-1,-1):
            if len(out)>=dec_size or pos>=len(data): break
            if not (flags>>bit&1): out.append(data[pos]); pos+=1
            else:
                b1=data[pos]; pos+=1
                if pos>=len(data): break
                t=b1>>4
                if t==0: b2=data[pos]; pos+=1; length=(b1&0xF)+1; dist=b2+1
                elif t==1: b2=data[pos]; pos+=1; b3=data[pos]; pos+=1; length=((b1&0xF)<<4|b2>>4)+17; dist=((b2&0xF)<<8|b3)+1
                else: b2=data[pos]; pos+=1; length=t+1; dist=((b1&0xF)<<8|b2)+1
                for _ in range(length): out.append(out[-dist] if len(out)>=dist else 0)
    return bytes(out[:dec_size])

def render_4bpp(data):
    stex = data.find(b'STEX')
    if stex < 0: return None
    w = struct.unpack_from('<H', data, stex+0x0C)[0]
    h = struct.unpack_from('<H', data, stex+0x0E)[0]
    pix_rel = struct.unpack_from('<I', data, stex+0x10)[0]
    pix_off = stex + pix_rel
    pix = data[pix_off:pix_off + w*h//2]
    img = Image.new('L', (w, h), 255)
    px = img.load()
    for y in range(h):
        for x in range(w):
            bi = (y*w+x)//2
            byte = pix[bi] if bi < len(pix) else 0
            idx = byte & 0xF if x%2==0 else (byte>>4)&0xF
            # Index 0 = transparent (white), non-zero = text (black)
            px[x,y] = 255 if idx == 0 else 0
    return img, w, h

nm_files = sorted(SPRITE_DIR.glob("ho_nm_*_sp.ospr"))
N = len(nm_files)
COLS = 5
ROWS = (N + COLS - 1) // COLS
CW, CH = 128, 16
SCALE = 3
LABEL_H = 12

grid_w = COLS * CW * SCALE
grid_h = ROWS * (CH * SCALE + LABEL_H)
grid = Image.new('L', (grid_w, grid_h), 200)
draw = ImageDraw.Draw(grid)

for i, f in enumerate(nm_files):
    col = i % COLS
    row = i // COLS
    gx = col * CW * SCALE
    gy = row * (CH * SCALE + LABEL_H)

    result = render_4bpp(decomp(f.read_bytes()))
    if result:
        img, w, h = result
        scaled = img.resize((CW * SCALE, CH * SCALE), Image.NEAREST)
        grid.paste(scaled, (gx, gy))

    label = f.stem.replace('ho_nm_', '').replace('_sp', '')
    draw.text((gx + 2, gy + CH*SCALE + 1), label, fill=0)

grid.save(OUT_DIR / "nm_grid.png")
print(f"Grid saved: {OUT_DIR / 'nm_grid.png'}")
print(f"Total sprites: {N}")
