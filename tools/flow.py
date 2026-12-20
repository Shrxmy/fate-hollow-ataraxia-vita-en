"""Translate Fate/hollow ataraxia's flow.mrg + flow.hed (all story choices and scene titles).

  python flow.py <hunex_tools_dir> <orig_dir> <pc_flow_en_dir> <out_dir>

Reads flow.nam, flow.hed, flow.mrg from <orig_dir>; translates:
  - SCENELIST.MZX (scene titles) from <pc_flow_en_dir>/シーン一覧.txt
  - All 27 *.FCF files (SCENE titles, SELECTER titles, and SELECTER choices) from <pc_flow_en_dir>/*.fcf
Preserves every Japanese flag, condition, and filename untouched, swaps ASCII ' to CP932 ’
inside .FCF fields (since ' is the .FCF field delimiter), and writes flow.hed + flow.mrg to <out_dir>.
"""
import struct
import sys
import unicodedata
from io import BytesIO
from pathlib import Path

import mrgd
import xp3

# Keep CP932-safe punctuation; swap ASCII ' -> ’ (CP932 81 66) inside .FCF fields so it never splits fields.
SAFE_FCF = {'‘': '’', "'": '’', '“': '"', '”': '"', '…': '...', '—': '--', '―': '--', '–': '-', ';': ',', ':': ' -'}
SAFE_TAB = {'‘': "'", '’': "'", '“': '"', '”': '"', '…': '...', '—': '--', '―': '--', '–': '-', '\t': ' '}


def clean_text(s, table):
    s = ''.join(table.get(c, c) for c in s.strip())
    out = []
    for c in s:
        if c == '’':
            out.append(c)
        else:
            c2 = unicodedata.normalize('NFKD', c).encode('ascii', 'ignore').decode()
            out.append(c2)
    return ''.join(out)


def read_hed_mrg(hed_bytes, mrg_bytes, n_entries):
    entries = []
    for i in range(n_entries):
        sect, ofs, upper, size = struct.unpack_from('<HHHH', hed_bytes, i * 8)
        start = sect * 0x800 + ofs
        entries.append(mrg_bytes[start:start + mrgd.real_size(ofs, upper, size)])
    tail = hed_bytes[n_entries * 8:]
    return entries, tail


