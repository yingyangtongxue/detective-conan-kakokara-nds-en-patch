"""
Inspect and render Nintendo DS FARC v2 archives (TITLE.bin, COMMON.bin, etc.)
containing NCGR (RGCN) + NCLR (RLCN) graphics.
"""
import pathlib, struct, sys
from PIL import Image

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import extract_scp

BASE = pathlib.Path(__file__).resolve().parent.parent
DD = BASE / "original" / "data" / "data"
OUT = BASE / "output" / "farc_preview"
OUT.mkdir(parents=True, exist_ok=True)


def parse_farc(raw: bytes):
    """Parse FARC v2 archive. Returns (flags, entries=[(name, data, raw_off, raw_sz)], data_blob)."""
    assert raw[:4] == b"FARC"
    ver, flags, count, dsz, eoff, doff, noff = struct.unpack_from("<IHHIIII", raw, 4)
    # Note: eoff=0x20, entry table starts at 0x1C? Let's verify alignment:
    # Actually: 0x00 magic(4), 0x04 ver(4), 0x08 flags(2), 0x0A count(2),
    # 0x0C dsz(4), 0x10 header_sz(4), 0x14 doff(4), 0x18 noff(4) -> 0x1C!
    # Wait: let's read from 0x1C: each entry is (off, size, name_off)
    if flags == 1:
        blob = extract_scp.decompress_lz11(raw[doff:])
    else:
        blob = raw[doff:]
    entries = []
    for i in range(count):
        foff, fsz, fnoff = struct.unpack_from("<III", raw, 0x1C + i * 12)
        end = raw.find(b"\x00", noff + fnoff)
        name = raw[noff + fnoff:end].decode("ascii", errors="replace") if end > noff + fnoff else f"file_{i}"
        entries.append((name, blob[foff:foff + fsz], foff, fsz))
    return flags, entries, blob


def parse_nclr(data: bytes):
    """Return list of 16-color or 256-color palettes from RLCN (NCLR)."""
    pltt = data.find(b"TTLP")
    if pltt < 0:
        return []
    # TTLP header: magic(4), sec_sz(4), fmt(4: 3=4bpp, 4=8bpp), pad(4), pal_sz(4), data_off(4)
    fmt = struct.unpack_from("<I", data, pltt + 8)[0]
    pal_sz = struct.unpack_from("<I", data, pltt + 16)[0]
    data_off = struct.unpack_from("<I", data, pltt + 20)[0]
    start = pltt + 8 + data_off
    n = min(pal_sz // 2, (len(data) - start) // 2)
    colors = []
    for i in range(n):
        c = struct.unpack_from("<H", data, start + i * 2)[0]
        colors.append(((c & 0x1F) << 3, ((c >> 5) & 0x1F) << 3, ((c >> 10) & 0x1F) << 3))
    return colors


def render_ncgr(data: bytes, colors: list, pal_idx=0):
    """Render RGCN (NCGR) 4bpp/8bpp 8x8 tiled graphics to PIL Image."""
    rahc = data.find(b"RAHC")
    if rahc < 0:
        return None
    h_tiles, w_tiles = struct.unpack_from("<HH", data, rahc + 8)
    fmt = struct.unpack_from("<I", data, rahc + 12)[0]  # 3=4bpp, 4=8bpp
    bpp = 4 if fmt == 3 else 8
    pix_sz = struct.unpack_from("<I", data, rahc + 24)[0]
    pix_off = rahc + 8 + struct.unpack_from("<I", data, rahc + 28)[0]
    pix = data[pix_off:pix_off + pix_sz]
    bytes_per_tile = 32 if bpp == 4 else 64
    num_tiles = len(pix) // bytes_per_tile
    if w_tiles == 0xFFFF or h_tiles == 0xFFFF or w_tiles == 0 or h_tiles == 0:
        w_tiles = 32
        h_tiles = (num_tiles + w_tiles - 1) // w_tiles
    img = Image.new("RGB", (w_tiles * 8, h_tiles * 8), (30, 30, 30))
    px = img.load()
    base_pal = pal_idx * 16 if bpp == 4 else 0
    for t in range(min(num_tiles, w_tiles * h_tiles)):
        tx = (t % w_tiles) * 8
        ty = (t // w_tiles) * 8
        tb = pix[t * bytes_per_tile:(t + 1) * bytes_per_tile]
        for y in range(8):
            for x in range(8):
                if bpp == 4:
                    b = tb[y * 4 + (x // 2)]
                    idx = (b & 0xF) if (x % 2 == 0) else (b >> 4)
                    ci = base_pal + idx
                else:
                    idx = tb[y * 8 + x]
                    ci = idx
                if idx != 0 and ci < len(colors):
                    px[tx + x, ty + y] = colors[ci]
    return img


def inspect_archive(fn: str):
    raw = (DD / fn).read_bytes()
    flags, entries, blob = parse_farc(raw)
    print(f"=== {fn}: flags={flags}, {len(entries)} entries, blob={len(blob)}B ===")
    # Collect palettes and NCGRs by magic
    pals = []
    ncgrs = []
    for i, (name, data, foff, fsz) in enumerate(entries):
        magic = data[:4]
        print(f"  [{i:2d}] {magic!r} {name:28s} off={foff:#8x} sz={fsz:6d}")
        if magic == b"RLCN":
            pals.append((i, name, parse_nclr(data)))
        elif magic == b"RGCN":
            ncgrs.append((i, name, data))
    for i, name, data in ncgrs:
        # Pick nearest palette after or before
        pal = pals[0][2] if pals else [(k * 16, k * 16, k * 16) for k in range(16)]
        for pi, pname, pcol in pals:
            if pi > i:
                pal = pcol
                break
        img = render_ncgr(data, pal, pal_idx=0)
        if img:
            out_p = OUT / f"{fn}_{i:02d}.png"
            img.save(out_p)
            print(f"    -> saved {out_p.name} ({img.size[0]}x{img.size[1]})")


if __name__ == "__main__":
    for fn in ("COMMON.bin", "TITLE.bin"):
        inspect_archive(fn)
