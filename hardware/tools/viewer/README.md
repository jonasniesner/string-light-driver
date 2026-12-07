# Board viewer pages

Two self-contained HTML pages generated from the v0.4 board of record. All data is inlined (base64, no fetch);
three.js r128 comes from cdn.jsdelivr.net. By default they are written to `hardware/review/` (committed, so reviewers
can download them; GitHub shows HTML as source, not as a page); pass `-o` to write elsewhere.

| Script | Output | What |
|---|---|---|
| `gen_viewer.py` | `review/board-3d-viewer.html` (~9 MB) | 3D board (`renders/board.glb`, orbit/pan/zoom), the top / no-XIAO / bottom renders as JPEG, the four sim plots with captions from `SPEC.md` section 7 |
| `gen_explorer.py` | `review/pcb-explorer.html` (~9 MB) | 2D SVG of `string-light-driver.silk.kicad_pcb` (tracks per layer incl. inner layers, pads, courtyards, faint zones), Top / Bottom / All, pan/zoom; click a part or net to highlight it, side panel with value, LCSC, what it is, why it's here and pins → nets; searchable part list; 3D tab (click to select, GLB node names = references). `--no-3d` drops the 3D tab |
| `descriptions.py` | | The plain-English part and net texts (from `DESIGN.md`, `SPEC.md`, `AI-DESIGN-REVIEW-v0.4.md`; current silk naming) |
| `check.mjs` | screenshots | Headless Chromium check at 1280 and 400 px: console errors, horizontal overflow; `--click "<js>"` runs steps after load |

```
python3 hardware/tools/viewer/gen_viewer.py      # -> hardware/review/board-3d-viewer.html
python3 hardware/tools/viewer/gen_explorer.py    # -> hardware/review/pcb-explorer.html; exits 1 if a part/net has no description
node hardware/tools/viewer/check.mjs hardware/review/pcb-explorer.html --click "slv.selectPart('U2')" --click "slv.selectNet('VM')"
```

Needs Python 3 with numpy + Pillow (and `hardware/sexp.py`); the check needs Node 22+ and `chromium`. The GLB is
compacted on the way in (KiCad's ~10 000 primitives merged per material, explicit non-metal materials). The explorer
takes deep links: `pcb-explorer.html#part=U2`, `#net=VM`.

After a board change: re-run `export.sh` (renders, GLB, sims), then both generators and commit `hardware/review/*.html`; add any new reference or net to
`descriptions.py` (the explorer warns about it).
