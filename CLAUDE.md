# Meitantei Conan: Kako Kara no Zensou Kyoku — EN Translation Project

## Overview
Translating this Nintendo DS mystery visual novel from Japanese to English.
Target style: natural American English ("translate like a native US speaker").

## What's Done
- **sysmes.dat** (54 strings): menus, save/load, chapter titles — TRANSLATED
- **kwdata.dat** (313 strings): character profiles, evidence, testimonies — TRANSLATED
- **movdata** (44 location names): map/scene location names — TRANSLATED
- **SCP scripts** (343 files, 29,919 dialogue segments): auto-translated via Google Translate
  - Translations stored in `project/translation/strings/scp_all.csv`
  - Patched binaries in `project/output/script/`
- **conan_en.nds**: fully rebuilt, 616 files patched

## SCP Dialogue — Text Expansion (SOLVED)
Dialogue is split into 2-6 char slots (furigana system). The OLD pipeline truncated
English to the Japanese char count, producing fragments like "I'", "He's", "No".
This is now FIXED by the expansion pipeline (`patch_expand.py` + `expand_scp.py`):
- English is written full-length into grown text runs; furigana runs blanked.
- Header offset tables are remapped via `expand_scp.rebuild` (offset-safe).
- Two modes: clean-stream (collapse layout-only blocks to one paginated English
  stream) and per-run distribution (fallback for blocks with special opcodes).
- `font_safe()` maps ASCII '/" (no glyph in JP font) to typographic ' " (paired).
- Page-breaks (opcode E000 0006) inserted every 2 lines; WRAP=17 chars/line.
- All 343 scripts rebuilt; decompressed body grows ~25% overall. Full English now
  renders in-game without truncation.

## How to Rebuild ROM
```powershell
cd "E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)"
python project/scripts/patch_expand.py       # expand+patch ALL SCP scripts (full EN)
python project/scripts/insert_strings.py     # rebuild sysmes + kwdata output files
python project/scripts/insert_movdata.py     # rebuild movdata output files
python project/scripts/repack_rom.py         # build project/conan_en.nds
```
Note: `extract_scp.py patch` is the OLD truncating pipeline — use `patch_expand.py`
instead for full-length English. Translations come from `block_cache.json` (keyed by
Japanese block text), built by translate_blocks.py.

To re-translate SCP scripts from scratch (takes ~30 min):
```powershell
python project/scripts/extract_scp.py extract-all   # regenerate scp_all.csv
python project/scripts/translate_scp.py             # fill english column via Google Translate
python project/scripts/extract_scp.py patch         # apply patches
```

## File Format Notes
- All text uses UTF-16LE (NOT Shift-JIS)
- sysmes.dat / kwdata: `[count u32][count×(charCount u32, byteOffset u32)][UTF-16LE strings]`
- movdata: `[index u16][count u16][x u16][y u16][UTF-16LE text][null u16]`
- SCP scripts: LZ11-compressed bytecode with UTF-16LE text fragments inline; header at 0x14 = script_start offset

## Key Files
- ROM: `Meitantei Conan - Kako Kara no Zensou Kyoku (Japan).nds`
- Translated ROM: `project/conan_en.nds`
- Translations: `project/translation/strings/`
- Scripts: `project/scripts/`
- Emulator: `E:\melonDS-1.1-windows-x86_64\melonDS.exe`

## No API Key
The `translate_strings.py` script needs `ANTHROPIC_API_KEY`. Since it's not set,
translate strings directly in conversation — do NOT run translate_strings.py.
