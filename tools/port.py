"""Port the PC Ultimate Edition English script onto a Vita allscr.mrg scene.

  python -I -X utf8 port.py <allscr_dir> <pc_dir> <out_dir> [scene_glob]

allscr_dir: entries from `mrgd.py unpack`; pc_dir: jp/ and en/ scene .ks files (UTF-8, from xp3.py),
plus po/translation.po from patch_lang_english.xp3 (scene titles).
Writes out_dir/NNNN.bin for every scene that has a PC match or a scene title, plus report.txt.

How the mapping works:
  Vita JP line  --(fuzzy text match)-->  PC JP line  --(same *page, same slot)-->  PC EN line
PC JP and PC EN share *pageN labels, so EN is looked up per page. When a page has a different
number of lines in EN (translators sometimes merge lines), its EN lines fill the Vita slots in order.
"""
import difflib
import math
import fnmatch
import re
import sys
import textwrap
import unicodedata
import zlib
from pathlib import Path

# Half-width columns per Vita text line. The engine hard-breaks at 55 (ruler test), but in play
# 53-col lines still spill their last word or period, apparently room kept for the page cursor. 52 fits.
WIDTH = 50
ROWS = 12  # text box height; Japanese pages never pass it
LABEL = re.compile(r'\*[A-Za-z_]\w*(\||$)')
VITA_TEXT = re.compile(r'(_(?:ZM[0-9a-f]{5}|MSA2|MSAD)\()(\^*)(.*?)((?:@[a-z](?:\([^)]*\))?)*)$', re.S)
DOUBLE = '\x02'  # joins the two halves of simultaneous speech (PC @doublecolumn, Vita @u..^@l..)

# Vita-only lines with no PC source, translated by hand; story lines lead with the PC's 2-space indent.
# Keyed after norm(), which drops the Vita's private dash glyphs and the ^ breaks, and only ever
# applied to lines the PC can't supply.
FIXED = {}


def vita_flag(expr):
    """Evaluate a PC [if exp=...] condition as the Vita is: all-ages (censored), Vita text on."""
    def atom(a):
        neg = a.startswith('!')
        name = a.lstrip('!').strip()
        if name in ('sf.censored', 'sf.vitaText', 'global.playVitaOp'):
            v = True
        else:
            m = re.fullmatch(r"sf\.gtext(==|!=)'(\w+)'", name)
            v = ((m.group(2) == 'realta') == (m.group(1) == '==')) if m else False
        return v != neg
    return any(all(atom(a.strip()) for a in alt.split('&&')) for alt in expr.split('||'))


def resolve_if(s):
    """Keep only the branch the Vita's text follows; the PC shows one of them per player setting."""
    s = re.sub(r'\[if exp=("?)(.*?)\1\](.*?)(?:\[else\](.*?))?\[endif\]',
               lambda m: m.group(3) if vita_flag(m.group(2)) else (m.group(4) or ''), s)
    return re.sub(r' +(?=[”’]\[)| +(?=[”’]$)', '', s)  # a dropped branch can strand the space before a closing quote


def pc_pages(path):
    """[(page, [text lines])] in order; text = what the reader sees on that line."""
    pages, cur = [], ['head', []]
    for line in open(path, encoding='utf-8').read().splitlines():
        line = resolve_if(line)
        s = line.strip()
        if LABEL.match(s):  # *page12| or *ad; not story text like "*Brrrrrr* Leaving..."
            pages.append(cur)
            cur = [s.split('|')[0], []]
        elif s.startswith('@align') and 'text=' in s:
            m = re.search(r'text=(?:"([^"]*)"|(\S+))', s)
            cur[1].append(m.group(1) if m.group(1) is not None else m.group(2))
        elif s.startswith('@doublecolumn'):
            # values are split on ASCII spaces only: JP values may contain or start with U+3000
            v = {k: a or b for k, a, b in re.findall(r'(upper|lower)=(?:"([^"]*)"|([^ ]+))', s)}
            cur[1].append(DOUBLE + v['upper'] + DOUBLE + v['lower'])
        elif s and s[0] not in '@;':
            cur[1].append(line.rstrip())  # keep the narration indent
    pages.append(cur)
    return pages


