# String Light Driver PCB (v0.3: architecture C, "XIAO Expansion Board pattern")

Carrier board, **55 x 30 mm**, 2 layers, 4x M2 holes (one per corner). A Seeed XIAO ESP32-C6 pushes into two 1x7 sockets, with its
USB-C on the board's left edge. Nothing touches the XIAO's underside: every connection goes through the 14 header pins.

On the board:
- A **BQ24072 power-path charger** fed from the XIAO's 5V pin (USB VBUS), charging a 1S LiPo at up to ~0.5 A.
- A **TPS61023 5 V boost** from the charger's system rail (VSYS) for the strings, on whenever they are lit (USB or battery).
- An **RT9080 3.3 V LDO** from VSYS into the XIAO's 3V3 pin (the Seeed Expansion Board pattern), with a fallback.
- A DRV8833 driving two 2-wire strings or one 3-wire string, **current-limited to about 300 mA per output** (0R68 sense
  resistors), with ESD on all four terminals and a TVS on VM.
- Reverse-polarity protection and a soft power switch on the cell, an NTC by the cell, battery/USB/switch sensing,
  a status LED and a charge LED.

The decision and its evidence (Seeed netlists, reference designs, the comparison) are in `REVIEW.md`.

| File | What |
|---|---|
| `gen_sch.py` | **Schematic source.** Writes `string-light-driver.kicad_sch` (net labels, no wires) and `bom.csv` from the PARTS table. |
| `build_pcb.py` | **Layout source.** Builds `string-light-driver.kicad_pcb` from the schematic netlist, the PLACE table and the silkscreen tables; autoroutes with Freerouting 2.1.0 (Java 21) and pours GND on both layers. |
| `fix_gnd.py` | After routing: stub + via for any GND pad the top pour can't reach. |
| `route_fix.py` | **Hand-finish of the routing** after the SES import: rips 18 segments, adds 15 explicit track/via paths (hard-coded waypoints), 29 GND stitching vias, refills the pours. |
| `silk_pcb.py` | Copies the routed board to **`string-light-driver.silk.kicad_pcb`** with the silkscreen redesign (black mask, KiCad stroke-font labels, the product name as Greybeard polygons). `--minimal` = no bottom block diagram. |
| `j3_vertical.py` | On the silk copy: J3 → vertical top-entry JST-PH (B2B-PH-SM4-TB, LCSC C160352, latch to the top edge), its re-routes, and M2 hole H3 at the USB-C end. |
| `isen_h4.py` | On the silk copy (v0.3): DRV8833 sense resistors R17/R18 (0R68 0805) + their routes, R11/R12 boost-divider fields (470k/68k) (U1 on a trimmed-exposed-pad footprint), TP1 moved, M2 hole H4 in the bottom-left corner. |
| `export.sh` | Works on the **silk copy = board of record**: DRC (with schematic parity), Gerbers + drill + JLC BOM/CPL to `fab/`, renders (`board-top`, `-top-noxiao`, `-bottom`, `-iso`.png, transparent) + GLBs (`board.glb`, `board-noxiao.glb`) to `renders/`, `schematic.pdf`. |
| `silk_render.sh` | Silk-copy renders to `renders/` (`silk-*.png`). |
| `lib/` | Local symbols (`TPS61023`, `XIAO_Model`) and footprints (the 3D-only XIAO, the stackable KF350 terminal, HTSSOP-16 with the exposed pad trimmed to 2.46 mm). `lib/3d/XIAO_ESP32C6_Seeed_v1.0.stpZ` = Seeed's own XIAO C6 PCB as STEP (not in this repo, see `lib/3d/README.md`). |
| `schematic.pdf`, `bom.csv`, `erc.rpt`, `drc.rpt` | Exported outputs and reports. |
| `sim/` | ngspice sims; results in `sim/SIM.md`, plots in `sim/plots/`. |
| `fonts/` | Greybeard 11px (MIT): only to regenerate the product-name polygons with `silk_pcb.py`. Opening, plotting and exporting the board need no font. |
| `renders/` | `board-*.png` + `board*.glb` (`export.sh`), `silk-*.png` (`silk_render.sh`), `sim-hbridge-ilimit.png`, `sim-stock-vs-board.png`. |

