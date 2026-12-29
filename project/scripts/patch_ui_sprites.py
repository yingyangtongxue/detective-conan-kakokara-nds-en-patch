"""
Patch ho_ui_150-155 chapter selection sprites: replace Japanese text with English.
Process:
  1. Decompress LZ11
  2. Extract STEX pixel data + palette
  3. Draw English text over the Japanese text areas
  4. Quantize back to 8bpp using original palette
  5. Re-encode STEX/ospr
  6. Re-compress LZ11
  7. Save patched ospr file
"""
import pathlib, struct, sys
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp

SPRITE_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")
OUT_DIR    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\output\sprite")
PREVIEW_DIR= pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\sprites\ospr_en")
OUT_DIR.mkdir(parents=True, exist_ok=True)
PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

FONT_BOLD  = r"C:\Windows\Fonts\arialbd.ttf"
FONT_REG   = r"C:\Windows\Fonts\arial.ttf"

# Chapter button content:
# Each sprite = 256×128px, shows chapter number + title + "からはじめる" (cut off at bottom)
# Japanese layout: line1=chapter label ~y=38, line2=title ~y=73, line3=action ~y=108
CHAPTERS = {
    "ho_ui_150_sp.ospr": ("Prologue",          "The Kudo Shinichi Case"),
    "ho_ui_151_sp.ospr": ("Chapter 1",         "Fraud Tower"),
    "ho_ui_152_sp.ospr": ("Chapter 2",         "The Suspect Detective"),
    "ho_ui_153_sp.ospr": ("Chapter 3",         "The Vanishing Phantom"),
    "ho_ui_154_sp.ospr": ("Chapter 4",         "Witch & Death Banquet"),
    "ho_ui_155_sp.ospr": ("Chapter 5",         "Murder at White Tower"),
}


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
                t = b1 >> 4
                if t == 0:
                    b2 = data[pos]; pos += 1
                    length = (b1 & 0xF) + 1
                    dist = b2 + 1
                elif t == 1:
                    b2 = data[pos]; pos += 1
                    b3 = data[pos]; pos += 1
                    length = ((b1 & 0xF) << 4 | b2 >> 4) + 17
                    dist = ((b2 & 0xF) << 8 | b3) + 1
                else:
                    b2 = data[pos]; pos += 1
                    length = t + 1
                    dist = ((b1 & 0xF) << 8 | b2) + 1
                for _ in range(length):
                    out.append(out[-dist] if len(out) >= dist else 0)
    return bytes(out[:dec_size])


def compress_lz11(data):
    """Nintendo LZ11 compression."""
    dec_size = len(data)
    out = bytearray()
    # Header
    if dec_size < 0x1000000:
        out += bytes([0x11, dec_size & 0xFF, (dec_size >> 8) & 0xFF, (dec_size >> 16) & 0xFF])
    else:
        out += bytes([0x11, 0, 0, 0])
        out += struct.pack('<I', dec_size)

    src = 0
    while src < len(data):
        # 8-flag group
        flag_pos = len(out)
        out.append(0)
        flag = 0

        for bit in range(7, -1, -1):
            if src >= len(data):
                break
            # Try to find a back-reference (minimum length 3)
            best_len = 0
            best_dist = 0
            search_start = max(0, src - 4096)
            for d in range(1, src - search_start + 1):
                match_start = src - d
                match_len = 0
                while (src + match_len < len(data) and
                       match_len < 273 and
                       data[match_start + (match_len % d)] == data[src + match_len]):
                    match_len += 1
                if match_len > best_len and match_len >= 3:
                    best_len = match_len
                    best_dist = d

            if best_len >= 3:
                flag |= (1 << bit)
                dist1 = best_dist - 1
                if best_len <= 16:
                    # Normal: 2-byte ref
                    length_field = best_len - 1
                    out.append((length_field << 4) | (dist1 >> 8))
                    out.append(dist1 & 0xFF)
                elif best_len <= 272:
                    # Medium: 3-byte ref
                    lf = best_len - 17
                    out.append(0x10 | (lf >> 4))
                    out.append(((lf & 0xF) << 4) | (dist1 >> 8))
                    out.append(dist1 & 0xFF)
                else:
                    # Long: 4-byte ref
                    lf = best_len - 273
                    out.append(0x20 | (lf >> 12))
                    out.append((lf >> 4) & 0xFF)
                    out.append(((lf & 0xF) << 4) | (dist1 >> 8))
                    out.append(dist1 & 0xFF)
                src += best_len
            else:
                out.append(data[src])
                src += 1

        out[flag_pos] = flag

    return bytes(out)


