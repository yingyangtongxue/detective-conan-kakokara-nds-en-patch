# Contributing

Contributions are welcome — whether you are proofreading dialogue, playtesting chapters, fixing UI alignment, or improving the ROM patching pipeline.

## Quick Links

- **Documentation index:** [docs/INDEX.md](docs/INDEX.md)
- **Translation style guide:** [docs/translation/style-guide.md](docs/translation/style-guide.md)
- **Canonical glossary:** [docs/translation/glossary.md](docs/translation/glossary.md)
- **Architecture Decision Records (ADRs):** [docs/adr/README.md](docs/adr/README.md)
- **Build & verification pipeline:** [docs/architecture/build-pipeline.md](docs/architecture/build-pipeline.md)

## Editing Translations

| What you want to edit | Source of Truth (SSOT) | Width / Size Rules |
|---|---|---|
| Dialogue, choices & question banners | `project/translation/strings/block_cache.json` | Dialogue: `15` chars/line, `2` lines/page · Choices (`OP 251`) & Banners (`OP 137`): **≤ 12 chars**, single line |
| Profiles, testimonies & evidence cards | `project/translation/strings/kwdata.csv` | **≤ 13 chars/line × ≤ 8 lines** per card |
| System & save menus | `project/translation/strings/sysmes.csv` | Total `sysmes.dat` **≤ 2,010 bytes** |
| Map location names | `project/scripts/insert_movdata.py` | Short labels, `font_safe()` applied automatically |
| Nameplates & location banners | `project/scripts/render_nm.py` / `render_la.py` | `128×16` px 4bpp sprites |
| Menus, HUD & Finishing Blow wheels | `project/scripts/patch_farc_ui.py` | Must compress `≤` original size (in-place LZ11) |

### Key Editorial Rules
- Write natural **American English** using Western name order (`Given Surname`, e.g., `Conan Edogawa`, `Kogoro Mouri`, `Tetsu Sugizaki`).
- Keep clues, timestamps, room numbers, and alibis 100% faithful to the Japanese original.
- Check [docs/translation/glossary.md](docs/translation/glossary.md) before renaming any character, location, or UI term.
- Never use raw ASCII quotes (`'`, `"`) or em-dashes (`—`) directly in binary outputs — the build scripts convert them automatically via `font_safe()`, and the regression suite rejects any forbidden glyphs.

## Building & Testing Locally

Place a legitimate copy of `Meitantei Conan - Kako Kara no Zensou Kyoku (Japan).nds` in the repository root, then run:

```powershell
python project/scripts/insert_strings.py
python project/scripts/insert_movdata.py
python project/scripts/patch_expand.py
python project/scripts/patch_farc_ui.py
python project/scripts/repack_rom.py
```

Always run both automated regression suites before opening a pull request:

```powershell
python project/scripts/test_opcode_integrity.py
python project/scripts/test_rom_health.py
```

## Pull Request & Commit Guidelines

- Use **Conventional Commits** in American English (`fix(scp): ...`, `feat(translation): ...`, `docs(readme): ...`).
- Reference the relevant `ADR-XXX` in your commit message or PR description when touching binary formats or engine constraints.
- Never commit ROM files (`*.nds`), save files (`*.sav`), emulator states, local backups, or extracted original game assets.
