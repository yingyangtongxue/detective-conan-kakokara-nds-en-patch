"""
Comprehensive offline ROM & asset health check (0 emulator/image tokens).

Validates:
  1. sysmes.dat: <= 2010 bytes, valid UTF-16LE table, no forbidden ASCII glyphs.
  2. kwdata/*.dat: valid UTF-16LE tables, no forbidden ASCII glyphs.
  3. movdata/*.dat: valid headers, no forbidden ASCII glyphs.
  4. sprite/*.ospr: canonical LZ11 round-trip, identical decompressed size,
     only [pix_off : pix_off + pix_sz] modified (header + palette byte-identical).
  5. script/*.bin: canonical LZ11 round-trip, opcode integrity (all 343 scripts),
     and page-break check (<= LINES_PER_PAGE lines per page in expanded blocks).

Run:  python project/scripts/test_rom_health.py
"""
import pathlib, struct, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp, expand_scp, patch_expand, test_opcode_integrity

PROJ = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project")
ORIG = PROJ / "original" / "data"
OUT  = PROJ / "output"
FORBIDDEN = set("'\"—–")


def check_utf16_table(path):
    data = path.read_bytes()
    count = struct.unpack_from("<I", data, 0)[0]
    strings = []
    for i in range(count):
        cc, off = struct.unpack_from("<II", data, 4 + i * 8)
        raw = data[off:off + cc * 2]
        strings.append(raw.decode("utf-16-le"))
    return len(data), strings


def check_sysmes():
    p = OUT / "mess" / "sysmes.dat"
    sz, strs = check_utf16_table(p)
    errs = []
    if sz > 2010:
        errs.append(f"sysmes.dat over budget: {sz} > 2010")
    for i, s in enumerate(strs):
        bad = [c for c in s if c in FORBIDDEN]
        if bad:
            errs.append(f"sysmes[{i}] forbidden chars {bad}: {s!r}")
    return f"sysmes.dat: {len(strs)} strings, {sz}/2010B", errs


def check_kwdata():
    files = sorted((OUT / "kwdata").glob("*.dat"))
    errs = []
    for p in files:
        _, strs = check_utf16_table(p)
        max_w = 13
        for i, s in enumerate(strs):
            bad = [c for c in s if c in FORBIDDEN]
            if bad:
                errs.append(f"{p.name}[{i}] forbidden chars {bad}")
            lines = s.splitlines()
            if len(lines) > 8:
                errs.append(f"{p.name}[{i}] > 8 lines ({len(lines)}L) — vertical card overflow (ADR-006)!")
            for ln in lines:
                if len(ln) > max_w:
                    errs.append(f"{p.name}[{i}] line > {max_w} chars ({len(ln)}): {ln!r}")
    return f"kwdata: {len(files)} files checked (<=13ch x <=8L, font-safe)", errs


def check_movdata():
    files = sorted((OUT / "movdata").glob("*.dat"))
    errs = []
    for p in files:
        data = p.read_bytes()
        idx, cnt, x, y = struct.unpack_from("<HHHH", data, 0)
        txt = data[8:8 + cnt * 2].decode("utf-16-le")
        bad = [c for c in txt if c in FORBIDDEN]
        if bad:
            errs.append(f"{p.name} (id={idx}) forbidden chars {bad}: {txt!r}")
    return f"movdata: {len(files)} files checked", errs


