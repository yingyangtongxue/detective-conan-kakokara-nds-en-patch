"""
Repack translated files back into a new NDS ROM.
- Files that shrank: replace in-place, zero-pad remainder
- Files that grew: append to free space at end of ROM, update FAT
"""

import struct, pathlib

ROM_IN   = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan).nds")
OUT_DIR  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project")
PATCH_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\output")
ROM_OUT  = OUT_DIR / "conan_en.nds"

def r32(data, off): return struct.unpack_from("<I", data, off)[0]
def r16(data, off): return struct.unpack_from("<H", data, off)[0]
def w32(buf, off, val): struct.pack_into("<I", buf, off, val)


def build_fnt_map(rom):
    """Return dict: relative path string (data/...) -> file_id."""
    fnt_off = r32(rom, 0x40)
    fat_off = r32(rom, 0x48)
    fat_size = r32(rom, 0x4C)
    file_count = fat_size // 8

    result = {}

    def parse_dir(dir_id, parent):
        de_off = fnt_off + (dir_id - 0xF000) * 8
        sub_table_off = r32(rom, de_off)
        first_file_id = r16(rom, de_off + 4)

        pos = fnt_off + sub_table_off
        fid = first_file_id
        while True:
            etype = rom[pos]; pos += 1
            if etype == 0:
                break
            is_sub = (etype & 0x80) != 0
            nlen   = etype & 0x7F
            name   = rom[pos:pos+nlen].decode("ascii", errors="replace")
            pos   += nlen
            if is_sub:
                sub_id = r16(rom, pos); pos += 2
                parse_dir(sub_id, parent + "/" + name)
            else:
                result[parent + "/" + name] = fid
                fid += 1

    parse_dir(0xF000, "data")
    return result


def align512(n):
    return (n + 511) & ~511


def main():
    print("Loading ROM...")
    rom = bytearray(ROM_IN.read_bytes())
    print(f"  ROM size: {len(rom):,} bytes")

    fat_off  = r32(rom, 0x48)
    fat_size = r32(rom, 0x4C)
    file_count = fat_size // 8

    # Build FNT map
    print("Parsing FNT...")
    fnt_map = build_fnt_map(bytes(rom))
    print(f"  {len(fnt_map)} files mapped")

    # Find end of used ROM space
    max_end = 0
    for i in range(file_count):
        end = r32(rom, fat_off + i * 8 + 4)
        if end > max_end:
            max_end = end
    append_pos = align512(max_end)
    print(f"  Used space ends at 0x{max_end:x}, appending from 0x{append_pos:x}")

    # Collect patch files (relative path -> new content)
    patches = {}

    def add_patches(subdir_out, subdir_orig):
        d = PATCH_DIR / subdir_out
        if not d.exists():
            return
        for f in d.iterdir():
            rel = f"data/{subdir_orig}/{f.name}"
            patches[rel] = f.read_bytes()

    add_patches("mess",    "mess")
    add_patches("kwdata",  "kwdata")
    add_patches("movdata", "movdata")
    add_patches("script",  "script")
    add_patches("sprite",  "sprite")

    print(f"  {len(patches)} patch files found")

    patched = 0
    appended = 0

    for rel_path, new_data in sorted(patches.items()):
        if rel_path not in fnt_map:
            print(f"  WARNING: {rel_path} not in ROM FNT, skipping")
            continue

        fid = fnt_map[rel_path]
        fat_entry = fat_off + fid * 8
        orig_start = r32(rom, fat_entry)
        orig_end   = r32(rom, fat_entry + 4)
        orig_size  = orig_end - orig_start
        new_size   = len(new_data)

        if new_size <= orig_size:
            # Write in place
            rom[orig_start:orig_start + new_size] = new_data
            # Zero-pad remainder
            if new_size < orig_size:
                rom[orig_start + new_size:orig_end] = b"\x00" * (orig_size - new_size)
            # Update FAT end
            w32(rom, fat_entry + 4, orig_start + new_size)
            patched += 1
        else:
            # Append at end
            if append_pos + new_size > len(rom):
                print(f"  ERROR: ROM too small to append {rel_path} ({new_size} bytes)")
                continue
            rom[append_pos:append_pos + new_size] = new_data
            # Update FAT
            w32(rom, fat_entry,     append_pos)
            w32(rom, fat_entry + 4, append_pos + new_size)
            append_pos = align512(append_pos + new_size)
            appended += 1

        patched_total = patched + appended

    print(f"  In-place: {patched}, appended: {appended}, total: {patched + appended}")

    ROM_OUT.write_bytes(rom)
    print(f"ROM written to {ROM_OUT}  ({len(rom):,} bytes)")


if __name__ == "__main__":
    main()
