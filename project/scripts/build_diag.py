"""
Diagnostic ROM builder: same as repack_rom but lets you choose which output
subdirs to apply, and a custom output filename. Used to isolate the crash:
  build_diag.py noscript  -> original JP scripts, English sprites/kwdata
  build_diag.py nosprite  -> original sprites, English scripts/kwdata
"""
import sys, struct, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import repack_rom as R

ALL = ["mess", "kwdata", "movdata", "script", "sprite"]


def build(skip, out_name):
    rom = bytearray(R.ROM_IN.read_bytes())
    fat_off = R.r32(rom, 0x48); fat_size = R.r32(rom, 0x4C)
    file_count = fat_size // 8
    fnt_map = R.build_fnt_map(bytes(rom))
    max_end = max(R.r32(rom, fat_off + i * 8 + 4) for i in range(file_count))
    append_pos = R.align512(max_end)

    patches = {}
    for sub in ALL:
        if sub in skip:
            continue
        d = R.PATCH_DIR / sub
        if not d.exists():
            continue
        for f in d.iterdir():
            patches[f"data/{sub}/{f.name}"] = f.read_bytes()

    inplace = appended = 0
    for rel, data in sorted(patches.items()):
        if rel not in fnt_map:
            continue
        fid = fnt_map[rel]; fe = fat_off + fid * 8
        os_, oe = R.r32(rom, fe), R.r32(rom, fe + 4)
        ns = len(data)
        if ns <= oe - os_:
            rom[os_:os_ + ns] = data
            if ns < oe - os_:
                rom[os_ + ns:oe] = b"\x00" * (oe - os_ - ns)
            R.w32(rom, fe + 4, os_ + ns); inplace += 1
        else:
            rom[append_pos:append_pos + ns] = data
            R.w32(rom, fe, append_pos); R.w32(rom, fe + 4, append_pos + ns)
            append_pos = R.align512(append_pos + ns); appended += 1
    out = R.OUT_DIR / out_name
    out.write_bytes(rom)
    print(f"{out_name}: skipped {skip}, patched {len(patches)} (inplace {inplace}, appended {appended}) -> {out}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    mode = sys.argv[1] if len(sys.argv) > 1 else "noscript"
    if mode == "noscript":
        build({"script"}, "conan_diag_jpscript.nds")
    elif mode == "nosprite":
        build({"sprite"}, "conan_diag_jpsprite.nds")
