"""
Find text patterns in SCP script files and kwdata.
Strategy: search for known CP932/UTF-16LE patterns.
"""
import struct, pathlib

BASE = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original")

def hexdump(data, offset=0, length=None):
    end = len(data) if length is None else min(len(data), offset + length)
    for i in range(offset, end, 16):
        chunk = data[i:i+16]
        hex_part = " ".join(f"{b:02X}" for b in chunk)
        text_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print(f"  {i:04X}: {hex_part:<47}  {text_part}")

def find_utf16le(data, min_len=3):
    """Find UTF-16LE Japanese strings."""
    results = []
    i = 0
    while i < len(data) - 1:
        if i % 2 == 1:
            i += 1
            continue
        w = struct.unpack_from("<H", data, i)[0]
        # Check if it's a valid Japanese character range
        if (0x3040 <= w <= 0x30FF or  # hira/kata
            0x4E00 <= w <= 0x9FFF or  # CJK
            0xFF01 <= w <= 0xFF9F or  # fullwidth/halfwidth kana
            0x3000 <= w <= 0x303F or  # CJK punctuation
            0x2018 <= w <= 0x201F):   # quotes
            j = i
            chars = []
            while j < len(data) - 1:
                c = struct.unpack_from("<H", data, j)[0]
                if c == 0:
                    j += 2
                    break
                if (0x20 <= c <= 0x7E or
                    0x3000 <= c <= 0x30FF or
                    0x4E00 <= c <= 0x9FFF or
                    0xFF00 <= c <= 0xFFFF or
                    c in (0x000A, 0x000D, 0x2019, 0x300C, 0x300D)):
                    chars.append(chr(c))
                    j += 2
                else:
                    break
            if len(chars) >= min_len:
                results.append((i, "".join(chars)))
            i = j if j > i else i + 2
        else:
            i += 2
    return results

def find_cp932(data, min_len=3):
    """Find CP932 strings."""
    results = []
    i = 0
    while i < len(data):
        b = data[i]
        if (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xFC):
            if i + 1 < len(data):
                j = i
                raw = b""
                while j < len(data):
                    b2 = data[j]
                    if b2 == 0:
                        break
                    if (0x81 <= b2 <= 0x9F) or (0xE0 <= b2 <= 0xFC):
                        if j + 1 < len(data):
                            raw += bytes([b2, data[j+1]])
                            j += 2
                        else:
                            break
                    elif 0x20 <= b2 <= 0x7E or b2 in (0x0A, 0x0D):
                        raw += bytes([b2])
                        j += 1
                    else:
                        break
                if len(raw) >= min_len * 2:
                    try:
                        s = raw.decode("cp932", errors="replace")
                        if len(s) >= min_len:
                            results.append((i, s))
                    except:
                        pass
                i = j if j > i else i + 1
        else:
            i += 1
    return results

# ============================================================
# Full dump of q000.bin (small quiz file)
# ============================================================
print("=" * 60)
print("q000.bin FULL HEX DUMP")
print("=" * 60)
q = (BASE / "data/script/q000.bin").read_bytes()
hexdump(q)
print(f"\nFile size: {len(q)} = 0x{len(q):X}")

# Search for コナン (Conan) in UTF-16LE
conan_utf16 = "コナン".encode("utf-16-le")
print(f"\nSearching for 'コナン' (UTF-16LE): {conan_utf16.hex()}")
for i in range(len(q) - len(conan_utf16)):
    if q[i:i+len(conan_utf16)] == conan_utf16:
        print(f"  Found at offset {i:#06x}")

# Search for コナン (Conan) in CP932
conan_cp932 = "コナン".encode("cp932")
print(f"Searching for 'コナン' (CP932): {conan_cp932.hex()}")
for i in range(len(q) - len(conan_cp932)):
    if q[i:i+len(conan_cp932)] == conan_cp932:
        print(f"  Found at offset {i:#06x}")

print("\nUTF-16LE strings (min 3 chars, aligned):")
for off, s in find_utf16le(q):
    print(f"  {off:04X}: {s!r}")

print("\nCP932 strings (min 3 chars):")
for off, s in find_cp932(q):
    print(f"  {off:04X}: {s!r}")

# ============================================================
# kwPerson000.dat
# ============================================================
print()
print("=" * 60)
print("kwPerson000.dat")
print("=" * 60)
kw = (BASE / "data/kwdata/kwPerson000.dat").read_bytes()
hexdump(kw)
print("\nUTF-16LE strings:")
for off, s in find_utf16le(kw, min_len=2):
    print(f"  {off:04X}: {s!r}")
print("CP932 strings:")
for off, s in find_cp932(kw, min_len=2):
    print(f"  {off:04X}: {s!r}")

# ============================================================
# kwPerson001.dat
# ============================================================
print()
print("=" * 60)
print("kwPerson001.dat")
print("=" * 60)
kw = (BASE / "data/kwdata/kwPerson001.dat").read_bytes()
hexdump(kw, length=64)
print("\nUTF-16LE strings:")
for off, s in find_utf16le(kw, min_len=2):
    print(f"  {off:04X}: {s!r}")
print("CP932 strings:")
for off, s in find_cp932(kw, min_len=2):
    print(f"  {off:04X}: {s!r}")

# ============================================================
# BACK_LOG.bin
# ============================================================
print()
print("=" * 60)
print("data/BACK_LOG.bin")
print("=" * 60)
bl = (BASE / "data/data/BACK_LOG.bin").read_bytes()
print(f"Size: {len(bl)}")
hexdump(bl, length=128)
print("\nUTF-16LE strings:")
for off, s in find_utf16le(bl, min_len=3):
    print(f"  {off:04X}: {s!r}")

# ============================================================
# Search for コナン in all script files
# ============================================================
print()
print("=" * 60)
print("Searching コナン / 江戸川 in ALL script files")
print("=" * 60)
script_dir = BASE / "data/script"
conan_utf16 = "コナン".encode("utf-16-le")
conan_cp932 = "コナン".encode("cp932")
edogawa_utf16 = "江戸川".encode("utf-16-le")
edogawa_cp932 = "江戸川".encode("cp932")

for f in sorted(script_dir.glob("*.bin")):
    data = f.read_bytes()
    hits = []
    for pat, label in [(conan_utf16, "UTF16"), (conan_cp932, "CP932"),
                       (edogawa_utf16, "UTF16"), (edogawa_cp932, "CP932")]:
        for i in range(len(data) - len(pat)):
            if data[i:i+len(pat)] == pat:
                hits.append(f"  {label}@{i:#06x}")
    if hits:
        print(f"{f.name}: " + ", ".join(hits))
