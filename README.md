# Fate/hollow ataraxia — PS Vita English Patch (`PCSG00386`)

English patch and porting tools for the 2014 PS Vita release of **Fate/hollow ataraxia** (`PCSG00386`), verified on both **Vita3K** and **real PS Vita hardware**.

Comes in **two complete script editions**—pick whichever translation style you prefer—both built onto the Vita's native HuneX engine with all Vita voice acting, art, UI packs, and `eboot.bin` runtime strings in English (~16 MB `rePatch` zip).

## Script Comparison: Steam REMASTERED vs Hollow Moon (Fan TL)

<table>
  <tr>
    <td width="50%"><img src="docs/opening-steam.png" alt="Opening narration — Official Steam REMASTERED script"></td>
    <td width="50%"><img src="docs/m2-opening-pages.png" alt="Opening narration — Hollow Moon fan translation"></td>
  </tr>
  <tr>
    <td align="center"><sub><b>Steam REMASTERED</b> — official 2025 localization</sub></td>
    <td align="center"><sub><b>Hollow Moon</b> — Beast's Lair fan translation (Voice Patch v1.0.1)</sub></td>
  </tr>
</table>

| | Steam REMASTERED Edition | Hollow Moon (Fan TL) Edition |
|---|---|---|
| **Script source** | Official *Fate/hollow ataraxia REMASTERED* (Steam) | Beast's Lair / Hollow Moon (PC PS Vita Voice Patch v1.0.1) |
| **Prose style** | Tighter, modern official localization | Classic fan translation prose |
| **Terminology** | Official Type-Moon naming (`Altria`, etc.) | Fan-preferred naming (`Artoria`, etc.) |
| **Coverage** | 44,164 / 44,164 lines, 85/85 choices, 640 scene titles | 44,164 / 44,164 lines, 85/85 choices, 640 scene titles |
| **UI, Map, Fonts & `eboot.bin`** | Identical (8 UI packs + 198 `eboot.bin` strings + 6 fonts) | Identical (8 UI packs + 198 `eboot.bin` strings + 6 fonts) |

**Sample line comparison:**
- **Prologue:**
  - *Steam REMASTERED:* `"The light filtering through the window is somewhat strong, and the air coming between the panel's seams is somewhat cold."`
  - *Hollow Moon:* `"The light coming through the window is a little bright, and the breeze seeping through the gaps is a little chilly."`
- **Caren's introduction:**
  - *Steam REMASTERED:* `"Her name has a glass-like ring to it. It reminds me of her slim body."`
  - *Hollow Moon:* `"The sound of that name is like a delicate piece of glasswork, reminiscent of her figure."`

## Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/ticket-counter.png" alt="Ticket Counter with English eboot.bin hover bubble"></td>
    <td width="50%"><img src="docs/title-screen.png" alt="Title Screen with English eboot.bin hover text"></td>
  </tr>
  <tr>
    <td align="center"><sub>Ticket Counter + <code>eboot.bin</code> English hover bubble</sub></td>
    <td align="center"><sub>Title Screen + <code>eboot.bin</code> hover hint</sub></td>
  </tr>
  <tr>
    <td><img src="docs/choice-box.png" alt="In-game English choice box"></td>
    <td><img src="docs/config-menu.png" alt="Config menu in English"></td>
  </tr>
  <tr>
    <td align="center"><sub>In-game story choice from <code>flow.mrg</code></sub></td>
    <td align="center"><sub>Config menu (all 6 tabs + 28 voice characters + English tooltip)</sub></td>
  </tr>
</table>

## What was translated

- **Full main story (44,164 / 44,164 lines):** all 328 dialogue scenes fitted to the Vita's 50-column box with `@a(N)` animation sync tags, page breaks, and native Vita dashes intact, plus Vita-only / all-ages lines (including Caren's Vita all-ages scene).
- **Choices, scene lists & Tiger Quiz:** all 85 story choices (`SELECTER`), all 640 scene titles in `flow.mrg`, and all 37 `_QADD` Tiger Quiz questions and answers.
- **8 standalone UI packs (151 textures):**
  - `title_parts.mrg` — Ticket Counter prompt, footer legend, card `Progress`/`h`/`m`, and time tags.
  - `map_parts.mrg` — all 41 Fuyuki / Emiya House / School / Ryuudou / Einzbern location pills, time-advance arrows (`To PM`, `To Dusk`, `To Night`, `Next Day`), and `Title` / `Go to Town` buttons.
  - `conf_parts.mrg` — all 6 Config tabs, options, sliders, button help, and all 28 voice characters (including Bazett, Caren, Avenger, and Luvia).
  - `flaglist_parts.mrg` — all 50 story flags across 4 button states.
  - `extra_scene.mrg` & `extra_parts.mrg` — all 17 Scene Play category tabs, `Play Scene` buttons, and `PlayTime` (`d h m s`).
  - `disp_parts.mrg` & `date_parts.mrg` — 11 in-game notice pills, Quick Saved banner, 6 name tags, and date/time/location banners.
