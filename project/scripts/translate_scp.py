"""
Auto-translate SCP dialogue segments in scp_all.csv using Google Translate.
Uses numbered-tag batching so context is preserved while keeping segment alignment.
Run this script; it saves progress every batch and can be resumed.
"""
import csv, re, sys, time, pathlib, random
sys.stdout.reconfigure(encoding='utf-8')

CSV_PATH = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings\scp_all.csv")
BATCH_SIZE = 20       # segments per Google Translate call
SAVE_EVERY = 25       # save CSV every N batches
DELAY_MIN = 0.6
DELAY_MAX = 1.2

try:
    from deep_translator import GoogleTranslator
except ImportError:
    print("Install deep-translator first: pip install deep-translator")
    sys.exit(1)

translator = GoogleTranslator(source='ja', target='en')


def parse_tagged_result(result, count):
    """Extract per-segment text from a tagged translation result like '<1>text<2>text...'"""
    translations = [''] * count
    # Find all tag positions
    pattern = re.compile(r'<(\d+)>')
    matches = list(pattern.finditer(result))
    for m_idx, m in enumerate(matches):
        tag_num = int(m.group(1))
        if 1 <= tag_num <= count:
            start = m.end()
            end = matches[m_idx + 1].start() if m_idx + 1 < len(matches) else len(result)
            translations[tag_num - 1] = result[start:end].strip()
    return translations


def translate_batch(texts):
    """Translate a list of texts using numbered tags. Returns list of English strings."""
    tagged = ''.join(f'<{i+1}>{t}' for i, t in enumerate(texts))
    try:
        result = translator.translate(tagged)
        parts = parse_tagged_result(result, len(texts))
        # If most are empty, tags were stripped — fall back to individual translation
        non_empty = sum(1 for p in parts if p)
        if non_empty < len(texts) // 2:
            return [_translate_one(t) for t in texts]
        return parts
    except Exception as e:
        print(f"  Batch error ({e}), retrying individually...")
        return [_translate_one(t) for t in texts]


def _translate_one(text):
    """Translate a single segment."""
    try:
        result = translator.translate(text)
        return result or text
    except Exception:
        return text


def fit_translation(en_text, jp_text):
    """Trim English to the character capacity of the original Japanese slot."""
    max_chars = len(jp_text)
    if len(en_text) <= max_chars:
        return en_text
    # Break at last word boundary within limit
    truncated = en_text[:max_chars]
    last_space = truncated.rfind(' ')
    if last_space > max_chars // 3:
        return truncated[:last_space]
    return truncated


def main():
    print(f"Loading {CSV_PATH}...")
    rows = []
    with open(CSV_PATH, encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f))
    print(f"  {len(rows)} total segments")

    fieldnames = list(rows[0].keys())
    if 'english' not in fieldnames:
        fieldnames.append('english')

    # Build index of rows needing translation (dialogue, not furigana, no english yet)
    to_translate = [(i, r) for i, r in enumerate(rows)
                    if r['is_furigana'] == 'no' and not r.get('english', '').strip()]
    print(f"  {len(to_translate)} segments need translation")

    if not to_translate:
        print("Nothing to translate.")
        return

    translated = 0
    batch_num = 0
    errors = 0

    for batch_start in range(0, len(to_translate), BATCH_SIZE):
        batch = to_translate[batch_start:batch_start + BATCH_SIZE]
        texts = [r['text'] for _, r in batch]

        print(f"  Batch {batch_num+1} ({translated}/{len(to_translate)}): {len(texts)} segs...",
              end=' ', flush=True)

        translations = translate_batch(texts)

        for (idx, row), en in zip(batch, translations):
            en_fitted = fit_translation(en or row['text'], row['text'])
            rows[idx]['english'] = en_fitted

        translated += len(batch)
        batch_num += 1
        print(f"ok [{translated} done]")

        if batch_num % SAVE_EVERY == 0:
            _save(rows, fieldnames, CSV_PATH)
            print(f"  [Saved at {translated} segments]")

        time.sleep(random.uniform(DELAY_MIN, DELAY_MAX))

    _save(rows, fieldnames, CSV_PATH)
    print(f"\nComplete! {translated} translated, {errors} errors -> {CSV_PATH}")


def _save(rows, fieldnames, path):
    with open(path, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


if __name__ == '__main__':
    main()
