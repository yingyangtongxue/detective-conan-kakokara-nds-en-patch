# ADR-008: Full English Finishing Blow (`MN_FINISH.bin` + `arm9.bin` BLZ)

- **Status:** Accepted

## Context
In the **Finishing Blow** (`とどめの一撃`) minigame, players stop spinning coins to spell each chapter's decisive keyword. Two separate assets drive this screen:
1. **`MN_FINISH.bin` (`FARC v2`):** 7 coin-wheel sprite sheets (`entries 28..54`, 16 cells each = 8 gold/gray pairs) plus the `消す` button (`entries 20..22`). On all 7 wheels, the correct answer coins always occupy the first indices in order (`c0/c1`, `c2/c3`, ...).
2. **`arm9.bin` (`0xaff38..0xaffb4`, BLZ-decompressed):** 7 UTF-16LE tables of 8 characters each (18 bytes with `\0`) that populate the `A: [ ][ ]` answer slots at the top of the bottom screen.

## Decision
1. **`project/scripts/patch_farc_ui.py` (`patch_mn_finish`):**
   - Clear only the inner black disk of each coin (preserving the gold/gray `"conan"` rim) and render English syllable chunks matching each chapter's slot count:
     - Prologue (2): `CH` + `AIR` (`CHAIR`)
     - Ch. 1 (4): `GL` + `O` + `VE` + `S` (`GLOVES`)
     - Ch. 2 (4): `S` + `O` + `CK` + `S` (`SOCKS`)
     - Ch. 3 (5): `U` + `V` + `R` + `A` + `Y` (`UVRAY`)
     - Ch. 4 (5): `MO` + `DE` + `L` + `G` + `UN` (`MODELGUN`)
     - Ch. 5 (3): `RA` + `DI` + `O` (`RADIO`)
     - Ch. 6 (3): `T` + `A` + `PE` (`TAPE`)
   - Translate `消す` → `Erase` (`MN_FINISH.bin[21]`).
2. **`project/scripts/repack_rom.py` (`patch_arm9_finishing_blow` + `compress_blz_arm9`):**
   - Patch all 7 UTF-16LE tables at `0xaff38..0xaffb4` with matching uppercase ASCII letters (`UVRAYXLZ`, `MODELKIT`, `CATBCKDO`, `RADPONTX`, `GLVSRPKY`, `SOCKSHHT`, `TAPDSNTC`), removing all remaining hiragana from the `A:` boxes.
   - Recompress `arm9.bin` in-place via BLZ (`456,264 B → 451,780 B`) with bit-exact round-trip verification, updating `moduleParams.compressed_static_end` (`0xb9c`), `header[0x2C]`, and `CRC16` (`0x15E`).

## Automated Regression Guard
- `project/scripts/test_rom_health.py` (`check_arm9_finishing_blow` + `check_farc`): Verifies all 7 `arm9.bin` Finishing Blow tables decompress cleanly with zero hiragana and that `MN_FINISH.bin` fits in-place (`59,832 → 52,541 B`).
