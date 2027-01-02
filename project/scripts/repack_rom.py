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


def decompress_blz(data: bytes) -> bytes:
    """Nintendo DS BLZ (backwards LZ) decompressor for ARM9 overlays."""
    inc_len = struct.unpack_from("<I", data, len(data) - 4)[0]
    hdr_len = data[len(data) - 5]
    comp_top = struct.unpack_from("<I", data, len(data) - 8)[0] & 0xFFFFFF
    out_len = len(data) + inc_len
    out = bytearray(out_len)
    base = len(data) - comp_top
    out[:base] = data[:base]
    src = len(data) - hdr_len
    dst = out_len
    while src > base and dst > base:
        flags = data[src - 1]; src -= 1
        for bit in range(7, -1, -1):
            if src <= base or dst <= base:
                break
            if (flags >> bit) & 1:
                b1 = data[src - 1]; b2 = data[src - 2]; src -= 2
                length = (b1 >> 4) + 3
                disp = (((b1 & 0xF) << 8) | b2) + 3
                for _ in range(length):
                    if dst <= base:
                        break
                    dst -= 1
                    out[dst] = out[dst + disp] if dst + disp < out_len else 0
            else:
                src -= 1; dst -= 1
                out[dst] = data[src]
    return bytes(out)


def compress_blz_arm9(raw_dec: bytes, base_off: int) -> bytes:
    """Lazy hash-accelerated Nintendo DS BLZ compressor for raw_dec[base_off:]."""
    rev = raw_dec[base_off:][::-1]
    n = len(rev)
    out = bytearray()
    head = {}
    i = 0

    def find_best(pos):
        if pos + 3 > n:
            return 0, 0
        cands = head.get(rev[pos:pos + 3])
        if not cands:
            return 0, 0
        bl, bd = 0, 0
        lim = min(18, n - pos)
        for j in reversed(cands):
            disp = pos - j
            if disp < 3:
                continue
            if disp > 4098:
                break
            ml = 3
            while ml < lim and rev[j + ml] == rev[pos + ml]:
                ml += 1
            if ml > bl:
                bl, bd = ml, disp
                if ml == 18:
                    break
        return bl, bd

    def add_pos(pos):
        if pos + 3 <= n:
            key2 = rev[pos:pos + 3]
            lst = head.get(key2)
            if lst is None:
                head[key2] = [pos]
            else:
                lst.append(pos)
                if len(lst) > 128:
                    del lst[:-96]

    while i < n:
        flag_pos = len(out)
        out.append(0)
        flags = 0
        for bit in range(7, -1, -1):
            if i >= n:
                break
            best_len, best_disp = find_best(i)
            if 3 <= best_len < 17:
                nlen, _ = find_best(i + 1)
                if nlen >= best_len + 2:
                    best_len = 0
            if best_len >= 3:
                flags |= (1 << bit)
                d = best_disp - 3
                out.append(((best_len - 3) << 4) | ((d >> 8) & 0xF))
                out.append(d & 0xFF)
                for k in range(i, i + best_len):
                    add_pos(k)
                i += best_len
            else:
                out.append(rev[i])
                add_pos(i)
                i += 1
        out[flag_pos] = flags

    comp_body = bytes(out[::-1])
    raw_len = base_off + len(comp_body)
    pad = (4 - ((raw_len + 8) & 3)) & 3
    hdr_len_new = 8 + pad
    comp_top_new = len(comp_body) + hdr_len_new
    total_new = base_off + comp_top_new
    inc_len_new = len(raw_dec) - total_new
    footer = struct.pack("<II", (comp_top_new & 0xFFFFFF) | (hdr_len_new << 24), inc_len_new)
    return raw_dec[:base_off] + comp_body + (b"\xFF" * pad) + footer


