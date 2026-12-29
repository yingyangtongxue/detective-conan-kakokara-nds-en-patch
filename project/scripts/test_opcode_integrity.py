"""
Regression test: text expansion must never alter an opcode.

The expansion pipeline only ever rewrites TEXT runs (and inserts page-break
opcodes). Every ORIGINAL opcode unit -- its opcode word AND all of its operand
words -- must survive byte-identically at its remapped position.

This guards the bug that broke the deduction minigame: rebuild() used to treat
any 16-bit operand that happened to fall in [script_start, declen) and land on a
token start as an internal pointer and "remap" it. Those values are game IDs
(opcode 0x03 uses 1000/1001/1002/2000, opcode 0x22 uses 850/851), so the remap
silently corrupted them -- including in pzl000.bin and 19 of the q*.bin
deduction-question scripts, whose answer buttons then never appeared.

Run:  python project/scripts/test_opcode_integrity.py
"""
import sys, pathlib, struct

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp, expand_scp, patch_expand

SD = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\script")


def new_starts(dec, spans, repl):
    """Replay rebuild()'s emission to learn each token's new start offset."""
    ss = struct.unpack_from('<I', dec, 0x14)[0]
    buf = bytearray(dec[:ss])
    starts = {}
    for (kind, st, end) in spans:
        starts[st] = len(buf)
        seg = repl.get(st)
        buf += seg if seg is not None else dec[st:end]
    return starts


def check_file(path):
    """Return list of human-readable failures for one script."""
    dec = extract_scp.decompress_lz11(path.read_bytes())
    if dec[:4] != b'SCP ':
        return []
    spans = expand_scp.tokenize_body(dec)
    repl = patch_expand.build_map(dec, patch_expand.cache)
    out = expand_scp.rebuild(dec, lambda i, tb: repl.get(spans[i][1]))
    starts = new_starts(dec, spans, repl)

    fails = []
    for (kind, st, end) in spans:
        if kind != 'OP':
            continue
        ns = starts[st]
        got = out[ns:ns + (end - st)]
        want = dec[st:end]
        if got != want:
            op = struct.unpack_from('<H', dec, st + 2)[0]
            olds = [struct.unpack_from('<H', want, k)[0] for k in range(4, len(want), 2)]
            news = [struct.unpack_from('<H', got, k)[0] for k in range(4, len(got), 2)]
            fails.append(f'{path.name}: opcode {op:#06x} @{st} operands {olds} -> {news}')
    return fails


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    files = sorted(SD.glob('*.bin'))
    all_fails = []
    for p in files:
        all_fails += check_file(p)

    print(f'scripts checked: {len(files)}')
    print(f'opcodes altered by expansion: {len(all_fails)}')
    for f in all_fails[:20]:
        print('  FAIL', f)
    if len(all_fails) > 20:
        print(f'  ... and {len(all_fails) - 20} more')

    if all_fails:
        print('\nRESULT: FAIL')
        return 1
    print('\nRESULT: PASS - every opcode preserved byte-identically')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
