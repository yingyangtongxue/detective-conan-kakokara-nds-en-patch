"""
Extract all translatable strings from the game's data files.
Handles: sysmes.dat, kwdata/*.dat, and SCP script *.bin files.
Outputs CSV files to translation/strings/
"""

import struct, pathlib, csv, re

BASE    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original")
OUT_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings")

# ── high-confidence Japanese character sets ───────────────────────────────────
HIRAGANA = set(range(0x3041, 0x3097))
KATAKANA = set(range(0x30A1, 0x30F7))
CJK_BASE = set(range(0x4E00, 0xA000))   # broad CJK (kanji)
FULLWIDTH = set(range(0xFF01, 0xFF9F))
JP_PUNCT  = {0x3000, 0x3001, 0x3002, 0x300C, 0x300D, 0x300E, 0x300F,
             0x3010, 0x3011, 0x30FB, 0x2026, 0x2018, 0x2019, 0x201C, 0x201D,
             0xFF01, 0xFF1F, 0xFF08, 0xFF09, 0x3008, 0x3009, 0xFF0E, 0xFF0C,
             0x30FC, 0x2015, 0x2212}
ASCII_OK  = set(range(0x0020, 0x007F)) | {0x000A}

HIGH_CONF = HIRAGANA | KATAKANA | JP_PUNCT  # definitely Japanese


def is_jp_char(cp):
    return cp in HIGH_CONF or cp in CJK_BASE or cp in FULLWIDTH or cp in ASCII_OK

def is_high_conf_jp(cp):
    return cp in HIGH_CONF


def read_u16le(data, off):
    return struct.unpack_from("<H", data, off)[0]

def read_u32le(data, off):
    return struct.unpack_from("<I", data, off)[0]


# ── UTF-16LE table format (sysmes.dat / kwdata/*.dat) ────────────────────────

def parse_utf16_table(data):
    """
    Parse files with the format:
      [4 bytes LE] count
      [count * 8 bytes] table of (char_count: u32, byte_offset: u32) entries
      [string data] null-terminated UTF-16LE strings
    Returns list of (index, char_count, byte_offset, text).
    """
    if len(data) < 4:
        return []
    count = read_u32le(data, 0)
    if count == 0 or count > 10000:
        return []
    table_end = 4 + count * 8
    if table_end > len(data):
        return []
    results = []
    for i in range(count):
        e = 4 + i * 8
        char_count = read_u32le(data, e)
        byte_off   = read_u32le(data, e + 4)
        if byte_off == 0 and char_count == 0:
            results.append((i, 0, 0, ""))
            continue
        end = byte_off + (char_count + 1) * 2
        if end > len(data):
            results.append((i, char_count, byte_off, ""))
            continue
        raw = data[byte_off:end]
        try:
            text = raw.decode("utf-16-le", errors="replace").rstrip("\x00")
        except Exception:
            text = ""
        results.append((i, char_count, byte_off, text))
    return results


# ── SCP script text extractor ────────────────────────────────────────────────

def extract_scp_strings(data, min_hc=2, min_len=3):
    """
    Find UTF-16LE text strings embedded in SCP bytecode.
    Strategy:
      - Scan every byte offset (not just even-aligned)
      - A "string" must start with a high-confidence Japanese char
      - Must contain at least min_hc high-confidence chars
      - Must be at least min_len characters long
    Returns list of (start_byte, end_byte, text).
    """
    results = []
    i = 0
    n = len(data)

    while i < n - 1:
        cp = read_u16le(data, i)
        if cp in HIGH_CONF:
            # possible string start — scan forward
            j = i
            chars = []
            hc_count = 0
            while j < n - 1:
                c = read_u16le(data, j)
                if c == 0:
                    j += 2
                    break
                if not is_jp_char(c):
                    break
                chars.append(chr(c))
                if is_high_conf_jp(c):
                    hc_count += 1
                j += 2

            if len(chars) >= min_len and hc_count >= min_hc:
                text = "".join(chars)
                results.append((i, j, text))
                i = j
                continue
        i += 1

    # deduplicate: remove overlapping shorter matches
    deduped = []
    prev_end = -1
    for (s, e, t) in sorted(results, key=lambda x: x[0]):
        if s >= prev_end:
            deduped.append((s, e, t))
            prev_end = e
    return deduped


# ── Writers ──────────────────────────────────────────────────────────────────

def write_csv(path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(fieldnames)
        for row in rows:
            w.writerow(row)


# ── Main extraction logic ─────────────────────────────────────────────────────

def extract_sysmes():
    src = BASE / "data/mess/sysmes.dat"
    if not src.exists():
        print("sysmes.dat not found"); return
    data = src.read_bytes()
    entries = parse_utf16_table(data)
    rows = []
    for idx, char_count, byte_off, text in entries:
        rows.append([idx, char_count, byte_off, text, "", ""])
    out = OUT_DIR / "sysmes.csv"
    write_csv(out, rows, ["index", "char_count", "byte_offset", "japanese", "english", "notes"])
    print(f"sysmes.dat: {len(rows)} strings → {out.name}")


def extract_kwdata():
    kw_dir = BASE / "data/kwdata"
    if not kw_dir.exists():
        print("kwdata dir not found"); return
    all_rows = []
    file_count = 0
    for f in sorted(kw_dir.glob("*.dat")):
        data = f.read_bytes()
        entries = parse_utf16_table(data)
        for idx, char_count, byte_off, text in entries:
            if text:
                all_rows.append([f.name, idx, char_count, byte_off, text, "", ""])
        file_count += 1
    out = OUT_DIR / "kwdata.csv"
    write_csv(out, all_rows, ["filename", "index", "char_count", "byte_offset", "japanese", "english", "notes"])
    print(f"kwdata: {file_count} files, {len(all_rows)} strings → {out.name}")


def extract_scripts():
    script_dir = BASE / "data/script"
    if not script_dir.exists():
        print("script dir not found"); return

    total = 0
    for f in sorted(script_dir.glob("*.bin")):
        data = f.read_bytes()
        strings = extract_scp_strings(data)
        if not strings:
            continue
        rows = []
        for start, end, text in strings:
            byte_len = end - start
            rows.append([start, end, byte_len, text, "", ""])
        out = OUT_DIR / "scripts" / f"{f.stem}.csv"
        write_csv(out, rows, ["start_byte", "end_byte", "byte_len", "japanese", "english", "notes"])
        total += len(rows)

    print(f"scripts: {total} strings extracted")


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "scripts").mkdir(exist_ok=True)
    print("Extracting strings...")
    extract_sysmes()
    extract_kwdata()
    extract_scripts()
    print("Done.")