ALIGN = re.compile(r'\[align\b((?:[^\]"]|"[^"]*")*)\]')  # quoted values may hold ] (nested [block] tags)


def align_text(m):
    """Centred and indented lines (poems, chants, flashbacks) keep their words in the tag itself."""
    t = re.search(r'\btext=("[^"]*"|[^\s\]]+)', m.group(1))
    return t.group(1).strip('"') if t else ''


def strip_ks(s):
    s = ALIGN.sub(align_text, s)
    s = re.sub(r'\[block len=(\d+)\]', lambda m: ' ' * int(m.group(1)), s)  # a deliberate blank gap
    s = re.sub(r'\[ruby[^\]]*\]', '', s)
    s = re.sub(r'\[line(?:\s+len=)?(\d+)\]', lambda m: '―' * int(m.group(1)), s)
    s = re.sub(r'\[br\]', ' ', s)
    return re.sub(r'\[[^\]]*\]', '', s)


def norm(s):
    """Comparison key: drop markup, ruby readings, Vita control codes and punctuation."""
    s = re.sub(r'<([^,>]*),[^>]*>', r'\1', s)                    # Vita ruby <base,reading>
    s = re.sub(r'@[a-z](?:\([^)]*\))?|\^', '', s)
    # Vita draws dashes with private codes (EC4A start, EC46 middle, EC48 end), one per [lineN] unit.
    # Byte 0xEC isn't valid CP932, so it arrives here as the surrogate \udcec followed by J/F/H.
    s = re.sub('\udcec[JFH]', '―', s)
    s = re.sub('\udcec.', '', s)
    # dashes stay in the key: lines like 「――っ」 are otherwise nearly empty
    return ''.join(c for c in strip_ks(s) if c == '―' or unicodedata.category(c)[0] in 'LN')


ASCII = {'‘': "'", '’': "'", '“': '"', '”': '"', '…': '...', '—': '--', '―': '--', '–': '-',
         ';': ',', '@': 'at', '^': '', '<': '(', '>': ')', '\u3000': '  '}


FIXED_KEYS = {norm(k): v for k, v in FIXED.items()}
DASH = '\x01'  # placeholder for one full-width dash unit while wrapping (2 columns)


