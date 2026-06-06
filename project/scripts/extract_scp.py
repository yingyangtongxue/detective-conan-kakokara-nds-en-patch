"""
Extract Japanese text from LZ11-compressed SCP script files.
SCP format: UTF-16LE text interleaved with U+E0xx opcodes.
Generates CSV for translation and patches back English text.
"""
import csv, pathlib, struct, sys
sys.stdout.reconfigure(encoding='utf-8')

SCRIPT_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\script")
TRANS_DIR  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings\scripts")
OUT_DIR    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\output\script")
TRANS_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)


def decompress_lz11(data):
    if not data or data[0] != 0x11:
        return data  # not compressed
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
                        # 8-bit length: length in (b1&F)<<4|b2>>4 + 0x11, 3 bytes total
                        b2 = data[pos]; pos += 1; b3 = data[pos]; pos += 1
                        length = ((b1 & 0xF) << 4 | b2 >> 4) + 0x11
                        dist = ((b2 & 0xF) << 8 | b3) + 1
                    elif t == 1:
                        # 16-bit length: 4 bytes total, length + 0x111
                        b2 = data[pos]; pos += 1; b3 = data[pos]; pos += 1; b4 = data[pos]; pos += 1
                        length = ((b1 & 0xF) << 12 | b2 << 4 | b3 >> 4) + 0x111
                        dist = ((b3 & 0xF) << 8 | b4) + 1
                    else:
                        # length = t+1, 2 bytes total
                        b2 = data[pos]; pos += 1
                        length = t + 1; dist = ((b1 & 0xF) << 8 | b2) + 1
                    for _ in range(length):
                        out.append(out[-dist] if len(out) >= dist else 0)
        except IndexError:
            break
    return bytes(out[:dec_size])


def compress_lz11(data):
    """Simple LZ11 compression (store only, no back-references for simplicity)."""
    dec_size = len(data)
    out = bytearray()
    if dec_size < 0x1000000:
        out += bytes([0x11, dec_size & 0xFF, (dec_size >> 8) & 0xFF, (dec_size >> 16) & 0xFF])
    else:
        out += bytes([0x11, 0, 0, 0]) + struct.pack('<I', dec_size)

    src = 0
    while src < len(data):
        flag_pos = len(out)
        out.append(0)  # flag byte: all literals
        for _ in range(8):
            if src < len(data):
                out.append(data[src])
                src += 1
    return bytes(out)


def is_japanese(c):
    cp = ord(c)
    return (0x3000 <= cp <= 0x9FFF) or (0xFF01 <= cp <= 0xFF60) or cp == 0x000A


def is_katakana_only(text):
    """True if text is pure katakana (furigana reading)."""
    cleaned = text.replace('\n', '').replace('　', '').replace(' ', '')
    if not cleaned:
        return False
    return all(0x30A0 <= ord(c) <= 0x30FF or ord(c) == 0x30FB or ord(c) == 0x30FC for c in cleaned)


def has_kana(text):
    """True if text contains at least one hiragana or katakana character."""
    return any(0x3041 <= ord(c) <= 0x309F or 0x30A1 <= ord(c) <= 0x30FF for c in text)


def extract_text_segments(dec_data):
    """
    Extract all Japanese text segments from decompressed SCP data.
    Returns list of (byte_offset, byte_end, text, is_furigana).
    Skips the SCP binary header (first N bytes per header field at 0x14).
    """
    # SCP header at 0x14 contains the byte offset where bytecode starts
    import struct as _struct
    if len(dec_data) > 0x18 and dec_data[:3] == b'SCP':
        script_start = _struct.unpack_from('<I', dec_data, 0x14)[0]
    else:
        script_start = 0

    segments = []
    i = script_start
    while i < len(dec_data) - 1:
        w = struct.unpack_from('<H', dec_data, i)[0]
        # Valid Japanese text ranges (excludes CJK Extension A 3400-4DBF which is bytecode in practice):
        # U+3000-U+33FF: CJK symbols, hiragana, katakana, bopomofo, compatibility
        # U+4E00-U+9FFF: CJK Unified Ideographs (standard kanji)
        # U+FF01-U+FF60: Fullwidth ASCII
        def is_text_char(c):
            return (0x3000 <= c <= 0x33FF) or (0x4E00 <= c <= 0x9FFF) or (0xFF01 <= c <= 0xFF60) or c == 0x000A or c == 0x0020
        if is_text_char(w):
            start = i
            chars = []
            while i < len(dec_data) - 1:
                w2 = struct.unpack_from('<H', dec_data, i)[0]
                if is_text_char(w2):
                    chars.append(chr(w2))
                    i += 2
                else:
                    break
            txt = ''.join(chars)
            # Require kana: differentiates real text from bytecode operands that land in CJK range
            if any(is_japanese(c) for c in txt) and has_kana(txt):
                segments.append((start, i, txt, is_katakana_only(txt)))
        else:
            i += 2
    return segments


