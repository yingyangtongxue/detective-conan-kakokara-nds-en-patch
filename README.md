# 名探偵コナン 過去からの前奏曲 — English Fan Translation
### Meitantei Conan: Kako Kara no Zensou Kyoku

> [!NOTE]
> **Playtest in progress:** All 343 dialogue scripts, keyword cards, system menus,
> and core UI graphics are 100% translated into English. The **Prologue** has been
> fully playtested end-to-end with zero crashes; **Chapters 1–6** are currently
> undergoing live playtesting and final polish.

---

## Disclaimer

This is an unofficial fan translation made for personal/educational enjoyment.
It is not affiliated with, endorsed by, or connected to Shogakukan, TMS Entertainment,
Toho, or any other rights holder. All original game assets remain the property of their
respective owners. **You must own a legitimate copy of the original game to use this patch.**

---

## Screenshots

| Kogoro Mouri introduction | Ran Mouri in conversation |
|:---:|:---:|
| ![Kogoro Mouri dialogue](docs/screenshots/0.png) | ![Ran Mouri dialogue](docs/screenshots/1.png) |
| **Dr. Agasa reacting** | **Conan Edogawa narrating** |
| ![Dr. Agasa dialogue](docs/screenshots/2.png) | ![Conan Edogawa dialogue](docs/screenshots/3.png) |

### Gameplay Recording

![Gameplay preview](docs/screenshots/preview2.gif)

[▶ Watch full recording (1:53)](docs/screenshots/recorder.mp4)

---

## Translation & Playtest Progress

### Overall Completion

| Category | Progress | Details |
|---|---|---|
| **Text & Script Translation** | **100%** | `16,530 / 16,530` unique script blocks (`343` files), `54 / 54` system strings, `313 / 313` keyword cards, `44 / 44` map locations |
| **UI, Sprites & Binary Patches** | **100%** | `10` FARC v2 archives, `186` OSPR sprites, `overlay_0019.bin` (skip Furigana), `arm9.bin` (`7 / 7` Finishing Blow `A:` tables) |
| **Automated Regression Checks** | **100%** | `343 / 343` scripts opcode-intact (`test_opcode_integrity.py`), `8 / 8` ROM health checks passing (`test_rom_health.py`) |
| **Live Emulator Playtest** | **~15%** | Title/New File + Prologue (`100%`) verified end-to-end; Chapter 1 started; Chapters 2–6 & Quizzes pending |

### Component Breakdown

| Component | Scope | Progress | Status |
|---|---|---|---|
| System menus (`sysmes.dat`) | 54 strings (`≤ 2,010 B` in-place) | 100% | Done & Tested |
| Profiles, testimonies & evidence (`kwdata`) | 313 cards / 238 files (`≤ 13×8` box fit) | 100% | Done & Tested |
| Map location names (`movdata`) | 44 locations | 100% | Done |
| Dialogue scripts (`SCP`) | 343 files / 16,530 unique blocks | 100% | Translated (Playtest WIP) |
| UI, menus, cut-ins & Finishing Blow (`FARC v2`) | 10 archives (`TITLE`, `COMMON`, `LOGO`, `MN_KEYWORD`, `MN_ICON`, `MN_PAUSE`, `MN_FINISH`, `RETRY`, `CUTIN_SP_TAO*`) | 100% | Done & Tested |
| Nameplates, location banners & chapter buttons (`OSPR`) | 186 sprites | 100% | Done & Tested |
| Binary patches (`overlay_0019.bin` & `arm9.bin`) | Skip Furigana prompt; 7/7 Finishing Blow `A:` tables | 100% | Done & Tested |

### Playtest Status by Chapter

| Section | Translated | Playtested | Notes |
|---|---|---|---|
| Title Screen, Save Menu & New File | 100% | **100%** | Boot, logo, menus, and Furigana-skip verified in BizHawk |
| Prologue (`e0_000_00`) | 100% | **100%** | All Q1/Q2 branches, both confrontations, Finishing Blow (`CHAIR`), and save transition verified (0 crashes) |
| Chapter 1 (`e1_*`) | 100% | **~5%** | Opening through party hall (`e1_002_00`) and investigation icons verified; remaining branches in progress |
| Chapter 2 (`e2_*`) | 100% | **0%** | Pending live playtest |
| Chapter 3 (`e3_*`) | 100% | **0%** | Pending live playtest |
| Chapter 4 (`e4_*`) | 100% | **0%** | Pending live playtest |
| Chapter 5 (`e5_*`) | 100% | **0%** | Pending live playtest |
| Final Chapter (`e6_*`, `o6_*`, `o7_*`) | 100% | **0%** | Pending live playtest |
| Puzzles & Conan Quizzes (`pzl000`, `q000`–`q050`) | 100% | **0%** | Pending live playtest |

