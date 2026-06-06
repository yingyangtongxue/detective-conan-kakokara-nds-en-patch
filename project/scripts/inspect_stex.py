"""
Inspect STEX header of ho_ui sprites to determine pixel format.
"""
import pathlib, struct, sys
sys.stdout.reconfigure(encoding="utf-8")

SPRITE_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\sprite")


def decompress_lz11(data):
    if data[0] != 0x11:
        return data  # not compressed
    dec_size = data[1] | (data[2] << 8) | (data[3] << 16)
    pos = 4 if dec_size else 8
    if not dec_size:
        dec_size = data[4] | (data[5] << 8) | (data[6] << 16) | (data[7] << 24)
    out = bytearray()
    while len(out) < dec_size and pos < len(data):
        flags = data[pos]; pos += 1
        for bit in range(7, -1, -1):
            if len(out) >= dec_size or pos >= len(data): break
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
                    length = ((b1 & 0xF) << 4 | b2 >> 4) + 17; dist = ((b2 & 0xF) << 8 | b3) + 1
                else:
                    b2 = data[pos]; pos += 1
                    length = t + 1; dist = ((b1 & 0xF) << 8 | b2) + 1
                for _ in range(length):
                    out.append(out[-dist] if len(out) >= dist else 0)
    return bytes(out[:dec_size])


targets = [
    "ho_ui_150_sp.ospr",  # known-good 8bpp
    "ho_ui_156_sp.ospr",  # same size as chapter buttons
    "ho_ui_450_sp.ospr",  # large, different index
    "ho_ui_458_sp.ospr",  # smaller
    "ho_ui_550_sp.ospr",  # tiny
    "ho_ui_600_sp.ospr",  # medium
    "ho_ui_649_sp.ospr",  # small
]

for fname in targets:
    f = SPRITE_DIR / fname
    if not f.exists():
        print(f"{fname}: NOT FOUND"); continue
    raw = f.read_bytes()
    data = decompress_lz11(raw)
    if data[:4] != b'ospr':
        print(f"{fname}: not ospr (magic={data[:4]})")
        continue
    stex = data.find(b'STEX')
    if stex < 0:
        print(f"{fname}: no STEX"); continue

    # Dump full STEX header (first 80 bytes)
    hdr = data[stex:stex+80]
    print(f"\n{fname} (decompressed {len(data)} bytes, STEX@0x{stex:04x}):")
    for i in range(0, 80, 16):
        hex_part = " ".join(f"{b:02x}" for b in hdr[i:i+16])
        print(f"  +{i:02x}: {hex_part}")

    # Parse key fields
    size_field = struct.unpack_from('<I', data, stex + 0x04)[0]
    unk1       = struct.unpack_from('<I', data, stex + 0x08)[0]
    w          = struct.unpack_from('<H', data, stex + 0x0C)[0]
    h          = struct.unpack_from('<H', data, stex + 0x0E)[0]
    unk2       = struct.unpack_from('<I', data, stex + 0x10)[0]
    unk3       = struct.unpack_from('<I', data, stex + 0x14)[0]
    pal_rel    = struct.unpack_from('<I', data, stex + 0x18)[0]
    pal_sz     = struct.unpack_from('<I', data, stex + 0x1C)[0]
    unk4       = struct.unpack_from('<I', data, stex + 0x20)[0]
    unk5       = struct.unpack_from('<I', data, stex + 0x24)[0]
    pix_rel    = struct.unpack_from('<I', data, stex + 0x28)[0]
    pix_sz     = struct.unpack_from('<I', data, stex + 0x2C)[0]

    print(f"  size={size_field} unk1=0x{unk1:08x} w={w} h={h}")
    print(f"  unk2=0x{unk2:08x} unk3=0x{unk3:08x}")
    print(f"  pal_offset=0x{pal_rel:04x} pal_size={pal_sz} ({pal_sz//2} colors)")
    print(f"  unk4=0x{unk4:08x} unk5=0x{unk5:08x}")
    print(f"  pix_offset_rel=0x{pix_rel:04x} pix_size={pix_sz}")
    print(f"  → expected 8bpp={w*h}, 4bpp={w*h//2}")
    if pix_sz > 0:
        bpp = (pix_sz * 8) / (w * h) if w*h > 0 else 0
        print(f"  → actual bpp from pix_size: {bpp:.1f}")
