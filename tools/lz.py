"""MZX0 compressor that actually compresses (the one in PS-HuneX_Tools only emits literals).

Format per Waku_Waku's Specifications/mzx_compression.md: a stream of 2-byte words, one command
byte each: RLE of the last word (0), back-reference up to 256 words (1), one of the last 64
literal words (2), or up to 64 literal words (3). Greedy with one step of lookahead, tracking the
decoder's state exactly, including the quirk that "last word" resets to 0000 every 0x1000 words.
Three rules the original encoder always keeps and the Vita's decoder evidently needs (it drew
garbage without them, though PS-HuneX's decoder doesn't care), all checked against CONF_PARTS:
no back-reference reaches behind the reset point, no command runs past it, no back-reference
goes farther than 255 words, and a literal run never follows another unless that one was full (64).
The ring of recent literals is not cleared between tiles on the Vita, so only slots this stream
has written are ever looked up (the original never reads an unwritten one either). Also, PS-HuneX's decoder resets "last word" to 0000 at each reset point but mangetsu's never does,
so an RLE right after a reset is only used when the previous word is 0000 and both agree.
Image tiles only, so no XOR-0xFF mode.
"""
import struct


def compress(data):
    out = bytearray(b'MZX0' + struct.pack('<I', len(data)))  # decoder truncates the odd byte
    if len(data) % 2:
        data += b'\0'
    w = [data[i:i + 2] for i in range(0, len(data), 2)]
    n = len(w)
    seen = {}  # word -> positions so far, for back-reference candidates

    def match(i):
        best, dist = 0, 0
        for p in reversed(seen.get(w[i], ())):
            if i - p > 255 or p < block:
                break
            k = 1
            while i + k < n and k < 64 and w[p + k] == w[i + k]:
                k += 1
            if k > best:
                best, dist = k, i - p
                if k == 64:
                    break
        return best, dist

    def note(a, b):
        for j in range(a, b):
            seen.setdefault(w[j], []).append(j)

    ring, rpos = [None] * 64, 0  # None: not written by this stream, holds the last tile's junk
    last, budget, block, lit_open = b'\0\0', 0, 0, False
    i = 0
    while i < n:
        if budget <= 0:
            budget, last, block, lit_open = 0x1000, b'\0\0', i, False
        rle = 0
        while i + rle < n and rle < 64 and w[i + rle] == last:
            rle += 1
        if i == block and i and w[i - 1] != b'\0\0':
            rle = 0  # the two decoders disagree on `last` here
        rle = min(rle, budget)
        best, dist = match(i)
        best = min(best, budget)
        if best < 4 and rle < 2 and i + 1 < n and not lit_open:
            note(i, i + 1)  # peek: would starting one word later buy a much longer copy?
            nxt = match(i + 1)[0]
            seen[w[i]].pop()
            if nxt >= best + 2:
                best = 0
        lit_open = False
        if rle >= 1 and rle >= best:
            out.append((rle - 1) << 2)
            step = rle
        elif best >= 2:
            out += bytes(((best - 1) << 2 | 1, dist - 1))
            step = best
        elif w[i] in ring:
            out.append(ring.index(w[i]) << 2 | 2)
            step = 1
        else:
            # literal run: stop as soon as something cheaper could take over
            k, peeked = 1, 0
            tmp, tpos = ring[:], (rpos + 1) % 64  # the ring as it will be once this run is written
            tmp[rpos] = w[i]
            while i + k < n and k < min(64, budget) and w[i + k] != w[i + k - 1] and w[i + k] not in tmp:
                note(i + k - 1, i + k)
                peeked += 1
                if min(match(i + k)[0], budget - k) >= 2:  # a copy that the block end won't cut short
                    break
                tmp[tpos], tpos = w[i + k], (tpos + 1) % 64
                k += 1
            for j in reversed(range(i, i + peeked)):  # undo the peeks; note() below re-adds in order
                seen[w[j]].pop()
            out.append((k - 1) << 2 | 3)
            for x in w[i:i + k]:
                out += x
                ring[rpos], rpos = x, (rpos + 1) % 64
            step, lit_open = k, k < 64
        note(i, i + step)
        last, budget, i = w[i + step - 1], budget - step, i + step
    return bytes(out)
