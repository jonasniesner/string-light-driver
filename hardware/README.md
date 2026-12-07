# Hardware

> **Reviewing the hardware? Start here: [`review/README.md`](review/README.md)** (what to look at, the open
> questions, every file, how to send feedback).

| Version | Where | What |
|---|---|---|
| **v0.4** (current design, not yet ordered) | this folder | Seeed **XIAO nRF54LM20A soldered flat** (SMD castellated); its nPM1300 charges, makes 3V3 and gauges; 2S/over-voltage + reverse-polarity cut-off, ship-mode POWER button, PAIR button, 4.7/6.3 V boost set by the LIGHT VOLTAGE switch, one shared ~590 mA current limit. **60 x 24 mm strip, 4 layers, 3x M2** (stacks on a 60 x 38 mm cell; square 58 x 36 layout on branch `v0.4-square`). |
| v0.3 (prototypes ordered from JLCPCB, 2026-12) | [`v0.3/`](v0.3/) | XIAO ESP32-C6 in sockets, BQ24072 charger + RT9080 LDO. 55 x 30 mm. Frozen: its scripts run from `v0.3/`. |

v0.4 **board of record: `string-light-driver.silk.kicad_pcb`** (the plain `string-light-driver.kicad_pcb` is its routing
source). Review package: [`SPEC.md`](SPEC.md) / [`SPEC.pdf`](SPEC.pdf). Design notes, sources and risks:
[`DESIGN.md`](DESIGN.md). AI design review (unverified: an AI model, not checked by a human):
[`AI-DESIGN-REVIEW-v0.4.md`](AI-DESIGN-REVIEW-v0.4.md). Bring-up: [`TEST-PLAN.md`](TEST-PLAN.md). Simulations: [`sim/SIM.md`](sim/SIM.md). JLCPCB files: [`fab/`](fab/). Renders + GLB:
[`renders/`](renders/). Schematic: [`schematic.pdf`](schematic.pdf). Interactive 3D viewer and PCB explorer:
[`review/`](review/) (made by [`tools/viewer/`](tools/viewer/)). Freerouting session for `build_pcb.py --import-ses`:
[`route/`](route/). CI: `.github/workflows/hardware.yml`.

No font is needed to open or plot the board (stroke-font labels; the product name is silkscreen polygons). The
Greybeard font in [`fonts/`](fonts/) is only for regenerating that name with `silk_pcb.py`. Renders use a generic XIAO
stand-in (`lib/3d/XIAO_nRF54LM20A_standin.wrl`), not Seeed's model.

Licensed under the CERN Open Hardware Licence v2, Permissive ([`LICENSE`](LICENSE)). Copyright Darren Griffin.
Source: <https://github.com/mrdarrengriffin/string-light-driver>
