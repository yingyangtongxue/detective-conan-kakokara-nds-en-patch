# ADR-005: Dynamic `STEX` Pixel Offsets (`stex+0x10`) & Universal `font_safe()`

- **Status:** Accepted

## Context
1. `patch_ui_sprites.py` hardcoded `pix_off = stex + 0x40` instead of reading `pix_rel` from `stex + 0x10`. On sprites where `pix_rel == 0x28`, writing pixels at `+0x40` shifted image data and overwrote 24 bytes past the pixel buffer. It also used an outdated LZ11 decoder incompatible with `extract_scp.py`.
2. `insert_movdata.py` omitted `font_safe()` (leaving 6 map names with raw ASCII `'` that rendered blank), and `insert_strings.py` did not map `—`/`–` to `―` (`U+2015`), leaving 39 blank dashes in `kwdata`.

## Decision
1. Every `ospr`/`STEX` sprite patcher must read `pix_rel` (`stex + 0x10`) and `pix_sz` (`stex + 0x14`) dynamically and use `extract_scp.decompress_lz11` / `recompress`.
2. All text written to `sysmes`, `kwdata`, `movdata`, and `script` must pass through `font_safe()` (`'`/`‘` → `’`, `"` → paired `“`/`”`, `—`/`–` → `―`).

## Automated Regression Guard
- `project/scripts/test_rom_health.py` (`check_sprites`, `check_sysmes`, `check_kwdata`, `check_movdata`): Verifies across all 186 sprites that zero bytes outside `[pix_off : pix_off + pix_sz]` are modified (header and palette remain byte-identical) and that zero forbidden ASCII glyphs exist in any text table.
