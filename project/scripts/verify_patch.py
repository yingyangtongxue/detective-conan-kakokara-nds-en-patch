"""Verify that output script files match what the CSV patches would produce."""
import csv, struct, pathlib, sys
sys.stdout.reconfigure(encoding='utf-8')

SCRIPT_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\script")
OUT_DIR    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\output\script")
ALL_CSV    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings\scp_all.csv")

def decompress_lz11(data):
    if not data or data[0] != 0x11:
        return data
    dec_size = data[1] | (data[2] << 8) | (data[3] << 16)
    pos = 4 if dec_size else 8
    if not dec_size:
        dec_size = data[4] | (data[5] << 8) | (data[6] << 16) | (data[7] << 24)
    out = bytearray()
    while len(out) < dec_size and pos < len(data):
        try:
            flags = data[pos]; pos += 1
            for bit in range(7, -1, -1):
                if len(out) >= dec_size or pos >= len(data): break
                if not (flags >> bit & 1):
                    if pos < len(data): out.append(data[pos]); pos += 1
                else:
                    if pos >= len(data): break
                    b1 = data[pos]; pos += 1; t = b1 >> 4
                    if t == 0:
                        b2 = data[pos]; pos += 1
                        length = (b1 & 0xF) + 1; dist = b2 + 1
                    elif t == 1:
                        b2 = data[pos]; pos += 1; b3 = data[pos]; pos += 1
                        length = ((b1 & 0xF) << 4 | b2 >> 4) + 17
                        dist = ((b2 & 0xF) << 8 | b3) + 1
                    else:
                        b2 = data[pos]; pos += 1
                        length = t + 1; dist = ((b1 & 0xF) << 8 | b2) + 1
                    for _ in range(length):
                        out.append(out[-dist] if len(out) >= dist else 0)
        except IndexError:
            break
    return bytes(out[:dec_size])

def compress_lz11(data):
    dec_size = len(data)
    out = bytearray()
    if dec_size < 0x1000000:
        out += bytes([0x11, dec_size & 0xFF, (dec_size >> 8) & 0xFF, (dec_size >> 16) & 0xFF])
    else:
        out += bytes([0x11, 0, 0, 0]) + struct.pack('<I', dec_size)
    src = 0
    while src < len(data):
        out.append(0)
        for _ in range(8):
            if src < len(data):
                out.append(data[src])
                src += 1
    return bytes(out)

def patch_script(dec_data, patches):
    buf = bytearray(dec_data)
    for start, end, en_text in patches:
        orig_len = end - start
        max_chars = orig_len // 2
        en_encoded = en_text.encode('utf-16-le')
        if len(en_encoded) < orig_len:
            padding = ((orig_len - len(en_encoded)) // 2) * '\x20'.encode('utf-16-le')
            en_encoded = en_encoded + padding
        elif len(en_encoded) > orig_len:
            en_encoded = en_text[:max_chars].encode('utf-16-le')
        buf[start:start + orig_len] = en_encoded[:orig_len]
    return bytes(buf)

# Load patches for a specific file
from collections import defaultdict
file_patches = defaultdict(list)
with open(ALL_CSV, encoding='utf-8-sig', newline='') as f:
    for row in csv.DictReader(f):
        en = row.get('english', '').strip()
        if not en:
            continue
        file_patches[row['file']].append((int(row['offset']), int(row['end']), en))

# Check e0_000_00.bin
fname = 'e0_000_00.bin'
src = SCRIPT_DIR / fname
raw = src.read_bytes()
dec = decompress_lz11(raw)
expected_dec = patch_script(dec, file_patches[fname])
expected_compressed = compress_lz11(expected_dec)
actual_compressed = (OUT_DIR / fname).read_bytes()

print(f"Expected size: {len(expected_compressed)}, Actual size: {len(actual_compressed)}")
if expected_compressed == actual_compressed:
    print("MATCH: output file matches CSV-based patch exactly")
else:
    print("MISMATCH: output file differs from CSV-based patch!")
    # Find first difference
    for i in range(min(len(expected_compressed), len(actual_compressed))):
        if expected_compressed[i] != actual_compressed[i]:
            print(f"  First diff at byte {i}: expected 0x{expected_compressed[i]:02X}, got 0x{actual_compressed[i]:02X}")
            break
    # Check decompressed diff
    actual_dec = decompress_lz11(actual_compressed)
    diffs = [(i, expected_dec[i], actual_dec[i]) for i in range(min(len(expected_dec), len(actual_dec))) if expected_dec[i] != actual_dec[i]]
    print(f"  Decompressed diffs: {len(diffs)}")
    if diffs:
        print("  First 10 decompressed diffs (offset, expected, actual):")
        for off, exp, act in diffs[:10]:
            print(f"    0x{off:05X}: expected 0x{exp:02X} ('{chr(exp) if 0x20<=exp<=0x7E else '?'}'), got 0x{act:02X} ('{chr(act) if 0x20<=act<=0x7E else '?'}')")
