"""
Extract Japanese character names from kwPerson binary files.
Names appear in the Japanese description text.
"""
import pathlib, struct, sys, csv
sys.stdout.reconfigure(encoding="utf-8")

ORIG  = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\original\data\kwdata")
KWCSV = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings\kwdata.csv")

def read_kwdata_strings(data):
    n = struct.unpack_from('<I', data, 0)[0]
    strings = []
    for i in range(n):
        cc = struct.unpack_from('<I', data, 4 + i*8)[0]
        bo = struct.unpack_from('<I', data, 4 + i*8 + 4)[0]
        try:
            text = data[bo:bo + cc*2].decode('utf-16-le').rstrip('\x00')
        except:
            text = ''
        strings.append(text)
    return strings

# Read CSV for English translations
with open(KWCSV, encoding='utf-8') as f:
    rows = list(csv.reader(f))

en_map = {}
for row in rows[1:]:
    if len(row) >= 6 and 'kwPerson' in row[0]:
        fname = row[0]
        num = fname.replace('kwPerson','').replace('.dat','')
        idx = row[1]
        if idx == '0': continue  # skip "not obtained" placeholder
        if num not in en_map:
            en_map[num] = row[5].replace('\n',' ').strip()[:80]

# Extract names from binary files
print("=== kwPerson character mapping ===")
for f in sorted(ORIG.glob("kwPerson*.dat")):
    num = f.name.replace('kwPerson','').replace('.dat','')
    try:
        data = f.read_bytes()
        strings = read_kwdata_strings(data)
    except:
        continue

    # Find first JP string that could be a name or title
    jp_first = ''
    for s in strings:
        s2 = s.strip()
        if s2 and '未取得' not in s2:
            jp_first = s2[:40]
            break

    en_desc = en_map.get(num, '')[:60]

    if jp_first or en_desc:
        print(f"\nkwPerson{num}:")
        if jp_first:
            print(f"  JP: {jp_first}")
        if en_desc:
            print(f"  EN: {en_desc}")
