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

WRAP = 17           # chars/line; ADV box fits ~17-18 full-width cells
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
    # Header offset tables hold EXACT byte positions the engine jumps to
    # (line-sync / choice / minigame-entry markers, e.g. the "Logic Puzzle"
    # entry). Expanding a text run that one of these points into shifts the exact
    # target and our remap can only approximate a mid-text position -> the engine
    # lands a few bytes off and crashes. So any block an offset points into is
    # left BYTE-IDENTICAL (original Japanese): its pointers then remap exactly
    # (every token keeps its size). Everything else expands to full English.
    ss = struct.unpack_from('<I', dec, 0x14)[0]
    declen = len(dec)
    offset_targets = set(struct.unpack_from('<I', dec, s)[0]
                         for s in expand_scp._header_offset_fields(dec, ss))
    # Also collect INTERNAL opcode-operand offsets (e.g. opcode 0x4D's pointer to
    # the Logic-Puzzle region). expand_scp.rebuild remaps these operand VALUES to
    # the token's new start, so the pointed-to token must stay byte-identical for
    # the engine to find the structure it expects there (else: minigame crash).
    token_starts = {st for (kind, st, end) in spans}
    for (kind, st, end) in spans:
        if kind != 'OP':
            continue
        for p in range(st + 4, end, 2):
            v = struct.unpack_from('<H', dec, p)[0]
            if ss <= v < declen and v in token_starts:
                offset_targets.add(v)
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
        # leave offset-target blocks byte-identical so their pointers stay exact
        if any(o0 <= t < o1 for t in offset_targets):
            continue
        # NOTE: a previous "clean_stream" mode collapsed layout-only blocks into a
        # single English run and DELETED all interior tokens. That broke the
        # header offset tables: those offsets point to exact positions *inside*
        # the text (line-sync / event / minigame-entry markers, e.g. the "Logic
        # Puzzle" entry), and deleting interior tokens made several distinct
        # offsets collapse onto the block start -> the engine jumped to the wrong
        # place and crashed when launching a minigame. We now ALWAYS keep every
        # token (structure-preserving per-run distribution) so each offset has a
        # valid, distinct remap target.
        # Keep structure; blank furigana, distribute English per-run.
        for (o, e, t, isr) in slots:
            if isr:
                repl[o] = b'\x20\x00' * ((e - o) // 2)
        if not en:
            continue
        en = font_safe(patch_blocks.tighten(en))
        wrapped = patch_blocks.wrap_text(en, max_lines=0)
        base = [(o, e) for (o, e, t, isr) in slots if not isr]
        if not base:
            continue
        caps = [(e - o) // 2 for (o, e) in base]
        chunks = distribute(wrapped, caps)
        lines_on_page = 0
        for idx, ((o, e), ch) in enumerate(zip(base, chunks)):
            data = ch.encode('utf-16-le')
            if idx > 0 and lines_on_page + (1 if ch else 0) > LINES_PER_PAGE:
                data = PAGEBREAK + data
                lines_on_page = 0
            lines_on_page += ch.count('\n') + (1 if ch and not ch.endswith('\n') else 0)
            repl[o] = data
    # Token-level safety net: block detection can mis-segment, so directly force
    # any token an offset points into back to its ORIGINAL bytes. Then that
    # token keeps its size and the offset remaps byte-exactly (content match).
    for t in offset_targets:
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
