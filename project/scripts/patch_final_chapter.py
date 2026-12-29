"""
Patch ho_ui_156_sp.ospr — Final Chapter button.
ho_ui_156 uses the same VRAM palette as ho_ui_150-155 (shared chapter button palette).
We must read and quantize using ho_ui_150's embedded palette.
"""
import pathlib, struct, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp

SPRITE_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")
OUT_DIR    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\output\sprite")
PREVIEW_DIR= pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites\ospr_en")
OUT_DIR.mkdir(parents=True, exist_ok=True)

FONT_BOLD = r"C:\Windows\Fonts\arialbd.ttf"

CHAPTERS = {
    "ho_ui_156_sp.ospr": ("Final Chapter", "Overture from the Past"),
}
# ho_ui_156 uses the VRAM palette from ho_ui_150; must load it for correct quantization
SHARED_PALETTE_SOURCE = "ho_ui_150_sp.ospr"


def decompress_lz11(data):
    if data[0] != 0x11:
        return None
    dec_size = data[1] | (data[2] << 8) | (data[3] << 16)
    pos = 4 if dec_size else 8
    if not dec_size:
        dec_size = data[4] | (data[5] << 8) | (data[6] << 16) | (data[7] << 24)
    out = bytearray()
    while len(out) < dec_size and pos < len(data):
        flags = data[pos]; pos += 1
        for bit in range(7, -1, -1):
            if len(out) >= dec_size or pos >= len(data):
                break
            if not (flags >> bit & 1):
                out.append(data[pos]); pos += 1
            else:
                b1 = data[pos]; pos += 1
                if pos >= len(data): break
                t = b1 >> 4
                if t == 0:
                    b2 = data[pos]; pos += 1
                    length = (b1 & 0xF) + 1; dist = b2 + 1
                elif t == 1:
                    b2 = data[pos]; pos += 1
                    b3 = data[pos]; pos += 1
                    length = ((b1 & 0xF) << 4 | b2 >> 4) + 17
                    dist = ((b2 & 0xF) << 8 | b3) + 1
                else:
                    b2 = data[pos]; pos += 1
                    length = t + 1; dist = ((b1 & 0xF) << 8 | b2) + 1
                for _ in range(length):
                    out.append(out[-dist] if len(out) >= dist else 0)
    return bytes(out[:dec_size])


def compress_lz11(data):
    dec_size = len(data)
    out = bytearray()
    if dec_size < 0x1000000:
        out += bytes([0x11, dec_size & 0xFF, (dec_size >> 8) & 0xFF, (dec_size >> 16) & 0xFF])
    else:
        out += bytes([0x11, 0, 0, 0])
        out += struct.pack('<I', dec_size)
    src = 0
    while src < len(data):
        flag_pos = len(out); out.append(0); flag = 0
        for bit in range(7, -1, -1):
            if src >= len(data): break
            best_len = 0; best_dist = 0
            search_start = max(0, src - 4096)
            for d in range(1, src - search_start + 1):
                match_start = src - d; match_len = 0
                while (src + match_len < len(data) and match_len < 273 and
                       data[match_start + (match_len % d)] == data[src + match_len]):
                    match_len += 1
                if match_len > best_len and match_len >= 3:
                    best_len = match_len; best_dist = d
            if best_len >= 3:
                flag |= (1 << bit); dist1 = best_dist - 1
                if best_len <= 16:
                    out.append(((best_len - 1) << 4) | (dist1 >> 8)); out.append(dist1 & 0xFF)
                elif best_len <= 272:
                    lf = best_len - 17
                    out.append(0x10 | (lf >> 4)); out.append(((lf & 0xF) << 4) | (dist1 >> 8)); out.append(dist1 & 0xFF)
                else:
                    lf = best_len - 273
                    out.append(0x20 | (lf >> 12)); out.append((lf >> 4) & 0xFF)
                    out.append(((lf & 0xF) << 4) | (dist1 >> 8)); out.append(dist1 & 0xFF)
                src += best_len
            else:
                out.append(data[src]); src += 1
        out[flag_pos] = flag
    return bytes(out)


