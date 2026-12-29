# AGENTS.md — Repository Guide for Coding Agents

This file defines a low-token, three-layer navigation protocol and the non-negotiable technical invariants for the *Meitantei Conan: Kako Kara no Zensou Kyoku* (Nintendo DS) English translation repository.

## 1. Three-Layer Context Loading

Load only what is required for the current task:

1. **Layer 0 (Always start here):** Read this file (`AGENTS.md`) and `README.md`.
2. **Layer 1 (Index):** Read `docs/INDEX.md` to locate the exact document for your task area.
3. **Layer 2 (Targeted docs):** Open only 1–2 specific files under `docs/adr/`, `docs/translation/`, or `docs/architecture/`, plus the exact script you are editing.
   - **Never** load `project/translation/strings/block_cache.json` (~2.3 MB) or `scp_all.csv` (~4.5 MB) in full into context — always inspect or edit them with targeted Python scripts.

## 2. Non-Negotiable Technical Invariants

Every change MUST preserve these invariants (all enforced by `project/scripts/test_opcode_integrity.py` and `project/scripts/test_rom_health.py`):

1. **Never remap SCP opcode operands (`ADR-002`):** Only header `Table A` and `Table B` (`0x24..script_start`) contain body offsets. Opcode `u16` operands are game IDs/durations and must remain byte-identical.
2. **Header `Table A`/`Table B` offsets are relative to `script_start` (`ADR-001`):** Always remap as `remap(ss + old_rel) - ss`.
3. **Dialogue & UI box budgets (`ADR-003`, `ADR-006`):**
   - Dialogue (`SCP`): `WRAP = 15` chars/line, `LINES_PER_PAGE = 2`, with internal `PAGEBREAK` (`E000 0006 0000`) insertion.
   - Single-line UI opcodes: `OP 137` (question banners) and `OP 251` (choice buttons) are strictly **1 line**, **≤ 12 chars**, no internal `\n` or `PAGEBREAK`, and **must end with `\n` (`0x000A`)**.
   - Keyword cards (`kwdata.csv`): all 313 cards (`kwPerson*`, `kwTesti*`, `kwProof*`) must fit strictly within **≤ 13 chars/line × ≤ 8 lines**.
   - System strings (`sysmes.dat`): strictly **≤ 2,010 bytes** total for in-place ROM patching.
4. **Always use `font_safe()` (`ADR-005`):** The Japanese game font lacks ASCII `'` (`U+0027`), `"` (`U+0022`), and em-dash `—` (`U+2014`). Map them to `’` (`U+2019`), paired `“`/`”` (`U+201C`/`U+201D`), and `―` (`U+2015`).
5. **FARC v2 archives must fit in-place with real LZ11 compression (`ADR-004`):** Use `compress_lz11_fast()` in `patch_farc_ui.py` and assert `len(patched) <= len(orig)` and round-trip decompression.
6. **Dynamic `STEX` pixel offsets (`ADR-005`):** Always read `pix_rel` from `stex + 0x10` (never hardcode `0x40`) and use `extract_scp.decompress_lz11`.
7. **Binary patches (`ADR-007`, `ADR-008`):**
   - `overlay_0019.bin` (Furigana skip) must stay uncompressed within `< 0x4000000` (64 MB NDS cartridge boundary) with valid header `CRC16`.
   - `arm9.bin` (7 Finishing Blow `A:` tables) must recompress via BLZ in-place with bit-exact round-trip verification.
8. **Use `patch_expand.py` (never legacy `extract_scp.py patch` or `patch_blocks.py`):** Legacy patchers truncate English text to Japanese byte lengths.

## 3. Mandatory Verification Gate

Before committing any code, translation, or asset change, run:

```powershell
python project/scripts/test_opcode_integrity.py
python project/scripts/test_rom_health.py
```

Both suites must report **PASS** (`343/343` scripts intact, `8/8` ROM health checks passing).

## 4. Repository Standards

- **Language:** All code, docs, translations, and commit messages use natural **American English**.
- **Commits:** Follow [Conventional Commits](https://www.conventionalcommits.org/) (e.g., `fix(scp): ...`, `feat(ui): ...`, `docs(adr): ...`).
- **Copyright:** Never commit `.nds` ROMs, `.sav` files, `project/original/`, `project/build/`, `project/output/`, or extracted game sprites (`project/sprites/`).
