"""
Search ROM for Shift-JIS encoded Japanese text (common for DS ARM9 code).
Also search overlays (arm9.bin) and scan SCP scripts for exact menu phrases.
"""
import pathlib, struct, sys
sys.stdout.reconfigure(encoding="utf-8")

ROM_PATH = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan).nds")
ORIG     = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data")

rom = ROM_PATH.read_bytes()

# Menu phrases to search in Shift-JIS
SJIS_TARGETS = [
    "はじめから", "最初から", "つづきから", "おまけ",
    "ゲームスタート", "ゲームをはじめる", "コンフィグ",
    "ボイスモード", "オープニング", "スタッフロール",
    "タイトルへ", "やめる", "もどる", "返す",
]

print("=== Searching ROM for Shift-JIS menu text ===")
found_any = False
for term in SJIS_TARGETS:
    try:
        enc = term.encode("shift-jis")
        pos = rom.find(enc)
        if pos >= 0:
            print(f"  FOUND 0x{pos:08x}: {repr(term)} ({enc.hex()})")
            # Show surrounding bytes
            ctx = rom[max(0,pos-8):pos+len(enc)+16]
            print(f"    Context: {ctx.hex()}")
            found_any = True
        else:
            print(f"  not found: {term}")
    except Exception as e:
        print(f"  error encoding {term}: {e}")

if not found_any:
    print("  None found in Shift-JIS either.")

print()
print("=== ARM9 overlay files ===")
# Check overlays (they're like extra code segments)
arm9_off  = struct.unpack_from("<I", rom, 0x20)[0]
arm9_size = struct.unpack_from("<I", rom, 0x2C)[0]
arm7_off  = struct.unpack_from("<I", rom, 0x30)[0]
arm7_size = struct.unpack_from("<I", rom, 0x3C)[0]

# ARM9 overlay table
ov9_off  = struct.unpack_from("<I", rom, 0x50)[0]
ov9_size = struct.unpack_from("<I", rom, 0x54)[0]
n_ov9 = ov9_size // 32  # each entry is 32 bytes
print(f"ARM9 overlays: {n_ov9}")

# Search each overlay for UTF-16LE and SJIS menu text
for i in range(n_ov9):
    entry = rom[ov9_off + i*32 : ov9_off + i*32 + 32]
    file_id  = struct.unpack_from("<I", entry, 24)[0]
    ov_size  = struct.unpack_from("<I", entry, 8)[0]

    # Get file position from FAT
    fat_off  = struct.unpack_from("<I", rom, 0x48)[0]
    ov_start = struct.unpack_from("<I", rom, fat_off + file_id*8)[0]
    ov_end   = struct.unpack_from("<I", rom, fat_off + file_id*8 + 4)[0]
    ov_data  = rom[ov_start:ov_end]

    for term in ["はじめから", "つづきから", "おまけ"]:
        enc_utf16 = term.encode("utf-16-le")
        try:
            enc_sjis = term.encode("shift-jis")
        except:
            enc_sjis = b""

        p_utf16 = ov_data.find(enc_utf16)
        p_sjis  = ov_data.find(enc_sjis) if enc_sjis else -1

        if p_utf16 >= 0:
            print(f"  Overlay {i} (file {file_id}): {repr(term)} at UTF-16LE offset {p_utf16}")
        if p_sjis >= 0:
            print(f"  Overlay {i} (file {file_id}): {repr(term)} at SJIS offset {p_sjis}")

print()
print("=== Scan for legible multi-char SJIS text in ARM9 ===")
arm9_data = rom[arm9_off:arm9_off+arm9_size]

def extract_sjis_strings(data, min_len=4):
    """Extract Shift-JIS strings from raw bytes."""
    results = []
    i = 0
    while i < len(data):
        b = data[i]
        # SJIS double-byte lead byte
        if (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xEF):
            if i+1 < len(data):
                try:
                    run = bytearray()
                    j = i
                    while j < len(data)-1:
                        b2 = data[j]
                        if (0x81 <= b2 <= 0x9F) or (0xE0 <= b2 <= 0xEF):
                            if j+1 < len(data):
                                pair = bytes([data[j], data[j+1]])
                                try:
                                    ch = pair.decode("shift-jis")
                                    run.extend(pair)
                                    j += 2
                                except:
                                    break
                            else:
                                break
                        elif 0x20 <= b2 <= 0x7E:  # ASCII
                            run.append(b2)
                            j += 1
                        else:
                            break
                    if len(run) >= min_len * 2:  # rough byte estimate
                        text = run.decode("shift-jis", errors="replace")
                        if len(text) >= min_len:
                            results.append((i, text))
                    i = max(j, i+1)
                    continue
                except:
                    pass
        i += 1
    return results

sjis_strings = extract_sjis_strings(arm9_data, min_len=4)
print(f"Found {len(sjis_strings)} SJIS strings in ARM9")
for off, s in sjis_strings[:40]:
    print(f"  ARM9+0x{off:05x}: {s[:60]}")