Rebuild everything:
```
python3 gen_sch.py && kicad-cli sch erc --severity-all -o erc.rpt string-light-driver.kicad_sch
python3 build_pcb.py --no-route && python3 build_pcb.py --import-ses route/string-light-driver.ses
python3 route_fix.py          # hand-finished routing on top of that SES (a fresh Freerouting run would need new waypoints)
python3 silk_pcb.py && python3 j3_vertical.py && python3 isen_h4.py   # -> string-light-driver.silk.kicad_pcb, the board of record
./export.sh && ./silk_render.sh
python3 sim/run_sims.py
```

## Block diagram
```
 XIAO USB-C ─VBUS─ XIAO pin 14 "5V" ─F1 PTC 0.75 A─ VBUS_F ──────────────────────┐ (also Q4 gate: USB forces Q2 on)
                                                        ▼ IN  (EN1 = IN, EN2 = GND: USB500)
 JST-PH ─► Q1 AO3401A ─► Q2 AO3401A ─VBAT_SW─► BAT ┌────────────┐ OUT = VSYS (VBAT + 225 mV, 3.6 V min)
 (1S LiPo) (reverse     (soft switch:              │ U3 BQ24072 │──────┬──────────────┬─────────────────┐
           polarity)    SW1 ON or USB)             │ ISET 1.8k  │      ▼              ▼                 ▼
 TH1 NTC 10k (by J3) ── TS ────────────────────────│ TMR open   │  U2 TPS61023    U4 RT9080-33     TP10 VSYS_BAT_ALT+
          PGOOD ─► D10 USB_SENSE (low = USB)       │ CHG ─► LED │  boost → VM     → 3V3_LDO ─JP1─► XIAO pin 12 "3V3"
                                                   └────────────┘  4.71 V, EN=D7   (JP1 closed by default; C13 10 µF)
                                                                     │
                                                    D4 SMF5.0A ── VM ─► U1 DRV8833 ─► A1 A2 B1 B2 (U5 SRV05-4 ESD)
                                                              xISEN ─ R17/R18 0R68 ─ GND (294 mA chopping)
```

- **Battery → protection → switch → charger.**
  - J3 (JST-PH **vertical, top entry**, B2B-PH-SM4-TB, LCSC C160352: the LiPo sits under the board in the case and its
    lead comes up over the top edge; pin 1 −, pin 2 +, printed on the silkscreen; **latch to the board edge**: JST's PH
    drawing (ePH.pdf, SMT top-entry side view) puts the lock in the housing wall away from the solder tails, on the
    hold-down side, so J3 sits at 0° with its hold-downs along the top edge and the tails toward the centre). **Q1** (AO3401A, gate to GND) is the reverse-polarity
    guard, ideal-diode style: with a correct cell it is fully enhanced (about 50 mΩ, no drop worth mentioning, 0 µA
    idle) and it conducts the charge current backwards too; a reversed cell leaves it off. Sim: 0 µA with a reversed
    cell on battery; on USB only the charger's 10 mA short-detect current flows (Q1 47 mW).
  - **Q2** (AO3401A) connects `BAT_P` to `VBAT_SW` (the charger's BAT pin). It is on when `PWR_G` is low: **SW1 ON**,
    or **USB present** (Q4, gate on XIAO 5V, pulls `PWR_G` low). OFF on battery = cell disconnected (≤ 1 µA, Q2 leakage);
    OFF + USB still charges, and SW_SENSE tells the firmware to keep the lights off.
- **U3 BQ24072** (power-path charger, `REVIEW.md` picks):
  - IN = XIAO 5V through F1 (0.75 A PTC). EN1 = IN, EN2 = GND → USB500 (about 475 mA input limit). CE, TD = GND.
    TMR open = default safety timers. ILIM 1.5 kΩ only matters if EN2 is lifted (ILIM mode, about 1 A).
  - ISET 1.8 kΩ → 494 mA charge (input-limited to about 430-465 mA with the C6 running). Use 3.6 kΩ for cells < 1000 mAh.
  - OUT = **VSYS** = VBAT + 225 mV (3.6 V min, ≤ 4.47 V) with DPPM: the system takes priority, the cell supplements.
  - TS = **TH1** 10 k NTC beside J3: no charging below about 0 °C or above about 50 °C (outdoor Christmas lights).
  - PGOOD → `USB_SENSE` (D10, R15 100 k to 3V3, **low = USB present**). CHG → green LED D3 from VBUS (dark on battery).
  - Thermal pad: 4 GND vias (0.3 mm) to the bottom pour; up to about 0.65 W at 500 mA from 5 V.
  - The input FET only sources current, so the XIAO's USB-C VBUS is never driven from the cell (sim: 1 mV into a dead host).
- **3V3 for the XIAO:** U4 RT9080-33 (2 µA Iq, 600 mA) from VSYS → `3V3_LDO` → **JP1** → XIAO pin 12, with C13
  10 µF at the pin. The XIAO's SGM6029 buck back-feeds through its body diode, and its D1 keeps VBUS dead (checked
  against Seeed's netlist in `REVIEW.md`). Below about a 3.6 V VSYS the LDO tracks the cell down (dropout).
- **Fallback if 3V3 injection misbehaves on the bench:**
  1. Cut **JP1** (solder jumper, closed by default; under the XIAO, so pull the XIAO first).
  2. Solder two short wires from the XIAO's underside **BAT+ / BAT−** pads to **TP10 / TP11** ("ALT+ / ALT−", the
     1.5 mm pads just right of the XIAO, in line with its BAT pads). TP10 is VSYS, TP11 GND.
  3. The XIAO then runs from VSYS through its own buck (VSYS ≤ 4.47 V is a valid "battery"; its own charger sees a
     full cell and stays idle). The carrier charger, boost and sensing are unchanged. Cost: the XIAO's
     LP0404/charger leakage, about the same idle current.
