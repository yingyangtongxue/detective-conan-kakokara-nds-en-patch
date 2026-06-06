"""
SCP text-EXPANSION engine (offset-safe).

Unlike patch_blocks.py (which writes English into the original fixed-size text
slots, truncating to fit), this rebuilds the decompressed SCP with text runs
GROWN to whatever size the English needs, then fixes up every absolute byte
offset in the header tables so the game's jump/line-sync pointers stay valid.

Model
-----
The decompressed script = [header bytes 0..script_start] + body tokens.
Tokens (from scp_blocks.tokenize) tile the body with zero gaps:
  OP  (opcode unit, fixed size)
  TXT (UTF-16LE text run, EXPANDABLE)
  RAW (stray word, fixed size)

Header (all little-endian u32):
  0x08 = total decompressed size            (rewritten)
  0x0C = body-end marker (== declen - tail?) (rewritten, see SIZE_FIELDS)
  0x14 = script_start (body start)           (unchanged)
  two offset tables of absolute byte offsets into the body  (remapped)

Offset remap
------------
Build new body by emitting each token; for a TXT token we may emit a longer
byte string. Record, for every ORIGINAL byte position p in the body, the NEW
position new(p). For offsets that land inside an expanded TXT run we anchor-map
them: run-start and each '\n' (and run-end) are anchors whose new positions are
known; an offset is mapped to the new position of the anchor at/just-before it,
plus the same byte delta clamped into the new run.

This module is import-friendly: `rebuild(dec, new_text_for)` returns new dec.
`new_text_for(tok_index, txt_token) -> bytes|None` supplies replacement bytes
for a TXT token (None = keep original). Identity rebuild = always return None.
"""
import struct, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import scp_blocks, extract_scp


def _header_offset_fields(dec, ss):
    """Return absolute file positions holding a body offset (u32) needing fixup.

    Header layout (validated across all 343 scripts):
      0x22 u16  = countA
      0x24      = Table A: countA * (id u32, off u32)
      <after A> = countB (u32)
      <+4>      = Table B: countB * (id u32, off u32)   ending at script_start
    Both tables hold absolute body offsets in their `off` field.
    Falls back to a tolerant stride scan if the structured parse is inconsistent.
    """
    countA = struct.unpack_from('<H', dec, 0x22)[0]
    posA = 0x24
    posCountB = posA + countA * 8
    if posCountB + 4 <= ss:
        countB = struct.unpack_from('<I', dec, posCountB)[0]
        posB = posCountB + 4
        if posB + countB * 8 == ss:
            slots = [posA + i * 8 + 4 for i in range(countA)]
            slots += [posB + i * 8 + 4 for i in range(countB)]
            return slots
    # fallback: keep every stride-8 u32 in 0x24..ss that looks like a body offset
    declen = len(dec)
    slots = []
    p = 0x24
    while p + 8 <= ss:
        v = struct.unpack_from('<I', dec, p + 4)[0]
        if ss <= v < declen:
            slots.append(p + 4)
        p += 8
    return slots


SIZE_FIELDS = (0x08,)  # u32 fields that equal total decompressed size


def tokenize_body(dec):
    """Return list of (kind, start, end) spanning ss..declen with no gaps."""
    toks = scp_blocks.tokenize(dec)
    spans = []
    for t in toks:
        if t[0] == 'OP':
            spans.append(('OP', t[1], t[1] + 4 + 2 * len(t[3])))
        elif t[0] == 'TXT':
            spans.append(('TXT', t[1], t[2]))
        else:
            spans.append(('RAW', t[1], t[1] + 2))
    return spans


