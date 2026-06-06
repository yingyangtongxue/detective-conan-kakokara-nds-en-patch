"""
Word-wraps all English translations in kwdata.csv to the profile box width.
The profile box is 13 full-width cells wide (measured from the original
Japanese, whose lines never exceed 13 chars). English renders one glyph per
full-width cell, so it must wrap at the SAME 13 chars — wrapping wider (the old
WIDTH=22) made every line overflow and clip off the right edge of the box.

Idempotent: first UN-wraps existing single newlines back to spaces (recovering
the prose), preserving blank-line paragraph breaks, then re-wraps at WIDTH.
"""

import csv, pathlib, re

PROJ     = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project")
CSV_PATH = PROJ / "translation" / "strings" / "kwdata.csv"
WIDTH    = 13  # chars/line. The profile/keyword boxes clip at ~14 chars, so 13
               # is the safe max (17 clipped "midnight"->"midnigh"). Long English
               # profiles get cramped vertically, but that beats losing letters.


def wrap_paragraph(para: str, width: int) -> str:
    """Wrap a single paragraph (no existing newlines) at word boundaries."""
    words = para.split()
    if not words:
        return ""
    lines = []
    current = ""
    for word in words:
        if not current:
            current = word
        elif len(current) + 1 + len(word) <= width:
            current += " " + word
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return "\n".join(lines)


def wrap_text(text: str, width: int = WIDTH) -> str:
    """Un-wrap (recover prose) then re-wrap at `width`, preserving paragraph
    breaks (blank lines). Single newlines are treated as soft wraps and become
    spaces; double newlines separate paragraphs and are kept."""
    paragraphs = re.split(r"\n[ \t]*\n", text)   # blank line = paragraph break
    out = []
    for para in paragraphs:
        prose = " ".join(para.split())            # collapse soft newlines+spaces
        if prose:
            out.append(wrap_paragraph(prose, width))
    return "\n\n".join(out).strip()


def main():
    rows = []
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        for row in reader:
            rows.append(row)

    # The character-profile box (kwPerson) is wider than the testimony/evidence
    # box (kwTesti/kwProof), which clips at ~14. Wrap each to its own box width.
    def width_for(fname):
        return 15 if fname.startswith("kwPerson") else WIDTH

    wrapped = 0
    for row in rows:
        en = row.get("english", "").strip()
        if not en:
            continue
        new_en = wrap_text(en, width_for(row["filename"]))
        if new_en != en:
            row["english"] = new_en
            wrapped += 1

    with open(CSV_PATH, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Word-wrapped {wrapped} entries in kwdata.csv (width={WIDTH})")


if __name__ == "__main__":
    main()
