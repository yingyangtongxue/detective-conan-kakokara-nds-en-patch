# ADR-001: Relative Offsets in SCP Header `Table A` and `Table B`

- **Status:** Accepted

## Context
The game crashed consistently right before the first deduction minigame (and at scene/choice transitions), while 2,828 dialogue blocks remained frozen in Japanese. Earlier versions of `expand_scp.py` treated `Table A` and `Table B` offset fields (`0x24..script_start`) as absolute file offsets.

## Empirical Finding
Scanning all 343 original SCP scripts proved that `script_start + off` lands directly on a `0xE000` opcode in **8,009 out of 8,014 entries (99.94%)** (the remaining 5 entries point to exact EOF or the start of a `TXT` token). Therefore, `Table A` and `Table B` store **offsets relative to `script_start` (`ss`)**.

## Decision
1. In `expand_scp.rebuild()`, remap each table entry as `new_abs = remap(ss + old_rel)` and write back `new_abs - ss`.
2. In `patch_expand.build_map()`, freeze only tokens where a jump target lands strictly *inside* a `TXT` token (`st < abs_off < end`), unlocking all ~2,828 previously frozen blocks for English translation.

## Automated Regression Guard
- `project/scripts/test_rom_health.py` (`check_scripts`): Verifies across all 343 scripts that 100% of the 8,009 `Table A`/`Table B` entries pointing to `0xE000` in the original ROM still point to the exact same 4 opcode bytes after text expansion.