- **VM:** U2 TPS61023 from VSYS to **4.71 V** (R11/R12 = 470 kΩ/68 kΩ, both 1 % 0402, JLC preferred; TI VREF 580-610 mV
  → 4.59-4.83 V, ~1 % higher in light-load PFM): a **fresh 3xAA pack under load**, so 100 % duty is stock new-battery
  brightness without overdriving resistorless strings (v0.2 was 4.95 V). VSYS ≤ 4.47 V, so it always boosts. L1 1 µH FNR3015S. EN = `BOOST_CTL` (D7)
  with R10 100 kΩ pull-down. **One VM in every mode**: on whenever the strings are lit, on USB and on battery, no
  blink on plug/unplug (sim). True output disconnect when off, so VM = 0 V and the TVS/ESD draw nothing at idle.
  D4 SMF5.0A TVS on VM. C7/C2 10 µF + C3 100 nF.
- **DRV8833 (U1):** VCP 10 nF to VM, VINT 2.2 µF, R3 pulls nSLEEP down, nFAULT uses the C6's internal pull-up.
  Exposed pad: 6 GND vias; the footprint's exposed-pad copper is trimmed to the 2.46 mm PowerPAD width so the xISEN
  tracks pass inside the right pin row. Signal pads are the stock KiCad/IPC ones (1.575 x 0.4 mm, toe at 3.65 mm;
  TI PWP0016C: 1.5 x 0.45, toe 3.65): only the exposed-pad copper is narrower than TI's 3.4 x 5.0 land (2.46 x 5.0,
  = the package's maximum PowerPAD width, so the whole pad still solders; mask/paste 2.46 x 2.31 as TI). The lost
  copper is ~28 % of the land area, recovered by 6 x 0.3 mm vias to the bottom pour; bridge loss is < 30 mW.