def patch_arm9_finishing_blow(rom: bytearray):
    """
    Translate the 7 Finishing Blow A:[ ] UTF-16LE tables in arm9.bin (0xaff38..0xaffb4)
    to match the English MN_FINISH.bin coin wheels, recompress with BLZ in-place,
    and update moduleParams.compressed_static_end + header arm9_size.
    """
    arm9_off = r32(rom, 0x20)
    arm9_sz  = r32(rom, 0x2C)
    arm9_raw = bytes(rom[arm9_off:arm9_off + arm9_sz])
    comp_top = r32(arm9_raw, len(arm9_raw) - 8) & 0xFFFFFF
    base_off = len(arm9_raw) - comp_top
    dec = bytearray(decompress_blz(arm9_raw))

    FB_A_PATCHES = {
        0xAFF38: ("しがいせんじきこ", "UVRAYXLZ"),  # Ch3: UVRAY
        0xAFF4A: ("もでるがんないふ", "MODELKIT"),  # Ch4: MODEL
        0xAFF5C: ("いすかつめひねぷ", "CATBCKDO"),  # Prologue: CH+AIR -> C A
        0xAFF6E: ("らじおさんそごあ", "RADPONTX"),  # Ch5: RA+DI+O -> R A D
        0xAFF80: ("てぶくろたのうま", "GLVSRPKY"),  # Ch1: GL+O+VE+S -> G L V S
        0xAFF92: ("くつしたじーぱん", "SOCKSHHT"),  # Ch2: SOCK
        0xAFFA4: ("てーぷふあいるび", "TAPDSNTC"),  # Ch6: T+A+PE -> T A P
    }
    for off, (orig_s, new_s) in FB_A_PATCHES.items():
        cur = dec[off:off + 16].decode("utf-16le")
        assert cur == orig_s, f"arm9 FB table mismatch at {off:#x}: {cur!r} != {orig_s!r}"
        dec[off:off + 16] = new_s.encode("utf-16le")

    comp = bytearray(compress_blz_arm9(bytes(dec), base_off))
    assert len(comp) <= arm9_sz, f"Recompressed arm9 grew ({len(comp)} > {arm9_sz})!"
    # Update moduleParams.compressed_static_end (at 0xb9c, inside uncompressed head < 0x4000)
    mp_magic = comp.find(struct.pack("<II", 0xDEC00621, 0x2106C0DE))
    assert mp_magic == 0xBA4
    w32(comp, mp_magic - 8, 0x02000000 + len(comp))
    w32(dec,  mp_magic - 8, 0x02000000 + len(comp))
    assert decompress_blz(bytes(comp)) == bytes(dec), "arm9 BLZ round-trip verification failed!"

    rom[arm9_off:arm9_off + len(comp)] = comp
    if len(comp) < arm9_sz:
        rom[arm9_off + len(comp):arm9_off + arm9_sz] = b"\x00" * (arm9_sz - len(comp))
    w32(rom, 0x2C, len(comp))
    print(f"  Patched arm9.bin Finishing Blow A: tables ({arm9_sz:,} -> {len(comp):,} bytes, in-place)")


def crc16_modbus(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc >> 1) ^ 0xA001) if (crc & 1) else (crc >> 1)
    return crc


def encode_bl(pc: int, target: int) -> int:
    diff = target - (pc + 8)
    assert (diff & 3) == 0
    return 0xEB000000 | ((diff >> 2) & 0xFFFFFF)


