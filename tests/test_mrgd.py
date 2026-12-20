"""Self-check for mrgd.build/read_entries; needs no game data.  python tests/test_mrgd.py"""
import sys; from pathlib import Path; sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))  # the modules live in tools/
from mrgd import build, read_entries

# Sizes around the 64K boundaries are where the header encoding gets ambiguous.
sizes = [1, 7, 8, 0x7FF, 0x800, 0xFFFF, 0x10000, 0x10001, 0x1F9FF, 0x20000, 92992]
entries = [bytes([i % 251]) * n for i, n in enumerate(sizes)]
for shift in range(0, 0x800, 0x101):  # vary where each entry starts inside a sector
    src = [b'\0' * shift] + entries
    back = read_entries(build(src))
    assert len(back) == len(src)
    for a, b in zip(src, back):
        assert b[:len(a)] == a and set(b[len(a):]) <= {0xFF}, (len(a), len(b))
print('ok')
