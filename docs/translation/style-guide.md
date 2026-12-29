# Translation Style Guide & In-Game Formatting

Editorial and technical rules for all English text in *Meitantei Conan: Kako Kara no Zensou Kyoku* (NDS).

## 1. Language & Tone

- **Target language:** Natural **American English** — idiomatic, readable, and concise for a small Nintendo DS screen.
- **Name order:** Western order (`Given Surname`), e.g., `Conan Edogawa`, `Shinichi Kudo`, `Ran Mouri`, `Kogoro Mouri`, `Tetsu Sugizaki`.
- **Honorifics & titles:** Adapt naturally to English (`Inspector Megure`, `Detective Takagi`, `Dr. Agasa`, `Prof. Kunimatsu`, `Madam Edano`).
- **Story & clue fidelity:** Never cut plot details, timestamps, room numbers, alibis, or deduction clues; adapt wording concisely to fit screen budgets.
- **Brackets:** Preserve `『 』` only inside `kwdata` system templates (e.g., `In 『 』, you haven’t gotten all keywords yet.`). Use standard English quotation marks in dialogue.

## 2. Font Safety (`font_safe()`)

The game's built-in Japanese font **lacks glyphs** for ASCII apostrophes (`'`), straight double quotes (`"`), and standard em-dashes (`—`, `U+2014`). Unconverted characters render as blank spaces in-game (e.g., `Ran s` instead of `Ran’s`).

Every build script applies `font_safe()` automatically:

| Input | Replacement | Unicode | Notes |
|---|---|---|---|
| `'` or `‘` | `’` | `U+2019` | Typographic apostrophe present in the JP font |
| `"` (open) | `“` | `U+201C` | Paired left double quote |
| `"` (close) | `”` | `U+201D` | Paired right double quote |
| `—` or `–` | `―` | `U+2015` | Horizontal bar (supported by the JP font) |
| `…` | `...` | ASCII | Normalized during dialogue cleanup |

## 3. Box Width, Pagination & Byte Budgets

The NDS engine renders each English character inside a fixed-width cell. Respect these hard limits (all enforced by `test_rom_health.py`):

| Area / File | Width Limit | Pagination / Byte Budget | Script |
|---|---|---|---|
| **Dialogue balloons (`SCP`)** | **15 chars/line** (`WRAP=15`) | **2 lines/page** with `PAGEBREAK` (`E000 0006 0000`) | `patch_expand.py` |
| **Question banners (`OP 137`)** | **≤ 12 chars** | Single line, no `\n` inside, trailing `\n` required | `patch_expand.py` |
| **Choice buttons (`OP 251`)** | **≤ 12 chars** | Single line (fixed 24-byte RAM buffer), trailing `\n` required | `patch_expand.py` |
| **Keyword cards (`kwdata.csv`)** | **≤ 13 chars/line** | **≤ 8 lines/card** (all 313 `kwPerson`, `kwTesti`, `kwProof` cards) | `insert_strings.py` |
| **System menus (`sysmes.dat`)** | Short labels | **≤ 2,010 bytes total** (436 B header + 1,574 B strings, in-place) | `insert_strings.py` |
| **Nameplates (`ho_nm_*`)** | `128×16` px | `Arial Narrow Bold`, 8–13 pt, 1 px dark outline | `render_nm.py` |
| **Location banners (`ho_la_*`)** | `128×16` px (`x=10..117`) | `Arial Narrow Bold`, 8–13 pt, centered with 1 px outline | `render_la.py` |
| **Chapter buttons (`ho_ui_150..156`)** | `256×128` px | `Arial Bold` + `"Start from here"` | `patch_ui_sprites.py` |

## 4. Furigana Handling

- In `patch_expand.py`, Japanese furigana reading slots (`is_reading=True`) are filled with UTF-16LE spaces (`0x0020`) to preserve original token structure.
- The New File `"Show furigana?"` prompt is bypassed via `overlay_0019.bin` ([ADR-007](../adr/ADR-007-skip-furigana-overlay19.md)).
