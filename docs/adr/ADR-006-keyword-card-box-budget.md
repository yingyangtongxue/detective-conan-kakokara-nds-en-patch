# ADR-006: Keyword Card Box Budget (`kwdata.csv` ≤ 13 Chars × 8 Lines)

- **Status:** Accepted

## Context
During gameplay, character profile, testimony, and evidence cards (`kwPerson*`, `kwTesti*`, `kwProof*`) overflowed both horizontally and vertically out of their UI frame. Auditing all 313 cards against the original Japanese data showed that **every** keyword card family has a maximum width of **13 characters per line** and a maximum height of **8 lines**.

## Decision
All **313 / 313** cards in `project/translation/strings/kwdata.csv` (238 `.dat` files) must be written in concise, natural American English — preserving 100% of clues, names, times, and facts — while strictly fitting within **≤ 13 chars/line × ≤ 8 lines**.

## Automated Regression Guard
- `project/scripts/test_rom_health.py` (`check_kwdata`): Validates all 238 `kwdata/*.dat` files and fails if any card exceeds 13 characters on any line, exceeds 8 lines total, or contains any forbidden ASCII glyph.
