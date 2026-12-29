# ADR-002: Immutability of SCP Opcode Operands

- **Status:** Accepted

## Context
An earlier revision of `expand_scp.py` attempted to heuristically detect internal pointers among `u16` opcode operands in `[script_start, declen)`. This corrupted **104 operands across 47 scripts** (for example, `pzl000.bin` `1000 -> 1056` and 19 `q*.bin` quiz scripts `850 -> 994`), causing answer buttons to disappear.

## Decision
**Never remap SCP opcode operands.** Only `Table A` and `Table B` in the script header hold body offsets. Every original opcode (`OP`) and all of its `u16` operands must survive byte-identically at their remapped positions.

## Automated Regression Guard
- `project/scripts/test_opcode_integrity.py` (also invoked by `test_rom_health.py`): Validates all 343 scripts and fails immediately if any original opcode or operand differs by even a single byte.