def patch_overlay_19_skip_furigana(rom: bytearray, fat_off: int, append_pos: int) -> int:
    """
    Patch overlay_0019.bin (Title/Save/Furigana overlay, RAM 0x020ce200) to skip
    the 'Show furigana?' screen cleanly on New File (ADR-007):
      - State 0x0e (0x020cecc4): SetFuriganaEnabled(0), StartFadeOut(top, 2),
        FadeOutBGM(20), obj->state = 0x14 (Start Prologue).
      - Title Menu case 7 (0x020cec40): redirect Furigana menu button to no-op (0x020cecb8)
        so it never accidentally triggers state 0x14.
    Stores overlay_0019 uncompressed inside the 64MB ROM and clears y9 compressed flag (bit 24).
    """
    y9_off = r32(rom, 0x50)
    oid, ram, rsz, bss, si, se, fid, flags = struct.unpack_from("<8I", rom, y9_off + 19 * 32)
    assert oid == 19 and ram == 0x020CE200 and rsz == 15584, f"Unexpected ov19 y9: {oid}, {ram:#x}, {rsz}"

    fstart = r32(rom, fat_off + fid * 8)
    fend   = r32(rom, fat_off + fid * 8 + 4)
    ov_dec = bytearray(decompress_blz(bytes(rom[fstart:fend])))
    assert len(ov_dec) == rsz

    # 1) Guard Title Menu case 7 (0x020cec40): b 0x020ceca0 -> b 0x020cecb8
    off_case7 = 0x020CEC40 - ram
    assert r32(ov_dec, off_case7) == 0xEA000016, f"Unexpected word at 0x020cec40: {r32(ov_dec, off_case7):#x}"
    w32(ov_dec, off_case7, 0xEA00001C)

    # 1b) Exclude hidden Furigana button (index 7) from Main Menu D-pad wrap and touch/confirm
    #     so cursor wraps cleanly 0..6 and never lands on index 7 (fixes BUG-06 softlock).
    menu_limit_patches = [
        (0x020D1604, 0xE3500008, 0xE3500007),  # D-pad Down: cmp r0, #8 -> #7
        (0x020D163C, 0xE3A00007, 0xE3A00006),  # D-pad Up (from -1): mov r0, #7 -> #6
        (0x020D1660, 0xB3A00007, 0xB3A00006),  # D-pad Up (wrap <0): movlt r0, #7 -> #6
        (0x020D1804, 0xE3540008, 0xE3540007),  # Touch/confirm: cmp r4, #8 -> #7
    ]
    for va, orig_w, new_w in menu_limit_patches:
        got_w = r32(ov_dec, va - ram)
        assert got_w == orig_w, f"Unexpected word at {va:#x}: {got_w:#x} != {orig_w:#x}"
        w32(ov_dec, va - ram, new_w)

    # 2) Patch State 0x0e (0x020cecc4..0x020cecf8) to set Furigana OFF, fade out, jump to state 0x14
    patch_va = 0x020CECC4
    assert r32(ov_dec, patch_va - ram) == 0xE92D4008
    assert r32(ov_dec, 0x020CECFC - ram) == 0x020D1EE0
    words = [
        0xE92D4008,                         # 0x020cecc4: push {r3, lr}
        0xE3A00000,                         # 0x020cecc8: mov r0, #0 (Furigana OFF)
        encode_bl(0x020CECCC, 0x02013188),  # 0x020ceccc: bl SetFuriganaEnabled
        0xE3A00000,                         # 0x020cecd0: mov r0, #0 (top screen)
        0xE3A01002,                         # 0x020cecd4: mov r1, #2 (fade speed)
        encode_bl(0x020CECD8, 0x02053FC4),  # 0x020cecd8: bl StartFadeOut
        0xE3A00014,                         # 0x020cecdc: mov r0, #0x14 (20 frames)
        encode_bl(0x020CECE0, 0x0201C280),  # 0x020cece0: bl FadeOutBGM
        0xE59F0010,                         # 0x020cece4: ldr r0, [pc, #0x10] ; =0x020d1ee0
        0xE5900000,                         # 0x020cece8: ldr r0, [r0, #0]
        0xE3A01014,                         # 0x020cecec: mov r1, #0x14 (Start Prologue)
        0xE5801000,                         # 0x020cecf0: str r1, [r0, #0]
        0xE8BD8008,                         # 0x020cecf4: pop {r3, pc}
        0xE1A00000,                         # 0x020cecf8: nop
    ]
    for i, w in enumerate(words):
        w32(ov_dec, (patch_va - ram) + i * 4, w)

    # Place uncompressed ov19 inside 64MB ROM
    new_start = align512(append_pos)
    new_end = new_start + len(ov_dec)
    assert new_end <= len(rom), f"ov19 overflowed 64MB ROM: {new_end:#x} > {len(rom):#x}"
    rom[new_start:new_end] = ov_dec
    w32(rom, fat_off + fid * 8, new_start)
    w32(rom, fat_off + fid * 8 + 4, new_end)
    w32(rom, y9_off + 19 * 32 + 28, 0x00000000)  # clear compressed flag bit 24
    w32(rom, 0x80, new_end)                      # update total used ROM size
    struct.pack_into("<H", rom, 0x15E, crc16_modbus(bytes(rom[:0x15E])))
    print(f"  Patched overlay_0019 (skip furigana, ADR-007) at 0x{new_start:x}..0x{new_end:x}")
    return align512(new_end)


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
    add_patches("g2pk",    "g2pk")
    add_patches("data",    "data")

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

    patch_arm9_finishing_blow(rom)
    append_pos = patch_overlay_19_skip_furigana(rom, fat_off, append_pos)

    ROM_OUT.write_bytes(rom)
    print(f"ROM written to {ROM_OUT}  ({len(rom):,} bytes)")


if __name__ == "__main__":
    main()
