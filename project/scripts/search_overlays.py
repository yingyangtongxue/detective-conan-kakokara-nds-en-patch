"""
Search all 21 ARM9 overlays for Japanese menu text.
Overlays are code pages loaded separately from the main ARM9.
"""
import pathlib, struct, sys
sys.stdout.reconfigure(encoding="utf-8")

ROM_PATH = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan).nds")
rom = ROM_PATH.read_bytes()

fat_off  = struct.unpack_from("<I", rom, 0x48)[0]
ov9_off  = struct.unpack_from("<I", rom, 0x50)[0]
ov9_size = struct.unpack_from("<I", rom, 0x54)[0]
n_ov9 = ov9_size // 32

MENU_TERMS_UTF16 = [
    "はじめから", "つづきから", "おまけ", "スタート",
    "タイトル", "ゲーム", "コンフィグ", "セーブ",
    "もどる", "やめる",
]

def extract_jp_runs(data, min_len=3):
    results = []
    i = 0
    while i < len(data) - 3:
        ch = data[i] | (data[i+1] << 8)
        if (0x3040 <= ch <= 0x30FF) or (0x4E00 <= ch <= 0x9FFF) or (0xFF01 <= ch <= 0xFF5E):
            run = []
            j = i
            while j < len(data) - 1:
                ch2 = data[j] | (data[j+1] << 8)
                if ((0x3040 <= ch2 <= 0x30FF) or (0x4E00 <= ch2 <= 0x9FFF) or
                        (0xFF01 <= ch2 <= 0xFF5E) or (0x20 <= ch2 <= 0x7E and ch2) or
                        ch2 in (0x0A, 0x3000, 0x300C, 0x300D, 0x3001, 0x3002)):
                    if ch2:
                        run.append(chr(ch2))
                else:
                    break
                j += 2
            text = "".join(run).strip()
            if len(text) >= min_len:
                results.append((i, text))
            i = max(j, i + 2)
        else:
            i += 2
    return results

print(f"Scanning {n_ov9} overlays...")
for ov_idx in range(n_ov9):
    entry_off = ov9_off + ov_idx * 32
    file_id = struct.unpack_from("<I", rom, entry_off + 24)[0]
    ov_start = struct.unpack_from("<I", rom, fat_off + file_id * 8)[0]
    ov_end   = struct.unpack_from("<I", rom, fat_off + file_id * 8 + 4)[0]
    ov_data  = rom[ov_start:ov_end]

    runs = extract_jp_runs(ov_data, min_len=3)
    clean_runs = [(off, s) for off, s in runs if all(
        (0x3040 <= ord(c) <= 0x9FFF) or (0xFF01 <= ord(c) <= 0xFF5E) or c.isascii()
        for c in s
    )]

    if clean_runs:
        print(f"\nOverlay {ov_idx} (file {file_id}, {len(ov_data)} bytes): {len(clean_runs)} text runs")
        for off, s in clean_runs[:30]:
            print(f"  0x{off:04x}: {s[:80]}")
    else:
        print(f"Overlay {ov_idx} (file {file_id}, {len(ov_data)} bytes): no clean JP text")
