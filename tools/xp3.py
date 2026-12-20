"""KiriKiri XP3 (v2) reader with optional cxdec xp3filter support (for Fate/hollow ataraxia).

usage:
  python xp3.py <archive.xp3> list [glob]
  python xp3.py <archive.xp3> extract <out_dir> [glob] [--filter xp3filter.tjs]
"""
import fnmatch
import re
import struct
import sys
import zlib
from pathlib import Path

MAGIC = b'XP3\r\n \n\x1a\x8b\x67\x01'


class Cxdec:
    """Exact Python port of the KiriKiri cxdec filter in xp3filter.tjs."""

    def __init__(self, filter_tjs):
        text = decode_text(Path(filter_tjs).read_bytes())
        m = re.search(r'tempBlock\s*=\s*\[(.*?)\];', text, re.S)
        assert m, 'could not find tempBlock in xp3filter.tjs'
        raw = bytes(int(x, 16) for x in re.findall(r'0x[0-9a-fA-F]+', m.group(1)))
        assert len(raw) == 4096, f'expected 4096-byte ECB, got {len(raw)}'
        self.ecb = struct.unpack('<1024I', raw)
        self.cache = {}

    def _rand(self):
        s = self._seed
        self._seed = (1103515245 * s + 12345) & 0xFFFFFFFF
        return (self._seed ^ ((s << 16) & 0xFFFFFFFF) ^ (s >> 16)) & 0xFFFFFFFF

    @staticmethod
    def _push(xcode, n, inst):
        xcode[0] += n
        if xcode[0] > 128:
            return False
        xcode.append(inst)
        return True

    def _first(self, xcode):
        r = self._rand() % 3
        if r == 2:
            xcode[0] += 7
            return xcode[0] <= 128 and self._push(xcode, 4, (0, self.ecb[self._rand() & 0x3FF]))
        if r == 0:
            xcode[0] += 1
            return xcode[0] <= 128 and self._push(xcode, 4, (0, self._rand()))
        return self._push(xcode, 2, (16,))

    def _stage0(self, xcode, stage):
        stage -= 1
        if stage == 0:
            return self._first(xcode)
        if not (self._stage1(xcode, stage) if (self._rand() & 1) else self._stage0(xcode, stage)):
            return False
        op = self._rand() & 7
        if op == 0:
            return self._push(xcode, 2, (2,))
        if op == 2:
            return self._push(xcode, 2, (3,))
        if op == 3:
            return self._push(xcode, 1, (4,))
        if op == 1:
            return self._push(xcode, 1, (5,))
        if op == 5:
            return self._push(xcode, 21, (79,))
        if op == 6:
            xcode[0] += 1
            return xcode[0] <= 128 and self._push(xcode, 4, (8, self._rand()))
        if op == 7:
            add = self._rand() & 1
            xcode[0] += 1
            return xcode[0] <= 128 and self._push(xcode, 4, (6 if add else 7, self._rand()))
        return self._push(xcode, 13, (80,))

    def _stage1(self, xcode, stage):
        stage -= 1
        if stage == 0:
            return self._first(xcode)
        if not self._push(xcode, 1, (11,)):
            return False
        if not (self._stage1(xcode, stage) if (self._rand() & 1) else self._stage0(xcode, stage)):
            return False
        if not self._push(xcode, 2, (1,)):
            return False
        if not (self._stage1(xcode, stage) if (self._rand() & 1) else self._stage0(xcode, stage)):
            return False
        op = self._rand() % 6
        if op == 2:
            ok = self._push(xcode, 2, (9,))
        elif op == 5:
            ok = self._push(xcode, 2, (10,))
        elif op == 3:
            ok = self._push(xcode, 2, (3,)) and self._push(xcode, 2, (9,))
        elif op == 4:
            ok = self._push(xcode, 3, (15,))
        elif op == 1:
            ok = self._push(xcode, 9, (14,))
        else:
            ok = self._push(xcode, 9, (13,))
        return ok and self._push(xcode, 1, (12,))

    def _build(self, seed):
        self._seed = seed
        for stage in range(5, 0, -1):
            xcode = [9]
            if self._stage1(xcode, stage) and xcode[0] + 6 <= 128:
                return xcode
        return [9]

    def _exec(self, xcode, arg):
        reg = reg2 = 0
        stack = []
        for inst in xcode[1:]:
            op = inst[0]
            if op == 0: reg = inst[1]
            elif op == 16: reg = arg
            elif op == 1: reg2 = reg
            elif op == 2: reg ^= 0xFFFFFFFF
            elif op == 3: reg = (-reg) & 0xFFFFFFFF
            elif op == 4: reg = (reg + 1) & 0xFFFFFFFF
            elif op == 5: reg = (reg - 1) & 0xFFFFFFFF
            elif op == 6: reg = (reg + inst[1]) & 0xFFFFFFFF
            elif op == 7: reg = (reg - inst[1]) & 0xFFFFFFFF
            elif op == 8: reg ^= inst[1]
            elif op == 9: reg = (reg + reg2) & 0xFFFFFFFF
            elif op == 10: reg = (reg - reg2) & 0xFFFFFFFF
            elif op == 11: stack.append(reg2)
            elif op == 12: reg2 = stack.pop()
            elif op == 13: reg >>= (reg2 & 0xF)
            elif op == 14: reg = (reg << (reg2 & 0xF)) & 0xFFFFFFFF
            elif op == 15: reg = (reg * reg2) & 0xFFFFFFFF
            elif op == 80: reg = self.ecb[reg & 0x3FF]
            elif op == 79: reg = ((reg & 0xAAAAAAAA) >> 1) | ((reg & 0x55555555) << 1)
        return reg & 0xFFFFFFFF

    def _keys(self, h):
        idx = h & 0x7F
        h >>= 7
        xcode = self.cache.get(idx)
        if xcode is None:
            xcode = self.cache[idx] = self._build(idx)
        return self._exec(xcode, h), self._exec(xcode, h ^ 0xFFFFFFFF)

    def _decode_chunk(self, h, ofs, buf, start, length):
        r0, r1 = self._keys(h)
        k8, k9, k10 = (r0 >> 8) & 0xFF, (r0 >> 16) & 0xFF, (r0 & 0xFF) or 1
        k1, k2 = (r1 >> 16) & 0xFFFF, r1 & 0xFFFF
        if k1 == k2:
            k2 += 1
        if ofs <= k2 < ofs + length:
            buf[start + k2 - ofs] ^= k9
        if ofs <= k1 < ofs + length:
            buf[start + k1 - ofs] ^= k8
        for i in range(start, start + length):
            buf[i] ^= k10

    def decode(self, h, data):
        buf = bytearray(data)
        n = len(buf)
        boundary = (h & 0x143) + 0x787
        pos = 0
        if pos < boundary:
            seg = min(boundary - pos, n)
            self._decode_chunk(h, pos, buf, 0, seg)
            pos += seg
        if pos < n:
            self._decode_chunk(((h >> 16) ^ h) & 0xFFFFFFFF, pos, buf, pos, n - pos)
        return bytes(buf)