- **Hardware current limit (v0.3), a safety net only:** AISEN/BISEN → **R17/R18 0.68 Ω 1 % 0805 250 mW** (TA-I
  RL10FTNR680, LCSC C912570) → GND, just below U1. TI (SLVSAR1): I_chop = V_TRIP / R_ISEN, V_TRIP 200 mV (160-240) →
  **294 mA per bridge (235-353 mA)**; fixed 50 kHz cycle, 3.75 µs blanking (= minimum on-time), then slow decay.
  xISEN abs max 0.5 V; R loss ≤ 85 mW at 353 mA (250 mW part). Internal OCP (2 A min, 4 µs deglitch) stays as the
  short-circuit backstop. It never dims a normal string: typical 3xAA strings draw 20-150 mA.
  - With a resistive string the trip is reached inside the blanking time, so the limit acts by duty: on for 3.75 µs
    of each 20 µs. Sim (`sim/run_sims.py`, `sim/plots/hbridge_ilimit.png`): a **resistorless 2xAA-type string at
    4.71 V** drops from **1.09 A to 143 mA average** (~1.3 A for 3.75 µs per cycle); a normal 3xAA string with
    its 12 Ω (112 mA) never trips and loses ~5 % to the 0.68 Ω (106 mA). The average depends on the blanking, not
    V_TRIP, for such strings.
  - **Brightness vs stock** (`sim/SIM.md` section 6, `sim/plots/stock_vs_board.png`): the typical 3xAA string at
    100 % draws 106 mA (100-113 mA over the VREF tolerance) against 116 mA on a brand-new pack (4.8 V) and 99 mA on a
    settled one (4.5 V), and the board holds it there as the LiPo drains.
  - **Firmware (planned):** a per-output `string type` profile. **"3xAA" defaults to 100 %** (= stock brightness);
    **"2xAA" (no resistor) caps the duty** so the string runs at its stock current; "5 V USB" 100 %. The hardware
    limit is the backstop, not the dimmer.
- **Outputs:** J4 + J5 (two KF350-3.5-2P butted into one 4-way 3.5 mm strip, right edge): **A1 A2 B1 B2** bottom to top
  = AOUT1 AOUT2 BOUT1 BOUT2. **U5 SRV05-4** clamps all four lines (rail diodes to VM, 5 V clamp to GND).
- **Sensing:** `VBAT_SENSE` = VBAT_SW/2 (2 × 1 MΩ, 0 µA when OFF); `USB_SENSE` = PGOOD; `SW_SENSE` (switch position).
- **LEDs:** D2 red "STAT" on D6 (flickers with the boot log); D3 green "CHG" = charging (from VBUS).
- **Test points** (bottom side, labelled): VBUS (TP1, left edge by the XIAO's 5V corner), then in a row along the bottom
  edge SYS (VSYS), BAT (VBAT), 3V3, VM, GND, SW (boost switch node), LED (TX, D6), BST (RX, D7).
  EN and BOOT are the XIAO's own buttons; they are not on the header, so the carrier can't reach them.

## Strings: 2-wire or 3-wire
**2-wire strings (up to 2):** string 1 on A1/A2, string 2 on B1/B2. One-way strings use `single` mode; anti-parallel
two-way strings use `dual` mode (the H-bridge flips polarity).

**One 3-wire string (two LED groups + common): COM = A1, G1 = B1, G2 = B2** (printed on both sides). DRV8833 bridge
states per input pair (IN1, IN2): 1/0 = OUT1 H OUT2 L; 0/1 = OUT1 L OUT2 H; 1/1 = both L; 0/0 = both off.
- **Common-anode (common is +):** hold A at 1/0 (COM high). Bridge B: G1 only = BIN 0/1, G2 only = 1/0, both = 1/1,
  off = 0/0. **Fully independent**, each group PWM'd by time-slicing those states.
- **Common-cathode (common is −):** hold A at 0/1 (COM low). G1 only = BIN 1/0, G2 only = 0/1; both on needs
  alternation at the PWM rate (each ≤ 50 %). For full independence wire **COM = A2, G1 = A1, G2 = B1**: hold AIN1 = 1
  and PWM AIN2 (low = G1 on), hold BIN1 = 1 and PWM BIN2 (low = G2 on).
- Telling them apart: put a 3 V cell between common and one group wire. If it lights with + on common, it is common-anode.

## Pin map (XIAO ESP32-C6)
| XIAO pin | GPIO | Net | |
|---|---|---|---|
| 1 D0 | GPIO0 | AIN1 | string A PWM |
| 2 D1 | GPIO1 | AIN2 | |
| 3 D2 | GPIO2 (ADC1_CH2) | VBAT_SENSE | `adc`, 12 dB, ×2 |
| 4 D3 | GPIO21 | nSLEEP | |
| 5 D4 | GPIO22 | BIN1 | string B |
| 6 D5 | GPIO23 | BIN2 | |
| 7 D6 | GPIO16 (TX) | STATUS_LED | flickers during the boot log (harmless) |
| 8 D7 | GPIO17 (RX) | BOOST_CTL | **high = boost on, whenever lit (USB or battery)** |
| 9 D8 | GPIO19 | nFAULT | enable the internal pull-up |
| 10 D9 | GPIO20 | SW_SENSE | internal pull-up; **low = switch OFF** |
| 11 D10 | GPIO18 | USB_SENSE | charger PGOOD: **low = on USB** |
| 12 3V3 | | 3V3 | **input from the carrier** (RT9080 via JP1) |
| 13 GND / 14 5V | | GND / XIAO_5V | 5V = USB VBUS, input to the charger only |

None of these are strapping pins (GPIO4/5/8/9/15) or the RF-switch pins (GPIO3/14).

**Firmware rules (v0.2):**
- Boost on (D7 high) at least a few ms before nSLEEP, whenever any string is lit, **in any power mode**.
- Per-output string profile (VM = 4.71 V always): "3xAA" `max_power` 1.0 (stock brightness), "2xAA" (no resistor) capped duty, "5 V USB" 1.0.
- Lights off when SW_SENSE is low. `USB_SENSE` is now active-low (PGOOD).
- Derate brightness below a 3.4 V cell (3V3 is in LDO dropout at 3.0 V with both strings at 100 %).
- RF-switch bias: the XIAO's R21 (10 kΩ to 3V3) burns **330 µA while GPIO3 is held LOW**, sleep included (R22 is
  DNP; the old "165 µA if fitted" note was wrong). In light sleep, set GPIO3 to input so R21 pulls it high and draws 0.

