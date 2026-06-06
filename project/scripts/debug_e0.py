"""Debug: compare original vs patched e0_000_00.bin decompressed."""
import struct, sys
sys.stdout.reconfigure(encoding='utf-8')

def decompress_lz11(data):
    if not data or data[0] != 0x11:
        return data
    dec_size = data[1] | (data[2] << 8) | (data[3] << 16)
    pos = 4 if dec_size else 8
    if not dec_size:
        dec_size = data[4] | (data[5] << 8) | (data[6] << 16) | (data[7] << 24)
    out = bytearray()
    while len(out) < dec_size and pos < len(data):
        try:
            flags = data[pos]; pos += 1
            for bit in range(7, -1, -1):
                if len(out) >= dec_size or pos >= len(data): break
                if not (flags >> bit & 1):
                    if pos < len(data): out.append(data[pos]); pos += 1
                else:
                    if pos >= len(data): break
                    b1 = data[pos]; pos += 1; t = b1 >> 4
                    if t == 0:
                        b2 = data[pos]; pos += 1
                        length = (b1 & 0xF) + 1; dist = b2 + 1
                    elif t == 1:
                        b2 = data[pos]; pos += 1; b3 = data[pos]; pos += 1
                        length = ((b1 & 0xF) << 4 | b2 >> 4) + 17
                        dist = ((b2 & 0xF) << 8 | b3) + 1
                    else:
                        b2 = data[pos]; pos += 1
                        length = t + 1; dist = ((b1 & 0xF) << 8 | b2) + 1
                    for _ in range(length):
                        out.append(out[-dist] if len(out) >= dist else 0)
        except IndexError:
            break
    return bytes(out[:dec_size])

base = r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)"
orig = open(f"{base}/project/original/data/script/e0_000_00.bin", 'rb').read()
patched = open(f"{base}/project/output/script/e0_000_00.bin", 'rb').read()

orig_dec = decompress_lz11(orig)
patched_dec = decompress_lz11(patched)

print(f"Original:  compressed={len(orig)}, decompressed={len(orig_dec)}")
print(f"Patched:   compressed={len(patched)}, decompressed={len(patched_dec)}")
print(f"Sizes match: {len(orig_dec) == len(patched_dec)}")
print(f"SCP magic orig:    {orig_dec[:4]}")
print(f"SCP magic patched: {patched_dec[:4]}")

# Show changed byte ranges (as UTF-16LE words)
diffs = [(i, orig_dec[i], patched_dec[i]) for i in range(min(len(orig_dec), len(patched_dec))) if orig_dec[i] != patched_dec[i]]
print(f"\nTotal differing bytes: {len(diffs)}")

# Group into word-aligned ranges
changed_offsets = set(i & ~1 for i, _, _ in diffs)
ranges = []
sorted_offsets = sorted(changed_offsets)
for off in sorted_offsets:
    w_orig = struct.unpack_from('<H', orig_dec, off)[0]
    w_pat  = struct.unpack_from('<H', patched_dec, off)[0]
    orig_ch = chr(w_orig) if 0x20 <= w_orig <= 0x7E or 0x3000 <= w_orig <= 0x9FFF else f'U+{w_orig:04X}'
    pat_ch  = chr(w_pat)  if 0x20 <= w_pat  <= 0x7E or 0x3000 <= w_pat  <= 0x9FFF else f'U+{w_pat:04X}'
    # Check if changed word is now an opcode
    if 0xE000 <= w_pat <= 0xE0FF:
        print(f"  !!! OPCODE OVERWRITE at 0x{off:05X}: '{orig_ch}' -> opcode 0x{w_pat:04X} !!!")

print("\nFirst 20 text-range changes (offset: JP->EN char):")
count = 0
for off in sorted_offsets[:100]:
    w_orig = struct.unpack_from('<H', orig_dec, off)[0]
    w_pat  = struct.unpack_from('<H', patched_dec, off)[0]
    if w_orig != w_pat:
        orig_ch = chr(w_orig) if 0x20 <= w_orig <= 0x7E or 0x3000 <= w_orig <= 0x9FFF else f'U+{w_orig:04X}'
        pat_ch  = chr(w_pat)  if 0x20 <= w_pat  <= 0x7E or 0x3000 <= w_pat  <= 0x9FFF else f'U+{w_pat:04X}'
        print(f"  0x{off:05X}: {repr(chr(w_orig))} ({w_orig:04X}) -> {repr(chr(w_pat))} ({w_pat:04X})")
        count += 1
        if count >= 20: break

# Specifically check the backtick entries
print("\n--- Checking backtick entries ---")
for off in range(0, len(patched_dec)-1, 2):
    w = struct.unpack_from('<H', patched_dec, off)[0]
    if w == 0x0060:  # backtick
        print(f"  Backtick at 0x{off:05X}")
        # Show context
        ctx_start = max(0, off-8)
        ctx_end = min(len(patched_dec), off+16)
        ctx = patched_dec[ctx_start:ctx_end]
        hex_str = ' '.join(f'{b:02X}' for b in ctx)
        print(f"  Context: {hex_str}")
