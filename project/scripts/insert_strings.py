"""
Insert translated strings back into game data files.
Handles: sysmes.dat, kwdata/*.dat, and SCP script *.bin files.
"""

import csv, pathlib, struct

PROJ      = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project")
ORIG_DIR  = PROJ / "original"
TRANS_DIR = PROJ / "translation" / "strings"
OUT_DIR   = PROJ / "output"


def write_u32le(val):
    return struct.pack("<I", val)


def font_safe(en):
    """The JP game font has no ASCII apostrophe/quote glyphs (U+0027/U+0022);
    they render blank ("Ran s" instead of "Ran's"). Map them to typographic
    punctuation the Japanese font carries, pairing double quotes (open/close)."""
    en = en.replace('``', '"').replace("''", '"')
    en = en.replace('“', '"').replace('”', '"')   # normalize curly
    out, open_dq = [], True
    for ch in en:
        if ch == '"':
            out.append('“' if open_dq else '”')
            open_dq = not open_dq
        else:
            out.append(ch)
    en = ''.join(out)
    en = en.replace('‘', '’').replace("'", '’')  # apostrophe -> ’
    en = en.replace('—', '―').replace('–', '―')  # em/en dash -> U+2015
    return en


# ── UTF-16LE table format (sysmes.dat / kwdata/*.dat) ────────────────────────

def rebuild_utf16_table(entries):
    """
    Rebuild a file with the UTF-16LE table format from (index, text) pairs.
    entries: list of (char_count, byte_offset_orig, text) — we recompute offsets.
    Returns bytes.
    """
    count = len(entries)
    # Compute new string data
    strings_data = bytearray()
    offsets = []
    char_counts = []
    table_end = 4 + count * 8

    for _, _, text in entries:
        off = table_end + len(strings_data)
        offsets.append(off)
        encoded = text.encode("utf-16-le") + b"\x00\x00"  # null-terminated UTF-16LE
        char_counts.append(len(text))
        strings_data.extend(encoded)

    # Build output
    out = bytearray()
    out.extend(write_u32le(count))
    for i in range(count):
        out.extend(write_u32le(char_counts[i]))
        out.extend(write_u32le(offsets[i]))
    out.extend(strings_data)
    return bytes(out)


def insert_sysmes():
    src_path = ORIG_DIR / "data" / "mess" / "sysmes.dat"
    csv_path = TRANS_DIR / "sysmes.csv"
    out_path = OUT_DIR / "mess" / "sysmes.dat"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if not csv_path.exists():
        print("  sysmes.csv not found, skipping"); return

    rows = []
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            en = row["english"].strip() if row["english"].strip() else row["japanese"]
            rows.append((int(row["char_count"]), int(row["byte_offset"]), font_safe(en)))

    data = rebuild_utf16_table(rows)
    out_path.write_bytes(data)
    print(f"  sysmes.dat: {len(rows)} strings -> {out_path}")


def insert_kwdata():
    orig_dir = ORIG_DIR / "data" / "kwdata"
    csv_path = TRANS_DIR / "kwdata.csv"
    out_dir  = OUT_DIR / "kwdata"
    out_dir.mkdir(parents=True, exist_ok=True)

    if not csv_path.exists():
        print("  kwdata.csv not found, skipping"); return

    # Group by filename
    by_file = {}
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            fname = row["filename"]
            en = row["english"].strip() if row["english"].strip() else row["japanese"]
            by_file.setdefault(fname, []).append(
                (int(row["index"]), int(row["char_count"]), int(row["byte_offset"]), font_safe(en))
            )

    for fname, entries in sorted(by_file.items()):
        entries.sort(key=lambda x: x[0])
        rebuild_entries = [(cc, off, en) for _, cc, off, en in entries]
        data = rebuild_utf16_table(rebuild_entries)
        out_path = out_dir / fname
        out_path.write_bytes(data)

    print(f"  kwdata: {len(by_file)} files rebuilt -> {out_dir}")


# ── SCP script patcher ────────────────────────────────────────────────────────

def patch_script(orig_data: bytes, translations: list[tuple]) -> bytes:
    """
    Patch SCP script bytecode by replacing UTF-16LE text at known positions.
    translations: list of (start_byte, end_byte, byte_len, english_text)
    If English is shorter: pad with spaces (U+0020) in UTF-16LE.
    If English is longer: truncate to fit, ending with ellipsis if possible.
    """
    buf = bytearray(orig_data)

    for start, end, byte_len, en_text in sorted(translations, key=lambda x: x[0], reverse=True):
        if not en_text.strip():
            continue  # skip untranslated

        # Encode English as UTF-16LE
        en_bytes = en_text.encode("utf-16-le")
        available = byte_len  # bytes available (exact match with original)

        if len(en_bytes) < available:
            # Pad with UTF-16LE spaces (0x20 0x00)
            padding = ((available - len(en_bytes)) // 2) * b"\x20\x00"
            en_bytes = en_bytes + padding

        if len(en_bytes) > available:
            # Truncate: keep as many chars as fit (2 bytes each)
            max_chars = available // 2
            if max_chars >= 1:
                truncated = en_text[:max_chars - 1] + "…" if max_chars > 1 else en_text[:max_chars]
                en_bytes = truncated.encode("utf-16-le")
            en_bytes = en_bytes[:available]

        buf[start:start + len(en_bytes)] = en_bytes

    return bytes(buf)


def insert_scripts():
    script_orig = ORIG_DIR / "data" / "script"
    csv_dir     = TRANS_DIR / "scripts"
    out_dir     = OUT_DIR / "script"
    out_dir.mkdir(parents=True, exist_ok=True)

    if not csv_dir.exists():
        print("  No script CSVs found, skipping"); return

    total_files = 0
    total_strings = 0

    for csv_path in sorted(csv_dir.glob("*.csv")):
        stem = csv_path.stem
        orig_path = script_orig / f"{stem}.bin"
        if not orig_path.exists():
            continue

        translations = []
        with open(csv_path, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                en = row.get("english", "").strip()
                if en:
                    translations.append((
                        int(row["start_byte"]),
                        int(row["end_byte"]),
                        int(row["byte_len"]),
                        en
                    ))

        if not translations:
            continue

        orig_data = orig_path.read_bytes()
        patched = patch_script(orig_data, translations)
        out_path = out_dir / f"{stem}.bin"
        out_path.write_bytes(patched)
        total_files += 1
        total_strings += len(translations)

    print(f"  scripts: {total_files} files patched, {total_strings} strings -> {out_dir}")


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Inserting translations...")
    insert_sysmes()
    insert_kwdata()
    insert_scripts()
    print("Done.")
