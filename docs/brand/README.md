# Sbobina: brand and style

**Status:** approved by the owner on 2026-12-23. This is the single source for the look of
the desktop app, the installer, the web version and the public pages.

<img src="sbobina.svg" width="420" alt="Sbobina, a snake made of cassette tape leaving a microcassette">

## Who Sbobina is

A snake made of the tape of a 1990s microcassette, and the guide of SbobinAI. *Sbobinare*
is Italian for transcribing a recording: unwinding the reel (*bobina*) into text.

- The body is flat tape: constant width, dark on the front, light brown on the back, with
  diagonal folds. Never a round, scaly or striped snake.
- The eyes are small reels. The coiled body is a reel with its toothed hub.
- Friendly and calm. Never threatening, never wrapped around a person or their data.
- It guides and reassures: welcome, progress, done. It never decorates errors.

## Files

| File | Use |
| --- | --- |
| `sbobina.svg` | Full mascot with the cassette: README, landing page, welcome screen |
| `sbobina-coil.svg` | Coiled mascot: sidebar, installer, empty states |
| `icon.svg`, `icon-512.png` | App icon from 65 px up |
| `icon-small.svg` | 25 to 64 px: fewer turns |
| `icon-tiny.svg` | 24 px and below: only the face |
| `sbobina.icns`, `sbobina.ico` | macOS and Windows icons |

Never edit the drawings by hand. Change `scripts/make-brand.py`, then run:

```sh
python scripts/make-brand.py         # SVG, also copied to the desktop assets
python scripts/make-brand-icons.py   # PNG, ICNS and ICO (macOS)
```

## Colors

| Name | Hex | Use |
| --- | --- | --- |
| Sun | `#f6b83c` | Icon background, sidebar, hero |
| Cream | `#fff4dc` | Page background, text on green |
| Paper | `#fffaf0` | Cards and fields |
| Green | `#246c55` | Main action, selection, progress |
| Deep green | `#17372e` | Header, focus ring, borders of the cassette |
| Orange | `#f08a24` | Small marks and the cassette label; never text or focus rings |
| Ink | `#24130c` | Text and outlines |
| Muted | `#6b5643` | Secondary text on cream or paper |
| Tape / tape back | `#4a2a1c` / `#a5673f` | The snake |
| Tongue | `#e23d3d` | Only the tongue. Errors use `#a23b2a` |

Text needs a contrast of at least 4.5:1. Checked pairs: ink, muted and green on cream; cream
on green and deep green; deep green and `#5a3a26` on sun.

## Type

- **Lilita One** for the name, titles and nothing else.
- **Nunito** 400 and 700 for everything else.
- Both are under the SIL Open Font License 1.1 and ship with the app
  (`desktop/assets/*.woff2` and `*-OFL.txt`). The app never loads a font from the network.

## Motion

Eyes blink, the tongue flicks, reels turn only while work is running. Everything stops with
the system setting *reduce motion*.

## Words

- Privacy first, as facts: "Your recording stays on this computer." Say only what has been
  checked.
- Short sentences, no jargon, no jokes about people's recordings.
- The product is **SbobinAI**, the mascot is **Sbobina**.