---

## How to Build the Patched ROM

You need Python 3 and a copy of the original NDS ROM named exactly:

```
Meitantei Conan - Kako Kara no Zensou Kyoku (Japan).nds
```

Place it in the project root, then run:

```powershell
python project/scripts/patch_expand.py         # expand + patch all 343 SCP scripts
python project/scripts/insert_strings.py       # rebuild sysmes.dat + 238 kwdata files
python project/scripts/insert_movdata.py       # rebuild 44 movdata files
python project/scripts/patch_farc_ui.py        # patch 10 FARC v2 UI/menu/minigame archives
python project/scripts/patch_ui_sprites.py     # patch chapter UI sprites
python project/scripts/patch_final_chapter.py  # patch Final Chapter sprite
python project/scripts/repack_rom.py           # build project/conan_en.nds (+ overlay_0019 & arm9)
```

Verify the build with the regression test suites:

```powershell
python project/scripts/test_opcode_integrity.py  # verify 0 altered opcodes across 343 scripts
python project/scripts/test_rom_health.py        # 8-check ROM health & layout verification
```

The output ROM `project/conan_en.nds` can be played in any NDS emulator (e.g., BizHawk / melonDS).

---

## Pipeline Overview

- **Text expansion & offset remapping** (`patch_expand.py` + `expand_scp.py`): Expands
  dialogue runs in-place and remaps `Table A` / `Table B` header offsets relative to
  `script_start` while preserving all opcode operands byte-identically.
- **Font safety** (`font_safe()`): Maps ASCII `'`, `"`, and `—` to typographic
  equivalents (`’`, `“`/`”`, `―`) since the original Japanese font lacks those ASCII glyphs.
- **Dialogue & UI box fitting**: Wraps dialogue at 15 chars/line (2 lines/page), enforces
  the 12-char single-line buffer on question banners (`OP 137`) and choice buttons
  (`OP 251`), and fits all 313 keyword cards within `13 chars × 8 lines`.
- **FARC v2 & OSPR graphics** (`patch_farc_ui.py`, `patch_ui_sprites.py`): Translates
  menus, HUD buttons, investigation icons, cut-ins, and all 7 Finishing Blow coin wheels
  using in-place LZ11 recompression.
- **Binary patches** (`repack_rom.py`): Patches `overlay_0019.bin` to bypass the
  Japanese Furigana toggle screen on New File, and patches the 7 UTF-16LE Finishing Blow
  `A:` tables in `arm9.bin` with in-place BLZ recompression.

---

## Translation Files

| File | Contents |
|---|---|
| `project/translation/strings/sysmes.csv` | Menu/system strings |
| `project/translation/strings/kwdata.csv` | Profiles, evidence, testimonies |
| `project/translation/strings/scp_all.csv` | Full dialogue script (all scenes) |
| `project/translation/strings/scripts/` | Per-scene CSV files (341 files) |
| `project/translation/strings/block_cache.json` | Translation cache keyed by JP source text |

To re-translate dialogue from scratch (requires internet, ~30 min):

```powershell
python project/scripts/extract_scp.py extract-all   # regenerate scp_all.csv
python project/scripts/translate_scp.py             # fill English column via Google Translate
```

---

## Technical Notes

- All in-game text uses **UTF-16LE** encoding (not Shift-JIS)
- SCP scripts are **LZ11-compressed** bytecode with UTF-16LE text fragments inline
- `sysmes.dat` / `kwdata.dat` format: `[count u32][count × (charCount u32, byteOffset u32)][UTF-16LE strings]`
- `movdata` format: `[index u16][count u16][x u16][y u16][UTF-16LE text][null u16]`

---

## Contributing & Documentation

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md) for the quickstart checklist and [docs/INDEX.md](docs/INDEX.md) for the full documentation map (translation style guide, canonical glossary, binary format specs, build pipeline, and Architecture Decision Records `ADR-001`–`ADR-008`).

1. Edit the relevant source file (`block_cache.json`, `kwdata.csv`, `sysmes.csv`, or scripts)
2. Re-run the build pipeline and both regression suites (`test_opcode_integrity.py` and `test_rom_health.py`)
3. Open a pull request using Conventional Commits with a clear note on what changed and why

---

*Fan translation project — not for commercial use.*
