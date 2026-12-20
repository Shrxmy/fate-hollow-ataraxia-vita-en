"""HuneX MZP image <-> PNG, for the indexed (palette) formats the Vita UI uses.

Reading follows _extract_mzp_tiles.py from PS-HuneX_Tools (Hintay, Quibi, caoyang131);
writing is just that, backwards. An MZP is a mrgd00 container: entry 0 = 16-byte header +
palette, then one MZX0-compressed block of palette indices per tile.

usage:
  python -I mzp.py <hunex_tools_dir> topng   <in.mzp> <out.png>
  python -I mzp.py <hunex_tools_dir> frompng <original.mzp> <edited.png> <out.mzp>
"""
import struct
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image

import lz
from mrgd import build, read_entries

HEAD = struct.Struct('<7HBB')  # w, h, tile w, tile h, tiles x, tiles y, bmp type, depth, crop


def _swizzle(cols):
    """PS2 'Tim2' palette order: inside every 32 colours, the 2nd and 3rd run of 8 trade places.
    It's its own inverse, so the same call reads and writes."""
    out = []
    for b in range(0, len(cols), 32):
        blk = cols[b:b + 32]
        out += blk[0:8] + blk[16:24] + blk[8:16] + blk[24:32]
    return out


def _alpha_in(a):   # PS2 alpha is 0..0x80
    return 255 if a >= 0x80 else (a << 1) + (a >> 6)


def _alpha_out(a):
    return 0x80 if a == 255 else a // 2  # exact inverse of _alpha_in over its outputs


def _info(entries):
    w, h, tw, th, tx, ty, kind, depth, crop = HEAD.unpack_from(entries[0])
    assert kind == 1 and crop == 0, f'only uncropped indexed MZPs (type {kind}, crop {crop})'
    assert depth in (0x01, 0x10, 0x11, 0x91), f'unknown depth 0x{depth:02X}'
    return w, h, tw, th, tx, ty, depth, (16 if depth == 0x10 else 256)


def decode(buf, mzx0_decompress):
    entries = read_entries(buf)
    w, h, tw, th, tx, ty, depth, ncol = _info(entries)
    raw = entries[0][16:16 + ncol * 4]
    pal = [(raw[i], raw[i + 1], raw[i + 2], _alpha_in(raw[i + 3])) for i in range(0, len(raw), 4)]
    if ncol == 256:
        pal = _swizzle(pal)
    idx = bytearray(tx * tw * ty * th)
    for t, e in enumerate(entries[1:1 + tx * ty]):
        size, = struct.unpack_from('<I', e, 4)
        px = mzx0_decompress(BytesIO(e[8:]), len(e) - 8, size)[1].getvalue()
        if ncol == 16:  # two pixels per byte, low nibble first
            px = bytes(n for b in px for n in (b & 15, b >> 4))
        ox, oy = t % tx * tw, t // tx * th
        for r in range(th):
            o = (oy + r) * tx * tw + ox
            idx[o:o + tw] = px[r * tw:(r + 1) * tw]
    img = Image.frombytes('P', (tx * tw, ty * th), bytes(idx))
    img.putpalette([c for p in pal for c in p], 'RGBA')
    return img.crop((0, 0, w, h)).convert('RGBA')


def encode(orig, img):
    """Re-encode img (RGBA, same size) using orig's header and tile layout."""
    entries = read_entries(orig)
    w, h, tw, th, tx, ty, depth, ncol = _info(entries)
    assert img.size == (w, h), f'image must stay {w}x{h}'
    img = img.convert('RGBA')
    cols = sorted(set(img.getdata()))
    if len(cols) <= ncol:  # keep colours exact when they fit
        lut = {c: i for i, c in enumerate(cols)}
        q = Image.frombytes('P', (w, h), bytes(lut[c] for c in img.getdata()))
        pal = cols
    else:
        q = img.quantize(ncol, method=Image.Quantize.FASTOCTREE)
        p = q.getpalette('RGBA')
        pal = [tuple(p[i:i + 4]) for i in range(0, len(p), 4)]
    pal = (pal + [(0, 0, 0, 0)] * ncol)[:ncol]
    # snap alpha to what the hardware can store, so the preview matches the game
    pal = [(r, g, b, _alpha_in(_alpha_out(a))) for r, g, b, a in pal]
    raw = b''.join(bytes((r, g, b, _alpha_out(a))) for r, g, b, a in (_swizzle(pal) if ncol == 256 else pal))
    head = entries[0][:16] + raw + entries[0][16 + ncol * 4:]
    canvas = Image.new('P', (tx * tw, ty * th), 0)
    canvas.paste(q, (0, 0))
    idx = canvas.tobytes()
    tiles = []
    for t in range(tx * ty):
        ox, oy = t % tx * tw, t // tx * th
        px = b''.join(idx[(oy + r) * tx * tw + ox:][:tw] for r in range(th))
        if ncol == 16:
            px = bytes(px[i] | px[i + 1] << 4 for i in range(0, len(px), 2))
        tiles.append(lz.compress(px))
    return build([head] + tiles + entries[1 + tx * ty:])


def repack(buf, mzx0_decompress):
    """Same pixels, tiles recompressed with lz: the original encoder left a little room."""
    entries = read_entries(buf)
    _, _, _, _, tx, ty, _, _ = _info(entries)
    for t in range(1, 1 + tx * ty):
        size, = struct.unpack_from('<I', entries[t], 4)
        px = mzx0_decompress(BytesIO(entries[t][8:]), len(entries[t]) - 8, size)[1].getvalue()
        entries[t] = min(entries[t], lz.compress(px), key=len)
    return build(entries)


def codec(tools):
    sys.path.insert(0, str(Path(tools) / 'tools'))
    from mzx.decomp_mzx0 import mzx0_decompress
    return mzx0_decompress


def main(tools, verb, src, a, b=None):
    decomp = codec(tools)
    if verb == 'topng':
        decode(Path(src).read_bytes(), decomp).save(a)
    elif verb == 'frompng':
        Path(b).write_bytes(encode(Path(src).read_bytes(), Image.open(a)))


if __name__ == '__main__':
    main(*sys.argv[1:])