def check_sprites():
    files = sorted((OUT / "sprite").glob("*.ospr"))
    errs = []
    for p in files:
        orig_p = ORIG / "sprite" / p.name
        if not orig_p.exists():
            errs.append(f"{p.name}: missing original")
            continue
        dec_o = extract_scp.decompress_lz11(orig_p.read_bytes())
        dec_n = extract_scp.decompress_lz11(p.read_bytes())
        if len(dec_o) != len(dec_n):
            errs.append(f"{p.name}: dec size mismatch {len(dec_o)} -> {len(dec_n)}")
            continue
        if dec_n[:4] != b"ospr":
            errs.append(f"{p.name}: bad magic {dec_n[:4]!r}")
            continue
        so = dec_o.find(b"STEX")
        if so < 0:
            errs.append(f"{p.name}: missing STEX")
            continue
        # Collect all STEX pixel ranges (full-screen 256x192 sprites have two STEX chunks: 256x128 + 256x64)
        ranges = []
        pos = 0
        while True:
            so = dec_o.find(b"STEX", pos)
            if so == -1:
                break
            pix_rel = struct.unpack_from("<I", dec_o, so + 0x10)[0]
            pix_sz  = struct.unpack_from("<I", dec_o, so + 0x14)[0]
            ranges.append((so + pix_rel, so + pix_rel + pix_sz))
            pos = so + 4
        # Every byte outside STEX pixel buffers (headers + palettes) MUST be byte-identical
        cur = 0
        for p_start, p_end in ranges:
            if dec_o[cur:p_start] != dec_n[cur:p_start]:
                errs.append(f"{p.name}: bytes in header/pal {cur:#x}..{p_start:#x} were modified!")
            cur = p_end
        if dec_o[cur:] != dec_n[cur:]:
            errs.append(f"{p.name}: bytes after pix_end ({cur:#x}) were modified (offset bug?)!")
    return f"sprites: {len(files)} files checked", errs


def check_scripts():
    files = sorted((ORIG / "script").glob("*.bin"))
    errs = []
    overflow_pages = 0
    for p in files:
        errs += test_opcode_integrity.check_file(p)
        out_p = OUT / "script" / p.name
        if not out_p.exists():
            errs.append(f"{p.name}: missing output")
            continue
        dec = extract_scp.decompress_lz11(out_p.read_bytes())
        if dec[:4] != b"SCP ":
            errs.append(f"{p.name}: bad SCP magic after LZ11 roundtrip")
            continue
        # Check that no expanded EN replacement chunk has > LINES_PER_PAGE lines without PAGEBREAK
        dec_o = extract_scp.decompress_lz11(p.read_bytes())
        ss_o = struct.unpack_from("<I", dec_o, 0x14)[0]
        # Verify every Table A / Table B relative offset still lands on the EXACT same opcode!
        for slot in expand_scp._header_offset_fields(dec_o, ss_o):
            old_abs = ss_o + struct.unpack_from("<I", dec_o, slot)[0]
            new_abs = ss_o + struct.unpack_from("<I", dec, slot)[0]
            if old_abs + 4 <= len(dec_o) and struct.unpack_from("<H", dec_o, old_abs)[0] == 0xE000:
                if new_abs + 4 > len(dec) or dec[new_abs:new_abs + 4] != dec_o[old_abs:old_abs + 4]:
                    errs.append(f"{p.name}: Table A/B slot {slot:#x} opcode mismatch after remap!")
        spans_o = {st: end for (_, st, end) in expand_scp.tokenize_body(dec_o)}
        # Map block kind by first base slot offset to enforce ADR-003 12-char RAM limit on OP 251
        kind_by_off = {}
        for b in patch_expand.scp_blocks.build_blocks(dec_o):
            for (o, e, t, isr) in b["slots"]:
                if not isr:
                    kind_by_off[o] = b.get("kind", "dialogue")
                    break
        repl = patch_expand.build_map(dec_o, patch_expand.cache)
        for st, val in repl.items():
            if not val:
                continue
            # Skip tokens intentionally kept byte-identical (mid-TXT safety net) or blanked furigana
            if st in spans_o and val == dec_o[st:spans_o[st]]:
                continue
            if all(val[i:i+2] == b'\x20\x00' for i in range(0, len(val), 2)):
                continue
            k = kind_by_off.get(st, "dialogue")
            if k in ("choice", "question"):
                try:
                    txt = val.decode("utf-16-le")
                except UnicodeDecodeError:
                    errs.append(f"{p.name}@{st}: invalid UTF-16LE in {k}")
                    continue
                lim = 12
                if not txt.endswith("\n") or "\n" in txt[:-1]:
                    errs.append(f"{p.name}@{st}: {k} must be single-line ending in \\n: {txt!r}")
                if len(txt[:-1]) > lim:
                    errs.append(f"{p.name}@{st}: {k} > {lim} chars (RAM overflow!): {txt[:-1]!r}")
                continue
            if k == "topic":
                if patch_expand.PAGEBREAK in val:
                    errs.append(f"{p.name}@{st}: PAGEBREAK inside OP 242 topic!")
                    continue
                try:
                    txt = val.decode("utf-16-le")
                except UnicodeDecodeError:
                    errs.append(f"{p.name}@{st}: invalid UTF-16LE in topic")
                    continue
                tlines = txt.rstrip("\n").split("\n")
                if not txt.endswith("\n") or len(tlines) > 2 or any(len(ln) > 11 for ln in tlines):
                    errs.append(f"{p.name}@{st}: topic violates <=11ch x <=2L: {txt!r}")
                continue
            for page in val.split(patch_expand.PAGEBREAK):
                if not page:
                    continue
                try:
                    txt = page.decode("utf-16-le")
                except UnicodeDecodeError:
                    errs.append(f"{p.name}@{st}: invalid UTF-16LE in replacement")
                    continue
                stripped = txt.rstrip("\n")
                if stripped.count("\n") >= patch_expand.LINES_PER_PAGE:
                    overflow_pages += 1
                for ln in stripped.split("\n"):
                    if len(ln) > patch_expand.WRAP:
                        errs.append(f"{p.name}@{st}: line > {patch_expand.WRAP} chars ({len(ln)}): {ln!r}")
    if overflow_pages:
        errs.append(f"scripts: {overflow_pages} replacement pages have >= {patch_expand.LINES_PER_PAGE} newlines (>2 lines)")
    return f"scripts: {len(files)} files checked", errs


