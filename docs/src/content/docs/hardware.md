---
title: Hardware
description: BOM, ordering from JLCPCB, assembly, pinout and test points.
---

The KiCad 9 project is in [`hardware/`](https://github.com/mrdarrengriffin/fairy-light-driver/tree/main/hardware).
The **board of record is `fairy-light-driver.silk.kicad_pcb`**. It opens, plots and exports with no extra font: the
labels use KiCad's stroke font and the product name is polygons. Design notes:
[`DESIGN.md`](https://github.com/mrdarrengriffin/fairy-light-driver/blob/main/hardware/DESIGN.md).

**Board:** 55 x 30 mm, 2 layers, 1.6 mm, 1 mm corner radius, 4x M2 holes (one per corner). Matte black solder mask, white silkscreen.
JLCPCB standard 2-layer rules (0.2 mm tracks, 0.15 mm clearance, 0.3 mm vias).

## Bill of materials
47 parts on 33 lines, about **US$3.10 per board** in parts at quantity 100 (LCSC prices, December 2026), plus about
$0.50 per board in JLCPCB extended-part fees. Plus the parts you add yourself:

- **Seeed XIAO ESP32-C6** (on the sockets).
- **1S LiPo** with a JST-PH 2.0 mm lead. **Check its polarity**: this board expects pin 1 −, pin 2 + (see
  [Battery & safety](../battery/)).
- Fairy-light strings (see [Supported fairy lights](../fairy-lights/)).

| Ref | Value | Package | LCSC | MPN | Qty |
|---|---|---|---|---|---|
| C1, C2, C7, C10, C13 | 10uF 25V | C_0805_2012Metric | [C15850](https://www.lcsc.com/product-detail/C15850.html) | CL21A106KAYNNNE | 5 |
| C3, C6 | 100nF | C_0402_1005Metric | [C1525](https://www.lcsc.com/product-detail/C1525.html) | CL05B104KO5NNNC | 2 |
| C4 | 10nF 50V | C_0402_1005Metric | [C15195](https://www.lcsc.com/product-detail/C15195.html) | CL05B103KB5NNNC | 1 |
| C5 | 2.2uF | C_0402_1005Metric | [C12530](https://www.lcsc.com/product-detail/C12530.html) | CL05A225MQ5NSNC | 1 |
| C8, C11, C12 | 1uF 25V | C_0402_1005Metric | [C52923](https://www.lcsc.com/product-detail/C52923.html) | CL05A105KA5NQNC | 3 |
| C9 | 4.7uF | C_0603_1608Metric | [C19666](https://www.lcsc.com/product-detail/C19666.html) | CL10A475KO8NNNC | 1 |
| D2 | RED | LED_0603_1608Metric | [C2286](https://www.lcsc.com/product-detail/C2286.html) | KT-0603R | 1 |
| D3 | GREEN CHG | LED_0603_1608Metric | [C12624](https://www.lcsc.com/product-detail/C12624.html) | KT-0603G | 1 |
| D4 | SMF5.0A | D_SOD-123F | [C46956403](https://www.lcsc.com/product-detail/C46956403.html) | SMF5.0A | 1 |
| F1 | 0.75A PTC | Fuse_1206_3216Metric | [C7542951](https://www.lcsc.com/product-detail/C7542951.html) | 1206L075/16NR | 1 |
| J1 | XIAO pins 1-7 | PinSocket_1x07_P2.54mm_Vertical | [C54876729](https://www.lcsc.com/product-detail/C54876729.html) | PM2.54-1x7PZZ-H8.5 | 1 |
| J2 | XIAO pins 8-14 | PinSocket_1x07_P2.54mm_Vertical | [C54876729](https://www.lcsc.com/product-detail/C54876729.html) | PM2.54-1x7PZZ-H8.5 | 1 |
| J3 | BAT JST-PH | JST_PH_B2B-PH-SM4-TB_1x02-1MP_P2.00mm_Vertical | [C160352](https://www.lcsc.com/product-detail/C160352.html) | JST B2B-PH-SM4-TB (vertical, top entry) | 1 |
| J4 | OUT A (A1 A2) | TerminalBlock_KF350-3.5-2P_Stackable | [C474892](https://www.lcsc.com/product-detail/C474892.html) | KF350-3.5-2P | 1 |
| J5 | OUT B (B1 B2) | TerminalBlock_KF350-3.5-2P_Stackable | [C474892](https://www.lcsc.com/product-detail/C474892.html) | KF350-3.5-2P | 1 |
| L1 | 1uH 2.5A | L_Changjiang_FNR3015S | [C167743](https://www.lcsc.com/product-detail/C167743.html) | FNR3015S1R0MT | 1 |
| Q1, Q2 | AO3401A | SOT-23 | [C15127](https://www.lcsc.com/product-detail/C15127.html) | AO3401A | 2 |
| Q4 | 2N7002 | SOT-23 | [C8545](https://www.lcsc.com/product-detail/C8545.html) | 2N7002 | 1 |
| R1, R2, R8 | 1M | R_0402_1005Metric | [C26083](https://www.lcsc.com/product-detail/C26083.html) | 0402WGF1004TCE | 3 |
| R3, R10, R15 | 100k | R_0402_1005Metric | [C25741](https://www.lcsc.com/product-detail/C25741.html) | 0402WGF1003TCE | 3 |
| R7, R16 | 1k | R_0402_1005Metric | [C11702](https://www.lcsc.com/product-detail/C11702.html) | 0402WGF1001TCE | 2 |
| R11 | 470k | R_0402_1005Metric | [C25790](https://www.lcsc.com/product-detail/C25790.html) | 0402WGF4703TCE | 1 |
| R12 | 68k | R_0402_1005Metric | [C36871](https://www.lcsc.com/product-detail/C36871.html) | 0402WGF6802TCE | 1 |
| R13 | 1.8k | R_0402_1005Metric | [C25871](https://www.lcsc.com/product-detail/C25871.html) | 0402WGF1801TCE | 1 |
| R14 | 1.5k | R_0402_1005Metric | [C25867](https://www.lcsc.com/product-detail/C25867.html) | 0402WGF1501TCE | 1 |
| R17, R18 | 0R68 1% 0805 250mW | R_0805_2012Metric | [C912570](https://www.lcsc.com/product-detail/C912570.html) | RL10FTNR680 | 2 |
| SW1 | POWER | SW_SPDT_PCM12 | [C431540](https://www.lcsc.com/product-detail/C431540.html) | MSK12C02 | 1 |
| TH1 | 10k B3380 | R_0402_1005Metric | [C77131](https://www.lcsc.com/product-detail/C77131.html) | NCP15XH103F03RC | 1 |
| U1 | DRV8833PWPR | HTSSOP-16-1EP_4.4x5mm_P0.65mm_EP2.46x5mm_Mask2.46x2.31mm | [C50506](https://www.lcsc.com/product-detail/C50506.html) | DRV8833PWPR | 1 |
| U2 | TPS61023DRLR | SOT-563 | [C919459](https://www.lcsc.com/product-detail/C919459.html) | TPS61023DRLR | 1 |
| U3 | BQ24072RGTR | VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm | [C140288](https://www.lcsc.com/product-detail/C140288.html) | BQ24072RGTR | 1 |
| U4 | RT9080-33GJ5 | TSOT-23-5 | [C841192](https://www.lcsc.com/product-detail/C841192.html) | RT9080-33GJ5 | 1 |
| U5 | SRV05-4 | SOT-23-6 | [C2972082](https://www.lcsc.com/product-detail/C2972082.html) | SRV05-4 | 1 |

Same-footprint fallback for the charger if the BQ24072 is out of stock: BQ24073RGTR (C15220).

## Ordering from JLCPCB
Files are in [`hardware/fab/`](https://github.com/mrdarrengriffin/fairy-light-driver/tree/main/hardware/fab):
`fairy-light-driver-gerbers.zip`, `fairy-light-driver-bom.csv`, `fairy-light-driver-cpl.csv`.

1. **Upload** `fairy-light-driver-gerbers.zip` on jlcpcb.com. It should detect 2 layers and 55 x 30 mm.
2. **PCB options:** FR-4, 1.6 mm, **black** solder mask (the silkscreen is designed for it; any colour works),
   HASL lead-free or ENIG, the rest default.
3. Turn on **PCB Assembly**, **top side** only (every SMD part is on the top; the bottom has test pads only).
4. **Upload BOM and CPL** (`-bom.csv`, `-cpl.csv`). Check every line matched an LCSC part and is in stock. The
   sockets J1/J2 and the terminal blocks J4/J5 are through-hole: either select JLC's THT assembly, or tick them out and
   solder them yourself.
5. **Check rotations in the placement preview.** The CPL carries KiCad's rotations, and JLC's library sometimes uses a
   different zero. For each part, compare the pin-1 marker on the part image with the dot on the footprint:
   - **U1 DRV8833** (HTSSOP-16), **U3 BQ24072** (QFN-16), **U2 TPS61023** (SOT-563), **U4 RT9080** (TSOT-23-5),
     **U5 SRV05-4** (SOT-23-6): pin 1 must land on the marked pad.
   - **Q1, Q2, Q4** (SOT-23): the single pin (drain) must point the same way as on the footprint.
   - **D2, D3** (LEDs) and **D4** (TVS): cathode marks on the cathode pad.
   - **J3** (vertical JST-PH): solder tails toward the top edge (see the open latch-orientation item on [Status](../status/)).
   - **SW1**: lever pointing out over the bottom edge.

   If a part is wrong, rotate it in the preview (90° steps) or add the offset to the CPL's Rotation column.
6. Order. The minimum is 2 assembled boards (5 bare PCBs).

## Assembly
1. **Through-hole parts** (if JLC didn't fit them): the two 1x7 **8.5 mm female sockets** J1/J2 on the top (fit the
   XIAO into them while soldering so they stay straight), then the two **KF350 terminal blocks** J4/J5 butted together
   into one 4-way strip on the right edge.
2. **Before the XIAO:** with no cell and no USB, check for shorts between VSYS, VM, 3V3 and GND at the test points.
3. Plug in the cell (switch OFF). Switch ON and check **VBAT** and **VSYS** (3.6-4.4 V) and **3V3** (3.3 V).
4. Fit the **XIAO**, USB-C toward the left edge. Flash the firmware over its USB-C.
5. Wire the strings to the terminal strip ([Supported fairy lights](../fairy-lights/)).

## Pinout
| XIAO pin | GPIO | Net | Notes |
|---|---|---|---|
| 1 D0 | GPIO0 | AIN1 | string A PWM |
| 2 D1 | GPIO1 | AIN2 | |
| 3 D2 | GPIO2 (ADC1_CH2) | VBAT_SENSE | ADC, 12 dB, x2 |
| 4 D3 | GPIO21 | nSLEEP | driver enable |
| 5 D4 | GPIO22 | BIN1 | string B |
| 6 D5 | GPIO23 | BIN2 | |
| 7 D6 | GPIO16 (TX) | STATUS_LED | red LED, flickers during the boot log |
| 8 D7 | GPIO17 (RX) | BOOST_CTL | high = boost on, whenever lit |
| 9 D8 | GPIO19 | nFAULT | use the internal pull-up |
| 10 D9 | GPIO20 | SW_SENSE | internal pull-up, low = switch OFF |
| 11 D10 | GPIO18 | USB_SENSE | low = on USB (charger PGOOD) |
| 12 3V3 | | 3V3 | **input from the carrier** (RT9080 via JP1) |
| 13 GND / 14 5V | | GND / XIAO_5V | 5V = USB VBUS, to the charger only |

None of these are strapping pins (GPIO4/5/8/9/15) or the XIAO's RF-switch pins (GPIO3/14).

**Firmware rules:** boost on (D7 high) a few ms before nSLEEP, whenever a string is lit; lights off when SW_SENSE is
low; derate brightness below a 3.4 V cell.

### Connectors
- **J3 battery:** JST-PH 2.0 mm, vertical top entry (B2B-PH-SM4-TB). Pin 1 −, pin 2 +, printed beside it.
- **J4 + J5 strings:** one 4-way 3.5 mm strip on the right edge, **A1 A2 B1 B2** from bottom to top.
- **SW1:** slide switch on the bottom edge, ON left, OFF right.
- **LEDs:** D2 red "STAT" (status), D3 green "CHG" (charging, USB only).

## Test points
Nine labelled pads in a row along the bottom edge, on the **bottom** side:

| Pad | What | Expect |
|---|---|---|
| VBUS | USB 5 V | 5 V on USB, 0 on battery |
| VSYS | charger output | VBAT + 0.225 V, min 3.6 V on USB; about VBAT on battery |
| VBAT | cell after the switch | 3.0-4.2 V |
| 3V3 | XIAO supply | 3.3 V |
| VM | boost output | 4.71 V when lit, 0 V when off |
| GND | ground | |
| SW | boost switch node | for a scope only |
| TX / RX | XIAO D6 / D7 | serial log / boost enable |

Two more pads, **TP10/TP11** (ALT+/ALT−), sit just right of the XIAO for the JP1 fallback
([How it works](../how-it-works/#why-feed-the-xiaos-3v3-pin)).

## Rebuilding from source
The schematic and layout are generated: `gen_sch.py` → `build_pcb.py` (Freerouting 2.1.0) → `route_fix.py` →
`silk_pcb.py` → `j3_vertical.py` → `export.sh` (DRC with schematic parity, Gerbers, drill, BOM, CPL, renders).
Details in `DESIGN.md`. The Seeed XIAO 3D model is not included (no stated licence); see `hardware/lib/3d/`.
