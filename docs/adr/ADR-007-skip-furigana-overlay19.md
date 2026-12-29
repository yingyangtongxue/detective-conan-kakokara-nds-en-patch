# ADR-007: Skipping the "Show furigana?" Prompt via `overlay_0019.bin`

- **Status:** Accepted

## Context
Because the game is fully localized into English, Japanese furigana readings (hiragana above kanji) are unused. The mandatory `"Show furigana?"` prompt when starting a `New File` added an unnecessary step before the Prologue.

## Reverse Engineering (`overlay_0019.bin`, RAM `0x020ce200`, `rsz = 15,584 B`, `fid = 19`)
The title/save menu state machine lives in `overlay_0019.bin` (state pointer at BSS `0x020d1ee0`, main switch at `0x020cf0b4`, states `0x00..0x14`):
- **State `0x06` (`0x020ce82c`):** `"Select play."` screen; confirming a slot starts the bottom-screen fade-out (`0x02053fc4(1, 2)`) and transitions to `0x04`.
- **State `0x04` (`0x020ce8f8`):** Checks if the slot is a `New File` (`0x02048880`). If so, transitions to **state `0x0e`** (`0x020cecc4`, `"Show furigana?"` init).
- **States `0x0f`/`0x10`:** ON/OFF prompt; calls `SetFuriganaEnabled(r0)` (`0x02013188`), fades out top screen + BGM (`0x0201c280(0x14)`), and transitions to **state `0x14`**.
- **State `0x14` (`0x020cefa0`):** Waits for both screen fades (`0x02054148(0)` and `0x02054148(1)`), unloads the title overlay, and launches the Prologue (`0x020655e4(6, 0x01000000)`).

## Pitfalls Resolved
1. **64 MB ROM boundary (`0x4000000`):** Appending `overlay_0019.bin` past 64 MB placed it outside the NDS header `devicecapacity` (`0x09`), preventing it from loading. Fix: write it into free space after the highest `FAT.end` strictly below `0x4000000`.
2. **Required top-screen fade-out:** Jumping directly to state `0x14` without fading the top screen caused `0x02054148(0)` to wait forever. Fix: call `StartFadeOut(0, 2)` and `FadeOutBGM(20)` before setting `obj->state = 0x14`.
3. **Main-menu Furigana button guard (case 7 at `0x020cec40`):** Redirected `b 0x020ceca0` (`0xEA000016`) to `b 0x020cecb8` (`0xEA00001C`, no-op) so clicking the Furigana option from the main menu cannot accidentally trigger New Game.

## Decision
In `project/scripts/repack_rom.py` (`patch_overlay_19_skip_furigana`):
- Decompress `overlay_0019.bin` (BLZ), apply the 14-instruction ARM patch at state `0x0e` (`0x020cecc4..0x020cecf8`) plus the case 7 guard (`0x020cec40`).
- Store it uncompressed in free space `< 0x4000000`, update `FAT[19]`, clear bit 24 (compressed flag) in `y9[19].flags`, update `header[0x80]`, and recalculate header `CRC16` at `0x15E`.

## Automated Regression Guard
- `project/scripts/test_rom_health.py` (`check_overlay_19`): Verifies `overlay_0019` is uncompressed (bit 24 = 0), located `< 0x4000000` with size `== 15,584 B`, has intact guard/skip instructions (`0xEA00001C`, `0xE3A00000`, `0xE3A01014`), and has a valid NDS header `CRC16`.
