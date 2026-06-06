"""
Translate unique SCP display blocks (whole sentences) JP->EN with caching.
Produces project/translation/strings/block_cache.json  {jp_base: english}
"""
import sys, json, pathlib, time, re, html
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import scp_blocks, extract_scp
sys.stdout.reconfigure(encoding='utf-8')

SD = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\script")
CACHE = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings\block_cache.json")

from deep_translator import GoogleTranslator
tr = GoogleTranslator(source='ja', target='en')


def collect_unique():
    uniq = {}
    for p in sorted(SD.glob('*.bin')):
        dec = extract_scp.decompress_lz11(p.read_bytes())
        if dec[:4] != b'SCP ':
            continue
        for b in scp_blocks.build_blocks(dec):
            s = b['jp_base']
            key = s.replace('\n', '').strip()
            if key:
                uniq[s] = True
    return list(uniq.keys())


def clean_jp(s):
    # newlines -> space for translation
    return re.sub(r'\s+', ' ', s.replace('\n', ' ')).strip()


def translate_batch(texts):
    tagged = ''.join(f'<{i}>{t} ' for i, t in enumerate(texts))
    try:
        res = tr.translate(tagged)
    except Exception:
        return None
    if not res:
        return None
    res = html.unescape(res)
    parts = [''] * len(texts)
    ms = list(re.finditer(r'<\s*(\d+)\s*>', res))
    for k, m in enumerate(ms):
        tag = int(m.group(1))
        if 0 <= tag < len(texts):
            start = m.end()
            end = ms[k + 1].start() if k + 1 < len(ms) else len(res)
            parts[tag] = res[start:end].strip()
    if sum(1 for p in parts if p) < len(texts) * 0.6:
        return None
    return parts


def main():
    cache = {}
    if CACHE.exists():
        cache = json.loads(CACHE.read_text(encoding='utf-8'))
    uniq = collect_unique()
    todo = [s for s in uniq if s not in cache]
    print(f'{len(uniq)} unique blocks, {len(todo)} to translate')

    BATCH = 20
    done = 0
    for i in range(0, len(todo), BATCH):
        chunk = todo[i:i + BATCH]
        cleaned = [clean_jp(s) for s in chunk]
        parts = translate_batch(cleaned)
        if parts is None:
            # fall back to per-string
            parts = []
            for c in cleaned:
                try:
                    parts.append(tr.translate(c) or c)
                except Exception:
                    parts.append(c)
                time.sleep(0.3)
        for s, en in zip(chunk, parts):
            cache[s] = html.unescape(en) if en else s
        done += len(chunk)
        if (i // BATCH) % 20 == 0:
            CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding='utf-8')
            print(f'  {done}/{len(todo)} translated, saved')
        time.sleep(0.4)

    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding='utf-8')
    print(f'Done. cache has {len(cache)} entries -> {CACHE}')


if __name__ == '__main__':
    main()
