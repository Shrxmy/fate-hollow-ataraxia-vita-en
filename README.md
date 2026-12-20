# Fate/hollow ataraxia (PS Vita, PCSG00386) English Patch

A fan translation of the Japanese PS Vita release of **Fate/hollow ataraxia**
(`PCSG00386`). It ports the Beast's Lair English script (from the PC PS Vita
Voice Patch v1.0.1) onto the Vita's native HuneX engine, keeping the Vita's
voice acting, art, and presentation intact.

**Status:** all 44,164 story lines, all 85 story choices, all 37 Tiger Quiz
questions, all 640 scene titles, 8 standalone UI packs (Ticket Counter, Config,
Fuyuki Map, Flag List, Scene Play, notices, date/location banners, Extra
PlayTime), and Pop/Pop2/Rounded fonts are in English and verified on both
Vita3K and real PS Vita hardware.

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/m2-opening-pages.png" alt="Opening narration in English"></td>
    <td width="50%"><img src="docs/choice-box.png" alt="In-game English choice box"></td>
  </tr>
  <tr>
    <td align="center"><sub>Opening narration, wrapped at 50 cols with native Vita dashes</sub></td>
    <td align="center"><sub>Story choice box from <code>flow.mrg</code></sub></td>
  </tr>
  <tr>
    <td><img src="docs/config-menu.png" alt="Config menu redrawn in English"></td>
    <td><img src="docs/ticket-counter.png" alt="Ticket Counter screen redrawn in English"></td>
  </tr>
  <tr>
    <td align="center"><sub>Config menu, redrawn in English</sub></td>
    <td align="center"><sub>Ticket Counter screen, redrawn in English</sub></td>
  </tr>
</table>

## Why this exists

Like *Fate/stay night [Réalta Nua]*, the 2014 PS Vita release of *Fate/hollow
ataraxia* stayed Japan-only, and it runs on the same HuneX engine. Because the Vita version splits its UI menus into standalone `.mrg` files
(instead of packing them inside the 1.5 GB `allpac.mrg`), the entire `rePatch`
folder is under 14 MB.

This project is not vibecoded or machine-translated. The story script comes
from the human Beast's Lair / Hollow Moon English translation (via the PC Voice
Patch v1.0.1), every container tool has byte-identical round-trip checks
(`tests/`), and every hand-translated line in `translation/manual.tsv` is
CRC32-checked against the Japanese source.

## What was translated

- **Story (44,164 / 44,164 lines):** all 328 dialogue scenes ported from the PC
  Voice Patch English script, fitted to the Vita's 12-row x 50-col text box and
  preserving `@a(N)` animation sync tags, native dashes, and pagination.
- **Vita-only and all-ages lines:** 353 lines in `translation/manual.tsv`
  translated by hand, including the 160-line Vita all-ages rewrite of Caren's
  scene (`0021.bin カレン-06`), Vita Capsule Servant references, and all-ages
  elixir/soft-drink edits.
- **Choices, scene titles, and Tiger Quiz:** all 85 `SELECTER` story choices
  and 316 `.FCF` scene titles + 324 `SCENELIST.MZX` titles in `flow.mrg`, plus
  all 37 `_QADD` Tiger Quiz questions and answers.
- **Menus and UI art (151 textures across 8 packs):**
  - Ticket Counter (`title_parts.mrg`): top-right prompt, bottom legend, card
    `Progress` / `h` / `m`, and time tags.
  - Fuyuki Map & Room Navigation (`map_parts.mrg`): all 41 location pills
    (Emiya House, Fuyuki City, School, Ryuudou Temple, Einzbern Castle),
    time-advance arrows (`To PM`, `To Dusk`, `To Night`, `Next Day`), and
    `Title` / `Go to Town` buttons.
  - Config (`conf_parts.mrg`): all 6 tabs, all options, slider marks, button
    help, and all 28 voice characters (including Bazett, Caren, Avenger, and
    Luvia).
  - Flag List (`flaglist_parts.mrg`): all 50 story flags across all 4 button
    states.
  - Scene Play & Extra (`extra_scene.mrg`, `extra_parts.mrg`): all 17 category
    tabs, `Play Scene` buttons, and `PlayTime` (`d h m s`).
  - In-game HUD (`disp_parts.mrg`, `date_parts.mrg`): 11 notice pills, Quick
    saved banner, 6 name tags, and date/time/location banners.
