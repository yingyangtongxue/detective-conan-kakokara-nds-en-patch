# Build & Verification Pipeline

Canonical order for rebuilding `project/conan_en.nds` from source files and running automated regression gates.

## 1. Prerequisites

- Python 3 + Pillow (`pip install pillow`)
- Original Japanese NDS ROM placed at the repository root:
  `Meitantei Conan - Kako Kara no Zensou Kyoku (Japan).nds`

## 2. Full Build Sequence

Run from the repository root:

```powershell
# 1. Text tables (run BEFORE patch_expand.py)
python project/scripts/insert_strings.py         # sysmes.dat + 238 kwdata/*.dat
python project/scripts/insert_movdata.py         # 44 movdata/*.dat

# 2. Dialogue scripts (offset-safe expansion from block_cache.json)
python project/scripts/patch_expand.py           # 343 script/*.bin

# 3. UI archives & sprites
python project/scripts/patch_farc_ui.py          # 10 FARC v2 archives (in-place LZ11)
python project/scripts/render_nm.py              # 99 nameplate sprites
python project/scripts/render_la.py              # 80 location banner sprites
python project/scripts/patch_ui_sprites.py       # 6 chapter button sprites
python project/scripts/patch_final_chapter.py    # Final Chapter sprite

# 4. Pack final ROM (+ overlay_0019.bin ADR-007 + arm9.bin ADR-008)
python project/scripts/repack_rom.py             # -> project/conan_en.nds
```

## 3. Mandatory Regression Gates

Always run both checks after rebuilding:

```powershell
python project/scripts/test_opcode_integrity.py  # 343/343 scripts, 0 altered opcodes
python project/scripts/test_rom_health.py        # 8/8 ROM health checks
```

`test_rom_health.py` verifies:
1. `sysmes.dat`: 54 strings, `≤ 2,010 B`, font-safe
2. `kwdata`: 238 files, all 313 cards `≤ 13 chars × ≤ 8 lines`, font-safe
3. `movdata`: 44 files, font-safe
4. `sprites`: 186 files, header/palette untouched outside `[pix_off : pix_off + pix_sz]`
5. `farc`: 10 archives, in-place size + LZ11 round-trip
6. `scripts`: 343 files, `Table A`/`B` opcode targets intact, dialogue/UI line budgets enforced
7. `overlay19`: uncompressed `< 0x4000000`, skip/guard instructions intact, valid NDS `CRC16`
8. `arm9_fb`: all 7 Finishing Blow `A:` tables verified in English after BLZ round-trip

## 4. Diagnostic Bisect Builds

To isolate an emulator bug to a specific asset group, use `build_variant.py`:

```powershell
python project/scripts/build_variant.py --skip script --out conan_no_script.nds
python project/scripts/build_variant.py --skip sprite --out conan_no_sprite.nds
python project/scripts/build_variant.py --only script --out conan_only_script.nds
```

Supported groups: `mess`, `kwdata`, `movdata`, `script`, `sprite`, `data`.

## 5. Deprecated Scripts (Do Not Run)

- Never run `extract_scp.py patch` or `patch_blocks.py` — legacy patchers that truncate English text to Japanese lengths.
- Never populate the `english` column in legacy `project/translation/strings/scripts/*.csv` files; `block_cache.json` is the single source of truth for SCP dialogue.
