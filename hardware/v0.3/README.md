# Hardware

KiCad 9 project for the String Light Driver v0.3. **Board of record: `string-light-driver.silk.kicad_pcb`** (the plain
`string-light-driver.kicad_pcb` is its routing source). Design notes: [`DESIGN.md`](DESIGN.md); power review:
[`REVIEW.md`](REVIEW.md); simulations: [`sim/SIM.md`](sim/SIM.md); JLCPCB files: [`fab/`](fab/).

No font needed to open or plot the board (stroke-font labels; the product name is silkscreen polygons). The Greybeard
font in [`../fonts/`](../fonts/) is only for regenerating that name with `silk_pcb.py`. The XIAO 3D model is not included
([`lib/3d/`](lib/3d/)).

Licensed under the CERN Open Hardware Licence v2, Permissive ([`../LICENSE`](../LICENSE)). Copyright Darren Griffin.
Source: <https://github.com/mrdarrengriffin/string-light-driver>