def check_farc():
    """ADR-004 regression guard: every patched FARC in output/data must fit in-place
    (<= original compressed size) and round-trip LZ11 to exact original blob length."""
    d = OUT / "data"
    if not d.exists():
        return "farc: 0 files", []
    files = sorted(d.glob("*.bin"))
    errs = []
    for p in files:
        orig_p = ORIG / "data" / p.name
        if not orig_p.exists():
            errs.append(f"{p.name}: missing original")
            continue
        raw_o = orig_p.read_bytes()
        raw_n = p.read_bytes()
        if len(raw_n) > len(raw_o):
            errs.append(f"{p.name}: grew ({len(raw_n)} > {len(raw_o)}) — risks DS RAM crash (ADR-004)!")
        ver, flags, count, dsz, eoff, doff, noff = struct.unpack_from("<IHHIIII", raw_o, 4)
        blob_o = extract_scp.decompress_lz11(raw_o[doff:]) if flags == 1 else raw_o[doff:]
        blob_n = extract_scp.decompress_lz11(raw_n[doff:]) if flags == 1 else raw_n[doff:]
        if len(blob_o) != len(blob_n):
            errs.append(f"{p.name}: decompressed blob size mismatch ({len(blob_o)} -> {len(blob_n)})")
    return f"farc: {len(files)} files checked (in-place + LZ11)", errs


