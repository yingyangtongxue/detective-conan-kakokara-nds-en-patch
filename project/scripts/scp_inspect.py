"""
Inspect SCP bytecode context around known text strings.
Goal: understand the bytecode opcode structure around text.
"""
import struct, pathlib

BASE = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original")

def hexdump(data, offset=0, length=128, mark=None):
    end = min(len(data), offset + length)
    for i in range(offset, end, 16):
        chunk = data[i:i+16]
        hp = " ".join(
            f"\033[1;33m{b:02X}\033[0m" if mark and (offset+i) <= mark < (offset+i+16) and i + (chunk.index(b) if b in chunk else 0) == mark
            else f"{b:02X}"
            for idx, b in enumerate(chunk)
        )
        # simpler:
        hp = " ".join(f"{b:02X}" for b in chunk)
        tp = "".join(chr(b) if 32<=b<127 else "." for b in chunk)
        marker = " <--" if mark and i <= mark < i+16 else ""
        print(f"  {i:04X}: {hp:<47}  {tp}{marker}")

def find_utf16le_any(data, min_len=3):
    """Find UTF-16LE strings at ANY byte offset."""
    results = []
    for align in range(2):
        i = align
        while i < len(data) - 1:
            w = struct.unpack_from("<H", data, i)[0]
            if (0x3040 <= w <= 0x30FF or 0x4E00 <= w <= 0x9FFF or
                0xFF01 <= w <= 0xFF9F or 0x3000 <= w <= 0x303F or
                0x2018 <= w <= 0x201F):
                j = i; chars = []
                while j < len(data) - 1:
                    c = struct.unpack_from("<H", data, j)[0]
                    if c == 0: j += 2; break
                    if (0x20 <= c <= 0x7E or 0x3000 <= c <= 0x9FFF or
                        0xFF00 <= c <= 0xFFFF or c in (0x0A, 0x2019, 0x300C, 0x300D)):
                        chars.append(chr(c)); j += 2
                    else: break
                if len(chars) >= min_len:
                    results.append((i, j, "".join(chars)))
                i = j if j > i else i+2
            else:
                i += 2
    # sort by offset, deduplicate
    results.sort(key=lambda x: x[0])
    seen = set()
    out = []
    for r in results:
        if r[0] not in seen:
            seen.add(r[0]); out.append(r)
    return out

# o3_000.bin has コナン at 0x40
print("="*60)
print("o3_000.bin (374 bytes) - full analysis")
print("="*60)
f = BASE / "data/script/o3_000.bin"
data = f.read_bytes()
hexdump(data, 0, len(data))
print(f"\nText strings found:")
for start, end, s in find_utf16le_any(data, min_len=2):
    before = data[max(0,start-8):start]
    print(f"  [{start:#06x}-{end:#06x}] {s!r}")
    print(f"    before: {before.hex(' ')}")

# o3_005.bin for comparison
print()
print("="*60)
print("o3_005.bin (598 bytes) - text analysis")
print("="*60)
f = BASE / "data/script/o3_005.bin"
data = f.read_bytes()
hexdump(data, 0, min(len(data), 256))
print(f"\nText strings found:")
for start, end, s in find_utf16le_any(data, min_len=2):
    before = data[max(0,start-8):start]
    print(f"  [{start:#06x}-{end:#06x}] {s!r}")
    print(f"    before: {before.hex(' ')}")

# q025.bin has コナン at 0xD3
print()
print("="*60)
print("q025.bin - コナン context")
print("="*60)
f = BASE / "data/script/q025.bin"
data = f.read_bytes()
print(f"File size: {len(data)}")
hexdump(data, 0, len(data))
print(f"\nText strings found:")
for start, end, s in find_utf16le_any(data, min_len=2):
    before = data[max(0,start-16):start]
    print(f"  [{start:#06x}-{end:#06x}] {s!r}")
    print(f"    before: {before.hex(' ')}")

# Also look at o2_000.bin (コナン at 0x87, odd offset)
print()
print("="*60)
print("o2_000.bin (329 bytes) - full analysis")
print("="*60)
f = BASE / "data/script/o2_000.bin"
data = f.read_bytes()
hexdump(data, 0, len(data))
print(f"\nText strings found (any alignment):")
for start, end, s in find_utf16le_any(data, min_len=2):
    before = data[max(0,start-8):start]
    print(f"  [{start:#06x}-{end:#06x}] {s!r}")
    print(f"    before: {before.hex(' ')}")