def vita_dash(run):
    """A run of placeholders -> the Vita's own connected dash glyph codes."""
    n = max(2, len(run) // 2)
    return '\udcecJ' + '\udcecF' * (n - 2) + '\udcecH'  # bytes EC4A EC46.. EC48 via surrogateescape


def to_vita(en):
    """Clean EN text: KiriKiri tags out, Vita-unsafe characters swapped, wrapped with ^."""
    if en.startswith(DOUBLE):
        upper, lower = en[1:].split(DOUBLE)
        return '@u' + to_vita(upper) + '^@l' + to_vita(lower)
    s = re.sub(r'\[line(?:\s+len=)?(\d+)\]', lambda m: DASH * 2 * int(m.group(1)), en)
    s = re.sub(r'\[br\]\s*', '\n', s)
    s = strip_ks(s).replace('―', '—')
    s = ''.join(ASCII.get(c, c) for c in unicodedata.normalize('NFKC', s))
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()  # é -> e; the font is ASCII-only
    out_lines = []
    for part in s.split('\n'):
        # PC sometimes pads with dozens of spaces to push text right; keep at most half a line of that
        indent = min(len(part) - len(part.lstrip(' ')), WIDTH // 2)
        out_lines += textwrap.wrap(part.strip(), WIDTH, initial_indent=' ' * indent, break_long_words=True) or ['']
    return re.sub(DASH + '+', lambda m: vita_dash(m.group()), '^'.join(out_lines))


def width(s):
    return len(s.encode('cp932', 'surrogateescape'))  # columns: full-width and dash glyphs take 2


def place(rows, col, breaks, text):
    """Lay one text command onto the box at (rows used, column). Returns (text, rows, col).
    A command without a leading ^ continues on the current row, so ported English there is
    rewrapped to start at that column (else the engine force-breaks it mid-word at its edge)."""
    if not rows:
        rows, col = 1, 0
    if breaks:
        rows, col = rows + len(breaks), 0
    ours = '@' not in text and all(ord(ch) < 128 or 0xDC80 <= ord(ch) <= 0xDCFF for ch in text)
    if col and ours:
        body = text.replace('^', ' ')
        sep = ' ' if body.startswith(' ') else ''  # a cue can sit mid-word ('bala|nce'): no space then
        body = body.lstrip(' ')
        lines = textwrap.wrap('\x03' * col + sep + body, WIDTH, break_long_words=False, break_on_hyphens=False)
        if lines and max(map(width, lines)) > WIDTH:  # a word piece too wide to fit: rewrap it below
            text = '^' + '^'.join(textwrap.wrap(body, WIDTH, break_long_words=True))
        elif lines:
            first = lines[0][col + len(sep):]
            text = '^'.join([first] + lines[1:])
            text = sep + text if first else text
    segs = text.split('^')
    rows += len(segs) - 1
    col = width(segs[-1]) if len(segs) > 1 else col + width(segs[0])
    return text, rows, col


def paginate(cmds):
    """English runs longer than the Japanese, so a page can outgrow the box and spill below it.
    Only a _ZM message clears the box (_TPG0 just ends a page), so the line that would overflow
    becomes a _ZM reusing its page's id (same read flag); the player already clicked past the
    previous line (_WTKY), and the moved line drops its leading breaks to start on top."""
    out, rows, col, zm = [], 0, 0, None
    for c in cmds:
        if c.startswith(('_TPG0(', '_TCM0(')):
            rows = col = 0
        elif m := VITA_TEXT.match(c):
            if m.group(1).startswith('_ZM'):
                zm = m.group(1)
            text, r, k = place(rows, col, m.group(2), m.group(3))
            if rows and r > ROWS and zm and not m.group(1).startswith('_ZM'):
                text, r, k = place(0, 0, '', m.group(3).lstrip('^'))
                c = zm + text + m.group(4)
            else:
                c = m.group(1) + m.group(2) + text + m.group(4)
            rows, col = r, k
        out.append(c)
    return out


BREAKS = (r'(?<=[.!?\u2026\u201d"\]])\s+', r'(?<=[,;:\u2014])\s+', r'\s+')  # sentence, clause, word


def break_cost(en, n):
    """How unnatural cutting this English into n pieces is: a real merge splits at a sentence or
    clause; one that only splits mid-clause usually means the translator dropped a line instead."""
    for cost, level in zip((0.0, 0.3, 1.2), BREAKS):
        if len([p for p in re.split(level, strip_ks(en).strip()) if p]) >= n:
            return cost
    return 3.0


def split_sentences(en, sizes):
    """Cut one English line into len(sizes) parts, as close as possible to the Japanese lines'
    share of the length: at sentence ends if there are enough, else at clause breaks, else between
    words. The Vita shows these lines one after another, so the sentence still reads as one."""
    n = len(sizes)
    glued = re.sub(r'\[[^\]]*\]', lambda m: m.group().replace(' ', '\x02'), en.strip())  # tags stay whole
    for level in BREAKS:
        parts = [p.replace('\x02', ' ') for p in re.split(level, glued) if p]
        if len(parts) >= n:
            break
    else:
        return [en.strip()] + [''] * (n - 1)
    total, want = sum(map(len, parts)), [sum(sizes[:i + 1]) / sum(sizes) for i in range(n - 1)]
    cum = [sum(map(len, parts[:i + 1])) / total for i in range(len(parts))]
    cuts, start = [], 0
    for w in want:  # each cut at the break nearest its target, leaving room for the rest
        i = min(range(start, len(parts) - (n - 1 - len(cuts))), key=lambda i: abs(cum[i] - w))
        cuts.append(i + 1)
        start = i + 1
    bounds = [0] + cuts + [len(parts)]
    return [' '.join(parts[a:b]) for a, b in zip(bounds, bounds[1:])]


def page_align(jl, el):
    """English text per Japanese line of one PC page. Translators merged or split lines on ~160
    pages, so pair them by length (Gale-Church style): 1:1, 2-3 JP to 1 EN, 1 JP to 2-3 EN."""
    if len(jl) == len(el) or not jl:
        return list(el) if len(jl) == len(el) else []
    J = [max(len(norm(x)), 1) for x in jl]
    E = [max(len(strip_ks(x).strip()), 1) for x in el]
    # dialogue opens with a bracket on both sides; narration never does
    jq = [strip_ks(x).lstrip(' \u3000').startswith(('「', '『', '（')) for x in jl]
    eq = [strip_ks(x).lstrip(' \u3000').startswith(('“', '"', '‘', "'", '(')) for x in el]
    ratio = sum(E) / sum(J)
    INF = float('inf')
    best = {(0, 0): (0.0, None)}
    for i in range(len(jl) + 1):
        for k in range(len(el) + 1):
            if (i, k) not in best:
                continue
            for a, b in ((1, 1), (2, 1), (3, 1), (1, 2), (1, 3), (1, 0), (0, 1)):
                if i + a > len(jl) or k + b > len(el):
                    continue
                jn, en_ = sum(J[i:i + a]), sum(E[k:k + b])
                if a and b:
                    cost = abs(math.log((en_ + 1) / (ratio * jn + 1))) + 0.6 * (a + b - 2)
                    cost += 1.5 * (jq[i] != eq[k])  # a quote paired with narration
                    cost += 2.0 * (len(set(jq[i:i + a])) > 1 or len(set(eq[k:k + b])) > 1)  # mixed merge
                    cost += break_cost(el[k], a) if a > 1 else 0
                else:  # the translator dropped or added a line: hand translation fills the gap
                    cost = 1.5
                c = best[(i, k)][0] + cost
                if c < best.get((i + a, k + b), (INF,))[0]:
                    best[(i + a, k + b)] = (c, (i, k, a, b))
    steps, pos = [], (len(jl), len(el))
    while pos != (0, 0):
        steps.append(best[pos][1])
        pos = steps[-1][:2]
    out, orphan = [''] * len(jl), ''
    for i, k, a, b in reversed(steps):  # forward, so a joined line is never overwritten
        if a == 1:
            out[i] = ' '.join(x.strip() if n else x.rstrip() for n, x in enumerate(el[k:k + b]))
        elif a > 1:
            lead = el[k][:len(el[k]) - len(el[k].lstrip())] or ' '
            out[i:i + a] = [lead + x if x else '' for x in split_sentences(el[k], J[i:i + a])]
        elif i:  # an English line with no Japanese partner joins the previous line
            out[i - 1] = out[i - 1].rstrip() + ' ' + el[k].strip()
        else:  # ...or the first one, if it opens the page
            orphan += el[k].strip() + ' '
        if orphan and a:
            lead = out[i][:len(out[i]) - len(out[i].lstrip())]
            out[i], orphan = lead + orphan + out[i].lstrip(), ''
    return out


CUE = re.compile(r'\[(?!ruby|line\b|line\d|block|align|br\]|lr\]|r\]|l\]|p\])([a-z]+)[^\]]*\]')  # sound/sprite/wait cues, not text markup


def split_cues(jl, el, vita_keys):
    """The Vita often cuts a PC line in two where a cue fires mid-line ([se], [wait], [chgfg]...),
    and the PC English carries the same cues (or fewer/more). Split at the Japanese cues whenever
    every Japanese piece is its own Vita line; if English cue sequences differ, distribute English
    proportionally by Japanese piece length."""
    if CUE.search(jl) is None:
        return [jl], [el]
    same_cues = [m.group(1) for m in CUE.finditer(jl)] == [m.group(1) for m in CUE.finditer(el)]
    if same_cues:
        pieces = []
        for j, e in zip(CUE.split(jl)[::2], CUE.split(el)[::2]):
            if pieces and not norm(j):
                pieces[-1] = (pieces[-1][0] + j, pieces[-1][1] + e)
            else:
                pieces.append((j, e))
        if not norm(pieces[0][0]) and len(pieces) > 1:
            pieces[1] = (pieces[0][0] + pieces[1][0], pieces[0][1] + pieces[1][1])
            pieces.pop(0)
        if len(pieces) < 2 or not all(norm(j) in vita_keys for j, _ in pieces):
            return [jl], [el]
        es = [e for _, e in pieces]
        for i in range(len(es) - 1):
            if es[i] != es[i].rstrip(' ') and not es[i + 1].startswith(' '):
                es[i], es[i + 1] = es[i].rstrip(' '), ' ' + es[i + 1]
        return [j for j, _ in pieces], es
    # Cue sequences differ between JP and EN: split JP pieces and split EN proportionally across them.
    jp_pieces = []
    for j in CUE.split(jl)[::2]:
        if jp_pieces and not norm(j):
            jp_pieces[-1] += j
        else:
            jp_pieces.append(j)
    if not norm(jp_pieces[0]) and len(jp_pieces) > 1:
        jp_pieces[1] = jp_pieces[0] + jp_pieces[1]
        jp_pieces.pop(0)
    if len(jp_pieces) < 2 or not all(norm(j) in vita_keys for j in jp_pieces):
        return [jl], [el]
    lead = el[:len(el) - len(el.lstrip())]
    es = split_sentences(el, [max(len(norm(j)), 1) for j in jp_pieces])
    if es and lead and es[0]:
        es[0] = lead + es[0]
    es = [e if i == 0 or not e else ' ' + e for i, e in enumerate(es)]
    return jp_pieces, es


def align(lines, jp_ks, en_ks):
    """Pair Vita text lines with PC slots. Returns (slots, match, runs, en_of, jp_keys):
    match maps Vita line -> PC slot index, runs maps it to every slot whose English it takes."""
    jp, en = pc_pages(jp_ks), pc_pages(en_ks)
    assert [p for p, _ in jp] == [p for p, _ in en], 'PC JP/EN page labels differ'
    vita_set = {norm(m.group(3)) for _, m in lines}
    for (_, jl), (_, el) in zip(jp, en):
        aligned_el = page_align(jl, el)
        pairs = [split_cues(j, e, vita_set) for j, e in zip(jl, aligned_el)]
        jl[:], el[:] = [x for j, _ in pairs for x in j], [x for _, e in pairs for x in e]
    slots = [(pi, li) for pi, (_, pl) in enumerate(jp) for li in range(len(pl))]
    jp_keys = [norm(jp[pi][1][li]) for pi, li in slots]
    vita_keys = [norm(m.group(3)) for _, m in lines]

    def score(a, j):  # a PC line the Vita line contains is a full match, the longest one first (the Vita joined lines)
        v, p = vita_keys[a], jp_keys[j]
        return 1.0 + len(p) / 1e4 if len(p) > 1 and p in v else difflib.SequenceMatcher(None, v, p).ratio()

    # Vita line k -> PC slot; exact runs first, then fuzzy pairs inside each changed block.
    match = {}
    sm = difflib.SequenceMatcher(None, vita_keys, jp_keys, autojunk=False)
    for tag, a0, a1, b0, b1 in sm.get_opcodes():
        if tag == 'equal':
            match.update({a0 + k: b0 + k for k in range(a1 - a0)})
        elif tag == 'replace' and a1 - a0 == b1 - b0 and not any(
                len(jp_keys[b0 + k]) > 1 and jp_keys[b0 + k] in vita_keys[a]
                for k in range(a1 - a0) for a in range(a0, a1) if a != a0 + k):  # else the block is shifted
            match.update({a0 + k: b0 + k for k in range(a1 - a0)})  # same shape, lines just reworded
        elif tag == 'replace':
            b = b0
            for a in range(a0, a1):
                best = max(range(b, b1), default=None, key=lambda j: score(a, j))
                if best is not None and score(a, best) > 0.6:
                    match[a], b = best, best + 1

    # PC slot -> EN text, page by page; pages with a different EN line count fill slots in order.
    en_of = {}
    for pi, (_, jl) in enumerate(jp):
        for li, e in enumerate(page_align(jl, en[pi][1])):
            en_of[(pi, li)] = e

    # A Vita line that joins several PC lines also takes its unpaired neighbours' English.
    def inside(j, k):  # most of PC line j shows up in Vita line k (the console touched up merged lines)
        p = jp_keys[j]
        hits = difflib.SequenceMatcher(None, p, vita_keys[k], autojunk=False).get_matching_blocks()
        return len(p) > 1 and sum(b.size for b in hits) >= 0.8 * len(p)

    used, runs = set(match.values()), {}
    for k, j in match.items():
        lo = hi = j
        if en_of[slots[j]].startswith(DOUBLE):  # simultaneous speech is already a pair
            runs[k] = range(j, j + 1)
            continue
        # the length budget keeps a line the PC simply repeats from being said twice
        room = 1.2 * len(vita_keys[k]) + 2 - len(jp_keys[j])
        while lo > 0 and lo - 1 not in used and inside(lo - 1, k) and len(jp_keys[lo - 1]) <= room:
            lo -= 1
            room -= len(jp_keys[lo])
        while hi + 1 < len(slots) and hi + 1 not in used and inside(hi + 1, k) and len(jp_keys[hi + 1]) <= room:
            hi += 1
            room -= len(jp_keys[hi])
        used |= set(range(lo, hi + 1))
        runs[k] = range(lo, hi + 1)
    return slots, match, runs, en_of, jp_keys


WORDLESS = re.compile(r'[「」『』“”‘’、。！？…っ―・~～♪\u3000\s^]|\udcec.|@[a-z](?:\([^)]*\))?')
MARKS = str.maketrans({'「': '"', '」': '"', '『': "'", '』': "'", '“': '"', '”': '"', '‘': "'", '’': "'",
                       '、': ',', '。': '.', '！': '!', '？': '?', '…': '...', 'っ': '', '～': '~', '\u3000': '  '})


def jp_crc(text):
    return f'{zlib.crc32(norm(text).encode()):08x}'


def load_manual(path):
    """manual.tsv: entry, line, crc of the Japanese, English. Hand translations for lines the PC
    can't supply; the crc makes a stale row fail loudly instead of landing on the wrong line."""
    table = {}
    for n, row in enumerate(Path(path).read_text(encoding='utf-8').splitlines(), 1):
        if row.strip() and not row.startswith('#'):
            entry, line, crc, *en = row.split('\t', 3)  # an editor may strip the tab of an empty row
            table.setdefault(entry, {})[int(line)] = (crc, en[0] if en else '', n)
    return table


def port_quiz(cmds, en_ks):
    """Translate _QADD( Tiger Quiz questions and answers from the PC EN .ks .quiz block."""
    q_cmds = [i for i, c in enumerate(cmds) if c.startswith('_QADD(')]
    if not q_cmds:
        return
    en_text = Path(en_ks).read_text(encoding='utf-8')
    qs = re.findall(r'question:\s*"((?:[^"\\]|\\.)*)"\s*,\s*alters:\s*\[(.*?)\]', en_text, re.S)
    if len(qs) != len(q_cmds):
        return
    clean_q = lambda s: (''.join(ASCII.get(c, c) for c in unicodedata.normalize('NFKC', s.replace('\\"', '"').replace('\\n', ' ')))
                         .encode('ascii', 'ignore').decode().strip().replace(', ', '，').replace(',', '，'))
    for ci, (q_raw, a_block) in zip(q_cmds, qs):
        alters = re.findall(r'"((?:[^"\\]|\\.)*)"', a_block)
        opts = []
        for a in alters:
            star = '※' if a.lstrip().startswith('※') else ''
            opts.append(star + clean_q(a.lstrip(' \u3000※')))
        cmds[ci] = f'_QADD(,`233:{clean_q(q_raw)},`234:' + ','.join(opts)


def port_scene(vita, jp_ks, en_ks, manual=None):
    """Translate one decompressed Vita scene. Returns (new bytes, translated, total, unmatched JP lines)."""
    cmds = vita.decode('cp932', 'surrogateescape').split(';')
    port_quiz(cmds, en_ks)
    lines = [(i, m) for i, c in enumerate(cmds) if (m := VITA_TEXT.match(c))]
    if manual and max(manual) >= len(lines):
        raise ValueError(f'manual.tsv row {manual[max(manual)][2]}: no line {max(manual)} in this scene')
    slots, match, runs, en_of, _ = align(lines, jp_ks, en_ks)

    unmatched = []
    for k, (ci, m) in enumerate(lines):
        en_text = '' if k not in match else ' '.join(
            t for t in (en_of[slots[j]].strip() if j != runs[k][0] else en_of[slots[j]].rstrip() for j in runs[k]) if t)
        if manual and k in manual:
            crc, hand, row = manual[k]
            if crc != jp_crc(m.group(3)):
                raise ValueError(f'manual.tsv row {row}: line {k} is no longer that Japanese line')
            cmds[ci] = m.group(1) + m.group(2) + to_vita(hand) + m.group(4)
        elif strip_ks(en_text).strip():
            cmds[ci] = m.group(1) + m.group(2) + to_vita(en_text) + m.group(4)
        elif norm(m.group(3)) in FIXED_KEYS:
            cmds[ci] = m.group(1) + m.group(2) + to_vita(FIXED_KEYS[norm(m.group(3))]) + m.group(4)
        elif not WORDLESS.sub('', m.group(3)):  # a scream or silence of pure dashes reads the same in English
            cmds[ci] = m.group(1) + m.group(2) + m.group(3).rstrip('、').translate(MARKS) + m.group(4)
        elif k in match and not norm(m.group(3)):
            cmds[ci] = m.group(1) + m.group(2) + to_vita(en_text) + m.group(4)
        else:
            unmatched.append((k, m.group(3)))
    out = ';'.join(paginate(cmds)).encode('cp932', 'surrogateescape')
    return out, len(lines) - len(unmatched), len(lines), unmatched


TITLE = re.compile(r'(f\.scripttitle=|_LVSV\()([^;]*)')  # the scene title Save/Load and the flowchart show


def po_table(path):
    """msgid -> msgstr of a gettext .po, keyed on letters and digits only: the Vita writes
    '2日前-プロローグ' and 'YoureMyOnlyStar' where the PC has '2日前/プロローグ' and 'Youre My Only Star'."""
    text = Path(path).read_text(encoding='utf-8')
    unq = lambda block: ''.join(re.findall(r'"((?:[^"\\]|\\.)*)"', block)).replace('\\"', '"').replace('\\n', ' ')
    pairs = re.findall(r'^msgid ((?:".*"\n)+)msgstr ((?:".*"\n?)+)', text, re.M)
    return {title_key(unq(i)): unq(t) for i, t in pairs if unq(t)}


def title_key(s):
    return ''.join(c for c in unicodedata.normalize('NFKC', s) if unicodedata.category(c)[0] in 'LN')


TITLE_MAX = 60  # save-slot title buffer is 60 CP932 bytes (engine auto-squishes to fit left of the date)


def trim_title(s, limit=TITLE_MAX):
    """Fit a scene title into the 60-byte save buffer without chopping mid-word."""
    if len(s.encode('cp932')) <= limit:
        return s
    # Drop trailing words/chars until it fits with '...' (3 bytes).
    out = s
    while len(out.encode('cp932')) > limit - 3:
        cut = out.rfind(' ')
        out = out[:cut] if cut > 0 else out[:-1]
    return out.rstrip(' -/:,，') + '...'


def port_titles(data, table):
    """Swap every scene title in one script for its PC English. Returns (bytes, swapped, missed)."""
    text, missed = data.decode('cp932', 'surrogateescape'), []

    def swap(m):
        en = table.get(title_key(m.group(2)))
        if en is None:
            missed.append(m.group(2))
            return m.group()
        en = ''.join(ASCII.get(c, c) for c in unicodedata.normalize('NFKC', en))
        en = unicodedata.normalize('NFKD', en).encode('ascii', 'ignore').decode().strip()
        # _LVSV( splits arguments on ASCII ',', so swap ', ' for full-width '，' (same 2-byte cost, safe).
        en = en.replace(', ', '，').replace(',', '，')
        return m.group(1) + trim_title(en)

    text, n = TITLE.subn(swap, text)
    return text.encode('cp932', 'surrogateescape'), n - len(missed), missed


def scene_names(allscr):
    """Entry 0000 is a table of 32-byte records (CP932 name, NUL pad, CRLF); scene i is entry i+3."""
    b = (allscr / '0000.bin').read_bytes()
    return [b[i:i + 30].rstrip(b'\0 ').decode('cp932') for i in range(0, len(b), 32)]


def resolve(allscr, pc):
    """[(entry file, PC scene name)] for every Vita scene we can pair with a PC script.

    The Vita name table chops the front off long names ('セイバールート十一日目-00' is stored as
    '一日目-00'), so names that don't match exactly are resolved by suffix + shared text."""
    names = scene_names(allscr)
    files = {p.stem for p in (pc / 'jp').glob('*.ks') if (pc / 'en' / p.name).exists()}
    pairs = {i: n for i, n in enumerate(names) if n in files}
    free = files - set(pairs.values())
    keys = lambda texts: {k for k in map(norm, texts) if len(k) > 4}  # short lines are too generic
    for i, n in enumerate(names):
        cands = [f for f in free if n and f.endswith(n)] if i not in pairs else []
        if not cands:
            continue
        vita = (allscr / f'{i + 3:04d}.bin').read_bytes().decode('cp932', 'surrogateescape').split(';')
        vk = keys(m.group(3) for c in vita if (m := VITA_TEXT.match(c)))
        score = {f: len(vk & keys(t for _, ts in pc_pages(pc / 'jp' / f'{f}.ks') for t in ts)) / max(len(vk), 1)
                 for f in cands}
        best = max(cands, key=score.get)
        # console rewrites keep only part of the PC text; wrong candidates score ~0, so 25% is safe
        if score[best] > 0.25:
            pairs[i] = best
            free.discard(best)
    # Console rewrites can also split one PC script into two Vita scenes under unrelated names
    # (0119 is the all-ages cut of セイバールート十一日目-00), so leftovers may reuse any PC script.
    pc_keys = {}
    for i, n in enumerate(names):
        entry = allscr / f'{i + 3:04d}.bin'
        if i in pairs or not entry.exists():
            continue
        vk = keys(m.group(3) for c in entry.read_bytes().decode('cp932', 'surrogateescape').split(';')
                  if (m := VITA_TEXT.match(c)))
        if not vk:
            continue
        pc_keys = pc_keys or {f: keys(t for _, ts in pc_pages(pc / 'jp' / f'{f}.ks') for t in ts) for f in files}
        best = max(pc_keys, key=lambda f: len(vk & pc_keys[f]))
        if len(vk & pc_keys[best]) / len(vk) > 0.5:  # real pairs score ~0.8, the runner-up under 0.1
            pairs[i] = best
    return [(f'{i + 3:04d}.bin', pairs[i]) for i in sorted(pairs)]


def main(allscr, pc, out, pattern='*'):
    allscr, pc, out = Path(allscr), Path(pc), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    report, done_all, total_all, written = [], 0, 0, set()
    manual = load_manual(Path(__file__).parent.parent / 'translation' / 'manual.tsv')
    scenes = resolve(allscr, pc)
    if stale := set(manual) - {entry for entry, _ in scenes}:
        sys.exit(f'manual.tsv names scenes that are not ported: {sorted(stale)}')
    for entry, name in scenes:
        if not fnmatch.fnmatch(name, pattern):
            continue
        jp, en = pc / 'jp' / f'{name}.ks', pc / 'en' / f'{name}.ks'
        try:
            data, done, total, unmatched = port_scene((allscr / entry).read_bytes(), jp, en, manual.get(entry))
        except Exception as e:  # one odd scene shouldn't sink the batch; it stays Japanese
            report.append(f'{entry} {name}: ERROR {type(e).__name__}: {e}')
            continue
        (out / entry).write_bytes(data)
        written.add(entry)
        done_all, total_all = done_all + done, total_all + total
        report.append(f'{entry} {name}: {done}/{total}')
        report += [f'    unmatched {k}: {u[:60]}' for k, u in unmatched]
    # scene titles live in hub scripts too, so this pass covers every entry, ported or not
    po_path = next((p for p in (pc / 'po').glob('*.po') if p.name.lower() == 'translation.po'), None)
    table, swapped, missed = (po_table(po_path) if po_path else {}), 0, set()
    for src in sorted(allscr.glob('[0-9][0-9][0-9][0-9].bin')):
        done = out / src.name  # this run's output only: an older run's titles are English already
        data, n, miss = port_titles((done if src.name in written else src).read_bytes(), table)
        if n:
            done.write_bytes(data)
        swapped, missed = swapped + n, missed | set(miss)
    report += [f'titles: {swapped} swapped'] + [f'    title missed: {t}' for t in sorted(missed)]
    print(f'titles: {swapped} swapped, {len(missed)} distinct missed')
    (out / 'report.txt').write_text('\n'.join(report) + '\n', encoding='utf-8', errors='backslashreplace')
    print(f'{len([r for r in report if not r.startswith(" ")])} scenes, '
          f'{done_all}/{total_all} lines translated ({done_all / max(total_all, 1):.1%}); see {out / "report.txt"}')


if __name__ == '__main__':
    main(*sys.argv[1:])
