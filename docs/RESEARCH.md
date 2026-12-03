# How other open-hardware projects present themselves

Notes from reading a handful of real project sites and READMEs (December 2026) before rebuilding this site.

| Project | What it is built with | Structure |
|---|---|---|
| Apollo Automation wiki | MkDocs Material | Per product: Introduction, FAQ, Getting Started, Additional Info, Troubleshooting (boot mode, factory re-flash, Wi-Fi reset). Left sidebar grouped by product, "on this page" TOC, heading anchors. |
| ZMK | Docusaurus | Getting Started (supported hardware, FAQ, installing, troubleshooting), then Features, Configuration, Hardware, Development. Prev/next pager, "Edit this page", support tables with a status legend. |
| Corne (crkbd) build guide | Markdown in the repo | Parts tables (Name / Count / Remarks), "flash the controller before you solder", check the PCB, then numbered build steps, one heading + short paragraph + photo each. Optional steps marked optional. Firmware is one line linking elsewhere. |
| Sofle, Ploopy | README + separate docs/wiki | README is short: photo, one paragraph, link to the docs, firmware, licence split (hardware CERN-OHL, firmware GPL/MIT). Everything else lives in the docs. |
| ESPHome ready-made projects | esphome.io (Hugo) | Choose what you want, choose the device (cards with photos), then install. States the WebSerial browser requirement; links "advanced users" to the YAML. |
| ESP Web Tools | - | One `<esp-web-install-button manifest=...>`; slots for the button, unsupported-browser and not-allowed messages; Improv Wi-Fi after flashing. |
| Home Assistant Connect ZBT-1 | home-assistant.io | Photo, short intro, feature blurbs, a spec table, FAQ accordions; firmware choice (Zigbee vs Thread) given with a plain recommendation. |
| Adafruit / SparkFun guides | Learn system | Overview with a real photo and a spec list, Pinouts, Assembly, Arduino/CircuitPython setup, Downloads (files, schematic, dimensions), "Next page" at the bottom. Notes as boxed callouts. |
| Hackaday.io | Hackaday.io | Description, Details, Components (BOM), Logs (dated build log), Files, Instructions. |

## What they share
- **Structure:** a plain overview (what it is, a real photo or render, short feature list, status), then
  Getting started; Hardware (renders, spec table, BOM, ordering, schematic/PCB files, pinout); Build/assembly guide
  (numbered steps, an image per step where there is one); Firmware (which one to choose, a web flasher button, from
  source for advanced users); setup in the home-automation platform; FAQ/Troubleshooting; changelog/log; licence.
- **Visual language:** a standard docs shell. Top bar with name, search, GitHub link and theme toggle; left sidebar
  in groups; right-hand "on this page"; prev/next at the bottom; "Edit this page". Neutral background, one accent
  colour, system or plain sans type, ordinary tables, boxed note/warning callouts, numbered step lists, code blocks with
  a copy button. Viewers and tools open as a normal page or a full-screen tool, not as framed widgets.
- **What makes them feel genuine:** first-person, plain sentences; real photos or renders with honest captions
  ("render, not built yet"); exact part numbers and counts; known issues stated openly; dated changes; links straight
  to files in the repo; nothing animated for its own sake.

## Decision for this site
Starlight (Astro's docs theme), themed: it is the Astro equivalent of MkDocs Material/Docusaurus, so the site gets the
same shell everyone else's docs have (search, sidebar groups, TOC, pager, callouts, steps, tabs) and keeps the existing
Astro components (3D viewer, power flow, effects, pinout). Custom theme: Geist type, neutral greys, one amber accent.