def rebuild(dec, new_text_for):
    ss = struct.unpack_from('<I', dec, 0x14)[0]
    spans = tokenize_body(dec)

    out = bytearray(dec[:ss])
    # position map: original body offset -> new body offset, recorded at token
    # boundaries; plus anchor maps for expanded text runs.
    # We collect (old_start, old_end, new_start, new_end, kind, anchors) per tok.
    tokinfo = []
    for i, (kind, st, end) in enumerate(spans):
        new_start = len(out)
        # provider may replace ANY token (return b'' to delete, None to keep)
        repl = new_text_for(i, dec[st:end])
        seg = repl if repl is not None else dec[st:end]
        out += seg
        tokinfo.append([kind, st, end, new_start, len(out)])

    # Build a fast lookup from original offset -> new offset.
    def remap(off):
        if off < ss:
            return off
        # find containing token
        for kind, ost, oend, nst, nend in tokinfo:
            if ost <= off < oend:
                rel = off - ost
                old_len = oend - ost
                new_len = nend - nst
                if kind != 'TXT' or new_len == old_len:
                    # fixed-size token: relative position preserved
                    return nst + min(rel, new_len)
                # expanded TXT: anchor-map on '\n' (0x000A) word boundaries
                old_txt = dec[ost:oend]
                new_txt = out[nst:nend]
                old_anchors = [0] + [k + 2 for k in range(0, old_len, 2)
                                     if struct.unpack_from('<H', old_txt, k)[0] == 0x000A] + [old_len]
                new_anchors = [0] + [k + 2 for k in range(0, new_len, 2)
                                     if struct.unpack_from('<H', new_txt, k)[0] == 0x000A] + [new_len]
                # which anchor segment does rel fall in
                ai = 0
                for j in range(len(old_anchors) - 1):
                    if old_anchors[j] <= rel:
                        ai = j
                    else:
                        break
                # interpolate PROPORTIONALLY within the segment so distinct
                # offsets stay distinct (snapping all to the segment start made
                # several header offsets collapse onto one position).
                os0, os1 = old_anchors[ai], old_anchors[min(ai + 1, len(old_anchors) - 1)]
                ns_i = min(ai, len(new_anchors) - 1)
                ns0 = new_anchors[ns_i]
                ns1 = new_anchors[min(ns_i + 1, len(new_anchors) - 1)]
                frac = (rel - os0) / (os1 - os0) if os1 > os0 else 0.0
                np = ns0 + int(round(frac * (ns1 - ns0)))
                np = (np // 2) * 2                       # keep UTF-16 alignment
                return nst + min(np, new_len)
        # past end
        return len(out)

    # fix header offset slots
    for pos in _header_offset_fields(dec, ss):
        old = struct.unpack_from('<I', out, pos)[0]
        struct.pack_into('<I', out, pos, remap(old))

    # fix INTERNAL opcode operands that are body offsets. Most opcode operands
    # are small IDs/params (< ss), but a few carry an absolute body offset (e.g.
    # opcode 0x4D's 3rd operand referencing the Logic-Puzzle region). When the
    # body grows these go stale -> the engine jumps wrong and crashes launching
    # the minigame. An operand is treated as a pointer only if it is >= ss AND
    # lands exactly on an original token start (filters out coincidental values).
    declen = len(dec)
    token_starts = {ost for (_k, ost, _oe, _ns, _ne) in tokinfo}
    old_to_new_start = {ost: nst for (_k, ost, _oe, nst, _ne) in tokinfo}
    for kind, ost, oend, nst, nend in tokinfo:
        if kind != 'OP':
            continue
        if (nend - nst) != (oend - ost):
            continue  # opcode was modified; skip (shouldn't happen)
        for p in range(ost + 4, oend, 2):
            val = struct.unpack_from('<H', dec, p)[0]
            if ss <= val < declen and val in token_starts:
                new_val = old_to_new_start[val]
                if new_val <= 0xFFFF:
                    struct.pack_into('<H', out, nst + (p - ost), new_val)
    # fix size fields
    for pos in SIZE_FIELDS:
        struct.pack_into('<I', out, pos, len(out))
    # 0x0C is declen - tail in original; preserve the *difference* (tail bytes)
    old_declen = struct.unpack_from('<I', dec, 0x08)[0]
    old_0c = struct.unpack_from('<I', dec, 0x0C)[0]
    tail = old_declen - old_0c
    struct.pack_into('<I', out, 0x0C, len(out) - tail)
    return bytes(out)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    fn = sys.argv[1] if len(sys.argv) > 1 else 'e0_000_00.bin'
    raw = (pathlib.Path(r'E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\script') / fn).read_bytes()
    dec = extract_scp.decompress_lz11(raw)
    # IDENTITY test: keep every text token unchanged
    out = rebuild(dec, lambda i, t: None)
    print(f'{fn}: identity rebuild {"OK byte-identical" if out == dec else "MISMATCH"}')
    if out != dec:
        for k in range(min(len(out), len(dec))):
            if out[k] != dec[k]:
                print(f'  first diff at {k}: {dec[k]:02X} -> {out[k]:02X}')
                break
        print(f'  len old={len(dec)} new={len(out)}')
