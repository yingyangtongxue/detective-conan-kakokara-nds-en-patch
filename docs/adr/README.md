# Architecture Decision Records (ADRs)

Every major binary discovery, crash fix, and layout constraint in this project is recorded as an ADR paired with an automated regression check in `project/scripts/test_rom_health.py` or `project/scripts/test_opcode_integrity.py`.

| ID | Title | Regression Guard |
|---|---|---|
| [ADR-001](ADR-001-scp-table-ab-relative-offsets.md) | Relative Offsets in SCP Header `Table A` and `Table B` | `test_rom_health.py::check_scripts` |
| [ADR-002](ADR-002-scp-opcode-operand-immutability.md) | Immutability of SCP Opcode Operands | `test_opcode_integrity.py` |
| [ADR-003](ADR-003-scp-single-line-ui-opcodes.md) | Dialogue Wrapping (`WRAP=15`) & Single-Line UI Opcodes (`OP 137` / `OP 251`) | `test_rom_health.py::check_scripts` |
| [ADR-004](ADR-004-farc-lz11-in-place-budget.md) | Real LZ11 Compression & In-Place Budget for `FARC v2` UI Archives | `test_rom_health.py::check_farc` |
| [ADR-005](ADR-005-sprite-stex-pixoff-and-font-safe.md) | Dynamic `STEX` Pixel Offsets (`stex+0x10`) & Universal `font_safe()` | `test_rom_health.py::check_sprites`, `check_sysmes`, `check_kwdata`, `check_movdata` |
| [ADR-006](ADR-006-keyword-card-box-budget.md) | Keyword Card Box Budget (`kwdata.csv` ≤ 13 chars × 8 lines) | `test_rom_health.py::check_kwdata` |
| [ADR-007](ADR-007-skip-furigana-overlay19.md) | Skipping the "Show furigana?" Prompt via `overlay_0019.bin` | `test_rom_health.py::check_overlay_19` |
| [ADR-008](ADR-008-finishing-blow-mn-finish-and-arm9.md) | Full English Finishing Blow (`MN_FINISH.bin` + `arm9.bin` BLZ) | `test_rom_health.py::check_arm9_finishing_blow`, `check_farc` |
