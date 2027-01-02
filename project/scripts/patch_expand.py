"""
Build EXPANDED script files: English text written full-length (no truncation)
into grown base text runs, furigana runs blanked (same size), header offsets
fixed up via expand_scp.rebuild.

Milestone 2a: distribute each block's English across its base runs
proportionally to original capacity, snapping chunk boundaries to spaces so
words are not split across runs. No new page-break opcodes are inserted yet, so
very long blocks may still overflow the box; this step proves the expansion +
offset-fixup pipeline runs in-game without crashing.

Usage:
  python patch_expand.py --file e0_000_00.bin   # one file -> output/script
  python patch_expand.py                         # all files
"""
import sys, json, pathlib, argparse, struct
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp, scp_blocks, patch_blocks, expand_scp

SD = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\script")
OUT = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\output\script")
CACHE = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings\block_cache.json")

WRAP = 15           # chars/line; leaves 1-2 cells breathing room from right edge & advance arrow
LINES_PER_PAGE = 2  # page-break after this many lines (safe for the 2-line ADV box)
patch_blocks.WRAP = WRAP   # wrap_text() reads patch_blocks.WRAP; keep them in sync

cache = json.loads(CACHE.read_text(encoding='utf-8')) if CACHE.exists() else {}


def distribute(english, caps):
    """Split english into len(caps) CONTIGUOUS slices, sized ~proportional to
    caps, cutting only at space/newline boundaries with the separator kept on
    the left slice. concat(result) == english exactly, so rendering the runs
    contiguously reproduces every space (no "Evenif" word-merge)."""
    n = len(caps)
    if n == 1:
        return [english]
    total_cap = sum(caps) or 1
    L = len(english)
    cuts = [i + 1 for i, c in enumerate(english) if c in ' \n']  # after a sep
    chunks = []
    start = 0
    for i in range(n - 1):
        target = round(L * sum(caps[:i + 1]) / total_cap)
        cand = [c for c in cuts if c > start]
        if not cand:
            chunks.append(english[start:])
            start = L
            chunks.extend([''] * (n - 1 - i))
            return chunks
        cut = min(cand, key=lambda c: (abs(c - target), c))
        chunks.append(english[start:cut])
        start = cut
    chunks.append(english[start:])
    return chunks


PAGEBREAK = b'\x00\xe0\x06\x00\x00\x00'  # E000 0006 0000 opcode (LE words)
LAYOUT_OPS = {0x0001, 0x0005, 0x0006}    # furigana / newline / page-break


def font_safe(en):
    """The JP game font has no ASCII apostrophe/quote glyphs (U+0027/U+0022);
    they render blank ("Ran s" instead of "Ran's"). Map them to typographic
    punctuation the Japanese font carries, PAIRING double quotes so an opening
    quote uses “ and a closing quote uses ” (not both ”)."""
    en = en.replace('``', '"').replace("''", '"')          # Google `` '' -> "
    en = en.replace('“', '"').replace('”', '"')            # normalize curly
    # pair straight double quotes: 1st=“ open, 2nd=” close, alternating
    out, open_dq = [], True
    for ch in en:
        if ch == '"':
            out.append('“' if open_dq else '”')
            open_dq = not open_dq
        else:
            out.append(ch)
    en = ''.join(out)
    en = en.replace("‘", '’').replace("'", '’')            # apostrophe -> ’
    en = en.replace('—', '―').replace('–', '―')            # em/en dash -> U+2015 (font has this glyph, not U+2014)
    return en


def clean_stream(en):
    """Format English into a clean byte stream: wrapped lines joined by \\n,
    a page-break opcode every LINES_PER_PAGE lines (breaks fall at word/line
    boundaries, never mid-word)."""
    en = font_safe(patch_blocks.tighten(en))
    wrapped = patch_blocks.wrap_text(en, max_lines=0)
    lines = wrapped.split('\n')
    out = b''
    for i in range(0, len(lines), LINES_PER_PAGE):
        page = '\n'.join(lines[i:i + LINES_PER_PAGE])
        if i:
            out += PAGEBREAK
        out += page.encode('utf-16-le')
    return out