- **Fonts:** Pop, Pop2, and Rounded (`popn/popf/pop2n/pop2f/marn/marf.mrg`)
  adjusted so wide Latin letters do not clip against the next glyph.
- **Content:** all-ages, matching the PS Vita release.

## Known issues and not yet translated

- **Capsule Servant (`minipac.mrg`):** Vita-exclusive minigame with no PC
  English source; still in Japanese.
- **Hover hint bubbles & Save/Load confirmation dialogs (`eboot.bin`):**
  runtime tooltip strings (like `"このチケットでゲームを始めます。"` or
  `"ロードしますか？"`) live inside the compiled `eboot.bin` executable rather
  than standalone `.mrg` image packs, so they stay in Japanese unless eboot
  binary patching is done separately.
- **Extra track/scene sprite sheets:** the large track-title sheet in
  `extra_music.mrg` and scene-title sheet in `extra_scene.mrg` (`026`) are still
  in Japanese.
- **Red text:** lines colored with `@c(R,G,B)` currently render in white.

## Installing

Requires a hacked PS Vita (HENkaku / Enso) with the **rePatch** plugin and the
Japanese game installed (`PCSG00386`).

1. Back up your save (`ux0:user/00/savedata/PCSG00386`).
2. Copy the `rePatch` folder from the release zip to `ux0:` (so the 17 patched
   files sit in `ux0:rePatch/PCSG00386/image/`).
3. Launch the game. To revert to Japanese, delete `ux0:rePatch/PCSG00386`.

## Credits

- **Beast's Lair / Hollow Moon translation team:** the English fan translation
  of *Fate/hollow ataraxia*
- **Jacktheinfinite101, Quibi, and Hintay:** the PC *Fate/hollow ataraxia* PS
  Vita Voice Patch v1.0.1
- **Waku_Waku, Hintay, Nanashi3, and Quibi:**
  [PS-HuneX_Tools](https://github.com/Hintay/PS-HuneX_Tools) (MIT), the format
  specs and MZX codec
- **Ross Schlaikjer:** [mangetsu](https://github.com/rschlaikjer/mangetsu),
  HuneX tooling for Tsukihime Remake

*Fate/hollow ataraxia* is © TYPE-MOON. This is an unofficial fan project;
please support the official releases.

## For developers

```text
tools/        Python 3 + Pillow porting and container tools
tests/        container and codec self-checks
translation/  manual.tsv: hand-translated Vita-only lines (CRC32-verified)
docs/         screenshots
```

| Tool | Does |
|---|---|
| `tools/xp3.py` | Lists and extracts KiriKiri XP3 archives with `cxdec` support (reads the ECB table from the user's `xp3filter.tjs`). |
| `tools/mrgd.py` | Unpacks and rebuilds `allscr.mrg` (`mrgd00` container of MZX0-compressed scripts). No-op rebuild is byte-identical. |
| `tools/port.py` | Ports the PC English script onto every Vita scene, aligns cues and pages, translates `_QADD` Tiger Quiz entries, and applies `translation/manual.tsv`. |
| `tools/flow.py` | Translates `flow.mrg` + `flow.hed` (`SCENELIST.MZX` titles and all 27 `.FCF` story choice/title tables). |
| `tools/mzp.py`, `tools/lz.py` | Indexed MZP UI images to PNG and back, with an MZX0 compressor matching the Vita hardware decoder's ring-buffer rules. |
| `tools/ui.py` | Redraws `conf_parts.mrg`, `disp_parts.mrg`, `date_parts.mrg`, `title_parts.mrg`, `flaglist_parts.mrg`, `extra_parts.mrg`, `map_parts.mrg`, and `extra_scene.mrg` in English. |
| `tools/fonts.py` | Pulls overhanging Latin glyphs in Pop, Pop2, and Rounded back inside Mincho's right edge. |

Run the self-checks:

```sh
python tests/test_mrgd.py
```

This repo holds tools, hand-translated Vita-only lines, and notes only, and
never game data.