def read_palette(data, stex):
    pal_rel = struct.unpack_from('<I', data, stex + 0x18)[0]
    pal_sz  = struct.unpack_from('<I', data, stex + 0x1C)[0]
    pal_off = stex + pal_rel
    n = min(pal_sz // 2, 256)
    palette = [(0, 0, 0, 0)] * n
    for i in range(1, n):
        off = pal_off + i * 2
        if off + 2 > len(data): break
        c = struct.unpack_from('<H', data, off)[0]
        palette[i] = ((c & 0x1F) << 3, ((c >> 5) & 0x1F) << 3, ((c >> 10) & 0x1F) << 3, 255)
    return palette


def render_ospr(data, stex, palette):
    w = struct.unpack_from('<H', data, stex + 0x0C)[0]
    h = struct.unpack_from('<H', data, stex + 0x0E)[0]
    pix_rel = struct.unpack_from('<I', data, stex + 0x10)[0]
    pix_off = stex + pix_rel
    pix_data = data[pix_off:pix_off + w * h]
    img = Image.new('RGBA', (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            i = y * w + x
            idx = pix_data[i] if i < len(pix_data) else 0
            px[x, y] = palette[idx] if idx < len(palette) else (255, 0, 255, 255)
    return img, w, h, pix_off


def img_to_8bpp(img, palette):
    w, h = img.size
    px = img.load()
    result = bytearray(w * h)
    pal_rgb = [(p[0], p[1], p[2]) for p in palette]
    for y in range(h):
        for x in range(w):
            c = px[x, y]
            r, g, b, a = c[0], c[1], c[2], c[3] if len(c) > 3 else 255
            if a < 128:
                result[y * w + x] = 0; continue
            best = 0; best_dist = 10**9
            for i, pc in enumerate(pal_rgb):
                dist = (r-pc[0])**2 + (g-pc[1])**2 + (b-pc[2])**2
                if dist < best_dist:
                    best_dist = dist; best = i
            result[y * w + x] = best
    return bytes(result)


def draw_chapter_text(img, line1, line2):
    w, h = img.size
    draw = ImageDraw.Draw(img)
    try:
        font_chapter = ImageFont.truetype(FONT_BOLD, 13)
        font_title   = ImageFont.truetype(FONT_BOLD, 14)
    except:
        font_chapter = font_title = ImageFont.load_default()

    px = img.load()
    bg_samples = []
    for sy in range(3, 20):
        for sx in range(3, w // 2):
            c = px[sx, sy]
            bg_samples.append(c[:3])
    avg_r = sum(s[0] for s in bg_samples) // len(bg_samples)
    avg_g = sum(s[1] for s in bg_samples) // len(bg_samples)
    avg_b = sum(s[2] for s in bg_samples) // len(bg_samples)
    fill_color = (avg_r, avg_g, avg_b, 255)

    draw.rectangle([8, 22, w - 10, h - 4], fill=fill_color)
    draw = ImageDraw.Draw(img)

    def draw_centered(draw, text, font, y, fill=(255,255,255), shadow=(0,0,0)):
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        x = (w - tw) // 2
        draw.text((x+1, y+1), text, font=font, fill=shadow)
        draw.text((x-1, y+1), text, font=font, fill=shadow)
        draw.text((x, y+2), text, font=font, fill=shadow)
        draw.text((x, y), text, font=font, fill=fill)

    draw_centered(draw, line1, font_chapter, 30)
    draw_centered(draw, line2, font_title, 62)
    draw_centered(draw, "Start from here", font_chapter, 90, fill=(220, 200, 150))
    return img


# Load shared palette from ho_ui_150
pal_source_data = extract_scp.decompress_lz11((SPRITE_DIR / SHARED_PALETTE_SOURCE).read_bytes())
stex_src = pal_source_data.find(b'STEX')
shared_palette = read_palette(pal_source_data, stex_src)
print(f"Loaded shared palette from {SHARED_PALETTE_SOURCE} ({len(shared_palette)} colors)")

for fname, (line1, line2) in CHAPTERS.items():
    src = SPRITE_DIR / fname
    raw = src.read_bytes()
    dec_data = extract_scp.decompress_lz11(raw)
    stex = dec_data.find(b'STEX')
    pix_sz = struct.unpack_from('<I', dec_data, stex + 0x14)[0]

    # Render using SHARED palette (not the file's own broken palette)
    img, w, h, pix_off = render_ospr(dec_data, stex, shared_palette)

    # Draw English text
    img_en = draw_chapter_text(img.copy(), line1, line2)

    # Save preview
    preview = PREVIEW_DIR / fname.replace('.ospr', '.png')
    img_en.resize((w*2, h*2), Image.NEAREST).save(preview)
    print(f"  Preview: {preview}")

    # Quantize back to 8bpp using SHARED palette (game uses ho_ui_150's palette at runtime)
    new_pix = img_to_8bpp(img_en, shared_palette)
    assert len(new_pix) == pix_sz, f"pixel size mismatch: {len(new_pix)} != {pix_sz}"

    # Patch pixel data in decompressed ospr
    patched = bytearray(dec_data)
    patched[pix_off:pix_off + pix_sz] = new_pix

    # Recompress via canonical LZ11
    patched_compressed = extract_scp.recompress(bytes(patched), raw)

    out_path = OUT_DIR / fname
    out_path.write_bytes(patched_compressed)
    print(f"  {fname}: {len(raw)} -> {len(patched_compressed)} bytes")

print("\nDone. Run repack_rom.py to rebuild the ROM.")