def build_map(dec, cache):
    """Return {token_start_offset: new_bytes} (b'' = delete the token)."""
    spans = expand_scp.tokenize_body(dec)
    op_at = {st: op for (kind, st, end) in spans
             for op in [struct.unpack_from('<H', dec, st + 2)[0]] if kind == 'OP'}
    # Table A and Table B store BODY-RELATIVE offsets (abs = ss + rel).
    # 99.94% land on exact 0xE000 opcode starts and remap byte-identically!
    # Only freeze a token if a header offset points strictly INSIDE a TXT token
    # (ost < abs_target < oend), which almost never happens.
    ss = struct.unpack_from('<I', dec, 0x14)[0]
    offset_targets = set(ss + struct.unpack_from('<I', dec, s)[0]
                         for s in expand_scp._header_offset_fields(dec, ss))
    mid_txt_targets = set()
    for t in offset_targets:
        for (kind, st, end) in spans:
            if kind == 'TXT' and st < t < end:
                mid_txt_targets.add(t)
                break
    blocks = scp_blocks.build_blocks(dec)
    repl = {}
    for b in blocks:
        slots = b['slots']
        if not slots:
            continue
        jp = b['jp_base']
        key = jp.replace('\n', '').strip()
        en = cache.get(jp) if key else None
        o0 = slots[0][0]
        o1 = slots[-1][1]
        # Only freeze blocks if a header offset points strictly inside a TXT run
        if any(o0 <= t < o1 for t in mid_txt_targets):
            continue
        # Keep structure; blank furigana, distribute English per-run.
        for (o, e, t, isr) in slots:
            if isr:
                repl[o] = b'\x20\x00' * ((e - o) // 2)
        if not en:
            continue
        kind = b.get('kind', 'dialogue')
        en = font_safe(patch_blocks.tighten(en))
        # Clamp runaway repeated-letter MT hallucinations (e.g. "Kyaaaaa...aaa")
        import re as _re
        en = _re.sub(r'(.)\1{4,}', r'\1\1\1', en)
        base = [(o, e) for (o, e, t, isr) in slots if not isr]
        if not base:
            continue

        # Single-line UI elements: Question banner (OP 137) & Choice button (OP 251).
        # OP 251 copies into a FIXED 12-char (24-byte) RAM buffer per button —
        # >=13 chars overflows into the next choice struct in RAM!
        # Both MUST be 1 single line (no internal \n, no PAGEBREAK) and MUST end
        # with \n (0x000A), otherwise the engine reads past into binary opcodes!
        if kind in ('question', 'choice'):
            max_w = 12
            single = ' '.join(en.split())
            if len(single) > max_w:
                cut = single[:max_w]
                sp = cut.rfind(' ')
                if sp >= max_w // 2:
                    cut = cut[:sp]
                single = cut.rstrip(' ,;:')
            repl[base[0][0]] = (single + '\n').encode('utf-16-le')
            for (o, e) in base[1:]:
                repl[o] = b''
            continue

        # Talk Topic button (OP 242): bottom-screen box fits max 11 chars/line x 2 lines,
        # no PAGEBREAK, must end with \n.
        if kind == 'topic':
            max_w = 11
            words_t = ' '.join(en.split()).split(' ')
            lines_t, cur_l = [], ''
            for w in words_t:
                if not cur_l:
                    cur_l = w[:max_w]
                elif len(cur_l) + 1 + len(w) <= max_w:
                    cur_l += ' ' + w
                else:
                    lines_t.append(cur_l)
                    cur_l = w[:max_w]
            if cur_l:
                lines_t.append(cur_l)
            topic_txt = '\n'.join(lines_t[:2]) + '\n'
            repl[base[0][0]] = topic_txt.encode('utf-16-le')
            for (o, e) in base[1:]:
                repl[o] = b''
            continue

        # Hard-break any single word longer than WRAP so no line ever overflows the box
        words = []
        for w in en.split():
            while len(w) > WRAP:
                words.append(w[:WRAP - 1] + '-')
                w = w[WRAP - 1:]
            words.append(w)
        en = ' '.join(words)
        wrapped = patch_blocks.wrap_text(en, max_lines=0)
        orig_trailing_nl = any(t.endswith('\n') for (_, _, t, isr) in slots[-1:] if not isr)
        caps = [(e - o) // 2 for (o, e) in base]
        chunks = distribute(wrapped, caps)
        lines_on_page = 0
        at_line_start = True
        last_nonempty_o = None
        prev_e = None
        for (o, e), ch in zip(base, chunks):
            # If an original PAGEBREAK opcode (E000 0006 0000) sits between the
            # previous base run and this one, the game engine already advances
            # to a fresh page here — reset our line counter so we don't emit a
            # redundant double page-break or leave stray 1-line pages.
            if prev_e is not None and PAGEBREAK in dec[prev_e:o]:
                lines_on_page = 0
                at_line_start = True
            prev_e = e
            if not ch:
                repl[o] = b''
                continue
            last_nonempty_o = o
            parts = ch.split('\n')
            buf = bytearray()
            for p_idx, part in enumerate(parts):
                if p_idx > 0:
                    lines_on_page += 1
                    at_line_start = True
                    is_trailing_nl = (p_idx == len(parts) - 1 and part == '')
                    if lines_on_page >= LINES_PER_PAGE:
                        if not is_trailing_nl:
                            buf += PAGEBREAK
                            lines_on_page = 0
                    else:
                        buf += b'\x0a\x00'
                elif at_line_start and lines_on_page >= LINES_PER_PAGE and part:
                    buf += PAGEBREAK
                    lines_on_page = 0
                if part:
                    buf += part.encode('utf-16-le')
                    at_line_start = False
            repl[o] = bytes(buf)
        if orig_trailing_nl and last_nonempty_o is not None and not repl[last_nonempty_o].endswith(b'\x0a\x00'):
            repl[last_nonempty_o] += b'\x0a\x00'
    # Token-level safety net: only freeze a token if an offset points strictly mid-TXT
    for t in mid_txt_targets:
        for (kind, st, end) in spans:
            if st <= t < end:
                repl[st] = dec[st:end]
                break
    return repl


def process(fn, preview=False):
    raw = (SD / fn).read_bytes()
    dec = extract_scp.decompress_lz11(raw)
    if dec[:4] != b'SCP ':
        return None
    repl = build_map(dec, cache)
    # rebuild needs offset-keyed lookup; wrap to map token index -> bytes by offset
    spans = expand_scp.tokenize_body(dec)
    def provider(i, tb):
        st = spans[i][1]
        return repl.get(st)
    out = expand_scp.rebuild(dec, provider)
    if preview:
        print(f'{fn}: {len(dec)} -> {len(out)} bytes decompressed')
        return out
    recomp = extract_scp.recompress(out, raw)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / fn).write_bytes(recomp)
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser()
    ap.add_argument('--file')
    ap.add_argument('--preview', action='store_true')
    args = ap.parse_args()
    files = [args.file] if args.file else [p.name for p in sorted(SD.glob('*.bin'))]
    for fn in files:
        out = process(fn, preview=args.preview)
        if out is not None and not args.preview:
            print(f'expanded {fn}: dec size {len(extract_scp.decompress_lz11((SD/fn).read_bytes()))} -> {len(out)}')
