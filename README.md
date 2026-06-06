# Meitantei Conan: Kako Kara no Zensou Kyoku — English Fan Translation

> [!WARNING]
> **This translation is a work in progress and is NOT ready for a full playthrough.**
> Dialogue is machine-translated (Google Translate) with manual review still ongoing.
> Known issues include mistranslations, text overflow on some lines, and occasional
> crashes. Use at your own risk and expect rough edges throughout.

---

## Disclaimer

This is an unofficial fan translation made for personal/educational enjoyment.
It is not affiliated with, endorsed by, or connected to Shogakukan, TMS Entertainment,
Toho, or any other rights holder. All original game assets remain the property of their
respective owners. **You must own a legitimate copy of the original game to use this patch.**

---

## Screenshots

| | |
|:---:|:---:|
| ![Kogoro Mouri dialogue](docs/screenshots/0.png) | ![Ran Mouri dialogue](docs/screenshots/1.png) |
| *Kogoro Mouri introduction* | *Ran Mouri in conversation* |
| ![Dr. Agasa dialogue](docs/screenshots/2.png) | ![Conan Edogawa dialogue](docs/screenshots/3.png) |
| *Dr. Agasa reacting* | *Conan Edogawa narrating* |

### Gameplay Recording

<video src="docs/screenshots/recorder.mkv" controls width="100%"></video>

> If the video does not play in your browser, [download it here](docs/screenshots/recorder.mkv).

---

## What Has Been Translated

| Component | Files | Status |
|---|---|---|
| System menus (`sysmes.dat`) | 54 strings | Done |
| Character profiles & evidence (`kwdata.dat`) | 313 strings | Done |
| Location names (`movdata`) | 44 names | Done |
| Dialogue scripts (`SCP`) | 343 files, 29,919 segments | Auto-translated (WIP) |
| UI sprites (nameplate boxes, etc.) | ~20 sprites | Done |

---

## How to Build the Patched ROM

You need Python 3 and a copy of the original NDS ROM named exactly:

```
Meitantei Conan - Kako Kara no Zensou Kyoku (Japan).nds
```

Place it in the project root, then run:

```powershell
python project/scripts/patch_expand.py    # expand + patch all SCP dialogue scripts
python project/scripts/insert_strings.py  # rebuild sysmes + kwdata output files
python project/scripts/insert_movdata.py  # rebuild movdata output files
python project/scripts/repack_rom.py      # build project/conan_en.nds
```

The output ROM `project/conan_en.nds` can be played in any NDS emulator (e.g., melonDS).

---

## Pipeline Overview

- **Text expansion** (`patch_expand.py` + `expand_scp.py`): The original game uses a
  furigana slot system (2–6 chars per slot). English text is longer, so the pipeline
  expands text runs in-place and remaps the script header offset table accordingly.
- **Font safety** (`font_safe()`): Maps ASCII `'` and `"` to typographic equivalents
  (`'` `'` `"` `"`) since the original Japanese font lacks ASCII quote glyphs.
- **Page breaking**: Inserts a line break every 2 lines (17 chars/line wrap).
- **Sprite patching** (`patch_ui_sprites.py`): Replaces Japanese text on UI sprites
  (nameplate boxes, profile boxes) with English renders.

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

## Contributing

Improvements to any translation string are welcome:
1. Edit the relevant CSV in `project/translation/strings/`
2. Re-run the build pipeline to generate a new ROM
3. Open a pull request with a note on what was changed and why

---

*Fan translation project — not for commercial use.*