def build_hed_mrg(entries, tail):
    hed, mrg = bytearray(), bytearray()
    for e in entries:
        sect = len(mrg) // 0x800
        assert len(mrg) % 0x800 == 0
        hed += struct.pack('<HHHH', sect, 0, -(-len(e) // 0x800), len(e) & 0xFFFF)
        mrg += e
        rem = len(mrg) % 0x800
        if rem:
            mrg += b'\x00' * (0x800 - rem)
    hed += tail
    return bytes(hed), bytes(mrg)


def translate_scenelist(vita_bytes, pc_txt_path):
    en_map = {}
    for line in xp3.decode_text(pc_txt_path.read_bytes()).splitlines():
        cols = line.split('\t')
        if len(cols) >= 5:
            en_map[(cols[3].strip(), cols[4].strip())] = clean_text(cols[2], SAFE_TAB)
    out, swapped, missed = [], 0, 0
    for line in vita_bytes.decode('cp932', 'surrogateescape').splitlines():
        cols = line.split('\t')
        if len(cols) >= 5 and (cols[3].strip(), cols[4].strip()) in en_map:
            cols[2] = en_map[(cols[3].strip(), cols[4].strip())]
            swapped += 1
        elif len(cols) >= 5:
            missed += 1
        out.append('\t'.join(cols))
    return ('\r\n'.join(out) + '\r\n').encode('cp932', 'surrogateescape'), swapped, missed


def clean_choice(raw):
    """Strip PC conditional 'mature|allages|gmature' choice syntax (Vita is all-ages)."""
    txt = raw.split(':', 1)[0].lstrip('!')
    if '|' in txt:
        parts = txt.split('|')
        if len(parts) == 3 and parts[2].strip() == 'gmature':
            txt = parts[1]
    return clean_text(txt, SAFE_FCF)


def parse_fcf_en(pc_fcf_path):
    """Map node_id -> (title, {target_id: choice_text}, [choice_texts]) from PC English .fcf."""
    titles, choices, choice_lists = {}, {}, {}
    for line in xp3.decode_text(pc_fcf_path.read_bytes()).splitlines():
        if ';' not in line:
            continue
        parts = line.split("'")
        kind = parts[0].split(';', 1)[1]
        nid = parts[1]
        if kind == 'SCENE' and len(parts) > 10:
            titles[nid] = clean_text(parts[10], SAFE_FCF)
        elif kind == 'SELECTER' and len(parts) > 11:
            titles[nid] = clean_text(parts[10], SAFE_FCF)
            cnt = int(parts[11])
            cmap, clist = {}, []
            for c in range(cnt):
                tgt = parts[12 + c * 3]
                txt = clean_choice(parts[12 + c * 3 + 2])
                cmap[tgt] = txt
                clist.append(txt)
            choices[nid] = cmap
            choice_lists[nid] = clist
    return titles, choices, choice_lists


def translate_fcf(vita_bytes, pc_fcf_path):
    titles, choices, choice_lists = parse_fcf_en(pc_fcf_path)
    out, t_swapped, c_swapped, c_missed = [], 0, 0, 0
    for line in vita_bytes.decode('cp932', 'surrogateescape').splitlines():
        if ';' not in line:
            out.append(line)
            continue
        parts = line.split("'")
        kind = parts[0].split(';', 1)[1]
        nid = parts[1]
        if kind == 'SCENE' and nid in titles and parts[10] not in ('', 'なし'):
            parts[10] = titles[nid]
            t_swapped += 1
        elif kind == 'SELECTER' and len(parts) > 11:
            if nid in titles and parts[10]:
                parts[10] = titles[nid]
                t_swapped += 1
            cnt = int(parts[11])
            cmap = choices.get(nid, {})
            clist = choice_lists.get(nid, [])
            for c in range(cnt):
                idx = 12 + c * 3 + 2
                tgt = parts[12 + c * 3]
                raw = parts[idx]
                bang = '!' if raw.startswith('!') else ''
                head, *rest = raw.split(':', 1)
                en = cmap.get(tgt) or (clist[c] if c < len(clist) else None)
                if en:
                    parts[idx] = bang + en + (':' + rest[0] if rest else '')
                    c_swapped += 1
                else:
                    c_missed += 1
        out.append("'".join(parts))
    return ('\r\n'.join(out) + '\r\n').encode('cp932', 'surrogateescape'), t_swapped, c_swapped, c_missed


def main(tools, orig_dir, pc_flow_en, out_dir):
    sys.path.insert(0, str(Path(tools) / 'tools'))
    from mzx.decomp_mzx0 import mzx0_decompress
    from mzx.comp_mzx0 import mzx0_compress

    orig_dir, pc_flow_en, out_dir = Path(orig_dir), Path(pc_flow_en), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    nam_b = (orig_dir / 'flow.nam').read_bytes()
    names = [nam_b[i:i + 30].rstrip(b'\0 \r\n').decode('cp932') for i in range(0, len(nam_b), 32)]
    names = [n for n in names if n]
    hed_orig = (orig_dir / 'flow.hed').read_bytes()
    mrg_orig = (orig_dir / 'flow.mrg').read_bytes()
    entries, tail = read_hed_mrg(hed_orig, mrg_orig, len(names))

    # Sanity check: header and every entry must round-trip byte-identically (tail sector slack varies)
    h0, m0 = build_hed_mrg(entries, tail)
    assert h0 == hed_orig and len(m0) == len(mrg_orig) and read_hed_mrg(h0, m0, len(names))[0] == entries, \
        'flow.hed/flow.mrg no-op rebuild mismatch'

    pc_fcfs = {p.stem.lower(): p for p in pc_flow_en.glob('*.fcf')}
    tot_t, tot_c, tot_cm = 0, 0, 0
    for i, nm in enumerate(names):
        if nm.upper() == 'SCENELIST.MZX':
            raw = entries[i]
            exlen, = struct.unpack_from('<I', raw, 4)
            dec = mzx0_decompress(BytesIO(raw[8:]), len(raw) - 8, exlen, xorff=False)[1].getvalue()
            new_dec, sw, ms = translate_scenelist(dec, pc_flow_en / 'シーン一覧.txt')
            entries[i] = bytes(mzx0_compress(BytesIO(new_dec), len(new_dec), xorff=False))
            print(f'SCENELIST.MZX: {sw} titles swapped, {ms} missed')
        elif nm.upper().endswith('.FCF'):
            stem = nm[:-4].lower()
            if stem in pc_fcfs:
                new_b, ts, cs, cm = translate_fcf(entries[i], pc_fcfs[stem])
                entries[i] = new_b
                tot_t, tot_c, tot_cm = tot_t + ts, tot_c + cs, tot_cm + cm
            else:
                print(f'  WARNING: no PC .fcf for {nm}')

    hed_new, mrg_new = build_hed_mrg(entries, tail)
    (out_dir / 'flow.hed').write_bytes(hed_new)
    (out_dir / 'flow.mrg').write_bytes(mrg_new)
    print(f'FCF totals: {tot_t} titles swapped, {tot_c} choices swapped, {tot_cm} choices missed -> {out_dir}')


if __name__ == '__main__':
    main(*sys.argv[1:])