def read_index(f):
    assert f.read(11) == MAGIC, 'not an XP3 archive'
    ofs, = struct.unpack('<Q', f.read(8))
    if ofs == 0x17:
        f.seek(0x17)
        f.read(9)
        ofs, = struct.unpack('<Q', f.read(8))
    f.seek(ofs)
    flag = f.read(1)[0]
    if flag & 1:
        packed, raw = struct.unpack('<QQ', f.read(16))
        index = zlib.decompress(f.read(packed))
        assert len(index) == raw
    else:
        size, = struct.unpack('<Q', f.read(8))
        index = f.read(size)
    return index


def files(index):
    pos = 0
    while pos < len(index):
        tag, size = index[pos:pos + 4], struct.unpack_from('<Q', index, pos + 4)[0]
        body, pos = index[pos + 12:pos + 12 + size], pos + 12 + size
        if tag != b'File':
            continue
        name, segs, enc, adlr = None, [], 0, 0
        p = 0
        while p < len(body):
            ctag, csize = body[p:p + 4], struct.unpack_from('<Q', body, p + 4)[0]
            c = body[p + 12:p + 12 + csize]
            if ctag == b'info':
                enc, _, _, nlen = struct.unpack_from('<IQQH', c)
                name = c[22:22 + nlen * 2].decode('utf-16-le')
            elif ctag == b'segm':
                segs = [struct.unpack_from('<IQQQ', c, i) for i in range(0, len(c), 28)]
            elif ctag == b'adlr':
                adlr, = struct.unpack_from('<I', c)
            p += 12 + csize
        yield name, enc, adlr, segs


def read_file(f, segs):
    out = bytearray()
    for flags, ofs, raw, packed in segs:
        f.seek(ofs)
        d = f.read(packed)
        out += zlib.decompress(d) if flags & 7 == 1 else d
    return bytes(out)


def decode_text(data):
    if data[:2] == b'\xFE\xFE':
        assert data[2] == 2 and data[3:5] == b'\xFF\xFE', f'unsupported simple-crypt mode {data[2]}'
        packed, raw = struct.unpack_from('<QQ', data, 5)
        data = b'\xFF\xFE' + zlib.decompress(data[21:21 + packed])
        assert len(data) == raw + 2
    for bom, enc in ((b'\xFF\xFE', 'utf-16-le'), (b'\xEF\xBB\xBF', 'utf-8')):
        if data.startswith(bom):
            return data[len(bom):].decode(enc)
    return data.decode('cp932')


def main(argv):
    flt = None
    if '--filter' in argv:
        i = argv.index('--filter')
        flt = Cxdec(argv[i + 1])
        argv = argv[:i] + argv[i + 2:]
    arc, verb, *rest = argv
    with open(arc, 'rb') as f:
        entries = list(files(read_index(f)))
        if verb == 'list':
            pat = rest[0] if rest else '*'
            for name, enc, adlr, segs in entries:
                if fnmatch.fnmatch(name, pat):
                    print(f'{sum(s[2] for s in segs):>10} {"E" if enc else " "} {name}')
            print(len(entries), 'files total', file=sys.stderr)
        elif verb == 'extract':
            out, pat = Path(rest[0]), rest[1] if len(rest) > 1 else '*'
            n = 0
            for name, enc, adlr, segs in entries:
                if not fnmatch.fnmatch(name, pat):
                    continue
                dst = out / name
                if not dst.resolve().is_relative_to(out.resolve()):
                    raise ValueError(f'unsafe path in archive: {name!r}')
                dst.parent.mkdir(parents=True, exist_ok=True)
                data = read_file(f, segs)
                if flt is not None:
                    data = flt.decode(adlr, data)
                if dst.suffix.lower() in ('.ks', '.tjs'):
                    data = decode_text(data).encode('utf-8')
                dst.write_bytes(data)
                n += 1
            print(n, 'files extracted', file=sys.stderr)


if __name__ == '__main__':
    main(sys.argv[1:])
