"""Analyze g2pk graphics format to find menu button images."""
import pathlib, struct, sys
sys.stdout.reconfigure(encoding="utf-8")

g2pk_dir = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\g2pk")
files = sorted(g2pk_dir.iterdir())

# Show unique prefix pairs
prefixes = {}
for f in files:
    parts = f.stem.split("_")
    key = parts[0] + "_" + parts[1] if len(parts) >= 2 else parts[0]
    prefixes.setdefault(key, []).append(f)

print("Unique prefix pairs:")
for p, flist in sorted(prefixes.items()):
    sizes = {f.stat().st_size for f in flist}
    print(f"  {p}: {len(flist)} files, sizes={sizes}")

print()

# Parse first file in detail
f = files[0]
data = f.read_bytes()
print(f"File: {f.name} ({len(data)} bytes)")
print(f"Header bytes 0-32: {data[:32].hex()}")

# Parse g2pk container
magic = data[:4]
print(f"Magic: {magic}")
ver = struct.unpack_from("<I", data, 4)[0]
print(f"Version: {ver}")

# Look at bytes 8 onward for structure
for i in range(0, 64, 4):
    val = struct.unpack_from("<I", data, i)[0]
    print(f"  u32 at {i}: {val} (0x{val:x})")
