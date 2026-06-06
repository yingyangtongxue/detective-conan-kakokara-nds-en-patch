"""
Deep inspection of file formats for this game.
"""
import struct, pathlib, sys

BASE = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original")

def hexdump(data, offset=0, length=256):
    for i in range(0, min(length, len(data)), 16):
        chunk = data[i:i+16]
        hex_part = " ".join(f"{b:02X}" for b in chunk)
        text_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        print(f"  {offset+i:04X}: {hex_part:<47}  {text_part}")

# ============================================================
# sysmes.dat - try UTF-16LE
# ============================================================
print("=" * 60)
print("sysmes.dat - trying UTF-16LE")
print("=" * 60)
sysmes = (BASE / "data/mess/sysmes.dat").read_bytes()
count = struct.unpack_from("<I", sysmes, 0)[0]
print(f"Count: {count}")
for i in range(count):
    e = 4 + i * 8
    char_count = struct.unpack_from("<I", sysmes, e)[0]
    offset     = struct.unpack_from("<I", sysmes, e+4)[0]
    end = offset + (char_count + 1) * 2
    raw = sysmes[offset:end]
    try:
        s = raw.decode("utf-16-le", errors="replace").rstrip("\x00")
    except:
        s = repr(raw)
    print(f"  [{i:02d}] len={char_count:3d} off={offset:#06x}: {s!r}")

# ============================================================
# Script files - look at e0_000_00.bin (smallest story script)
# ============================================================
print()
print("=" * 60)
print("script/e0_000_00.bin - header analysis")
print("=" * 60)
script = (BASE / "data/script/e0_000_00.bin").read_bytes()
print(f"File size: {len(script)}")
hexdump(script, length=256)

# Look for 'SCP' magic
scp_pos = script.find(b'SCP ')
print(f"\n'SCP ' found at offset: {scp_pos}")

# Try to find text sections - look for sequences of printable UTF-16LE
print("\nSearching for UTF-16LE Japanese text in script...")
i = 0
results = []
while i < len(script) - 1:
    w = struct.unpack_from("<H", script, i)[0]
    # Hiragana: 3040-309F, Katakana: 30A0-30FF, CJK: 4E00-9FFF
    if 0x3040 <= w <= 0x9FFF or 0xFF00 <= w <= 0xFFEF:
        # Found Japanese char, try to read a full string
        j = i
        chars = []
        while j < len(script) - 1:
            c = struct.unpack_from("<H", script, j)[0]
            if c == 0:
                break
            if 0x20 <= c <= 0x7E or 0x3040 <= c <= 0x9FFF or 0xFF00 <= c <= 0xFFEF or c in (0x0A, 0x0D):
                chars.append(chr(c))
                j += 2
            else:
                break
        if len(chars) >= 3:
            results.append((i, "".join(chars)))
        i = max(i + 2, j)
    else:
        i += 1

for off, s in results[:50]:
    print(f"  {off:04X}: {s!r}")

# ============================================================
# q000.bin
# ============================================================
print()
print("=" * 60)
print("script/q000.bin - analysis")
print("=" * 60)
q = (BASE / "data/script/q000.bin").read_bytes()
print(f"File size: {len(q)}")
hexdump(q, length=128)

print("\nSearching for UTF-16LE text in q000.bin...")
i = 0
results = []
while i < len(q) - 1:
    w = struct.unpack_from("<H", q, i)[0]
    if 0x3040 <= w <= 0x9FFF or 0xFF00 <= w <= 0xFFEF or (0x20 <= w <= 0x7E and i > 10):
        j = i
        chars = []
        while j < len(q) - 1:
            c = struct.unpack_from("<H", q, j)[0]
            if c == 0:
                break
            if 0x20 <= c <= 0x7E or 0x3040 <= c <= 0x9FFF or 0xFF00 <= c <= 0xFFEF or c in (0x0A,):
                chars.append(chr(c))
                j += 2
            else:
                break
        if len(chars) >= 3:
            results.append((i, "".join(chars)))
        i = max(i + 2, j)
    else:
        i += 1
for off, s in results[:30]:
    print(f"  {off:04X}: {s!r}")

# ============================================================
# List other directories
# ============================================================
print()
print("=" * 60)
print("Other directories")
print("=" * 60)
for d in ["data/data", "data/g2pk", "data/kwdata", "data/movdata", "data/sprite"]:
    p = BASE / d
    if p.exists():
        files = list(p.rglob("*"))
        files = [f for f in files if f.is_file()]
        print(f"\n{d}: {len(files)} files")
        for f in files[:10]:
            print(f"  {f.name} ({f.stat().st_size} bytes)")
        if len(files) > 10:
            print(f"  ... and {len(files)-10} more")
