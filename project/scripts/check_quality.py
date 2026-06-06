"""Check quality of extracted strings."""
import csv, pathlib

base = pathlib.Path(r"E:\Meitantei Conan - Kako Kara no Zensou Kyoku (Japan)\project\translation\strings")

print("=== sysmes.dat (first 15) ===")
with open(base / "sysmes.csv", encoding="utf-8-sig") as f:
    for i, row in enumerate(csv.DictReader(f)):
        if i >= 15: break
        print(f"  [{row['index']}] {row['japanese']}")

print()
print("=== kwdata.csv (first 10) ===")
with open(base / "kwdata.csv", encoding="utf-8-sig") as f:
    for i, row in enumerate(csv.DictReader(f)):
        if i >= 10: break
        print(f"  {row['filename']} [{row['index']}] {row['japanese']}")

print()
print("=== e1_000_00.csv (first 20) ===")
p = base / "scripts" / "e1_000_00.csv"
if p.exists():
    with open(p, encoding="utf-8-sig") as f:
        for i, row in enumerate(csv.DictReader(f)):
            if i >= 20: break
            print(f"  @{row['start_byte']:>5} len={row['byte_len']:>3}  {row['japanese']}")

print()
print("=== q000.csv ===")
p = base / "scripts" / "q000.csv"
if p.exists():
    with open(p, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            print(f"  @{row['start_byte']:>5} len={row['byte_len']:>3}  {row['japanese']}")

print()
print("=== o3_000.csv ===")
p = base / "scripts" / "o3_000.csv"
if p.exists():
    with open(p, encoding="utf-8-sig") as f:
        for i, row in enumerate(csv.DictReader(f)):
            if i >= 20: break
            print(f"  @{row['start_byte']:>5} len={row['byte_len']:>3}  {row['japanese']}")

print()
# Count total strings by category
e_total = sum(
    sum(1 for _ in open(p, encoding="utf-8-sig").readlines()) - 1
    for p in (base / "scripts").glob("e*.csv")
)
q_total = sum(
    sum(1 for _ in open(p, encoding="utf-8-sig").readlines()) - 1
    for p in (base / "scripts").glob("q*.csv")
)
o_total = sum(
    sum(1 for _ in open(p, encoding="utf-8-sig").readlines()) - 1
    for p in (base / "scripts").glob("o*.csv")
)
print(f"Script string counts: e*.bin={e_total}  q*.bin={q_total}  o*.bin={o_total}")
