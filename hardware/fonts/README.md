# Fonts

The silkscreen on `string-light-driver.silk.kicad_pcb` uses **Greybeard 11px** (Regular + Bold), a pixel font by
Andy Walker based on UW ttyp0 by Uwe Waldmann: <https://github.com/flowchartsman/greybeard>. MIT licence, see
`LICENSE` in this folder (it covers these two files only, not the rest of `hardware/`).

KiCad needs the font installed to open or export the board; without it, it substitutes a fallback font and the
Gerbers change:

```sh
mkdir -p ~/.local/share/fonts && cp Greybeard-11px*.ttf ~/.local/share/fonts/ && fc-cache -f
```
