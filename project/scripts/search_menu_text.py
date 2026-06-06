"""
Search all game data files for Japanese menu button text.
Also examine unknown .bin files and SCP scripts for button labels.
"""
import pathlib, struct, sys
sys.stdout.reconfigure(encoding="utf-8")

ORIG = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data")
ROM  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan).nds")

# Common title-screen / UI phrases
TARGETS = [
    "はじめから", "つづきから", "おまけ", "タイトルへ",
    "スタート", "ニューゲーム", "コンテニュー",
    "オプション", "セーブ", "ロード", "やめる",
    "ゲームを", "もどる", "ボイス", "テスト",
    "最初から", "初めから",
]

def find_in_data(data: bytes, label: str) -> list:
    """Find all UTF-16LE occurrences of term in data."""
    enc = label.encode("utf-16-le")
    found = []
    pos = 0
    while True:
        pos = data.find(enc, pos)
        if pos < 0:
            break
        found.append(pos)
        pos += 2
    return found


def extract_jp_strings(data: bytes, min_len=3) -> list:
    """Extract all JP/ASCII text runs from binary data."""
    results = []
    i = 0
    while i < len(data) - 3:
        ch = data[i] | (data[i+1] << 8)
        is_jp = (0x3040 <= ch <= 0x30FF) or (0x4E00 <= ch <= 0x9FFF) or (0xFF01 <= ch <= 0xFF5E)
        if is_jp:
            run = []
            j = i
            while j < len(data) - 1:
                ch2 = data[j] | (data[j+1] << 8)
                if ((0x3040 <= ch2 <= 0x30FF) or (0x4E00 <= ch2 <= 0x9FFF) or
                        (0xFF01 <= ch2 <= 0xFF5E) or (0x20 <= ch2 <= 0x7E) or ch2 == 0x0A or ch2 == 0x3000):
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


print("=" * 60)
print("1) Searching unknown .bin files for menu button text")
print("=" * 60)

for unk in sorted(ORIG.glob("unknown*.bin")):
    data = unk.read_bytes()
    strings = extract_jp_strings(data, min_len=2)
    short_strings = [(off, s) for off, s in strings if 2 <= len(s) <= 15]
    if short_strings:
        print(f"\n{unk.name} ({len(data)} bytes) - short JP strings:")
        for off, s in short_strings[:40]:
            print(f"  0x{off:04x}: {s}")


print()
print("=" * 60)
print("2) Small SCP scripts (potential menu scripts)")
print("=" * 60)

script_dir = ORIG / "script"
small_scripts = sorted(
    [(f.stat().st_size, f) for f in script_dir.iterdir()],
    key=lambda x: x[0]
)
for size, f in small_scripts[:20]:
    data = f.read_bytes()
    strings = extract_jp_strings(data, min_len=2)
    if strings:
        print(f"\n{f.name} ({size} bytes):")
        for off, s in strings[:10]:
            print(f"  0x{off:04x}: {s[:60]}")
    else:
        print(f"\n{f.name} ({size} bytes): no JP text")
