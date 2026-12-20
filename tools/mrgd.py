"""HuneX 'mrgd00' container (allscr.mrg) unpack / replace.

Format per Waku_Waku/Hintay's PS-HuneX_Tools (Specifications/mzp_format.md);
the MZX codec is theirs too (tools/mzx/).

usage:
  python -I mrgd.py <hunex_tools_dir> unpack  <in.mrg> <out_dir>
  python -I mrgd.py <hunex_tools_dir> replace <in.mrg> <edited_dir> <out.mrg>

unpack writes NNNN.bin (MZX entries decompressed). replace recompresses every
NNNN.bin in edited_dir and swaps it in; untouched entries keep their original bytes.
"""
import struct
import sys
from io import BytesIO
from pathlib import Path


def read_entries(buf):
    assert buf[:6] == b'mrgd00', 'not a mrgd00 container'
    n, = struct.unpack_from('<H', buf, 6)
    base = 8 + n * 8
    out = []
    for i in range(n):
        sect, ofs, upper, size = struct.unpack_from('<HHHH', buf, 8 + i * 8)
        start = base + sect * 0x800 + ofs
        out.append(buf[start:start + real_size(ofs, upper, size)])
    return out


def real_size(ofs, sectors, low):
    """The header keeps only the low 16 bits of a size, plus how many 2K sectors the entry touches.
    One 64K step is 32 sectors, so exactly one candidate ends in the stated sector."""
    return next(n for n in range(low, low + 0x1000000, 0x10000) if -(-(ofs + n) // 0x800) == sectors)


def size_fits(ofs, n):
    """True if the header's (sector count, low 16 bits) pair decodes back to exactly n."""
    return real_size(ofs % 0x800, -(-(ofs % 0x800 + n) // 0x800), n & 0xFFFF) == n


def build(entries):
    n = len(entries)
    table, data = bytearray(), bytearray()
    for e in entries:
        ofs = len(data)
        # Sizes just under a 64K boundary are ambiguous in this header format; pad until
        # they aren't. MZX readers stop at the length in their own header, so tail bytes are inert.
        while not size_fits(ofs, len(e)):
            e += b'\xFF'
        table += struct.pack('<HHHH', ofs // 0x800, ofs % 0x800,
                             -(-(ofs % 0x800 + len(e)) // 0x800), len(e) & 0xFFFF)
        data += e
        # HuneX always pads to the *next* 8-byte boundary, even when already aligned
        data += b'\xFF' * ((len(data) & ~7) + 8 - len(data))
    assert len(data) < 0x800 * 0x10000, 'archive too large for 16-bit sector offsets'
    return b'mrgd00' + struct.pack('<H', n) + table + data


def main(tools, verb, src, dst, out=None):
    sys.path.insert(0, str(Path(tools) / 'tools'))
    from mzx.decomp_mzx0 import mzx0_decompress
    from mzx.comp_mzx0 import mzx0_compress

    entries = read_entries(Path(src).read_bytes())
    if verb == 'unpack':
        d = Path(dst)
        d.mkdir(parents=True, exist_ok=True)
        for i, e in enumerate(entries):
            if e[:4] == b'MZX0':
                exlen, = struct.unpack_from('<I', e, 4)
                # scripts are XOR'd with 0xFF on top of the compression (see prep_tpl.py)
                e = mzx0_decompress(BytesIO(e[8:]), len(e) - 8, exlen, xorff=True)[1].read()
            (d / f'{i:04d}.bin').write_bytes(e)
        print(len(entries), 'entries unpacked')
    elif verb == 'replace':
        changed = sorted(Path(dst).glob('[0-9][0-9][0-9][0-9].bin'))
        for p in changed:
            raw = p.read_bytes()
            entries[int(p.stem)] = bytes(mzx0_compress(BytesIO(raw), len(raw), xorff=True))
        Path(out).write_bytes(build(entries))
        print(len(changed), 'entries replaced ->', out)


if __name__ == '__main__':
    main(*sys.argv[1:])