## Soft switch: why not hold the XIAO's EN low
EN (CHIP_PU) is only on the XIAO's underside (TP8), pulled up by R16 10 kΩ, so holding it low costs 330 µA and leaves
the buck and the RF-switch bias running. Q2 cuts the cell instead: ≤ 1 µA, and it also disconnects the charger,
boost, LDO and divider.

## Layout (v0.2)
- **Size:** 55 x 30 mm, 2 layers, 1.6 mm, 1 mm corner radius, 4x M2 holes (one per corner).
- **Placement:**
  - XIAO on the left, USB-C flush with the left edge, sockets at rows y = 7.38 / 22.62 mm (pin 1 = D0 bottom-left,
    pin 14 = 5V top-left, as Seeed's pinout with USB to the left). Pin names printed beside both socket rows.
  - **Stack height:** J1/J2 are female 1x7 2.54 mm sockets (PM2.54-1x7PZZ-H8.5, 8.5 mm body; KiCad PinSocket model).
    The XIAO's own male headers (2.5 mm plastic) sit on top, so the XIAO PCB underside is **11.0 mm** above the
    carrier. From Seeed's model (measured in `renders/board.glb`): XIAO PCB 11.0-12.5 mm, USB-C shell 12.74-15.9 mm
    above the carrier top (centre **14.3 mm**, 8.94 mm wide, centred on the board's y = 15 mm line), its face 1.36 mm
    proud of the carrier's left edge. In 3D, MOD1 carries the XIAO (Seeed STEP, not in the repo: `lib/3d/README.md`) and its two male headers at
    that height; the `-noxiao` renders/GLB drop MOD1 and show only the sockets.
  - Under the XIAO: F1, the RT9080 + JP1 + C13 (next to the 3V3 pin), Q4/R8, sensing, R15.
  - Right of the XIAO: TP10/TP11 (ALT+/ALT−), then the boost (the v0.1 pre-routed loop, moved), the DRV8833.
  - Top edge: J3 (vertical JST-PH at 0°: latch + hold-downs toward the edge, − / + printed under the hold-downs), TH1
    beside it, Q1/Q2, the BQ24072 + its passives. 3D: KiCad (incl. packages3D master) has no B2B-PH-SM4-TB model,
    so renders use the B2B-PH-K (THT twin, same housing family) as a stand-in; its pins poke through the bottom in
    renders only (beside the product name).
  - Mounting: M2 holes H1/H2 at the right corners (3.5 mm in), H3/H4 at the USB-C end corners (2.8 mm in, to clear
    the socket courtyards); H4 mirrors H3 about the board's centre line, so the pattern is symmetric top/bottom.
    TP1 moved out of that corner; the corner's GND stitching via went.
  - Bottom edge: SW1 (lever out, ON left / OFF right), STAT + CHG LEDs. Right edge: the 4-way strip, U5, D4.
  - Bottom side: TP1 on the left edge and TP2-TP9 in a row along the bottom edge, and the pin map / wiring notes.
- **Rules (JLC standard 2-layer):** default track 0.2 mm; Power class (VM, VSYS, VBAT_SW, VBUS_F, 3V3, 3V3_LDO,
  BAT_*, GND, XIAO_5V, BST_SW, outputs) 0.3 mm. Clearance 0.15 mm. Vias 0.6/0.3 mm. Copper to edge 0.3 mm.
  Silkscreen (silk copy): **KiCad's built-in stroke font** for every label (no font dependency), 1.2 mm tall where
  there is room and never under 1.0 mm, 0.15 mm strokes (JLC minimums). Only the product name "String Light Driver"
  is Greybeard, converted to silkscreen polygons by `silk_pcb.py`. The v0.3 prototypes ordered 2026-12-03 still carry the old "Fairy Light Driver" silkscreen (the project was renamed
  after the order; nothing else on the board changed). GND poured on both layers. Reference designators are on the fab layer only (Seeed-style
  clean silkscreen); `schematic.pdf` and the CPL carry them.
- **Routing:** Freerouting 2.1.0 autoroute on both layers (no pour during routing: with the bottom pour in the DSN,
  Freerouting treats B.Cu as a plane and won't use it), boost loop pre-routed, then GND poured on both layers.
  Freerouting's SES lost 11 nets; `route_fix.py` finishes them by hand (2026-12-02): AIN2, AOUT2, BOOST_CTL, CHG_K,
  nFAULT, PWR_G, TS, USB_SENSE, VBUS_F (both gaps). To free U1 pads 15 (AIN2) and 4 (AOUT2) it re-routes VINT, a GND
  link (pad 13 to R10.2), an nSLEEP diagonal and the VM via beside D4. No parts moved.
  - Long ways round (the centre is walled on both layers): **PWR_G** runs left of J1 and along the bottom edge to SW1;
    **CHG_K** and **VBUS_F** (to R16/D3) go along y = 123 on B and up the right edge past J4/J5 to U3; **BOOST_CTL**
    takes 3 via hops from U2 to J2.1. All are slow/static signals or the 1 mA CHG LED, so length doesn't matter.
  - Signal tracks 0.2-0.25 mm; VBUS_F (LED feed + U3 IN hop) and AOUT2 0.3 mm; the moved VM link 0.5 mm; vias 0.6/0.3.
  - **XIAO antenna keep-out (2026-12-02, partial):** rule area `XIAO antenna keepout`, x 119.3-123.0, y 104.05-125.95
    (the XIAO's last ~1.8 mm, where the ceramic antenna and its L5/C27/C28 match sit in Seeed's model, over the full
    XIAO width, + 2 mm past its end and sides; starts just clear of the J1/J2 pin-7 pads). It bans **copper pour on both
    layers** only: both GND planes are gone from under the antenna. **Tracks still cross it** (12 nets: BAT_P, BIN1/2,
    BOOST_CTL, GND to TP11, PWR_G, STATUS_LED, SW_SENSE, VBAT_SW, VM, VSYS, nSLEEP) and TP10/TP11 + R7 pads sit in
    the margin. The antenna end faces the board centre, so every XIAO-to-DRV8833/charger net has to pass it; the only
    ways round are 4 mm strips above (J3's mounting pads) and below (LEDs, TPs). A full no-tracks/no-vias keep-out
    needs a placement change (e.g. XIAO on the short axis, or the drivers moved to the XIAO's sides) and a re-route.
    Mitigation: the XIAO sits on 8.5 mm sockets, so its antenna is ~11 mm above this copper, not on it.
  - **Antenna-edge re-layout attempt (2026-12-02, WIP, not adopted):** `wip-antenna-edge/` holds a Seeed-style
    placement: board 21 x 60 mm (XIAO length), USB-C flush left, antenna end flush right, full rule-area keep-out
    (no tracks/vias/pours, both layers) x 19.3-21.5 over the XIAO width + 2 mm; everything else below the XIAO or
    under its middle; J3 on the right edge, SW1 lever out the right edge, 4-way strip on the bottom edge, TPs in a
    bottom-side column on the left edge, R8 kept under the XIAO, C5/R3 moved left of U1. Power trunks are hand-routed
    (`TRUNKS` in its `route_fix.py`, 0.4-0.6 mm, DRC clean on their own). **Blocked:** Freerouting 2.1 then stalls at
    14-21 unrouted (226 passes, `freerouting-226pass.ses`), and the SES import loses more; the 21 mm width leaves too
    few channels round U1/U3. Next: grow to ~21 x 66-70 mm (or 25-26 mm wide with the XIAO overhanging the edge)
    and hand-route the DRV8833 fan-out (outputs on F, AIN/BIN on B) before any autorouting. The board files at the
    top level are still the 55 x 30 v0.2 (pour-only keep-out), DRC clean.

## DRC
`kicad-cli pcb drc --severity-all --schematic-parity` (JLC rules) on 2026-12-02 on the v0.3 board of record (after `isen_h4.py`): **clean: 0 violations,
0 unconnected, 0 footprint errors, no warnings** (`drc.rpt`). GND has no isolated pour islands (island removal on; every
GND pad connected). Fab files are in `fab/`: `string-light-driver-gerbers.zip` (Gerbers + Excellon), `-bom.csv`, `-cpl.csv`
(KiCad rotations: check them in JLC's placement preview).
- History: Freerouting 2.1.0's SES writer dropped whole nets on this board (no `(net ...)` block for them, 3 runs);
  the best run (`route/string-light-driver.ses`) lost 11, now finished by `route_fix.py`.

## Cost (JLC, qty 100, LCSC prices 2026-12-02)
- 47 BOM parts on 33 lines: **US$3.11 per board** in parts (`bom.csv`). Biggest: BQ24072 $0.67, DRV8833 $0.65, TPS61023 $0.22.
- R17/R18 (C912570, 0.68 Ω 0805 250 mW) are extended: JLC has no basic 0.68 Ω. 1,850 in stock on LCSC 2026-12-02; fallback with the same footprint: Uniroyal 0805W8F680LT5E C47389 (125 mW, ~40k stock; 85 mW worst case). R11/R12 (C25790/C36871) are JLC preferred (no feeder fee).
- D4 is the JLC preferred SMF5.0A (C19077497, same 5 V / 9.2 V clamp / 200 W, SOD-123FL): no feeder fee.
- 13 extended part types (D3, F1, J3, L1, R13, R17/R18, SW1, TH1, U1-U5) add about $3 each per order in feeder fees:
  about **$0.39 per board at 100**, so about $3.50. Checked 2026-12-03: JLC has no basic or preferred 0603 green LED,
  1206 PTC, 3x3 mm 1 µH power inductor, 0402 1.8 kΩ, 0.68 Ω 0805 or 0402 10 k NTC, so those stay.
- The THT parts (2 sockets, 2 terminals) need JLC THT assembly or hand soldering.
- Stock checked on LCSC 2026-12-02: BQ24072RGTR C140288 2,749; RT9080-33GJ5 C841192 19,895; SRV05-4 C2972082 4,960;
  TPS61023 22,680; DRV8833 35,396. Same-footprint fallback for the charger: BQ24073RGTR C15220 (7,262).

## ERC
**0 errors, 0 warnings** (v0.3: AISEN/BISEN now have their own nets through R17/R18, so the old GND-tie waivers are
gone). The RT9080 uses KiCad's generic 5-pin LDO symbol (`AP2204K-1.5`: same pinout VIN GND EN NC
VOUT); value, footprint and LCSC are the RT9080's.

## Open questions
1. **Bench test before ordering** (`REVIEW.md`, 30 min, bare XIAO + bench supply): 3.30 V into pin 12 with USB
   unplugged, then 20 USB plug/unplug cycles, then 3.1 V. If it fails, the board still works via the JP1 fallback.
2. **Input current:** USB500 (475 mA) keeps any USB port happy but leaves only 50-95 mA of charge with both strings at
   100 %. ILIM mode (about 1 A) needs EN1 low and EN2 high: a bodge (lift EN2 off GND, tie EN1 to GND).
3. **JST polarity:** pin 1 −, pin 2 +. Meter your cells (Q1 makes a wrong cell harmless, it just won't work).
4. **Switch part:** MSK12C02 (SMD, JLC-assembled); the case cut-out must follow it. Check pin pitch in JLC's preview.
5. **Layout review:** autorouted; a hand pass on the BQ24072 VSYS/BAT copper and the boost loop is recommended.
