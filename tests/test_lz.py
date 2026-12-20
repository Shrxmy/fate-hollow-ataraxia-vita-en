"""Self-check for lz.py: python tests/test_lz.py <hunex_tools> <dir of .mzp>. Every tile must decode back exactly."""
import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))  # the modules live in tools/
import struct
import sys
import time
from io import BytesIO
from pathlib import Path

import mrgd
import mzp
import lz

decomp = mzp.codec(sys.argv[1])
orig = new = 0
t = time.time()
cases = [b'', b'a', b'\0' * 9000, bytes(range(256)) * 40]  # empty, odd length, past the 0x1000 reset
for f in sorted(Path(sys.argv[2]).glob('*.mzp')):
    for e in mrgd.read_entries(f.read_bytes())[1:]:
        size, = struct.unpack_from('<I', e, 4)
        cases.append(decomp(BytesIO(e[8:]), len(e) - 8, size)[1].getvalue())
        orig += len(e)


def rules(c, raw):
    """The original encoder's habits the Vita decoder relies on (see lz.py)."""
    i, budget, pos, short_lit, lits = 8, 0, 0, False, 0
    while i < len(c):
        if budget <= 0:
            budget, block, short_lit = 0x1000, pos, False
        t, n = c[i] & 3, c[i] // 4 + 1
        i += 1
        if t == 0 and pos == block and pos:
            assert raw[2 * pos - 2:2 * pos] == b'\0\0', 'RLE after a reset with nonzero last word'
        if t == 1:
            d = c[i] + 1
            i += 1
            assert d <= 255 and pos - d >= block, 'back-reference too far / across a reset'
        elif t == 2:
            assert c[i - 1] // 4 < lits, 'ring slot read before this stream wrote it'
            n = 1
        elif t == 3:
            assert not short_lit, 'literal run right after a short one'
            i += 2 * n
            lits += n
        short_lit = t == 3 and n < 64
        assert n <= budget, 'command runs past a reset'
        budget, pos = budget - n, pos + n


for raw in cases:
    c = lz.compress(raw)
    rules(c, raw)
    back = decomp(BytesIO(c[8:]), len(c) - 8, len(raw))[1].getvalue()
    assert back == raw, f'round trip failed on a {len(raw)}-byte block'
    new += len(c)
print(f'ok {len(cases)} blocks; original {orig} bytes, ours {new - sum(len(lz.compress(x)) for x in cases[:4])} ({time.time() - t:.0f}s)')
