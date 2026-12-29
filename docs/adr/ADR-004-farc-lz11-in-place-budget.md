# ADR-004: Real LZ11 Compression & In-Place Budget for `FARC v2` UI Archives

- **Status:** Accepted

## Context
Translating `COMMON.bin` and `TITLE.bin` with `extract_scp.compress_lz11()` (a literal-only encoder with no back-references) inflated the archives from 160 KB → 293 KB and 95 KB → 241 KB, causing an **immediate black-screen crash at boot** due to Nintendo DS read-buffer / RAM overflow.

## Decision
1. Use `compress_lz11_fast()` (hash-chain back-reference matching) in `project/scripts/patch_farc_ui.py` with `assert extract_scp.decompress_lz11(body) == bytes(blob)` on every build.
2. Require every patched `FARC v2` archive (`COMMON.bin`, `TITLE.bin`, `LOGO.bin`, `MN_KEYWORD.bin`, `MN_ICON.bin`, `MN_PAUSE.bin`, `MN_FINISH.bin`, `RETRY.bin`, `CUTIN_SP_TAO.bin`, `CUTIN_SP_TAO_HEIJI.bin`) to compress to **≤ its original byte size** so `repack_rom.py` writes it strictly *in-place*.

## Automated Regression Guard
- `project/scripts/test_rom_health.py` (`check_farc`): Verifies for every `project/output/data/*.bin` archive that `len(patched) <= len(orig)` and that LZ11 decompression yields the exact original uncompressed size.