def extract_script(path):
    """Decompress and extract text segments from an SCP file."""
    raw = path.read_bytes()
    dec = decompress_lz11(raw)
    if not dec or dec[:3] != b'SCP':
        return None, []
    segs = extract_text_segments(dec)
    return dec, segs


def patch_script(dec_data, patches):
    """
    Apply English patches to decompressed SCP data.
    patches: list of (byte_offset, byte_end, english_text)
    """
    buf = bytearray(dec_data)
    for start, end, en_text in patches:
        orig_len = end - start  # bytes
        max_chars = orig_len // 2

        # Encode English in UTF-16LE
        en_encoded = en_text.encode('utf-16-le')
        if len(en_encoded) < orig_len:
            # Pad with spaces
            padding = ((orig_len - len(en_encoded)) // 2) * '\x20'.encode('utf-16-le')
            en_encoded = en_encoded + padding
        elif len(en_encoded) > orig_len:
            # Truncate to fit
            en_encoded = en_text[:max_chars].encode('utf-16-le')

        buf[start:start + orig_len] = en_encoded[:orig_len]
    return bytes(buf)


def recompress(dec_data, orig_raw):
    """Re-compress SCP data. Use LZ11 only if original was compressed."""
    if orig_raw[0] == 0x11:
        return compress_lz11(dec_data)
    return dec_data


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['extract', 'patch', 'extract-all'])
    ap.add_argument('--file', help='Specific SCP file to process')
    args = ap.parse_args()

    if args.mode == 'extract-all':
        # Extract all scripts to a single CSV
        all_rows = []
        scripts = sorted(SCRIPT_DIR.glob('*.bin'))
        for path in scripts:
            dec, segs = extract_script(path)
            if dec is None:
                continue
            for start, end, txt, is_furi in segs:
                all_rows.append({
                    'file': path.name,
                    'offset': start,
                    'end': end,
                    'text': txt,
                    'is_furigana': 'yes' if is_furi else 'no',
                    'english': ''
                })

        out_csv = TRANS_DIR.parent / 'scp_all.csv'
        with open(out_csv, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=['file', 'offset', 'end', 'text', 'is_furigana', 'english'])
            w.writeheader()
            w.writerows(all_rows)
        print(f'Extracted {len(all_rows)} text segments from {len(scripts)} scripts -> {out_csv}')

    elif args.mode == 'extract':
        fname = args.file or 'e0_000_00.bin'
        path = SCRIPT_DIR / fname
        dec, segs = extract_script(path)
        if dec is None:
            print(f'Failed to load {fname}')
        else:
            print(f'{fname}: {len(segs)} segments')
            for start, end, txt, is_furi in segs:
                tag = '[FURI]' if is_furi else '[TEXT]'
                print(f'  0x{start:05x}: {tag} {repr(txt)}')

    elif args.mode == 'patch':
        # Patch all scripts using scp_all.csv (global translation file)
        all_csv = TRANS_DIR.parent / 'scp_all.csv'
        if not all_csv.exists():
            print(f'scp_all.csv not found at {all_csv}')
            sys.exit(1)

        # Group rows by file
        from collections import defaultdict
        file_patches = defaultdict(list)
        with open(all_csv, encoding='utf-8-sig', newline='') as f:
            for row in csv.DictReader(f):
                en = row.get('english', '').strip()
                if not en:
                    continue
                file_patches[row['file']].append((int(row['offset']), int(row['end']), en))

        total_patched = 0
        for fname, patches in sorted(file_patches.items()):
            src = SCRIPT_DIR / fname
            if not src.exists():
                continue
            dec, _ = extract_script(src)
            if dec is None:
                continue
            patched_dec = patch_script(dec, patches)
            recompressed = recompress(patched_dec, src.read_bytes())
            out = OUT_DIR / fname
            out.write_bytes(recompressed)
            total_patched += len(patches)
            print(f'  {fname}: {len(patches)} patches applied')

        print(f'Total: {total_patched} patches applied')
