"""
Extract files from .nds ROM to output folder.
Usage: python extract_rom.py
"""

import struct
import pathlib

ROM_PATH = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan).nds")
OUT_DIR  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original")

def read_u32(data, offset):
    return struct.unpack_from("<I", data, offset)[0]

def read_u16(data, offset):
    return struct.unpack_from("<H", data, offset)[0]

def extract_nds(rom_path, out_dir):
    rom = rom_path.read_bytes()
    print(f"ROM loaded: {len(rom):,} bytes")

    game_title  = rom[0x00:0x0C].rstrip(b"\x00").decode("ascii", errors="replace")
    game_code   = rom[0x0C:0x10].decode("ascii", errors="replace")
    fnt_offset  = read_u32(rom, 0x40)
    fnt_size    = read_u32(rom, 0x44)
    fat_offset  = read_u32(rom, 0x48)
    fat_size    = read_u32(rom, 0x4C)
    arm9_offset = read_u32(rom, 0x20)
    arm9_size   = read_u32(rom, 0x2C)
    arm7_offset = read_u32(rom, 0x30)
    arm7_size   = read_u32(rom, 0x3C)
    banner_offset = read_u32(rom, 0x68)

    print(f"Game: {game_title!r}  Code: {game_code}")
    print(f"FNT offset=0x{fnt_offset:X} size={fnt_size}")
    print(f"FAT offset=0x{fat_offset:X} size={fat_size}")

    file_count = fat_size // 8
    print(f"Files in FAT: {file_count}")

    out_dir.mkdir(parents=True, exist_ok=True)

    (out_dir / "arm9.bin").write_bytes(rom[arm9_offset: arm9_offset + arm9_size])
    (out_dir / "arm7.bin").write_bytes(rom[arm7_offset: arm7_offset + arm7_size])
    if banner_offset:
        (out_dir / "banner.bin").write_bytes(rom[banner_offset: banner_offset + 0x840])
    (out_dir / "header.bin").write_bytes(rom[0:0x200])
    print("arm9.bin, arm7.bin, banner.bin, header.bin saved.")

    file_paths = {}

    def parse_fnt():
        def parse_dir_full(fnt_dir_id, parent_path):
            dir_entry_offset = fnt_offset + (fnt_dir_id - 0xF000) * 8
            sub_table_offset = read_u32(rom, dir_entry_offset)
            first_file_id    = read_u16(rom, dir_entry_offset + 4)

            pos = fnt_offset + sub_table_offset
            file_id = first_file_id
            while True:
                entry_type = rom[pos]
                pos += 1
                if entry_type == 0:
                    break
                is_subdir = (entry_type & 0x80) != 0
                name_len  = entry_type & 0x7F
                name = rom[pos: pos + name_len].decode("ascii", errors="replace")
                pos += name_len
                if is_subdir:
                    sub_id = read_u16(rom, pos)
                    pos += 2
                    parse_dir_full(sub_id, parent_path / name)
                else:
                    file_paths[file_id] = parent_path / name
                    file_id += 1

        parse_dir_full(0xF000, pathlib.Path("data"))

    parse_fnt()
    print(f"Files mapped by FNT: {len(file_paths)}")

    extracted = 0
    skipped = 0
    for file_id in range(file_count):
        start = read_u32(rom, fat_offset + file_id * 8)
        end   = read_u32(rom, fat_offset + file_id * 8 + 4)
        if start == 0 and end == 0:
            skipped += 1
            continue
        data = rom[start:end]
        if file_id in file_paths:
            dest = out_dir / file_paths[file_id]
        else:
            dest = out_dir / "data" / f"unknown_{file_id:04d}.bin"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        extracted += 1

    print(f"Extracted: {extracted} files  |  Skipped (empty): {skipped}")

    overlay_table_offset = read_u32(rom, 0x50)
    overlay_table_size   = read_u32(rom, 0x54)
    overlay_dir = out_dir / "overlay"
    overlay_dir.mkdir(exist_ok=True)
    if overlay_table_offset and overlay_table_size:
        n_overlays = overlay_table_size // 32
        for i in range(n_overlays):
            ov_base = overlay_table_offset + i * 32
            ov_file_id  = read_u32(rom, ov_base + 24)
            ov_fat_start = read_u32(rom, fat_offset + ov_file_id * 8)
            ov_fat_end   = read_u32(rom, fat_offset + ov_file_id * 8 + 4)
            ov_data = rom[ov_fat_start:ov_fat_end]
            (overlay_dir / f"overlay_{i:04d}.bin").write_bytes(ov_data)
        print(f"Overlays extracted: {n_overlays}")

    print(f"\nExtraction complete: {out_dir}")

if __name__ == "__main__":
    if not ROM_PATH.exists():
        print(f"ERROR: ROM not found at {ROM_PATH}")
    else:
        extract_nds(ROM_PATH, OUT_DIR)
