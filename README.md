# Fate/hollow ataraxia — PS Vita English Patch (`PCSG00386`)

English fan-translation tools for the 2014 PS Vita release of **Fate/hollow ataraxia** (`PCSG00386`).
This ports the Beast's Lair / Hollow Moon English script (from the PC PS Vita Voice Patch v1.0.1) directly into the Vita's native HuneX engine, keeping all Vita voice acting, art, and presentation intact.

Running and verified on both **Vita3K** and **real PS Vita hardware** via `rePatch`.

> **Note:** No release archive is published here yet. This repository contains only the patching tools, tests, and hand-translated Vita-only lines (`translation/manual.tsv`)—never copyrighted game assets.

## Preview

<table>
  <tr>
    <td width="50%"><img src="docs/m2-opening-pages.png" alt="Opening narration in English"></td>
    <td width="50%"><img src="docs/choice-box.png" alt="In-game English choice box"></td>
  </tr>
  <tr>
    <td align="center"><sub>Dialogue wrapped for the Vita's 50-column box with native dashes</sub></td>
    <td align="center"><sub>In-game story choice from <code>flow.mrg</code></sub></td>
  </tr>
  <tr>
    <td><img src="docs/config-menu.png" alt="Config menu in English"></td>
    <td><img src="docs/ticket-counter.png" alt="Ticket Counter in English"></td>
  </tr>
  <tr>
    <td align="center"><sub>Config menu (all 6 tabs + 28 voice characters)</sub></td>
    <td align="center"><sub>Ticket Counter screen</sub></td>
  </tr>
</table>

## What's covered

- **Full main story (44,164 / 44,164 lines):** all 328 dialogue scenes aligned from the PC Voice Patch script, preserving `@a(N)` animation sync tags, page breaks, and native dashes.
- **Vita-exclusive & all-ages edits:** 353 hand-translated lines in `translation/manual.tsv` (CRC32-checked against the JP source), including the 160-line Vita all-ages rewrite of Caren's scene (`0021.bin`), Capsule Servant references, and all-ages drink/elixir edits.
- **Choices, scene lists & Tiger Quiz:** all 85 story choices (`SELECTER`) and 316 `.FCF` scene titles + 324 `SCENELIST.MZX` titles in `flow.mrg`, plus all 37 `_QADD` Tiger Quiz questions and answers.
- **Standalone UI packs (151 textures across 8 `.mrg` files):**
  - `title_parts.mrg` — Ticket Counter prompt, footer legend, card `Progress`/`h`/`m`, and time tags.
  - `map_parts.mrg` — all 41 Fuyuki / Emiya House / School / Ryuudou / Einzbern location pills, time-advance arrows (`To PM`, `To Dusk`, `To Night`, `Next Day`), and `Title` / `Go to Town` buttons.
  - `conf_parts.mrg` — all 6 Config tabs, options, sliders, button help, and all 28 voice characters (including Bazett, Caren, Avenger, and Luvia).
  - `flaglist_parts.mrg` — all 50 story flags across 4 button states.
  - `extra_scene.mrg` & `extra_parts.mrg` — all 17 Scene Play category tabs, `Play Scene` buttons, and `PlayTime` (`d h m s`).
  - `disp_parts.mrg` & `date_parts.mrg` — 11 in-game notice pills, Quick Saved banner, 6 name tags, and date/time/location banners.
- **Patched `eboot.bin` (198 runtime strings):** Ticket Counter, Title, Extra, Config, and in-game menu hover bubbles plus Save/Load/Delete/Copy confirmation popups in English.
- **Latin font spacing:** adjusted overhanging glyphs in Pop, Pop2, and Rounded (`popn/popf/pop2n/pop2f/marn/marf.mrg`) so wide characters don't clip into their neighbors.

Unlike *Fate/stay night*, Hollow Ataraxia keeps its UI menus in standalone `.mrg` files instead of inside the 1.5 GB `allpac.mrg`, so the entire `rePatch` folder comes out to ~16 MB (18 files).

Everything here is human-translated (Beast's Lair / Hollow Moon script + manual Vita-only lines) with deterministic, round-trip-tested container tools—no machine translation.

## What's still in Japanese

- **Capsule Servant (`minipac.mrg`):** Vita-exclusive minigame with no PC English script.
- **Extra track/scene sprite sheets:** the full track-title sheet in `extra_music.mrg` and scene-title sheet in `extra_scene.mrg` (`026`).
- **Colored text:** `@c(R,G,B)` lines currently render in white.

## How to install (once packaged)

Needs a hacked PS Vita (HENkaku / Enso) with **rePatch** and the Japanese game (`PCSG00386`) installed.

1. Back up `ux0:user/00/savedata/PCSG00386`.
2. Drop the patched `rePatch/PCSG00386/image/` files (17 files) onto `ux0:`.
3. Launch the game. Deleting `ux0:rePatch/PCSG00386` restores stock Japanese.

## Tooling overview

```text
tools/        Python 3 + Pillow extractors, script porter, and UI/font builders
tests/        round-trip checks for mrgd00, MZX0, and MZP
translation/  manual.tsv (CRC32-verified Vita-only lines)
docs/         screenshots from Vita3K
```

- `tools/xp3.py` — unpacks KiriKiri `.xp3` archives with `cxdec` support (reads the ECB table from `xp3filter.tjs`).
- `tools/mrgd.py` — unpacks/rebuilds `allscr.mrg` (`mrgd00` container of MZX0 scripts, byte-identical no-op rebuild).
- `tools/port.py` — aligns PC English lines onto Vita scenes, translates `_QADD` Tiger Quiz entries, and applies `translation/manual.tsv`.
- `tools/flow.py` — translates `flow.mrg` + `flow.hed` (`SCENELIST.MZX` and all 27 `.FCF` choice/title tables).
- `tools/mzp.py`, `tools/lz.py` — decodes/encodes indexed MZP textures with a Vita-compatible MZX0 compressor.
- `tools/ui.py` — redraws all 8 standalone UI `.mrg` packs in English.
- `tools/eboot.py` — patches HuneX CP932 UI strings in-place inside `eboot.bin.elf` and packs a `rePatch`-ready FSELF `eboot.bin`.
- `tools/fonts.py` — tightens overhanging Latin glyphs in Pop, Pop2, and Rounded.

Self-check:

```sh
python tests/test_mrgd.py
```

## Credits

- **Beast's Lair / Hollow Moon team** — English fan translation of *Fate/hollow ataraxia*
- **Jacktheinfinite101, Quibi, and Hintay** — PC *Fate/hollow ataraxia* PS Vita Voice Patch v1.0.1
- **Waku_Waku, Hintay, Nanashi3, and Quibi** — [PS-HuneX_Tools](https://github.com/Hintay/PS-HuneX_Tools) (MIT)
- **Ross Schlaikjer** — [mangetsu](https://github.com/rschlaikjer/mangetsu)

*Fate/hollow ataraxia* is © TYPE-MOON. Unofficial fan project—please support the official releases.
