"""
Rewrites sysmes.csv with shortened English translations that fit within
the original sysmes.dat byte budget (2010 bytes total = 436 header + 1574 strings).
This ensures sysmes.dat is written in-place by repack_rom.py instead of
being appended, which matters if the game uses hardcoded ROM offsets.
"""

import csv, pathlib

PROJ      = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project")
CSV_PATH  = PROJ / "translation" / "strings" / "sysmes.csv"

# Shortened English translations calculated to fit in exactly 1574 bytes of string data
# (so total file = 436-byte header + 1574 bytes = 2010 bytes = original size)
TRANSLATIONS = {
    0:  "Show furigana?",
    1:  "Save?",
    2:  "Overwrite?",
    3:  "Saved!",
    4:  "Quit?",
    5:  "Done!",
    6:  "Saving.\nDon't turn off.",
    7:  "Saved!",
    8:  "Init.\nDon't turn off.",
    9:  "Save error!\nCheck card.",
    10: "Read error!\nCheck card.",
    11: "Corrupted!\nDeleting.\nDon't turn off.",
    12: "Deleted!",
    13: "Write error!\nCheck card.",
    14: "Overwriting.\nDon't turn off.",
    15: "Delete save?",
    16: "Deleting.\nDon't turn off.",
    17: "Deleted!",
    18: "Save here?",
    19: "Delete error!\nCheck card.",
    20: "Write failed!\nCheck card.",
    21: "Select save.",
    22: "Select play.",
    23: "Select delete.",
    24: "0123456789",
    25: "   hr   m",
    26: "New File",
    27: "Prologue",
    28: "Ch.1 Fraud Tower",
    29: "Ch.2 Fake Det.",
    30: "Ch.3 Phantom",
    31: "Ch.4 Witch & Death",
    32: "Ch.5 White Tower",
    33: "Final Overture",
    34: "Final End",
    35: "Clear",
    36: "Quiz 1 (1-10)",
    37: "Quiz 2 (11-20)",
    38: "Quiz 3 (21-30)",
    39: "Quiz 4 (31-40)",
    40: "Quiz 5 (41-50)",
    41: "Q.  ",
    42: "Q.   ",
    43: "All Stars",
    44: "Mouri Agency",
    45: "Love Detective",
    46: "Summer Beach",
    47: "Perfect Couple",
    48: "Boys Choir",
    49: "Snow Showdown",
    50: "Det. VS Thief",
    51: "????",
    52: "LP restored!",
    53: "LP already full!",
}


def verify_size():
    """Compute expected file size to confirm it fits in 2010 bytes."""
    count = len(TRANSLATIONS)
    header = 4 + count * 8  # 4 + 54*8 = 436
    string_bytes = 0
    for text in TRANSLATIONS.values():
        string_bytes += (len(text) + 1) * 2  # UTF-16LE + null terminator
    total = header + string_bytes
    print(f"  Expected file size: {total} bytes (budget: 2010)")
    if total > 2010:
        print(f"  ERROR: Over budget by {total - 2010} bytes!")
        return False
    return True


def main():
    rows = []
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        for row in reader:
            rows.append(row)

    updated = 0
    for row in rows:
        idx = int(row["index"])
        if idx in TRANSLATIONS:
            row["english"] = TRANSLATIONS[idx]
            updated += 1

    with open(CSV_PATH, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Updated {updated} entries in sysmes.csv")
    verify_size()


if __name__ == "__main__":
    main()
