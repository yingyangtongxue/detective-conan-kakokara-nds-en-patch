"""
Translate and insert movdata location name strings.
Format: u16 index, u16 char_count, u16 x, u16 y, UTF-16LE text, u16 null
"""
import pathlib, struct


def font_safe(en):
    """Map ASCII apostrophe/quotes/dashes to typographic glyphs present in the JP font."""
    en = en.replace('``', '"').replace("''", '"')
    en = en.replace('“', '"').replace('”', '"')
    out, open_dq = [], True
    for ch in en:
        if ch == '"':
            out.append('“' if open_dq else '”')
            open_dq = not open_dq
        else:
            out.append(ch)
    en = ''.join(out)
    en = en.replace('‘', '’').replace("'", '’')
    en = en.replace('—', '―').replace('–', '―')
    return en

ORIG_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\movdata")
OUT_DIR  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\output\movdata")

TRANSLATIONS = {
    0:   "1F  Reception",
    1:   "East Tower 1F",
    2:   "Base Tower Roof",
    3:   "Party Hall Stage",
    4:   "Party Hall Window",
    5:   "48F  Obs. Deck",
    6:   "48F  Trash Area",
    7:   "Office Balcony",
    8:   "53F  Office",
    100: "3F  Naruzawa's Room",
    101: "Classroom",
    102: "Game Room",
    103: "Lounge",
    104: "Resource Room",
    105: "Office",
    106: "Agency Reception",
    200: "Karaoke Izumi Lobby",
    201: "Karaoke Izumi 2F",
    202: "Rm 201 Kasahara",
    203: "Karaoke Izumi 3F",
    204: "Rm 301 Small Room",
    205: "Karaoke Izumi 4F",
    206: "Rm 401 Wataya",
    207: "Rm 402 Club Room",
    208: "Stairway Hall",
    209: "Emergency Stairs",
    210: "Rooftop",
    211: "Karaoke Izumi Outside",
    300: "Kimiko's Room",
    301: "Azrael's Room",
    302: "Michelle's Room",
    303: "Madam Edano's Room",
    304: "Common Room",
    305: "Lobby",
    306: "Fortune House Front",
    307: "Fortune House Back",
    308: "On the Roof",
    400: "Campus Front",
    401: "Kunimatsu Lab",
    402: "Kunimatsu's Office",
    403: "Hallway",
    404: "School Cafeteria",
    405: "Student Co-op",
    406: "Waiting Room",
}

def patch_movdata():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    count = 0

    for src in sorted(ORIG_DIR.glob("movdata*.dat")):
        data = src.read_bytes()
        if len(data) < 8:
            continue

        idx       = struct.unpack_from("<H", data, 0)[0]
        orig_cnt  = struct.unpack_from("<H", data, 2)[0]
        x_val     = struct.unpack_from("<H", data, 4)[0]
        y_val     = struct.unpack_from("<H", data, 6)[0]

        if idx in TRANSLATIONS:
            en_text = font_safe(TRANSLATIONS[idx])
        else:
            # Keep original text
            en_text = data[8:8+orig_cnt*2].decode("utf-16-le", errors="replace").rstrip("\x00")

        en_encoded = en_text.encode("utf-16-le")
        new_cnt = len(en_text)

        out = struct.pack("<HHHH", idx, new_cnt, x_val, y_val)
        out += en_encoded + b"\x00\x00"

        (OUT_DIR / src.name).write_bytes(out)
        count += 1

    print(f"  movdata: {count} files patched -> {OUT_DIR}")


if __name__ == "__main__":
    patch_movdata()
