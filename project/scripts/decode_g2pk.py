"""
Analyze the g2pk graphics format and attempt to render sprites to PNG.
g2pk appears to be a custom NDS sprite container with embedded NCER/NANR/NCGR/NCLR data.
"""
import pathlib, struct, sys
sys.stdout.reconfigure(encoding="utf-8")

G2PK_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\g2pk")

def parse_g2pk(path):
    data = path.read_bytes()
    magic = data[:4]
    ver   = struct.unpack_from("<I", data, 4)[0]
    assert magic == b"g2pk", f"Not g2pk: {magic}"

    print(f"\n{'='*60}")
    print(f"File: {path.name} ({len(data)} bytes, ver={ver})")

    # Scan for 4-byte tags that look like ASCII chunk IDs
    known_chunks = {}
    for off in range(0, len(data) - 7, 4):
        candidate = data[off:off+4]
        if all(0x20 <= b < 0x7F for b in candidate):
            tag = candidate.decode("ascii")
            if tag not in ("g2pk",) and tag.strip():
                known_chunks[off] = tag

    print(f"ASCII 4-byte tags found:")
    for off, tag in sorted(known_chunks.items()):
        print(f"  0x{off:04x}: '{tag}'")

    # Look for NITRO sub-file headers (BOM marker 0xFEFF common in NITRO files)
    nitro_offsets = []
    for off in range(0, len(data) - 3):
        if data[off:off+2] == b'\xff\xfe':  # BOM
            nitro_offsets.append(off)
    if nitro_offsets:
        print(f"NITRO BOM (0xFFFE) found at: {[hex(o) for o in nitro_offsets]}")

    # Dump the key u32 values in the header area
    print(f"\nHeader u32 values (first 128 bytes):")
    for i in range(0, min(128, len(data)), 4):
        val = struct.unpack_from("<I", data, i)[0]
        b = data[i:i+4]
        # Show as ASCII if printable
        ascii_repr = ""
        if all(0x20 <= x < 0x7F for x in b):
            ascii_repr = f" '{b.decode('ascii')}'"
        print(f"  [{i:3d}] 0x{val:08x} = {val:8d}{ascii_repr}")

    # Check if large section starts with NCGR-like data
    # NCGR tiles: consecutive 4bpp 8x8 tiles (32 bytes each)
    # Look for the section that could be tile pixel data
    # Rule: a tile data section has no recognizable structure but is large
    section_sizes = []
    tags = sorted(known_chunks.items())
    for i, (off, tag) in enumerate(tags):
        next_off = tags[i+1][0] if i+1 < len(tags) else len(data)
        section_sizes.append((off, tag, next_off - off))

    print(f"\nEstimated sections:")
    for off, tag, sz in section_sizes:
        print(f"  0x{off:04x} '{tag}': ~{sz} bytes")

    return data


# Analyze a few different g2pk file types
files_to_check = [
    "ho_ci_000_cl.g2pk",  # character icon
    "ho_te_000_cl.g2pk",  # text (button text?)
    "ho_pr_000_cl.g2pk",  # profile portrait
    "ho_ycu_000_cl.g2pk", # largest type
]

for fname in files_to_check:
    path = G2PK_DIR / fname
    if path.exists():
        parse_g2pk(path)
