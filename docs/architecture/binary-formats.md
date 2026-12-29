# Binary Formats Reference

All in-game text uses **UTF-16LE** encoding (never Shift-JIS).

## 1. Dialogue Scripts (`data/script/*.bin`, 343 files)

Wrapped in Nintendo DS **LZ11** compression (`0x11` magic + 24-bit LE uncompressed length).

### Uncompressed `SCP ` Header (little-endian)

| Offset | Type | Field | Notes on Expansion (`expand_scp.py`) |
|---|---|---|---|
| `0x00` | `char[4]` | `b'SCP '` | Unchanged |
| `0x08` | `u32` | `declen` | Updated to `len(out)` |
| `0x0C` | `u32` | `declen - tail` | Updated preserving `tail = old_declen - old_0c` |
| `0x14` | `u32` | `script_start` (`ss`) | Bytecode start offset (unchanged) |
| `0x22` | `u16` | `countA` | Entry count for `Table A` |
| `0x24` | `countA × 8B` | **Table A** `(id: u32, off: u32)` | `off` is **relative to `ss`** ([ADR-001](../adr/ADR-001-scp-table-ab-relative-offsets.md)) |
| `0x24 + 8*countA` | `u32` | `countB` | Entry count for `Table B` |
| `+4..ss` | `countB × 8B` | **Table B** `(id: u32, off: u32)` | `off` is **relative to `ss`** ([ADR-001](../adr/ADR-001-scp-table-ab-relative-offsets.md)) |

### Bytecode Tokens (`ss..declen`)
- `OP`: `0xE000` + `opcode: u16` + `0..N operands: u16` (`< 0x3000`). Operands are **immutable** ([ADR-002](../adr/ADR-002-scp-opcode-operand-immutability.md)).
- `TXT`: Contiguous UTF-16LE text words.
- `RAW`: Standalone 2-byte `u16` word.
- Key opcodes: `0x0001` (furigana marker), `0x0005` (newline + print), `0x0006` (`PAGEBREAK`), `0x0053` (print), `0x0089` (`137`, question banner), `0x00E8` (message box boundary), `0x00FB` (`251`, choice button).

## 2. UTF-16LE Text Tables

### `data/mess/sysmes.dat` (54 strings) & `data/kwdata/*.dat` (238 files / 313 strings)
```text
[0x00]              u32 count
[0x04 .. 4+8*count] count × (char_count: u32, byte_offset: u32)
[table_end .. EOF]  null-terminated UTF-16LE strings
```
- `sysmes.dat` must stay **≤ 2,010 bytes** total to fit *in-place*.

### `data/movdata/movdata*.dat` (44 files)
```text
[0x00] u16 index
[0x02] u16 char_count
[0x04] u16 x
[0x06] u16 y
[0x08] UTF-16LE text (char_count * 2 bytes) + u16 null (0x0000)
```

## 3. UI Archives (`data/data/*.bin` — `FARC v2`)

`FARC v2` archives pack Nitro graphics sub-files (`NCER` / `RECN` cell banks, `NCGR` / `RGCN` tile graphics, `NCLR` / `RLCN` BGR555 palettes) inside an LZ11-compressed data blob (`flags == 1`).
- Patched archives (10 files in `project/scripts/patch_farc_ui.py`) must use real hash-chain LZ11 compression (`compress_lz11_fast()`) and fit **≤ original size** for in-place ROM writing ([ADR-004](../adr/ADR-004-farc-lz11-in-place-budget.md)).

## 4. Sprites (`data/sprite/*.ospr` — `STEX`)

LZ11-compressed `ospr` containers with a `STEX` chunk (`so = dec.find(b'STEX')`):
- `so + 0x0C`: `u16 width`, `so + 0x0E`: `u16 height`
- `so + 0x10`: `u32 pix_rel` (`pix_off = so + pix_rel`) — always read dynamically ([ADR-005](../adr/ADR-005-sprite-stex-pixoff-and-font-safe.md))
- `so + 0x14`: `u32 pix_sz`
- `so + 0x18`: `u32 pal_rel`, `so + 0x1C`: `u32 pal_sz` (BGR555 colors; index `0` = transparent)
- Families: `ho_nm_*` (99 nameplates, `128×16` 4bpp), `ho_la_*` (80 location banners, `128×16` 4bpp), `ho_ui_150..156` (7 chapter buttons, `256×128` 8bpp; `ho_ui_156` shares `ho_ui_150`'s VRAM palette).

## 5. NDS ROM Layout & Binary Patches (`repack_rom.py`)

- Original cartridge size: **64 MB** (`67,108,864` bytes, `0x4000000`).
- **FAT/FNT patching:** Files with `len(new) <= orig_size` are written *in-place*; larger files are appended after the highest `FAT.end` aligned to 512 bytes (strictly `< 0x4000000`).
- **`overlay_0019.bin`:** Stored uncompressed `< 0x4000000` with `y9[19].flags` bit 24 cleared to bypass `"Show furigana?"` ([ADR-007](../adr/ADR-007-skip-furigana-overlay19.md)).
- **`arm9.bin`:** Decompressed via BLZ, patched at `0xaff38..0xaffb4` (7 Finishing Blow `A:` tables), and recompressed in-place via BLZ with `moduleParams.compressed_static_end`, `header[0x2C]`, and header `CRC16` (`0x15E`) updated ([ADR-008](../adr/ADR-008-finishing-blow-mn-finish-and-arm9.md)).