def check_overlay_19():
    """ADR-007 regression guard: verify conan_en.nds has overlay_0019 patched uncompressed
    inside the 64MB ROM boundary, with valid header CRC16 and skip-furigana + case-7 guard."""
    rom_p = OUT.parent / "conan_en.nds"
    if not rom_p.exists():
        return "overlay19: missing conan_en.nds", ["conan_en.nds not found"]
    rom = rom_p.read_bytes()
    errs = []
    y9_off = struct.unpack_from("<I", rom, 0x50)[0]
    fat_off = struct.unpack_from("<I", rom, 0x48)[0]
    oid, ram, rsz, bss, si, se, fid, flags = struct.unpack_from("<8I", rom, y9_off + 19 * 32)
    fstart, fend = struct.unpack_from("<II", rom, fat_off + fid * 8)
    if (flags >> 24) & 1:
        errs.append("ov19 compressed flag bit 24 still set")
    if fend > len(rom) or fend > 0x4000000:
        errs.append(f"ov19 end {fend:#x} exceeds 64MB ROM boundary!")
    if (fend - fstart) != rsz:
        errs.append(f"ov19 FAT size {fend - fstart} != rsz {rsz}")
    else:
        ov = rom[fstart:fend]
        w_case7 = struct.unpack_from("<I", ov, 0x020CEC40 - ram)[0]
        w_st0e_1 = struct.unpack_from("<I", ov, 0x020CECC8 - ram)[0]
        w_st0e_state = struct.unpack_from("<I", ov, 0x020CECEC - ram)[0]
        if w_case7 != 0xEA00001C:
            errs.append(f"ov19 case7 guard mismatch: {w_case7:#x}")
        for va, exp_w in (
            (0x020D1604, 0xE3500007),
            (0x020D163C, 0xE3A00006),
            (0x020D1660, 0xB3A00006),
            (0x020D1804, 0xE3540007),
        ):
            got_w = struct.unpack_from("<I", ov, va - ram)[0]
            if got_w != exp_w:
                errs.append(f"ov19 menu-limit patch mismatch at {va:#x}: {got_w:#x} != {exp_w:#x}")
        if w_st0e_1 != 0xE3A00000 or w_st0e_state != 0xE3A01014:
            errs.append(f"ov19 state 0x0e skip-furigana patch mismatch: {w_st0e_1:#x}, {w_st0e_state:#x}")
    # Verify NDS header CRC16 at 0x15E
    crc = 0xFFFF
    for b in rom[:0x15E]:
        crc ^= b
        for _ in range(8):
            crc = ((crc >> 1) ^ 0xA001) if (crc & 1) else (crc >> 1)
    hdr_crc = struct.unpack_from("<H", rom, 0x15E)[0]
    if crc != hdr_crc:
        errs.append(f"NDS header CRC16 mismatch: computed {crc:#06x} != header {hdr_crc:#06x}")
    return f"overlay19: uncompressed at {fstart:#x}..{fend:#x} (ADR-007)", errs


def check_arm9_finishing_blow():
    """Verify arm9.bin in conan_en.nds decompresses cleanly and has all 7 English Finishing Blow A: tables."""
    rom_p = OUT.parent / "conan_en.nds"
    if not rom_p.exists():
        return "arm9_fb: missing conan_en.nds", ["conan_en.nds not found"]
    import repack_rom
    rom = rom_p.read_bytes()
    arm9_off = struct.unpack_from("<I", rom, 0x20)[0]
    arm9_sz  = struct.unpack_from("<I", rom, 0x2C)[0]
    arm9_raw = rom[arm9_off:arm9_off + arm9_sz]
    dec = repack_rom.decompress_blz(arm9_raw)
    errs = []
    expected = {
        0xAFF38: "UVRAYXLZ", 0xAFF4A: "MODELKIT", 0xAFF5C: "CATBCKDO",
        0xAFF6E: "RADPONTX", 0xAFF80: "GLVSRPKY", 0xAFF92: "SOCKSHHT", 0xAFFA4: "TAPDSNTC",
    }
    for off, exp in expected.items():
        got = dec[off:off + 16].decode("utf-16le", errors="replace")
        if got != exp:
            errs.append(f"arm9@{off:#x}: expected {exp!r}, got {got!r}")
    return f"arm9_fb: 7 Finishing Blow A: tables verified ({arm9_sz:,}B)", errs


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    checks = [check_sysmes, check_kwdata, check_movdata, check_sprites, check_farc, check_scripts, check_overlay_19, check_arm9_finishing_blow]
    total_errs = 0
    for fn in checks:
        summary, errs = fn()
        status = "PASS" if not errs else f"FAIL ({len(errs)})"
        print(f"[{status}] {summary}")
        for e in errs[:10]:
            print(f"    - {e}")
        if len(errs) > 10:
            print(f"    ... and {len(errs) - 10} more")
        total_errs += len(errs)
    print(f"\nOVERALL: {'PASS' if total_errs == 0 else f'FAIL ({total_errs} errors)'}")
    return 0 if total_errs == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