- **Patched `eboot.bin` (198 runtime strings):** Ticket Counter, Title, Extra, Config, and in-game menu hover bubbles plus Save/Load/Delete/Copy/Memory Card confirmation popups in English.
- **Latin font spacing:** adjusted overhanging glyphs in Pop, Pop2, and Rounded (`popn/popf/pop2n/pop2f/marn/marf.mrg`) so wide characters don't clip.

Unlike *Fate/stay night*, Hollow Ataraxia keeps its UI menus in standalone `.mrg` files instead of inside `allpac.mrg`, so the entire `rePatch` folder is only ~16 MB (18 files).

No machine translation or vibecoded guesswork is used here—every story line comes from the human-translated Steam REMASTERED or Hollow Moon scripts (plus CRC32-verified manual lines in `translation/manual.tsv`), and every archive/container tool has byte-identical round-trip checks (`tests/`).

### Known issues

- **Minigames (`minipac.mrg`):** Vita-exclusive *Capsule Servant* and bonus minigames remain in Japanese.
- **Extra sprite sheets:** the full track-title sheet in `extra_music.mrg` and scene-title sheet in `extra_scene.mrg` (`026`) remain in Japanese.
- **Colored text:** `@c(R,G,B)` lines render in white.

## Installing

### Real PS Vita (`rePatch`)
Requires a hacked PS Vita (HENkaku / Enso) with **rePatch** (`rePatch-reDux0` / `rePatch-reLoaded` under `*KERNEL` in `ur0:tai/config.txt`) and a **NoNpDrm** copy of `PCSG00386`.

- **Paste-in (easiest):** download either `rePatch-Steam-FHA-v1.0.zip` or `rePatch-HollowMoon-FHA-v1.0.zip` (~16 MB) from Releases and copy its `rePatch` folder to `ux0:` (so `eboot.bin` sits in `ux0:rePatch/PCSG00386/` and the 17 `.mrg`/`.hed` files sit in `ux0:rePatch/PCSG00386/image/`).
- **Small download (`xdelta`):** download `xdelta-patcher-FHA-v1.0.zip` (~7 MB) to build either Steam or Hollow Moon locally from your own decrypted dump.

### Vita3K (Emulator)
Vita3K does not read `ux0:rePatch/`. Copy the contents of `rePatch/PCSG00386/` directly into your Vita3K `ux0/app/PCSG00386/` folder (overwriting the Japanese files).

## For developers

```text
tools/        Python 3 + Pillow extractors, script porter, UI/font/eboot builders
tests/        round-trip checks for mrgd00, MZX0, and MZP
translation/  manual.tsv (CRC32-verified Vita-only lines)
docs/         screenshots from Vita3K
```

- `tools/xp3.py` — unpacks KiriKiri `.xp3` archives with `cxdec` support (reads the ECB table from `xp3filter.tjs`).
- `tools/mrgd.py` — unpacks/rebuilds `allscr.mrg` (`mrgd00` container of MZX0 scripts, byte-identical no-op rebuild).
- `tools/port.py` — aligns English `.ks` scripts onto Vita scenes, translates `_QADD` Tiger Quiz entries, and applies `translation/manual.tsv`.
- `tools/flow.py` — translates `flow.mrg` + `flow.hed` (`SCENELIST.MZX` and all 27 `.FCF` choice/title tables).
- `tools/mzp.py`, `tools/lz.py` — decodes/encodes indexed MZP textures with a Vita-compatible MZX0 compressor.
- `tools/ui.py` — redraws all 8 standalone UI `.mrg` packs in English.
- `tools/eboot.py` — patches HuneX CP932 UI strings in-place inside `eboot.bin.elf` and packs a `rePatch`-ready FSELF `eboot.bin`.
- `tools/fonts.py` — tightens overhanging Latin glyphs in Pop, Pop2, and Rounded.

Self-check:

```sh
python tests/test_mrgd.py
```

This repository holds tools, tests, screenshots, and hand-translated Vita-only lines only—never copyrighted game data.

## Credits

- **TYPE-MOON / Aniplex** — *Fate/hollow ataraxia* & *Fate/hollow ataraxia REMASTERED*
- **Beast's Lair / Hollow Moon team** — English fan translation of *Fate/hollow ataraxia*
- **Jacktheinfinite101, Quibi, and Hintay** — PC *Fate/hollow ataraxia* PS Vita Voice Patch v1.0.1
- **DaZombieKiller** — [FatePackageManager](https://github.com/DaZombieKiller/FatePackageManager) (FPD container format)
- **kurikomoe** — [FSNr_tools](https://github.com/kurikomoe/FSNr_tools) (EPK decryption & hash mapping)
- **Waku_Waku, Hintay, Nanashi3, and Quibi** — [PS-HuneX_Tools](https://github.com/Hintay/PS-HuneX_Tools) (MIT)
- **Ross Schlaikjer** — [mangetsu](https://github.com/rschlaikjer/mangetsu)
- **VitaSDK & CelesteBlue / dots-tb** — `vita-make-fself` FSELF spec, FAGDec, and `rePatch`

*Fate/hollow ataraxia* is © TYPE-MOON. Unofficial fan project—please support the official releases.
