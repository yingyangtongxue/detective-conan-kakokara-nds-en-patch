"""
Re-translate SCP dialogue by grouping adjacent segments into full sentences.
Adjacent non-furigana segments (byte gap <= GROUP_GAP) belong to the same
displayed text block. We translate the full Japanese sentence and distribute
the English chars across the slots — far more readable than fragment-by-fragment.
"""
import csv, re, sys, time, pathlib, random
from collections import defaultdict
sys.stdout.reconfigure(encoding='utf-8')

CSV_PATH    = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings\scp_all.csv")
GROUP_GAP   = 60      # max byte gap between segments in the same sentence
BATCH_SIZE  = 10      # groups per translate API call
SAVE_EVERY  = 50      # save every N batches
DELAY_MIN   = 0.5
DELAY_MAX   = 1.0

try:
    from deep_translator import GoogleTranslator
except ImportError:
    print("pip install deep-translator"); sys.exit(1)

translator = GoogleTranslator(source='ja', target='en')


def parse_tagged(result, count):
    """Extract per-group text from '<1>text<2>text...' result."""
    parts = [''] * count
    matches = list(re.compile(r'<(\d+)>').finditer(result))
    for m_idx, m in enumerate(matches):
        tag = int(m.group(1))
        if 1 <= tag <= count:
            start = m.end()
            end = matches[m_idx + 1].start() if m_idx + 1 < len(matches) else len(result)
            parts[tag - 1] = result[start:end].strip()
    return parts


def translate_batch(texts):
    """Translate a list of Japanese sentences. Returns English list."""
    tagged = ''.join(f'<{i+1}>{t}' for i, t in enumerate(texts))
    try:
        result = translator.translate(tagged)
        parts = parse_tagged(result, len(texts))
        non_empty = sum(1 for p in parts if p)
        if non_empty < len(texts) // 2:
            return [_one(t) for t in texts]
        return parts
    except Exception:
        return [_one(t) for t in texts]


def _one(text):
    try:
        return translator.translate(text) or text
    except Exception:
        return text


def fit(english, total):
    """Trim English to total chars at a word boundary."""
    english = english.strip()
    if len(english) <= total:
        return english
    chunk = english[:total]
    sp = chunk.rfind(' ')
    if sp > total // 4:
        return chunk[:sp]
    return chunk


def distribute(english, capacities):
    """Distribute english chars across slots (char-by-char)."""
    result = []
    pos = 0
    for cap in capacities:
        result.append(english[pos:pos + cap])
        pos += cap
    return result


def build_groups(rows):
    """
    Return list of (fname, [row_indices]) for multi-segment groups.
    Furigana entries are ignored when computing gaps — they sit between
    main text segments and should not break groups.
    Single-segment entries are skipped (kept as-is).
    """
    file_rows = defaultdict(list)
    for i, row in enumerate(rows):
        file_rows[row['file']].append(i)

    groups = []
    for fname, indices in file_rows.items():
        indices.sort(key=lambda i: int(rows[i]['offset']))
        current = []
        last_end = -1
        for idx in indices:
            row = rows[idx]
            if row['is_furigana'] == 'yes':
                continue  # skip furigana — don't use as group separator
            start = int(row['offset'])
            end_off = int(row['end'])
            if current and (start - last_end) > GROUP_GAP:
                if len(current) > 1:
                    groups.append((fname, current))
                current = []
            current.append(idx)
            last_end = end_off
        if len(current) > 1:
            groups.append((fname, current))
    return groups


def main():
    print(f"Loading {CSV_PATH}...")
    with open(CSV_PATH, encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    fieldnames = list(rows[0].keys())
    print(f"  {len(rows)} rows loaded")

    groups = build_groups(rows)
    print(f"  {len(groups)} multi-segment groups to re-translate")

    batch_num = 0
    done = 0
    for batch_start in range(0, len(groups), BATCH_SIZE):
        batch = groups[batch_start:batch_start + BATCH_SIZE]

        # Build JP sentences and capacities for each group in batch
        jp_texts   = []
        capacities = []
        for fname, indices in batch:
            group_rows = [rows[i] for i in indices]
            jp_texts.append(''.join(r['text'].replace('\n', ' ') for r in group_rows))
            capacities.append([len(r['text']) for r in group_rows])

        translations = translate_batch(jp_texts)

        for (fname, indices), en, jp, caps in zip(batch, translations, jp_texts, capacities):
            total_cap = sum(caps)
            en = (en or '').strip()[:total_cap]  # char-boundary: use all available space
            chunks = distribute(en, caps)
            for idx, chunk in zip(indices, chunks):
                if chunk:  # only overwrite if non-empty; tail slots keep old value
                    rows[idx]['english'] = chunk

        done += len(batch)
        batch_num += 1

        if batch_num % SAVE_EVERY == 0:
            _save(rows, fieldnames)
            print(f"  [{done}/{len(groups)} groups done] saved")

        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

    _save(rows, fieldnames)
    print(f"\nDone. {done} groups re-translated -> {CSV_PATH}")


def _save(rows, fieldnames):
    with open(CSV_PATH, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    main()
