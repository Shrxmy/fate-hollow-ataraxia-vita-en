"""Fit the Pop and Rounded fonts' Latin letters into the space the game actually draws.

Each font (gotn/gotf Gothic, seif/sein Mincho, marn/marf Rounded, popn/popf Pop) is a mrgd00 of
22 glyph pages. Page 1 holds the half-width set (ASCII + half-width kana) in 21x36 cells, 4bpp
with a 16-entry palette (not sorted by alpha). The game advances 14 px per half-width letter and
the next letter overwrites whatever sticks out, so Pop's and Rounded's wide letters get their right
side eaten in play ("lunch" -> "lurch"). Mincho, the default, never clips, so each Pop/Rounded
letter whose ink passes Mincho's right edge for the same character and variant is moved back inside: only the right edge is bound (the left never clips), so a letter
first slides left into its own blank margin and is squeezed only when that isn't enough.
Mincho and Gothic themselves are left alone.

Checked in Vita3K on "Oh, it's time already? / I finish my hot lemon drink and stand up." in
Pop and Rounded, outline on and off.

usage: python -I fonts.py <PS-HuneX_Tools> <dir with the original .mrg fonts> <out dir>
"""
import struct
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image

import lz
import mrgd

LATIN = 1              # page index of the half-width set
CELL_W, CELL_H, PER_ROW = 21, 36, 24
INK = 40               # alpha (of 127) that counts as ink
SLACK = 0              # px a letter may reach past Mincho's right edge (1 still clipped 'm' before 'e' in play)
LEFT = 1               # first cell column that survives


def read_page(entry, decompress):
    head, tile = mrgd.read_entries(entry)
    w, h = struct.unpack_from('<2H', head)
    pal = [tuple(head[16 + 4 * i:20 + 4 * i]) for i in range(16)]
    size, = struct.unpack_from('<I', tile, 4)
    px = decompress(BytesIO(tile[8:]), len(tile) - 8, size)[1].getvalue()
    idx = [n for b in px for n in (b & 15, b >> 4)]  # low nibble first
    return head, pal, w, idx


def cell(code):
    i = code - 0x20
    return i % PER_ROW * CELL_W, i // PER_ROW * CELL_H


def ink_span(idx, pal, w, code):
    """[x0, x1) of the columns holding ink in one cell, or None."""
    cx, cy = cell(code)
    xs = [x for x in range(CELL_W) for y in range(CELL_H) if pal[idx[(cy + y) * w + cx + x]][3] > INK]
    return (min(xs), max(xs) + 1) if xs else None


def fit(idx, pal, w, code, src, dst):
    """Squeeze columns src into dst (both [x0, x1)) in one cell; pixels go to the nearest palette entry."""
    cx, cy = cell(code)
    img = Image.new('RGBA', (src[1] - src[0], CELL_H))
    img.putdata([pal[idx[(cy + y) * w + cx + x]] for y in range(CELL_H) for x in range(*src)])
    img = img.resize((dst[1] - dst[0], CELL_H), Image.LANCZOS)
    near = {}
    for y in range(CELL_H):
        for x in range(CELL_W):
            p = img.getpixel((x - dst[0], y)) if dst[0] <= x < dst[1] else pal[0]
            if p not in near:
                near[p] = min(range(16), key=lambda i: sum((a - b) ** 2 for a, b in zip(p, pal[i])))
            idx[(cy + y) * w + cx + x] = near[p]


def main(tools, fonts, out):
    sys.path.insert(0, str(Path(tools) / 'tools'))
    from mzx.decomp_mzx0 import mzx0_decompress
    fonts, out = Path(fonts), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for kind in 'nf':
        _, gpal, gw, gidx = read_page(mrgd.read_entries((fonts / f'sei{kind}.mrg').read_bytes())[LATIN], mzx0_decompress)
        for name in (f'mar{kind}', f'pop{kind}', f'pop2{kind}'):
            if not (fonts / f'{name}.mrg').exists():
                continue
            pages = mrgd.read_entries((fonts / f'{name}.mrg').read_bytes())
            head, pal, w, idx = read_page(pages[LATIN], mzx0_decompress)
            assert pal[0][3] == 0, 'index 0 must be the clear colour'
            moved = []
            for code in range(0x21, 0x7F):
                mine, room = ink_span(idx, pal, w, code), ink_span(gidx, gpal, gw, code)
                if mine and room and mine[1] > room[1] + SLACK:
                    right = room[1] + SLACK
                    left = max(min(LEFT, room[0]), mine[0] - (mine[1] - right))  # slide, then squeeze
                    fit(idx, pal, w, code, mine, (left, right))
                    assert ink_span(idx, pal, w, code)[1] <= right, f'{name} {chr(code)!r} still sticks out'
                    moved.append(chr(code))
            raw = bytes(idx[k] | idx[k + 1] << 4 for k in range(0, len(idx), 2))
            pages[LATIN] = mrgd.build([head, lz.compress(raw)])
            (out / f'{name}.mrg').write_bytes(mrgd.build(pages))
            print(f'{name}.mrg: {len(moved)} letters pulled inside Mincho\'s right edge: {"".join(moved)}')


if __name__ == '__main__':
    main(*sys.argv[1:])
