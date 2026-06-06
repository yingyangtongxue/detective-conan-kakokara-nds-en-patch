"""
Patch SCP scripts with block-level English translations (offset-safe).
For each display block, the English sentence is word-wrapped and distributed
char-by-char across the block's text slots in offset order. Byte lengths are
preserved exactly (pad with spaces / truncate), so script structure is intact.

Usage:
  python patch_blocks.py            # patch all -> project/output/script
  python patch_blocks.py --file X   # one file, print preview, no write
  python patch_blocks.py --reading blank|fill   (default fill)
"""
import sys, json, pathlib, argparse, re
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import scp_blocks, extract_scp
sys.stdout.reconfigure(encoding='utf-8')


def tighten(en):
    """Trim wasted characters to fit tight slot budgets."""
    en = en.replace('``', '"').replace("''", '"').replace('“', '"').replace('”', '"')
    en = en.replace('…', '...')
    en = re.sub(r'\s+([,.!?;:])', r'\1', en)   # no space before punctuation
    en = re.sub(r'\s+', ' ', en).strip()
    return en

SD = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\script")
OUT = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\output\script")
CACHE = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings\block_cache.json")
OUT.mkdir(parents=True, exist_ok=True)

WRAP = 13  # chars per visual line (full-width font; box fits ~13-14 cells)


def wrap_text(en, max_lines):
    words = en.split()
    lines, cur = [], ''
    for w in words:
        if cur and len(cur) + 1 + len(w) > WRAP:
            lines.append(cur); cur = w
        else:
            cur = (cur + ' ' + w) if cur else w
    if cur:
        lines.append(cur)
    if max_lines and len(lines) > max_lines:
        # merge overflow into last allowed line
        lines = lines[:max_lines]
    return '\n'.join(lines)


def fit_to_caps(text, caps_total):
    if len(text) <= caps_total:
        return text
    cut = text[:caps_total]
    sp = cut.rfind(' ')
    nl = cut.rfind('\n')
    b = max(sp, nl)
    if b > caps_total * 0.5:
        return cut[:b]
    return cut


def patch_dec(dec, blocks, cache, reading_mode='fill'):
    buf = bytearray(dec)
    stats = [0, 0]
    for b in blocks:
        jp = b['jp_base']
        key = jp.replace('\n', '').strip()
        if not key:
            continue
        en = cache.get(jp)
        if not en:
            continue
        en = tighten(en)
        slots = b['slots']  # (off,end,text,is_reading) offset order

        if reading_mode == 'blank':
            target = [s for s in slots if not s[3]]
        else:
            target = slots
        if not target:
            target = slots

        caps = [((e - o) // 2) for (o, e, _, _) in target]
        total = sum(caps)
        # Do NOT cap lines to the JP line count: English needs more lines than
        # Japanese, and capping crams overflow into one line that the engine then
        # re-wraps mid-word. Let it wrap to as many lines as the text needs.
        wrapped = wrap_text(en, max_lines=0)
        wrapped = fit_to_caps(wrapped, total)

        # distribute across target slots in order
        pos = 0
        used = set()
        for (o, e, _, _), cap in zip(target, caps):
            chunk = wrapped[pos:pos + cap]
            pos += cap
            enc = chunk.encode('utf-16-le')
            slot_bytes = e - o
            if len(enc) < slot_bytes:
                enc += b'\x20\x00' * ((slot_bytes - len(enc)) // 2)
            buf[o:e] = enc[:slot_bytes]
            used.add((o, e))
        # blank any reading slots not in target
        if reading_mode == 'blank':
            for (o, e, _, isr) in slots:
                if isr and (o, e) not in used:
                    buf[o:e] = b'\x20\x00' * ((e - o) // 2)
        stats[0] += 1
        stats[1] += len(en)
    return bytes(buf), stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--file')
    ap.add_argument('--reading', default='fill', choices=['fill', 'blank'])
    ap.add_argument('--preview', action='store_true')
    args = ap.parse_args()

    cache = json.loads(CACHE.read_text(encoding='utf-8')) if CACHE.exists() else {}
    print(f'cache: {len(cache)} entries')

    files = [SD / args.file] if args.file else sorted(SD.glob('*.bin'))
    total_blocks = 0
    for p in files:
        raw = p.read_bytes()
        dec = extract_scp.decompress_lz11(raw)
        if dec[:4] != b'SCP ':
            continue
        blocks = scp_blocks.build_blocks(dec)
        patched, stats = patch_dec(dec, blocks, cache, args.reading)
        total_blocks += stats[0]
        if args.preview:
            # show first few blocks decoded back
            print(f'--- {p.name}: {stats[0]} blocks patched ---')
            for b in blocks[:8]:
                en = cache.get(b['jp_base'], '')
                print(f"  JP {b['jp_base'][:30]!r}\n  EN {en[:60]!r}")
        else:
            recomp = extract_scp.recompress(patched, raw)
            (OUT / p.name).write_bytes(recomp)
    if not args.preview:
        print(f'Patched {total_blocks} blocks across {len(files)} files -> {OUT}')


if __name__ == '__main__':
    main()
