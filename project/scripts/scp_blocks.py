"""
SCP block parser.
Tokenizes a decompressed SCP script into opcodes and text runs, then groups
text into display BLOCKS (dialogue boxes) for coherent translation.

Grammar discovered:
  - Control unit:  E000 <opcode:u16> <operand:u16>*   (operands are < 0x3000)
  - Text run:      maximal sequence of text-range UTF-16LE words
  - Text-print opcodes: 0x53 (print), 0x05 (newline+print)
  - Furigana: within a block, runs alternate <reading(katakana)> 0x01 <base> ...
              the 0x01 marker (E000 0001 0000) pairs a reading with the next base
  - Block boundary: OP 0xe8 (E000 00e8 ...) starts a new message box
"""
import struct

TEXT_RANGES = None  # set below

def is_text_word(w):
    return (0x3000 <= w <= 0x33FF) or (0x4E00 <= w <= 0x9FFF) or \
           (0xFF01 <= w <= 0xFF60) or (0x2010 <= w <= 0x2030) or \
           w == 0x000A or w == 0x0020 or w == 0x30FB


def is_katakana_only(text):
    cleaned = text.replace('\n', '').replace('　', '').replace(' ', '')
    if not cleaned:
        return False
    return all(0x30A0 <= ord(c) <= 0x30FF for c in cleaned)


def tokenize(dec):
    """Return list of tokens: ('OP', off, opcode, [operands]) or ('TXT', off, end, text)."""
    ss = struct.unpack_from('<I', dec, 0x14)[0]
    toks = []
    i = ss
    n = len(dec)
    while i < n - 1:
        w = struct.unpack_from('<H', dec, i)[0]
        if w == 0xE000:
            op = struct.unpack_from('<H', dec, i + 2)[0]
            j = i + 4
            ops = []
            while j < n - 1:
                v = struct.unpack_from('<H', dec, j)[0]
                if v == 0xE000 or is_text_word(v) and v not in (0x0A, 0x20):
                    break
                # stop if a text run clearly starts (text char >= 0x3000)
                if v >= 0x3000:
                    break
                ops.append(v)
                j += 2
            toks.append(('OP', i, op, ops))
            i = j
        elif is_text_word(w):
            st = i
            chars = []
            while i < n - 1:
                w2 = struct.unpack_from('<H', dec, i)[0]
                if is_text_word(w2):
                    chars.append(chr(w2))
                    i += 2
                else:
                    break
            toks.append(('TXT', st, i, ''.join(chars)))
        else:
            toks.append(('RAW', i, w))
            i += 2
    return toks


def build_blocks(dec):
    """
    Group text runs into display blocks.
    Returns list of blocks; each block is a dict:
      {'slots': [(off, end, text, is_reading), ...],
       'jp_base': str,    # concatenated base (displayed) Japanese
       'jp_full': str}    # base with readings stripped
    A block is a run of text separated from the next by an 0xe8 message opcode
    (or a large stretch of non-text opcodes).
    """
    toks = tokenize(dec)
    blocks = []
    cur = []  # list of TXT token tuples (off,end,text)
    cur_kind = 'dialogue'
    GAP = 16  # bytes; larger gap = new display block
    BREAK_OPS = {0xE8, 77, 78, 133, 134, 136, 137, 242, 251}

    def flush():
        nonlocal cur, cur_kind
        if cur:
            b = _make_block(cur)
            b['kind'] = cur_kind
            blocks.append(b)
            cur = []
            cur_kind = 'dialogue'

    for t in toks:
        if t[0] == 'TXT':
            if cur:
                prev_end = cur[-1][1]
                if t[1] - prev_end > GAP:
                    flush()
            cur.append((t[1], t[2], t[3]))
        elif t[0] == 'OP':
            op = t[2]
            if op in BREAK_OPS:
                flush()
                if op == 137:
                    cur_kind = 'question'
                elif op == 251:
                    cur_kind = 'choice'
                elif op == 242:
                    cur_kind = 'topic'
    flush()
    return blocks


def _make_block(txt_tuples):
    slots = []
    for off, end, text in txt_tuples:
        slots.append((off, end, text, is_katakana_only(text)))
    # base text = non-reading slots concatenated
    base = ''.join(s[2] for s in slots if not s[3])
    return {'slots': slots, 'jp_base': base}


if __name__ == '__main__':
    import sys, pathlib, importlib
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    import extract_scp
    sys.stdout.reconfigure(encoding='utf-8')
    fn = sys.argv[1] if len(sys.argv) > 1 else 'e0_000_00.bin'
    dec = extract_scp.decompress_lz11(
        (pathlib.Path(r'E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\script') / fn).read_bytes())
    blocks = build_blocks(dec)
    print(f'{fn}: {len(blocks)} blocks')
    for b in blocks[:20]:
        nslot = len(b['slots'])
        cap = sum((s[1] - s[0]) // 2 for s in b['slots'])
        print(f'  [{nslot} slots, {cap} chars] {b["jp_base"][:50]!r}')
