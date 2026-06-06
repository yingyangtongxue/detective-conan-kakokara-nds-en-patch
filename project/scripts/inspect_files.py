"""
Inspect binary files to understand their format and find text content.
"""
import struct, pathlib, sys

BASE = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original")

def hexdump(data, offset=0, length=256):
    for i in range(0, min(length, len(data)), 16):
        chunk = data[i:i+16]
        hex_part = " ".join(f"{b:02X}" for b in chunk)
        try:
            text_part = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        except:
            text_part = "?"
        print(f"  {offset+i:04X}: {hex_part:<47}  {text_part}")

def try_decode_cp932(data):
    """Try to decode CP932 strings from binary data."""
    results = []
    i = 0
    current = b""
    while i < len(data):
        b = data[i]
        if (0x81 <= b <= 0x9F) or (0xE0 <= b <= 0xFC):
            # Lead byte of CP932 double-byte char
            if i + 1 < len(data):
                current += bytes([b, data[i+1]])
                i += 2
                continue
        elif 0x20 <= b <= 0x7E:
            current += bytes([b])
        elif b == 0x0A or b == 0x0D:
            current += bytes([b])
        else:
            if len(current) >= 4:
                try:
                    decoded = current.decode("cp932", errors="replace")
                    results.append((i - len(current), decoded))
                except:
                    pass
            current = b""
            i += 1
            continue
        i += 1
    if len(current) >= 4:
        try:
            decoded = current.decode("cp932", errors="replace")
            results.append((i - len(current), decoded))
        except:
            pass
    return results

# --- sysmes.dat ---
print("=" * 60)
print("sysmes.dat")
print("=" * 60)
sysmes = (BASE / "data/mess/sysmes.dat").read_bytes()
hexdump(sysmes, length=64)
print()
count = struct.unpack_from("<I", sysmes, 0)[0]
print(f"First u32: {count} (0x{count:X})")
# Try parsing as count + table of (length, offset) or (offset, length)
print(f"\nAssuming count={count}, table entries at offset 4:")
data_start = 4 + count * 8
print(f"  Data starts at offset {data_start} (0x{data_start:X})")
print(f"  File size: {len(sysmes)}")
for i in range(min(count, 10)):
    e = 4 + i * 8
    a = struct.unpack_from("<I", sysmes, e)[0]
    b = struct.unpack_from("<I", sysmes, e+4)[0]
    # Try reading string at offset b with length a
    if b < len(sysmes) and a < 200:
        s = sysmes[b:b+a]
        try:
            decoded = s.decode("cp932", errors="replace")
        except:
            decoded = repr(s)
        print(f"  [{i}] a={a:#x} b={b:#010x} -> {decoded!r}")
    else:
        print(f"  [{i}] a={a:#010x} b={b:#010x}")

# Also try strings directly
print("\nCP932 strings found:")
for off, s in try_decode_cp932(sysmes):
    if len(s) > 2:
        print(f"  {off:04X}: {s!r}")

# --- e1_000_00.bin ---
print()
print("=" * 60)
print("script/e1_000_00.bin")
print("=" * 60)
script = (BASE / "data/script/e1_000_00.bin").read_bytes()
hexdump(script, length=128)
print(f"\nFile size: {len(script)}")
print("\nCP932 strings found in first 500 bytes:")
for off, s in try_decode_cp932(script[:500]):
    if len(s) > 2:
        print(f"  {off:04X}: {s!r}")

print("\nAll CP932 strings in file (len>=4):")
for off, s in try_decode_cp932(script):
    if len(s) >= 4:
        print(f"  {off:04X}: {s!r}")

# --- q000.bin ---
print()
print("=" * 60)
print("script/q000.bin")
print("=" * 60)
q000 = (BASE / "data/script/q000.bin").read_bytes()
hexdump(q000, length=64)
print("\nCP932 strings:")
for off, s in try_decode_cp932(q000):
    if len(s) >= 2:
        print(f"  {off:04X}: {s!r}")
