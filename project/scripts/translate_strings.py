"""
Translate extracted strings from Japanese to English using Claude API.
Processes: sysmes.csv, kwdata.csv, and script CSVs.
"""

import csv, pathlib, time, anthropic

TRANS_DIR = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings")
client = anthropic.Anthropic()

GAME_CONTEXT = """
You are translating strings from a Nintendo DS game called "Meitantei Conan: Kako Kara no Zensou Kyoku"
(Detective Conan: Overture from the Past). It's a mystery adventure/visual novel featuring:
- Edogawa Conan (secretly high school detective Shinichi Kudo, transformed into a child)
- Ran Mouri (Conan's childhood love, daughter of detective Kogoro Mouri)
- Kogoro Mouri ('Sleeping Kogoro', famous detective, actually solved by Conan)
- Dr. Agasa (inventor, knows Conan's true identity)
- The Detective Boys gang (Genta, Ayumi, Mitsuhiko)
- Haibara (former Black Organization scientist, also shrunk)
- Hattori Heiji (detective from Osaka)
- Kaito Kid (phantom thief)

Character name translations:
- コナン → Conan
- 江戸川コナン → Edogawa Conan
- 工藤新一 → Shinichi Kudo
- 毛利蘭 / 蘭 → Ran
- 毛利小五郎 / 小五郎 → Kogoro
- 阿笠博士 / 博士 → Dr. Agasa
- 灰原 / 哀 → Haibara
- 服部 / 平次 → Hattori
- 怪盗キッド → Kaito Kid
- 目暮警部 → Inspector Megure
- 高木刑事 → Detective Takagi

Control codes to PRESERVE as-is (never translate):
- \\n = line break
- Any text inside 『』or 「」 = keep the brackets, translate the content

Rules:
- Keep translations concise — DS screens are small
- Preserve \\n line breaks exactly
- Use natural English game dialogue style
- For menu/system text: be brief and clear
- For character descriptions: informative but concise
"""

def translate_batch(texts: list[str], context_hint: str = "") -> list[str]:
    """Translate a batch of Japanese strings to English."""
    if not texts:
        return []

    numbered = "\n".join(f"[{i+1}] {t}" for i, t in enumerate(texts))
    prompt = f"""{GAME_CONTEXT}

{context_hint}

Translate each numbered string from Japanese to English.
Output ONLY the translations, numbered the same way, one per line.
Preserve \\n line breaks. Keep it concise for a small DS screen.

{numbered}"""

    msg = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}]
    )
    raw = msg.content[0].text.strip()

    # Parse numbered output
    result = [""] * len(texts)
    for line in raw.split("\n"):
        line = line.strip()
        if not line:
            continue
        for i in range(len(texts), 0, -1):
            prefix = f"[{i}]"
            if line.startswith(prefix):
                result[i-1] = line[len(prefix):].strip()
                break
    return result


def translate_csv(src: pathlib.Path, jp_col: str, en_col: str,
                  context_hint: str = "", batch_size: int = 20,
                  skip_empty: bool = True):
    """Translate a CSV file in place."""
    rows = []
    with open(src, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        for row in reader:
            rows.append(row)

    # Find rows needing translation
    to_translate = [(i, row[jp_col]) for i, row in enumerate(rows)
                    if row[jp_col] and not row[en_col]]
    if not to_translate:
        print(f"  {src.name}: all already translated ({len(rows)} rows)")
        return

    print(f"  {src.name}: translating {len(to_translate)}/{len(rows)} strings...")

    # Batch translate
    for batch_start in range(0, len(to_translate), batch_size):
        batch = to_translate[batch_start:batch_start+batch_size]
        indices = [idx for idx, _ in batch]
        texts   = [text for _, text in batch]

        translations = translate_batch(texts, context_hint)
        for idx, en in zip(indices, translations):
            rows[idx][en_col] = en

        print(f"    {batch_start+len(batch)}/{len(to_translate)} done")
        time.sleep(0.5)  # rate limiting

    # Write back
    with open(src, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"  {src.name}: saved.")


def main():
    print("=== Translating sysmes.dat ===")
    translate_csv(
        TRANS_DIR / "sysmes.csv", "japanese", "english",
        context_hint="These are save/load/system menu messages.",
        batch_size=20
    )

    print("\n=== Translating kwdata (keyword descriptions) ===")
    translate_csv(
        TRANS_DIR / "kwdata.csv", "japanese", "english",
        context_hint="These are character profile/keyword descriptions shown in the detective notebook.",
        batch_size=15
    )

    print("\n=== Translating o*.bin scripts (opening sequences) ===")
    script_dir = TRANS_DIR / "scripts"
    o_files = sorted(script_dir.glob("o*.csv"))
    for f in o_files:
        rows = list(csv.DictReader(open(f, encoding="utf-8-sig")))
        untranslated = sum(1 for r in rows if r["japanese"] and not r["english"])
        if untranslated == 0:
            continue
        translate_csv(f, "japanese", "english",
                      context_hint="These are dialogue lines from the story's opening sequence.",
                      batch_size=15)

    print("\n=== Translating q*.bin scripts (quiz questions) ===")
    q_files = sorted(script_dir.glob("q*.csv"))
    for f in q_files:
        rows = list(csv.DictReader(open(f, encoding="utf-8-sig")))
        untranslated = sum(1 for r in rows if r["japanese"] and not r["english"])
        if untranslated == 0:
            continue
        translate_csv(f, "japanese", "english",
                      context_hint="These are quiz question strings. Translate naturally.",
                      batch_size=15)

    print("\n=== Translating e*.bin scripts (episode dialogue) ===")
    e_files = sorted(script_dir.glob("e*.csv"))
    for f in e_files:
        rows = list(csv.DictReader(open(f, encoding="utf-8-sig")))
        untranslated = sum(1 for r in rows if r["japanese"] and not r["english"])
        if untranslated == 0:
            continue
        translate_csv(f, "japanese", "english",
                      context_hint="These are story dialogue lines from a detective mystery visual novel.",
                      batch_size=15)

    print("\nTranslation complete!")


if __name__ == "__main__":
    main()
