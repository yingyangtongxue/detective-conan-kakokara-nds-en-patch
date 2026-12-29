"""
Build bisection ROMs: same repack as repack_rom.py, but only the chosen asset
groups are patched; everything else stays original Japanese.

This isolates WHICH component breaks a feature, instead of guessing.

Usage:
  python build_variant.py --only script            -> conan_only_script.nds
  python build_variant.py --skip sprite            -> conan_noskip_sprite.nds
  python build_variant.py --only script,sprite --out foo.nds

Groups: mess, kwdata, movdata, script, sprite
"""
import struct, pathlib, argparse, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import repack_rom

ROM_IN = repack_rom.ROM_IN
PATCH_DIR = repack_rom.PATCH_DIR
OUT_DIR = repack_rom.OUT_DIR
GROUPS = ['mess', 'kwdata', 'movdata', 'script', 'sprite', 'data']


def build(groups, out_path):
    rom = bytearray(ROM_IN.read_bytes())
    fat_off = repack_rom.r32(rom, 0x48)
    fat_size = repack_rom.r32(rom, 0x4C)
    fnt_map = repack_rom.build_fnt_map(bytes(rom))

    max_end = max(repack_rom.r32(rom, fat_off + i * 8 + 4)
                  for i in range(fat_size // 8))
    append_pos = repack_rom.align512(max_end)

    patches = {}
    for g in groups:
        d = PATCH_DIR / g
        if not d.exists():
            continue
        for f in d.iterdir():
            patches[f"data/{g}/{f.name}"] = f.read_bytes()

    inplace = appended = 0
    for rel, new in sorted(patches.items()):
        if rel not in fnt_map:
            continue
        e = fat_off + fnt_map[rel] * 8
        s0 = repack_rom.r32(rom, e)
        e0 = repack_rom.r32(rom, e + 4)
        if len(new) <= e0 - s0:
            rom[s0:s0 + len(new)] = new
            rom[s0 + len(new):e0] = b"\x00" * (e0 - s0 - len(new))
            repack_rom.w32(rom, e + 4, s0 + len(new))
            inplace += 1
        else:
            if append_pos + len(new) > len(rom):
                print(f"  ERROR: no room for {rel}")
                continue
            rom[append_pos:append_pos + len(new)] = new
            repack_rom.w32(rom, e, append_pos)
            repack_rom.w32(rom, e + 4, append_pos + len(new))
            append_pos = repack_rom.align512(append_pos + len(new))
            appended += 1

    out_path.write_bytes(rom)
    print(f"{out_path.name}: groups={','.join(groups) or 'NONE'} "
          f"({inplace} in-place, {appended} appended)")


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', help='comma-separated groups to patch')
    ap.add_argument('--skip', help='comma-separated groups to leave Japanese')
    ap.add_argument('--out')
    a = ap.parse_args()

    if a.only:
        groups = [g.strip() for g in a.only.split(',')]
        default = f"conan_only_{'_'.join(groups)}.nds"
    elif a.skip:
        skip = {g.strip() for g in a.skip.split(',')}
        groups = [g for g in GROUPS if g not in skip]
        default = f"conan_no_{'_'.join(sorted(skip))}.nds"
    else:
        groups = GROUPS
        default = "conan_all.nds"

    build(groups, OUT_DIR / (a.out or default))
