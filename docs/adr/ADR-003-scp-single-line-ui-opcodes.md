# ADR-003: Dialogue Wrapping (`WRAP=15`) & Single-Line UI Opcodes (`OP 137` / `OP 251`)

- **Status:** Accepted

## Context
1. Dialogue overflowed vertically out of speech balloons because `patch_expand.py` originally inserted `PAGEBREAK` (`E000 0006 0000`) only *between* runs (`idx > 0`), not inside a single long run spanning 3+ lines.
2. `WRAP=17` collided with the bottom-right advance arrow; long unbroken tokens were not split.
3. During deduction minigames, question banners (`OP 137`) and choice buttons (`OP 251`) either truncated at the first internal `\n` or leaked binary garbage when missing their trailing `\n` (`0x000A`).

## Decision
1. **Dialogue (`kind='dialogue'`):** Use `WRAP = 15` chars/line, `LINES_PER_PAGE = 2`, insert `PAGEBREAK` inside long individual runs, reset page line counters on `OP 6`, force-break words `> 15` chars, and clamp excessive repeated letters.
2. **Question banner (`OP 137`, `kind='question'`):** Single line, **strictly ≤ 12 chars** (a 13th character overlaps the Hint lightbulb icon), no internal `\n` or `PAGEBREAK`, and **must end with `\n` (`0x000A`)**.
3. **Choice buttons (`OP 251`, `kind='choice'`):** Single line, **strictly ≤ 12 chars** (the engine copies each choice into a fixed 12-char / 24-byte RAM buffer — 13+ chars overflow into the next button's struct in RAM), no internal `\n` or `PAGEBREAK`, and **must end with `\n` (`0x000A`)**.

## Automated Regression Guard
- `project/scripts/test_rom_health.py` (`check_scripts`): Verifies across all 343 scripts that no dialogue page exceeds 2 lines, no dialogue line exceeds 15 chars, every `OP 137` has `<= 14` chars + `\n` (target `<= 12`), and every `OP 251` has `<= 12` chars + `\n`.