def load_ospr(raw_data):
    """Decompress and parse ospr/STEX sprite. Returns (dec_data, stex_off, img, palette, pix_off, pix_sz, pal_off, pal_sz, w, h)."""
    data = extract_scp.decompress_lz11(raw_data)
    if not data or data[:4] != b'ospr':
        return None
    stex = data.find(b'STEX')
    if stex < 0:
        return None
    w = struct.unpack_from('<H', data, stex + 0x0C)[0]
    h = struct.unpack_from('<H', data, stex + 0x0E)[0]
    if not (0 < w <= 4096 and 0 < h <= 4096):
        return None
    pix_rel = struct.unpack_from('<I', data, stex + 0x10)[0]
    pix_sz  = struct.unpack_from('<I', data, stex + 0x14)[0]
    pix_off = stex + pix_rel
    pal_off = stex + struct.unpack_from('<I', data, stex + 0x18)[0]
    pal_sz  = struct.unpack_from('<I', data, stex + 0x1C)[0]

    # Build palette as list of (R, G, B, A)
    palette = [(0, 0, 0, 0)]
    for i in range(1, min(pal_sz // 2, 256)):
        off = pal_off + i * 2
        if off + 2 <= len(data):
            c = struct.unpack_from('<H', data, off)[0]
            palette.append(((c & 0x1F) << 3, ((c >> 5) & 0x1F) << 3, ((c >> 10) & 0x1F) << 3, 255))
        else:
            palette.append((255, 0, 255, 255))

    pix_data = data[pix_off:pix_off + pix_sz]
    img = Image.new('RGBA', (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            idx = pix_data[y * w + x] if y * w + x < len(pix_data) else 0
            px[x, y] = palette[idx] if idx < len(palette) else (255, 0, 255, 255)

    return data, stex, img, palette, pix_off, pix_sz, pal_off, pal_sz, w, h


def img_to_8bpp(img, palette):
    """Convert RGBA image back to 8bpp using the closest palette color."""
    w, h = img.size
    px = img.load()
    result = bytearray(w * h)
    pal_rgb = [(p[0], p[1], p[2]) for p in palette]

    for y in range(h):
        for x in range(w):
            c = px[x, y]
            r, g, b, a = c[0], c[1], c[2], c[3] if len(c) > 3 else 255
            if a < 128:
                result[y * w + x] = 0  # transparent
                continue
            # Find nearest palette color
            best = 0
            best_dist = 10**9
            for i, pc in enumerate(pal_rgb):
                dist = (r - pc[0])**2 + (g - pc[1])**2 + (b - pc[2])**2
                if dist < best_dist:
                    best_dist = dist
                    best = i
            result[y * w + x] = best

    return bytes(result)


def draw_chapter_text(img, line1, line2):
    """
    Draw English chapter text onto the sprite.
    line1 = chapter label (e.g., "Chapter 1")
    line2 = chapter title (e.g., "Fraud Tower")
    The bottom "からはじめる" / action line is left as-is (it's mostly cut off).
    """
    w, h = img.size
    draw = ImageDraw.Draw(img)

    # Fonts
    try:
        font_chapter = ImageFont.truetype(FONT_BOLD, 13)
        font_title   = ImageFont.truetype(FONT_BOLD, 14)
    except:
        font_chapter = ImageFont.load_default()
        font_title   = font_chapter

    # Cover the text area with a patch from the background
    # The text occupies roughly y=25..125, x=10..240
    # Sample background color from top-left corner (untextured by text)
    bg_sample_x, bg_sample_y = 10, 10
    px = img.load()
    bg_color = px[bg_sample_x, bg_sample_y][:3]

    # Draw dark semi-transparent rectangle over original text
    # We'll use a darker fill to cover the Japanese text
    text_area = (10, 22, w - 20, h - 12)

    # Sample a larger patch of bg for average
    bg_r, bg_g, bg_b = 0, 0, 0
    samples = 0
    for sx in range(5, 25):
        for sy in range(5, 15):
            c = px[sx, sy]
            bg_r += c[0]; bg_g += c[1]; bg_b += c[2]
            samples += 1
    bg_color = (bg_r//samples, bg_g//samples, bg_b//samples)

    # Fill text area with a darker version of background
    dark_bg = (max(0, bg_color[0]-30), max(0, bg_color[1]-30), max(0, bg_color[2]-30))

    # Draw text positions
    # Line 1 (chapter label): centered, y~38
    # Line 2 (title): centered, y~73
    # Text color: white with shadow

    def draw_text_centered(draw, text, font, y, fill=(255,255,255), shadow=(0,0,0)):
        # Calculate text width
        bbox = draw.textbbox((0, 0), text, font=font)
        tw = bbox[2] - bbox[0]
        x = (w - tw) // 2
        # Shadow
        draw.text((x+1, y+1), text, font=font, fill=shadow)
        draw.text((x-1, y+1), text, font=font, fill=shadow)
        draw.text((x, y+2), text, font=font, fill=shadow)
        # Main text
        draw.text((x, y), text, font=font, fill=fill)

    # Sample average background from the top-left quadrant (no text there)
    # Use a solid fill + slight noise to cover Japanese text cleanly
    bg_samples = []
    for sy in range(3, 20):
        for sx in range(3, w // 2):
            c = px[sx, sy]
            bg_samples.append(c[:3])
    avg_r = sum(s[0] for s in bg_samples) // len(bg_samples)
    avg_g = sum(s[1] for s in bg_samples) // len(bg_samples)
    avg_b = sum(s[2] for s in bg_samples) // len(bg_samples)

    # Fill entire text area with solid background color to erase Japanese
    fill_color = (avg_r, avg_g, avg_b, 255)
    draw2 = ImageDraw.Draw(img)
    # Cover the text rows and the bottom action row
    draw2.rectangle([8, 22, w - 10, h - 4], fill=fill_color)

    # Redraw after clearing
    draw = ImageDraw.Draw(img)
    draw_text_centered(draw, line1, font_chapter, 30)
    draw_text_centered(draw, line2, font_title, 62)
    draw_text_centered(draw, "Start from here", font_chapter, 90, fill=(220, 200, 150))

    return img


def save_ospr(dec_data, new_pix, pix_off, pix_sz, orig_raw):
    """Patch pixel data back into decompressed ospr and re-compress via canonical LZ11."""
    assert len(new_pix) == pix_sz, f"pixel size mismatch: {len(new_pix)} != {pix_sz}"
    patched = bytearray(dec_data)
    patched[pix_off:pix_off + pix_sz] = new_pix
    return extract_scp.recompress(bytes(patched), orig_raw)


for fname, (line1, line2) in CHAPTERS.items():
    src = SPRITE_DIR / fname
    if not src.exists():
        print(f"  {fname}: not found")
        continue

    orig_raw = src.read_bytes()
    result = load_ospr(orig_raw)
    if result is None:
        print(f"  {fname}: failed to load")
        continue

    dec_data, stex_off, img, palette, pix_off, pix_sz, pal_off, pal_sz, w, h = result

    # Draw English text
    img_en = draw_chapter_text(img.copy(), line1, line2)

    # Save preview
    preview = PREVIEW_DIR / fname.replace('.ospr', '.png')
    img_en.resize((w*2, h*2), Image.NEAREST).save(preview)

    # Convert back to 8bpp
    new_pix = img_to_8bpp(img_en, palette)

    # Save patched ospr
    patched_data = save_ospr(dec_data, new_pix, pix_off, pix_sz, orig_raw)
    out_path = OUT_DIR / fname
    out_path.write_bytes(patched_data)

    print(f"  {fname}: {len(orig_raw)} -> {len(patched_data)} bytes, preview saved")

print("\nDone. Preview images in:", PREVIEW_DIR)
print("Patched sprites in:", OUT_DIR)
