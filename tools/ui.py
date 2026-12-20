"""Redraw the Vita's Japanese UI art in English.

Each edit wipes a box in a decoded MZP and draws the English there in the game's own look:
italic with a soft glow, colours sampled from the label being replaced. The game crops each
label out of its texture at fixed coordinates, so every box below was measured from the art.

usage: python -I -X utf8 ui.py <hunex_tools_dir> <in_XXX_PARTS.mrg> <out.mrg> [preview_dir]
       (CONF_PARTS or DISP_PARTS, picked by the input's name)
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

import mrgd
import mzp

FONT = 'C:/Windows/Fonts/seguisbi.ttf'  # Segoe UI Semibold Italic; close to the JP rounded italic gothic
UPRIGHT = 'C:/Windows/Fonts/seguisb.ttf'  # for the in-game notices, which are upright gothic
GLOW = (92, 196, 193)
NORMAL = dict(fill=(199, 255, 246), glow=110)
LIT = dict(fill=(255, 255, 255), glow=180)


def tabs():
    """02: the six tab labels; left = idle, right = selected. JP centred at x 60.5 / 180.5, rows 40 px."""
    names = ['Display', 'Sound', 'Voice', 'Text', 'Playback', 'Controls']
    return [((x - 60.5, y - 20, x + 67.5, y + 20), t, dict(style, center=(x, y), glow_rgb=GLOW))
            for r, t in enumerate(names) for y in [20 + 40 * r]
            for x, style in ((60.5, NORMAL), (180.5, LIT))]


def options(names):
    """04-09: option names, left-aligned at x 5, one per 60 px; the underline 2 px below stays."""
    return [((0, max(0, 60 * r - 8), 512, 60 * r + 28), t, dict(center=(5, 60 * r + 15), align='left', size=21))
            for r, t in enumerate(names)]


def grid(cells):
    """03: value words, 32 px rows; (row, centre x, box x0, box x1, text)."""
    return [((x0, 32 * r, x1, 32 * r + 32), t, dict(center=(cx, 32 * r + 16), size=20))
            for r, cx, x0, x1, t in cells]


def rows(texts, x0, pitch, size, cols, width=None):
    """21 / 26: one entry per row; cols = [(box x0, box x1, anchor x, align)]."""
    return [((bx0, pitch * r, bx1, pitch * r + pitch), t,
             dict(center=(ax, pitch * r + pitch / 2), align=al, size=size, width=width))
            for r, t in enumerate(texts) if t for bx0, bx1, ax, al in cols]


CONF = {
    3: tabs(),
    4: grid([(0, 96, 0, 290, 'Reset to defaults'), (0, 360, 290, 440, 'Shadow'),
             (1, 72, 0, 150, 'All text'), (1, 216, 150, 290, 'At choices'),
             (2, 72, 0, 150, 'Read only'), (2, 216, 150, 290, 'Normal'),
             (3, 72, 0, 150, 'Each chapter'), (3, 216, 150, 290, 'Medium'),
             (4, 72, 0, 150, 'Gothic'), (4, 216, 150, 290, 'Wide'),
             (5, 72, 0, 150, 'Mincho'), (5, 216, 150, 290, 'Unread'),
             (6, 72, 0, 150, 'Pop'), (6, 216, 150, 290, 'Read'),
             (7, 72, 0, 150, 'Rounded'), (7, 216, 150, 290, 'Outline')]),
    5: options(['Screen mode', 'Auto-scroll', 'Wallpaper', 'Window style', 'Window opacity']),
    6: options(['BGM volume', 'Voice volume', 'SE volume', 'System volume', 'Lower BGM during voices']),
    8: options(['Text speed', 'Font', 'Read text colour', 'Text outline', 'Text shadow']),
    9: options(['Auto-advance speed', 'Skip mode', 'Stop skipping at choices', 'Show help']),
    10: options(['Rear touch', 'Button layout']),
    20: [((32 * c, 32 * r, 32 * c + 32, 32 * r + 32), t, dict(size=20))
         for r, line in enumerate([['−', '+', '−', '+', '→', '←'], ['↑', '↓', '+', '−', '−', '+']])
         for c, t in enumerate(line)],
    22: rows(['Auto mode on/off', 'Cancel, hide text, stop skipping', 'Quick save', 'Skip on/off',
              'Change pages (Save / Config)', 'Open backlog', 'Replay voice', 'Advance text',
              'Open menu', 'Open mode panel', 'Rewind while held', 'Hold to fast-forward, pick choice',
              'Switch screen mode', 'Confirm, advance text', 'Jump to start of scene', 'Skip scene'],
             0, 32, 19, [(119, 512, 125, 'left')], width=290),
    27: rows(['Shirou', 'Saber', 'Rin', 'Sakura', 'Bazett', 'Caren', 'Avenger', 'Illya', 'Taiga', 'Archer',
              'Lancer', 'Rider', 'Caster', 'Kojirou', 'Berserker', 'Gilgamesh', 'Shinji', 'Kuzuki', 'Issei',
              'Ayako', 'Yukika', 'Kaede', 'Kane', 'Sella', 'Leysritt', 'Luvia', 'Others', '???'],
             0, 24, 15, [(0, 128, 60, 'center'), (128, 256, 180, 'center')]),
    28: [((35, 72 * s + 14, 112, 72 * s + 56), 'Mute', dict(center=(74, 72 * s + 34), size=20, bg_col=34))
         for s in range(4)],
    30: [b for s in range(4) for b in (
        ((20, 56 * s + 6, 118, 56 * s + 39), 'New BGM', dict(center=(67.5, 56 * s + 21.5), size=18, bg_col=17)),
        ((184, 56 * s + 6, 314, 56 * s + 39), 'Original BGM', dict(center=(249.5, 56 * s + 21.5), size=18, bg_col=17)))],
}


def pills(img, texts):
    """59: the in-game notices, one teal pill per 40 px row. A pill is a left cap, a flat middle and a
    right cap; the faintest pixel across all eleven rows is the bare pill (text and its outline only add
    alpha), so build that once and cut each row to its English. Shorter than the JP is always safe, the
    game crops the whole old rect and the rest is clear."""
    a = img.getchannel('A').load()
    ends = [max(x for x in range(img.width) if a[x, 40 * r + 20] > 30) + 1 for r in range(len(texts))]
    def bare(x_of):  # min-alpha over rows of the column at x_of(row end)
        return [min((img.getpixel((x_of(e), 40 * r + y)) for r, e in enumerate(ends)), key=lambda p: p[3]) for y in range(40)]
    cap = 10
    left = [bare(lambda e, x=x: x) for x in range(cap)]
    right = [bare(lambda e, x=x: e - cap + x) for x in range(cap)]
    flat = [min(col, key=lambda p: p[3]) for col in zip(*(bare(lambda e, x=x: x) for x in range(cap, min(ends) - cap)))]
    font = ImageFont.truetype(UPRIGHT, 19)
    for r, (t, e) in enumerate(zip(texts, ends)):
        w = cap + 2 + round(font.getlength(t)) + 2 + cap
        if w > e:
            print(f'  too long: {t!r} needs {w} px, the JP pill is {e}')
        y0 = 40 * r
        img.paste((0, 0, 0, 0), (0, y0, img.width, y0 + 40))
        for x, col in [*enumerate(left), *((w - cap + i, c) for i, c in enumerate(right))] + [(x, flat) for x in range(cap, w - cap)]:
            for y, px in enumerate(col):
                img.putpixel((x, y0 + y), px)
        label(img, (cap, y0 + 4, w - cap, y0 + 36), t, fill=(255, 255, 255), center=(cap + 2, y0 + 21), align='left',
              size=19, bg_col=cap, font=UPRIGHT, stroke=(50, 114, 113), width=e)


NOTICE = dict(fill=(70, 38, 60), glow=0, size=17, font=UPRIGHT)  # dark text on the lavender banner, between its icons
DISP = {
    22: lambda img: pills(img, [
        'Status and weapon info updated', 'Weapon info updated', 'Skipping to the next choice', 'Skip cancelled',
        'Quick saved', 'Status info updated', 'Auto mode on', 'Auto mode off', 'Sound settings updated',
        'Settings updated', 'Skipping to next choice or unread text']),
    35: [((21, 1, 154, 28), 'Quick saved', dict(NOTICE, center=(87.5, 15), bg_col=141))],
    47: rows(['Illya', 'Rin', 'Taiga', 'Yukika', 'Liz', '???'], 0, 36, 22, [(0, 84, 42, 'center')]),
}

DATE = {
    2: [((0, 0, 128, 24), 'Oct 8', dict(fill=(255, 255, 255), glow=120, glow_rgb=GLOW, size=18, font=UPRIGHT))],
    3: [((0, 0, 128, 24), 'Oct 9', dict(fill=(255, 255, 255), glow=120, glow_rgb=GLOW, size=18, font=UPRIGHT))],
    4: [((0, 0, 128, 24), 'Oct 10', dict(fill=(255, 255, 255), glow=120, glow_rgb=GLOW, size=18, font=UPRIGHT))],
    5: [((0, 0, 128, 24), 'Oct 11', dict(fill=(255, 255, 255), glow=120, glow_rgb=GLOW, size=18, font=UPRIGHT))],
    6: [((0, 0, 56, 20), 'AM', dict(fill=(255, 255, 255), glow=100, glow_rgb=GLOW, size=15, font=UPRIGHT))],
    7: [((0, 0, 56, 20), 'PM', dict(fill=(255, 255, 255), glow=100, glow_rgb=GLOW, size=15, font=UPRIGHT))],
    8: [((0, 0, 56, 20), 'Dusk', dict(fill=(255, 255, 255), glow=100, glow_rgb=GLOW, size=15, font=UPRIGHT))],
    9: [((0, 0, 56, 20), 'Night', dict(fill=(255, 255, 255), glow=100, glow_rgb=GLOW, size=15, font=UPRIGHT))],
    10: [((0, 0, 224, 32), 'Emiya Residence', dict(fill=(255, 255, 255), glow=120, glow_rgb=GLOW, size=20, font=UPRIGHT))],
    11: [((0, 0, 224, 32), 'Fuyuki City', dict(fill=(255, 255, 255), glow=120, glow_rgb=GLOW, size=20, font=UPRIGHT))],
    12: [((0, 0, 224, 32), 'Ryuudou Temple', dict(fill=(255, 255, 255), glow=120, glow_rgb=GLOW, size=20, font=UPRIGHT))],
    13: [((0, 0, 224, 32), 'Homurahara Academy', dict(fill=(255, 255, 255), glow=120, glow_rgb=GLOW, size=19, font=UPRIGHT))],
    14: [((0, 0, 224, 32), 'Einzbern Castle', dict(fill=(255, 255, 255), glow=120, glow_rgb=GLOW, size=20, font=UPRIGHT))],
}


def _vblend(img, x0, y0, x1, y1):
    """Wipe an opaque box by vertically blending between the clean rows just above and below."""
    for x in range(x0, x1):
        top_p, bot_p = img.getpixel((x, y0 - 1)), img.getpixel((x, y1))
        for y in range(y0, y1):
            t = (y - (y0 - 1)) / (y1 - (y0 - 1))
            img.putpixel((x, y), tuple(round(a + (b - a) * t) for a, b in zip(top_p, bot_p)))


def ticket_bg(img):
    """title_parts/035: Ticket Counter screen top-right prompt + bottom legend."""
    _vblend(img, 475, 28, 930, 64)
    label(img, (475, 28, 930, 64), 'Select a ticket to start the game.',
          fill=(255, 255, 255), glow=0, font=UPRIGHT, size=20, align='right', center=(920, 46), bg_col='keep')
    maroon = (92, 28, 64)
    for (x0, x1), txt in (((114, 258), 'Start the game.'),
                          ((328, 502), 'Delete data.'),
                          ((572, 750), 'Copy data.')):
        _vblend(img, x0, 500, x1, 528)
        label(img, (x0, 500, x1, 528), txt, fill=maroon, glow=0, font=UPRIGHT, size=16,
              align='left', center=(x0 + 4, 514), bg_col='keep')


def ticket_card(img):
    """title_parts/044: Ticket Counter card ('達成率' -> 'Progress', '時間'/'分' -> 'h'/'m')."""
    maroon = (82, 20, 46)
    # '達成率' sits on the solid pink pill (x=256..340, y=76..98)
    label(img, (256, 76, 344, 98), 'Progress', fill=(255, 255, 255), glow=0, font=UPRIGHT,
          size=17, center=(300, 87), bg_col=252)
    # '時間' (x=780..818) and '分' (x=845..868) above the underline at y=38
    label(img, (776, 18, 822, 36), 'h', fill=maroon, glow=0, font=UPRIGHT, size=16, center=(799, 28), bg_col=770)
    label(img, (842, 18, 870, 36), 'm', fill=maroon, glow=0, font=UPRIGHT, size=16, center=(856, 28), bg_col=838)


TITLE = {
    35: ticket_bg,
    44: ticket_card,
    45: rows(['AM', 'PM', 'Dusk', 'Night'], 0, 18, 13, [(0, 48, 24, 'center')]),
}

EXTRA = {
    16: [((158, 0, 180, 24), 'd', dict(fill=(255, 255, 255), glow=0, font=UPRIGHT, size=16, center=(168, 12))),
         ((214, 0, 254, 24), 'h', dict(fill=(255, 255, 255), glow=0, font=UPRIGHT, size=16, center=(232, 12))),
         ((288, 0, 312, 24), 'm', dict(fill=(255, 255, 255), glow=0, font=UPRIGHT, size=16, center=(299, 12))),
         ((346, 0, 372, 24), 's', dict(fill=(255, 255, 255), glow=0, font=UPRIGHT, size=16, center=(357, 12)))],
}

FLAGS = [
    'Fairy Tale', 'Archer Defeated', 'Caren 1', 'Caren 2', 'Caren 3', 'Caren 4', 'Caren 5',
    "Caster's Answer", "Saber's Answer", 'Saber Defeated', 'Dead Bridge', "Rider's Answer",
    'Lancer: Overseer', 'Lancer Co-op', "Lancer's Answer", 'London Stories', "Rin's Guidance",
    "Rin's Return", 'Twin Mansions', 'Mansion Murder', 'Training Camp 1', 'Training Camp 2',
    'Training Camp 3', 'End of 4th Night', 'Night Grail War 1', 'Night Grail War 2',
    'Night Grail War 3', 'Night Grail War 4', 'Night Grail War 5', 'Night Grail War 6',
    'Night Grail War 7', "Heaven's Feel", 'Inverted Moon', 'Guardian (Saber)',
    'Guardian (Ryuudou)', 'Guardian (Caster)', 'Return News', 'Possessed Night',
    'Night on Mt. Kage', 'Final Guardian', 'Sakura: Overseer', '100 Ruins', "King's Remark",
    'Unseen Arm', 'Golden Kid', 'Cleaning Revenge', 'Magecraft Learned', 'Association Letter',
    'No Magecraft', 'Saber Date: School',
]


def flag_row(text):
    """flaglist_parts/006..055: 4 states x 142x36 px."""
    return [((142 * s + 6, 4, 142 * s + 136, 32), text,
             dict(center=(142 * s + 71, 18), size=14, font=UPRIGHT, glow=0,
                  fill=(255, 255, 255), bg_col=142 * s + 4, width=128))
            for s in range(4)]


FLAGLIST = {6 + i: flag_row(t) for i, t in enumerate(FLAGS)}


def _map_arrow(text):
    """map_parts/045,046,059,065: 304x32 = 4 states of 3 overlapping chevrons + stroked white label."""
    def draw(img):
        fills = [(112, 248, 255, 255), (72, 240, 198, 255), (34, 224, 168, 255), (176, 176, 176, 255)]
        shads = [(40, 110, 120, 220), (30, 115, 95, 220), (15, 110, 80, 220), (85, 85, 85, 220)]
        img.paste((0, 0, 0, 0), (0, 0, img.width, img.height))
        d = ImageDraw.Draw(img)
        for s in range(4):
            ox = s * 76
            y0, y1 = (2, 26) if s == 1 else (4, 28)
            ym = (y0 + y1) // 2
            for tx in (ox + 3, ox + 22, ox + 41):
                d.polygon([(tx + 1, y0 + 2), (tx + 28, ym + 1), (tx + 1, y1 + 1)], fill=shads[s])
                d.polygon([(tx, y0), (tx + 27, ym), (tx, y1)], fill=fills[s])
            label(img, (ox, 0, ox + 76, 32), text, fill=(255, 255, 255), stroke=(55, 70, 75),
                  font=UPRIGHT, size=12, center=(ox + 36, ym), bg_col='keep', width=68)
    return draw


def _map_oval(text):
    """map_parts/057,058,080: 548x48, left half holds 2 states (137x48 each) on teal ovals."""
    def draw(img):
        img.paste((0, 0, 0, 0), (0, 0, 276, 48))
        d = ImageDraw.Draw(img)
        # Idle slate-teal oval, hover bright aqua oval
        d.ellipse((2, 3, 134, 45), fill=(98, 126, 128, 235), outline=(140, 170, 172, 200), width=2)
        d.ellipse((139, 3, 271, 45), fill=(156, 214, 212, 245), outline=(195, 238, 236, 220), width=2)
        label(img, (4, 4, 132, 44), text, fill=(245, 255, 255), glow=60, glow_rgb=(50, 80, 85),
              font=FONT, size=17, center=(68, 24), bg_col='keep', width=116)
        label(img, (141, 4, 269, 44), text, fill=(255, 255, 255), glow=160, glow_rgb=(70, 230, 235),
              font=FONT, size=17, center=(205, 24), bg_col='keep', width=116)
    return draw


def _map_pill(text):
    """map_parts/107..146,159: 2-state location pill (left idle, right hover), preserving border + pointer."""
    def draw(img):
        a = img.getchannel('A').load()
        half = img.width // 2
        # Locate the horizontal pill body in half 0 (ignoring thin pointer tails)
        row_runs = []
        for y in range(img.height):
            best = (0, 0, 0)
            cur = start = 0
            for x in range(half):
                if a[x, y] > 128:
                    if cur == 0:
                        start = x
                    cur += 1
                    if cur > best[0]:
                        best = (cur, start, x + 1)
                else:
                    cur = 0
            row_runs.append((y, best[0], best[1], best[2]))
        win = max(range(0, img.height - 13), key=lambda y0: min(row_runs[y][1] for y in range(y0, y0 + 14)))
        y0, y1 = win, win + 14
        while y0 > 0 and row_runs[y0 - 1][1] >= 40:
            y0 -= 1
        while y1 < img.height and row_runs[y1][1] >= 40:
            y1 += 1
        mid = row_runs[y0 + 4:y1 - 4]
        px0 = sorted(r[2] for r in mid)[len(mid) // 2]
        px1 = sorted(r[3] for r in mid)[len(mid) // 2]
        for s in range(2):
            bx0, bx1 = s * half + px0 + 4, s * half + px1 - 4
            by0, by1 = y0 + (3 if y1 - y0 >= 24 else 2), y1 - (3 if y1 - y0 >= 24 else 2)
            # Sample clean interior fill from the 4 inner corners (avoids text ink!)
            corners = [img.getpixel((bx0, by0)), img.getpixel((bx1 - 1, by0)),
                       img.getpixel((bx0, by1 - 1)), img.getpixel((bx1 - 1, by1 - 1))]
            bg = tuple(sorted(c[i] for c in corners)[2] for i in range(4))
            img.paste(bg, (bx0, by0, bx1, by1))
            # Pick high-contrast text style matching the pill theme (yellow-lime on red/green/purple, dark on cyan)
            luma = bg[0] * 0.299 + bg[1] * 0.587 + bg[2] * 0.114
            if luma > 165 and bg[1] > 170 and bg[0] < 160:
                fill, stroke = (30, 45, 95), (220, 250, 255)
            elif luma > 165:
                fill, stroke = (255, 255, 90), (40, 35, 10)
            else:
                fill, stroke = (255, 245, 85), (30, 18, 12)
            label(img, (bx0 - 1, by0 - 1, bx1 + 1, by1 + 1), text, fill=fill, stroke=stroke,
                  font=UPRIGHT, size=11, center=((bx0 + bx1) / 2, (by0 + by1) / 2),
                  bg_col='keep', width=(bx1 - bx0) - 2)
    return draw


MAP_PILLS = {
    107: 'Part-Time', 108: 'Salon', 109: "Saber's Rm", 110: "Rider's Rm", 111: 'Lobby',
    112: '3rd-Yr Hall', 113: '3rd-Yr Cls', 114: 'Courtyard', 115: 'Crossroads',
    116: 'North Area', 117: 'South Area', 118: "Rin's Room", 119: 'Shopping St',
    120: 'Shed', 121: 'Courtyard', 122: 'Main Hall', 123: 'Grounds', 124: 'Park',
    125: 'School', 126: 'Living Rm', 127: 'Rooftop', 128: 'Temple Gate',
    129: 'Old Manor', 130: 'Old Manor', 131: 'Archery', 132: 'Church',
    133: 'Ryuudou', 134: 'Yard', 135: "Sakura's Rm", 136: 'Forest Ruins',
    137: 'Harbor', 138: 'Entryway', 139: 'Council Rm', 140: 'My Room',
    141: 'Emiya Home', 142: 'Back Woods', 143: "Tohsaka's", 144: 'Suburbs',
    145: "Matou's", 146: 'Station', 159: 'Empty Room',
}

MAP = {
    45: _map_arrow('To PM'),
    46: _map_arrow('To Night'),
    57: _map_oval('Title'),
    58: _map_oval('Title'),
    59: _map_arrow('To Dusk'),
    65: _map_arrow('Next Day'),
    80: _map_oval('Go to Town'),
    **{k: _map_pill(v) for k, v in MAP_PILLS.items()},
}


def _scene_tab(text):
    """extra_scene/004..008,011..022: 4-state category tab (424x46 or 672x46)."""
    def draw(img):
        sw = img.width // 4
        # State 0: plain white on transparent; State 1: pink-glow white on transparent
        label(img, (2, 10, sw - 2, 44), text, fill=(255, 255, 255), glow=0,
              font=UPRIGHT, size=15, center=(sw / 2, 28), width=sw - 10)
        label(img, (sw + 2, 10, 2 * sw - 2, 44), text, fill=(255, 255, 255), glow=160,
              glow_rgb=(255, 110, 215), font=UPRIGHT, size=15, center=(sw * 1.5, 28), width=sw - 10)
        # States 2 & 3: white on solid pink tab (sample clean pink col inside tab)
        label(img, (2 * sw + 8, 16, 3 * sw - 8, 42), text, fill=(255, 255, 255), glow=0,
              font=UPRIGHT, size=15, center=(sw * 2.5, 28), bg_col=2 * sw + 8, width=sw - 16)
        label(img, (3 * sw + 8, 16, 4 * sw - 8, 42), text, fill=(255, 255, 255), glow=90,
              glow_rgb=(170, 30, 90), font=UPRIGHT, size=15, center=(sw * 3.5, 28), bg_col=3 * sw + 8, width=sw - 16)
    return draw


EXTRA_SCENE = {
    4: _scene_tab('Oct 8'), 5: _scene_tab('Oct 9'), 6: _scene_tab('Oct 10'), 7: _scene_tab('Oct 11'),
    8: _scene_tab('Other'), 11: _scene_tab('Emiya Home'), 12: _scene_tab('Fuyuki'),
    13: _scene_tab('School'), 14: _scene_tab('Ryuudou'), 15: _scene_tab('Night'),
    16: _scene_tab('Camp'), 17: _scene_tab('Main Story'), 18: _scene_tab('Special'),
    19: _scene_tab('Side Story'), 20: _scene_tab('Einzbern Castle'), 21: _scene_tab('Tiger Dojo'),
    22: _scene_tab('Night Grail War'),
    28: [((18, 2, 142, 24), 'Play Scene', dict(fill=(235, 210, 222), glow=0, font=UPRIGHT, size=15, center=(80, 13), bg_col=16))],
    29: [((18, 2, 142, 24), 'Play Scene', dict(fill=(235, 210, 222), glow=0, font=UPRIGHT, size=15, center=(80, 13), bg_col=16))],
    30: [((18, 2, 142, 24), 'Play Scene', dict(fill=(255, 255, 255), glow=140, glow_rgb=(255, 110, 210), font=UPRIGHT, size=15, center=(80, 13), bg_col=16))],
    31: [((18, 2, 142, 24), 'Play Scene', dict(fill=(210, 210, 210), glow=0, font=UPRIGHT, size=15, center=(80, 13), bg_col=16))],
}


UNDERLINED = (5, 6, 8, 9, 10)


def clean_underlines(imgs):
    """Old glyph glow bleeds onto the shared underline under long labels. The line is the same 1 px
    row under every label, so the faintest pixel across all of them is the bare line: stamp it back.
    imgs: [(image, number of labels)]. The line sits at 60r + 28, except the art's last row is 1 px
    lower, so find it: the row solid across 50 px (glyph strokes never are)."""
    rows = []
    for im, n in imgs:
        a = im.getchannel('A').load()
        for r in range(n):
            y = next(y for y in range(60 * r + 26, min(60 * r + 33, im.height))
                     if min(a[x, y] for x in range(10, 60)) >= 200)
            im.paste((0, 0, 0, 0), (0, 60 * r + 28, im.width, y))  # glyph glow above a low line
            rows.append((im, y))
    lines = [list(im.crop((0, y, im.width, y + 1)).get_flattened_data()) for im, y in rows]
    clean = Image.new('RGBA', (rows[0][0].width, 1))
    clean.putdata([min(px, key=lambda p: p[3]) for px in zip(*lines)])
    for im, y in rows:
        im.paste(clean, (0, y))


def _mean(px):
    px = list(px)
    return tuple(sum(p[i] for p in px) // len(px) for i in range(3)) if px else None


def label(img, box, text, fill=None, glow=110, glow_rgb=None, center=None, size=22, align='center', bg_col=None,
          width=None, font=FONT, stroke=None):
    """Replace what's in box with text in the game's glow style.

    Colours default to the ones in the box (bright core = fill, soft halo = glow colour).
    bg_col: the box sits on opaque art; rebuild it row by row from that clean column instead of clearing.
    width: most px the text may take (default: what the box allows); past it, it warns and shrinks.
    stroke: rgb of a hard outline drawn instead of the glow (the in-game notices).
    Vertical centring uses cap height, so descenders (p, y) don't push a word up."""
    x0, y0, x1, y1 = box = tuple(round(v) for v in box)
    old = list(img.crop(box).get_flattened_data())
    if bg_col == 'keep':
        fill = fill or (255, 255, 255)
        glow_rgb = glow_rgb or GLOW
    elif bg_col is None:
        fill = fill or _mean(p for p in old if p[3] >= 230)
        glow_rgb = glow_rgb or _mean(p for p in old if 30 <= p[3] <= 120) or GLOW
        img.paste((0, 0, 0, 0), box)
    else:
        bright = sorted(old, key=lambda p: sum(p[:3]))[-max(1, len(old) // 30):]  # the old text's core
        fill = fill or _mean(bright)
        glow_rgb = glow_rgb or fill
        for y in range(y0, y1):
            img.paste(img.getpixel((bg_col, y)), (x0, y, x1, y + 1))
    face, font = font, ImageFont.truetype(font, size)
    cx, cy = center or ((x0 + x1) / 2, (y0 + y1) / 2)
    room = width or ((x1 - cx - 4) if align == 'left' else (x1 - x0) - 10)
    if font.getlength(text) > room:  # a smaller font looks off next to its neighbours: re-translate shorter instead
        print(f'  too long: {text!r} is {font.getlength(text):.0f} px, room {room:.0f}')
    while font.getlength(text) > room and size > 8:
        size -= 1
        font = ImageFont.truetype(face, size)
    ink = font.getbbox(text, anchor='ls')
    cap = font.getbbox('H', anchor='ls')
    x = cx - ink[0] if align == 'left' else (cx - ink[2] if align == 'right' else cx - (ink[0] + ink[2]) / 2)
    mask = Image.new('L', (x1 - x0, y1 - y0), 0)
    ImageDraw.Draw(mask).text((x - x0, cy - y0 - (cap[1] + cap[3]) / 2), text, font=font, fill=255, anchor='ls')
    if stroke:
        halo, glow_rgb = mask.filter(ImageFilter.MaxFilter(5)).point(lambda v: v * 225 // 255), stroke
    else:
        halo = mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(2.5))
        halo = halo.point(lambda v: min(255, v * glow // 128))
    layer = Image.new('RGBA', mask.size, glow_rgb + (0,))
    layer.putalpha(halo)
    layer.alpha_composite(Image.merge('RGBA', (*Image.new('RGB', mask.size, fill).split(), mask)))
    img.alpha_composite(layer, (x0, y0))


def main(tools, src, dst, preview=None):
    decomp = mzp.codec(tools)
    entries = mrgd.read_entries(Path(src).read_bytes())  # untouched art keeps its original bytes
    name = Path(src).name.upper()
    table = (DISP if 'DISP' in name else
             DATE if 'DATE' in name else
             TITLE if 'TITLE' in name else
             FLAGLIST if 'FLAGLIST' in name else
             MAP if 'MAP' in name else
             EXTRA_SCENE if 'EXTRA_SCENE' in name else
             EXTRA if 'EXTRA' in name else CONF)
    imgs = {i: mzp.decode(entries[i], decomp) for i in table}
    if table is CONF:
        clean_underlines([(imgs[i], len(CONF[i])) for i in UNDERLINED])
    for i, edits in table.items():
        img = imgs[i]
        if callable(edits):
            edits(img)
            edits = []
        for box, text, style in edits:
            label(img, box, text, **style)
        entries[i] = mzp.encode(entries[i], img)
        if preview:
            mzp.decode(entries[i], decomp).save(Path(preview) / f'{i:02d}.png')  # what the game will see
    out = mrgd.build(entries)
    Path(dst).write_bytes(out)
    print(f'{len(table)} images redrawn -> {dst} ({len(out)} bytes, was {Path(src).stat().st_size})')


if __name__ == '__main__':
    main(*sys.argv[1:])
