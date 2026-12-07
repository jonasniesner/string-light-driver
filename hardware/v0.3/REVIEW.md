# String Light Driver: power and wiring review (2026-12-02)

> **Archived.** This is a review of the **v0.2** carrier (which became v0.3), kept for history. It does not describe
> v0.4: for the current board see [`../review/README.md`](../review/README.md) and [`../SPEC.md`](../SPEC.md). Like the
> v0.4 review, it was written by an AI model, not a qualified engineer, and has not been checked by a human.

A review of the v0.2 carrier (`DESIGN.md`, `sim/SIM.md`, `bom.csv`, schematic), written as the review a Seeed product team would give.

**Status (2026-12-02): architecture C approved and implemented** in the KiCad project (still called v0.2 on the silkscreen; `DESIGN.md` describes it). All eleven changes below are in, plus: a reverse-polarity FET kept as Q1, SRV05-4 ESD on the four string terminals, the JP1 solder jumper (3V3 injection, closed by default) and the TP10/TP11 "ALT+/ALT−" pads for the BAT-pad fallback, and Seeed-style silkscreen. The bench test below was not done (no bench available): the design relies on Seeed's Expansion Board precedent, with JP1/TP10/TP11 as the way out. Sim results for the new power path are in `sim/SIM.md` (sections 1, 1a-1c). Layout: placed and DRC-clean for placement, but 11 nets are still unrouted (a Freerouting 2.1.0 session-export bug, `DESIGN.md` "DRC"), so no Gerbers yet.

## Executive summary
**Recommendation: architecture C, the "XIAO Expansion Board pattern".**
- The XIAO stays socketed, and the pogo pins and the XIAO's BAT pads are no longer used.
- The XIAO's 5V pin (raw VBUS) feeds a **carrier power-path charger** (TI BQ24072, 500 mA).
- The charger's system rail `VSYS` feeds **both** loads:
  - the **TPS61023 boost → VM**, always, on USB and on battery;
  - a **2 µA RT9080 3.3 V LDO → the XIAO's 3V3 pin**.

Why:
1. **It is Seeed's own pattern.** The XIAO Expansion Board does exactly this: XIAO 5V pin → ETA6003 power-path charger → VSYS → ETA3410 buck → `SYS_3V3`, which goes to the XIAO's 3V3 pin (verified in Seeed's Eagle netlist).
2. **No underside contacts at all.** Every connection goes through the 14 header pins, so the pogo mechanics, the 11.0 mm stack-height bet and the "XIAO lifted by spring preload" risk all go away.
3. **One VM source in every mode.** That removes D1/Q5 and the BOOST_EN sequencing, gives the same brightness on USB and on battery (one `max_power`), and stops the strings blinking on unplug.
4. **About 4x faster, safer charging.** Charging rises from 120 mA (about 17 h for 2000 mAh) to about 500 mA (about 4.5 h). The charger adds DPPM (USB powers the lights and the charger takes what is left), NTC cold/hot inhibit, safety timers and 6.6 V OVP.
5. **USB-correct.** The charger's input FET blocks reverse current, so VBUS on the XIAO's USB-C is never driven from the battery. The 3V3 back-feed into the XIAO is benign: checked against Seeed's netlist below, but it **must be bench-verified (30 min, bare XIAO + bench supply) before ordering**.

If this ever goes to volume (JLC placing the XIAO), switch to **E1, the EE04 pattern**: XIAO soldered as a castellated SMD, carrier charger, cell → P-FET → XIAO BAT pad. That is Seeed's 2025 product practice.

## What the XIAO ESP32-C6 actually has (verified from Seeed's v1.0 KiCad netlist)
Source: `XIAO ESP32 C6_v1.0_SCH&PCB_260114`, sheet 03 Power and sheet 04, from the [XIAO C6 wiki](https://wiki.seeedstudio.com/xiao_esp32c6_getting_started/) resources. The netlist was exported with `kicad-cli`.

| Net | Connections | Meaning for the carrier |
|---|---|---|
| `VBUS` = header pin 14 "5V" | USB-C VBUS, ESD D2, **D3 LNZ8F5V6 zener → Q2 LN237 N-FET crowbar** (OVP), R9 100 kΩ to GND, charger U3 VIN, D1 anode, R11 + CHG LED | The 5V pin is raw VBUS with no diode, as stated by Seeed. Anything that drives it drives the USB connector. |
| `+5V` (internal) | D1 LMBR4010 cathode, Q1 LP0404 **source**, buck U1 VIN **and EN** | Q1's drain is on VBAT, so its body diode conducts VBAT → +5V. The buck enables whenever +5V > UVLO (1.76 V). |
| `VBAT` | Q1 drain, SGM40567 BAT, TP9 (underside pad), 1 µF | Charger: R10 200 kΩ, "ICharge = 24000/200K = 120 mA". |
| `+3V3` = header pin 12 | buck U1 = **SGM6029** VOS, L1 0.47 µH → SW, ESP32-C6, pull-ups | The buck is synchronous with 2.3 µA Iq, 100 % duty capable, and has an output discharge only when disabled ([datasheet](https://www.sg-micro.com/rect/assets/3323f5dc-718f-4b81-b820-398ddb702989/SGM6029.pdf)). |
| `GPIO3` (RF-switch power) | **R21 10 kΩ to +3V3 (fitted)**, R22 to GND (**DNP**), Q3 LP0404 gate | **New finding:** holding GPIO3 LOW (RF switch on) burns **330 µA** through R21 for as long as the pin is low, sleep included. `DESIGN.md`'s "R21/R22 165 µA if fitted" is wrong: R22 is DNP and the real cost is 330 µA. |

**3V3 injection, checked.**
- When the carrier drives the 3V3 pin with USB absent, current back-flows from 3V3 → L1 → the SGM6029 high-side body diode → `+5V`, so +5V sits at about 2.9-3.3 V.
- The buck enables (EN = VIN). Its output is already in regulation, so it idles in PSM (2.3 µA) or, in 100 % mode, connects +5V to 3V3.
- **D1 blocks VBUS**, so the USB connector stays dead.
- Q1 (gate = VBUS = 0 V via R9) turns on and lifts the empty BAT pad to about 3.3 V. The SGM40567 then sees BAT at 3.3 V with VIN = 0. Its leakage is unspecified here, but expected to be about 1 µA.
- With USB present, both the XIAO buck and the carrier LDO regulate 3V3. The LDO input (VSYS ≥ 3.4 V) is above its output, so there is no reverse current, and whichever regulator sits higher carries the load.
- Seeed ships this paralleling on the Expansion Board.
- Forum caveats: Seeed staff warn against putting a **raw LiPo** on 3V3. A regulated 3.3 V source needs enough bulk capacitance for radio bursts ([forum 1](https://forum.seeedstudio.com/t/3v3-pin-vs-bat-pad-on-esp32c6-xiao/284141), [forum 2](https://forum.seeedstudio.com/t/back-power-through-the-3-3v-pin/280214)).

## Reference designs examined
| Design | Power path | Source |
|---|---|---|
| Adafruit Feather RP2040 | MCP73831 from VBUS (R_PROG 5.1 k ≈ 200 mA); **MBR0540 Schottky VBUS→VSYS + DMG3415 P-FET VBAT→VSYS, gate = VBUS**; RT9080/AP2112 LDO | [Eagle sch](https://github.com/adafruit/Adafruit-Feather-RP2040-PCB), [power page](https://learn.adafruit.com/adafruit-feather-rp2040-pico/power-management) |
| Adafruit Feather ESP32-C6 | Same: MCP73831 (5.1 k), MBR540 + DMG3415U, AP2112/RT9080; second LDO for STEMMA/NeoPixel (GPIO-switched); MAX17048 gauge | [Eagle sch](https://github.com/adafruit/Adafruit-ESP32-C6-Feather-PCB), [power page](https://learn.adafruit.com/adafruit-esp32-c6-feather/power-management) |
| SparkFun Thing Plus ESP32-C6 | Same again: MCP73831 (4.7 k ≈ 213 mA), Schottky + P-FET load share, RT9080-33, MAX17048 | [Eagle sch](https://github.com/sparkfun/SparkFun_Thing_Plus_ESP32_C6) |
| XIAO ESP32-C6 itself | The same Feather pattern, shrunk: LMBR4010 + LP0404 load share, SGM40567 120 mA, SGM6029 buck | above |
| **Seeed XIAO Expansion Board (2020)** | **XIAO 5V pin → ETA6003 power-path charger (460 mA) → VSYS → ETA3410 buck → `SYS_3V3` → XIAO 3V3 pin**; ETA1038 5 V boost for servo/Grove | [sch PDF](https://files.seeedstudio.com/wiki/Seeeduino-XIAO-Expansion-Board/document/Seeeduino%20XIAO%20Expansion%20board_v1.0_SCH_200824.pdf), [Eagle .sch](https://files.seeedstudio.com/wiki/Seeeduino-XIAO-Expansion-Board/document/Seeeduino%20XIAO%20Expansion%20board_v1.0_200824.sch) (netlist parsed) |
| Seeed LED Driver Board for XIAO (2025) | 12 V jack → SS34 reverse diode → SMF12CA TVS → CJ3407 P-FET switch → TPS563201 buck to EXT_5V (5.05 V) → **B5817WS Schottky → XIAO 5V pin** (diode-OR with USB). PTC 1206L200 on the strip | [sch PDF](https://files.seeedstudio.com/wiki/LED_Driver_Board_for_XIAO/LED_Driver_Board_for_Seeed_Studio_XIAO_SCH_PDF_20250417.pdf) |
| **Seeed XIAO ePaper EE04 v1.2 (Oct 2025)** | XIAO S3 Plus **soldered as castellated SMD**. XIAO VBUS → **2 A fuse + SMF5.0CA + TVS0500 + TPD1E10B06 ESD** → SY6974B NVDC switching charger (I²C, NTC on board, ship mode). JST 2.0 cell → CJ3407 (switch + Q4) → VBAT → **CJ3407 Q6 → XIAO BAT pad, gate pulled up by VBUS (off on USB)**. ETA3410 buck + TPS22916 load switches for peripherals; battery ADC divider gated by a TPS22916 | [sch PDF](https://files.seeedstudio.com/wiki/Epaper/EE04/XIAO_ePaper_Display_Board_EE04_SCH_V1.2.pdf), [KiCad zip](https://files.seeedstudio.com/wiki/Epaper/EE04/XIAO_ePaper_Display_Board_EE04_V1.2_SCH&PCB.zip) (netlist parsed) |
| Power-bank SoCs (IP5306 etc.) | Charger + 5 V boost + fuel LEDs in one chip, but the **boost auto-shuts off below about 45-50 mA after about 30 s** (an M5Stack register lengthens the timer to 64 s, but it can't be disabled on common variants) | [M5ez #99](https://github.com/M5ez/M5ez/issues/99), [done.land](https://done.land/components/power/powersupplies/battery/chargers/charge-discharge/ip5306/) |

Seeed uses two patterns:
- **Socketed accessories** (Expansion Board) feed the XIAO's **3V3** from their own charger + regulator.
- **Embedded products** (EE04) solder the XIAO down and feed its **BAT pad**, switching the XIAO's own charger out on USB.
- Seeed uses the diode-into-5V-pin approach only where a mains adapter is the source (LED Driver Board). That accepts driving VBUS when USB is unplugged.

## Comparison
Costs are the change vs the v0.2 BOM (US$2.61 per board @100, JLC). Idle is **carrier + XIAO board parts only**, with the switch ON and the lights off. The ESP32-C6 itself is the same for every option (see the idle budget below).

| | A: v0.2 as-is (pogo → BAT pads, XIAO charger) | B1: wires to BAT pads | B2: XIAO as castellated SMD, BAT pads reflowed | **C: carrier charger from 5V pin, LDO → XIAO 3V3** | D: carrier's own USB-C + Feather path | E1: EE04 pattern (SMD XIAO, charger, P-FET → BAT pad) | E2: power-bank SoC (IP5306) | F: diode into 5V pin (LED-driver style) |
|---|---|---|---|---|---|---|---|---|
| Parts / cost Δ @100 | baseline (36 parts, $2.61) | −2 pogo (−$0.29), + hand labour | −2 pogo, −2 sockets (−$0.52); XIAO must be placed by JLC (consigned) or hot-plate | −pogo, −D1/Q5/R5/R6/R9/C9; +BQ24072, RT9080, NTC, PTC, TVS, LED: **≈ +$0.75 → ≈ $3.35** | C + USB-C receptacle, CC resistors, ESD: ≈ +$1.0 | B2 + BQ24072 + 1 P-FET: ≈ +$0.4 | +IP5306 ≈ $0.25, −boost | +5 V boost always on, diode |
| Idle, lights off | ≈ 5 µA | ≈ 5 µA | ≈ 5 µA | **≈ 12 µA** (BQ 4.3 + LDO 2 + XIAO buck 2.3 + divider 1.9 + leakage) | ≈ 12 µA | ≈ 10 µA | n/a: the output **switches off** at light load, killing a sleepy device, or a keep-alive load ≥ 45 mA is needed | ≈ 30-80 µA (boost Iq + double conversion + R9 100 kΩ on VBUS) |
| Charge rate | 120 mA (≈ 17 h / 2 Ah) | 120 mA | 120 mA | **≈ 500 mA (≈ 4.5 h)**, DPPM | 500 mA+ | 500 mA | 1-2 A | 120 mA |
| Safety | No NTC; XIAO charger only | as A | as A | **NTC cold/hot inhibit, timers, 6.6 V OVP, thermal regulation**, reverse-polarity FET kept | as C | as C | Good charger; no NTC on cheap variants | as A |
| Assembly / UX | Pogo gap must be measured; XIAO removable | Fiddly soldering under the module; fragile | Not removable; underside pads need reflow; antenna keep-out under the module | **Removable XIAO; one USB port; all JLC SMD** | Two USB-C ports: users plug the "wrong" one | Not removable | Simple | Simple |
| Robustness | Pogo fretting, spring preload lifts the XIAO, contamination | Wire fatigue | Excellent | **Excellent** (header pins only) | Good | Excellent | Shutdown behaviour | Good |
| USB / regulatory | OK | OK | OK | **OK**: charger blocks reverse; VBUS never driven | Both plugged: two sinks, no back-feed if each port only feeds its charger/diode; more ESD surface | OK | OK | **Drives VBUS on the XIAO's USB-C when unplugged** (sink sourcing VBUS: non-compliant, can back-power a hub) |
| Firmware impact | BOOST_CTL/nSLEEP sequencing, 2 `max_power` values, unplug blink | as A | as A | **Simpler**: boost whenever lit, one `max_power`; `USB_SENSE` becomes PGOOD (active-low) | as C | as C | Keep-alive hacks | Charger LED confusion on the XIAO |

**Verdict.**
- **C** for this board.
- **E1** for a volume product.
- **A** works, but carries the three things a Seeed reviewer would bounce: pogo mechanics, the 17 h charge, and two VM sources.
- **D** adds a port with no benefit, because the XIAO's USB-C already carries VBUS to the carrier.
- **E2 and F are rejected.**

## Recommended block diagram (C)
```
 XIAO USB-C ──VBUS── XIAO pin 14 "5V" ──F1 PTC 0.75 A──┬──────────────► Q4 2N7002 (USB forces Q2 on, as v0.2)
 (flash + charge)                                       │
                                                        ▼ IN (EN1=H, EN2=L → USB500; OVP 6.6 V)
 JST-PH ─► Q1 AO3401A ─► Q2 AO3401A ─VBAT_SW─► BAT ┌──────────────┐ OUT = VSYS (VBAT+225 mV, ≥3.4 V, ≤4.47 V)
 (1S LiPo) (rev. pol.)  (soft switch,              │  U3 BQ24072  │──────┬─────────────┬───────────────┐
                         SW1 or USB)               │ ISET 1.8 k   │      │             │               │
 NTC 10 k (on board, by the JST) ── TS ────────────│ TMR open     │      ▼             ▼               ▼
                     PGOOD ─► XIAO D10 (USB_SENSE, │ CHG ─► LED   │  U2 TPS61023    U4 RT9080-33   VBAT_SENSE
                              active low)          └──────────────┘  boost → VM     LDO → 3V3      2×1 MΩ → D2
                                                                     4.95 V         (10 µF at pin)
                                                                       │ EN = D7      │
                                                                       ▼              ▼
                                                                  U1 DRV8833     XIAO pin 12 "3V3"
                                                                  VM + SMF5.0A   (XIAO buck back-fed via
                                                                  TVS → A1 A2 B1 B2   body diode; D1 blocks VBUS)
```

## Concrete part picks
| Function | Part | LCSC | Notes |
|---|---|---|---|
| Power-path charger | **TI BQ24072RGTR** (QFN-16 3x3) | **C140288** | OUT = VBAT + 225 mV, so VSYS ≤ 4.47 V: the boost always regulates. TI's standard USB power-path charger (Adafruit's power-path charger breakout uses the BQ24074 sibling). ICHG = 890 AΩ / R_ISET: **1.8 kΩ → 494 mA** (use 3.6 kΩ for cells < 1000 mAh). EN1 = IN (high), EN2 = GND → USB500. TD = GND. TMR open = default timers. CE = GND. IBAT(PDWN) 4.3 µA typ / 6.5 max ([datasheet](https://www.ti.com/lit/ds/symlink/bq24072.pdf)). Alternative with the same footprint: BQ24073RGTR **C15220** (fixed 4.4 V OUT). |
| 3.3 V for the XIAO | **Richtek RT9080-33GJ5** (TSOT-23-5) | **C841192** | 600 mA, ≈ 2 µA Iq; the LDO Adafruit and SparkFun use. 1 µF in, 1 µF + **10 µF at the XIAO 3V3 pin**. Dropout ≈ 0.36 V @ 600 mA: below about a 3.5 V cell the rail tracks VBAT down (the C6 is fine to 3.0 V). |
| Boost (keep) | TPS61023DRLR | C919459 | Keep at 4.95 V and one `max_power` ≈ 0.79 for 4.5 V strings. Its input is now VSYS. |
| H-bridge (keep) | DRV8833PWPR | C50506 | Built-in OCP + TSD covers a shorted string; report nFAULT to HA. |
| Rev. polarity + soft switch (keep) | AO3401A ×2, 2N7002 | C15127, C8545 | Now carries charge current (≤ 0.5 A) as well as load: ≈ 70 mΩ each, fine. |
| VBUS input fuse | PTC 1206L075 (0.75 A hold) | C7542951 | Covers a carrier fault upstream of the charger's limit. The XIAO's own VBUS crowbar (D3/Q2) is the OVP backstop. |
| VM / string ESD | SMF5.0A on VM | C19077497 | String ESD goes through the DRV8833 body diodes into VM, and this TVS plus 20 µF absorbs it. VM = 0 V when off, so there is no idle leakage. |
| NTC | NCP15XH103F03RC (0402, 10 k, B 3380) | C77131 | Placed beside the JST/cell, the EE04 approach. BQ TS window is about 0-50 °C: **no charging in a cold garden**, which matters for outdoor Christmas lights. |
| Charge LED | KT-0603G green + 1 k | C12624 | On BQ CHG (the XIAO's own CHG LED will just blink for 30 s on plug-in: say so in the docs). |
| Battery connector (keep) | JST S2B-PH-SM4-TB | C295747 | Silkscreen **+ / −** next to the pins. Keep Q1 (JST polarity is not standardised). |

## Idle current budget (lights off, switch ON, Zigbee SED, 3.8 V cell)
| Item | Typ | Source |
|---|---|---|
| BQ24072 sleep (no input) | 4.3 µA | datasheet (6.5 max) |
| RT9080 Iq | ≈ 2 µA | Richtek |
| XIAO SGM6029 (back-fed, PSM) | 2.3 µA | datasheet |
| SGM40567 BAT leakage, VIN = 0 | ≈ 1 µA | estimate: **measure** |
| VBAT divider 2 × 1 MΩ | 1.9 µA | |
| Q1/Q2, TPS61023 (0.1 µA), DRV8833 (VM = 0), PGOOD/CHG (open) | < 1 µA | |
| **Carrier + XIAO board** | **≈ 12 µA** | |
| XIAO R21 (GPIO3 held LOW for the RF switch) | **330 µA** | Seeed netlist. **Firmware fix:** in light sleep set GPIO3 to input (`gpio_sleep_sel_en` + sleep direction input) so R21 pulls it high and draws 0. Today `main.c` disables the sleep select for this pin. |
| ESP32-C6 light-sleep floor | tens to 100s of µA | Seeed quotes 3.1 mA for the XIAO in light sleep (wiki), which includes R21. **Measure.** |
| SED poll every 1 s (wake + TX data request + RX) | ≈ 100-400 µA | Estimate: about 5 ms at 20-80 mA per poll. Scales with 1/poll period. |

**Totals.**
- **Today: about 0.5-0.8 mA.** That is about 15 mAh/day, or about 4-5 months on 2000 mAh.
- **With the GPIO3 fix and a 5 s off-poll: about 60-120 µA.**

"Tens of µA" is set by the firmware, not the carrier. Below about 70 µA, the LiPo's own self-discharge (about 3 %/month ≈ 2 mAh/day) dominates anyway. Switch OFF stays at ≤ 1 µA (Q2 open).

## Changes vs v0.2 (the current layout; v0.1 was the pre-boost schematic)
1. **Delete:** P1/P2 pogo pins, D1 RB160M-40, Q5, R5/R6 (USB divider), R9/C9 (boost delay). The XIAO 5V pin no longer touches VM.
2. **Add U3 BQ24072** between `VBAT_SW` (after Q2) and a new `VSYS` rail: ISET 1.8 k, TMR open, TD/CE/EN2 to GND, EN1 to IN, IN 1 µF, OUT 4.7 µF + 10 µF, BAT 4.7 µF. The thermal pad goes to GND with vias, because it dissipates up to about 0.65 W at 500 mA from 5 V.
3. **Add U4 RT9080-33** from VSYS to **XIAO pin 12 (3V3)**, with 10 µF at the pin. Rename the net `3V3_SYS` and update the pin-map row ("3V3: input from carrier").
4. **Boost input = VSYS**, `BOOST_EN` = D7 + 100 kΩ pull-down only. Firmware: boost on whenever lit, in any power mode; one `max_power`.
5. **D10 USB_SENSE = BQ PGOOD** (open drain, 100 kΩ pull-up to 3V3, **low = USB present**). Q4 still forces Q2 on from VBUS, so OFF + USB still charges.
6. **Safety:** F1 PTC on the 5V-pin input, SMF5.0A on VM, NTC by the cell, green CHG LED, **polarity silkscreen** at the JST.
7. **Test points:** VBUS, VSYS, VBAT_SW, 3V3, VM, GND, BOOST_SW, plus TX/RX/EN/BOOT pads for bring-up.
8. **2 x M2 mounting holes** (accept about +4 mm). Seeed would not ship a board held only by its terminal block and a socket.
9. **Silkscreen:** string map (A1 A2 B1 B2, 3-wire COM/G1/G2), cell polarity, "Charge via XIAO USB-C", and the switch's ON/OFF direction.
10. Optional Seeed touch: a Grove 4-pin footprint (DNP), only if a pin frees up (for example, a dusk sensor). Today all 11 GPIOs are used, so skip it.
11. **Correct `DESIGN.md`'s EN-pin note:** RF-switch bias is R21 only, 330 µA while GPIO3 is low (R22 is DNP).

## Risks and what must be bench-verified
**Before ordering (bare XIAO C6 + bench supply, about 30 min):**
1. Feed 3.30 V into pin 12 with USB unplugged and nothing on BAT. Expect:
   - current = ESP draw + under 10 µA extra;
   - +5V node (D1 cathode / C1) about 3 V;
   - BAT pad about 3.3 V;
   - **0 V on VBUS.**
2. With 3.30 V applied, plug and unplug USB 20 times. Watch 3V3 on a scope: no reset, no overshoot above 3.6 V.
3. Repeat at 3.1 V (low-cell dropout) and confirm boot and Zigbee TX.

**On first boards:**
4. BQ24072 thermal at 500 mA charge with the lights on in a closed case. TJ(REG) 125 °C will throttle, but check the case temperature.
5. Unplug transient: VSYS must ride through on the cell (BQ supplement mode). Confirm no ESP reset and no string blink.
6. Idle current with a µCurrent/PPK2, switch ON, lights off. Check before and after the GPIO3 sleep fix.
7. NTC: cold-spray the thermistor and confirm charging pauses.

**Residual risks:**
- 3V3 paralleling with the XIAO's own buck while on USB. It is Seeed precedent, but on a different XIAO (the SAMD21 had an LDO, not a buck).
- The BQ24072 QFN pad needs good paste (JLC handles it).
- The layout is a redo of the power section in any case. v0.2 still has 2 unrouted nets, and the boost loop is autorouted.

## Will it work first time?
- **Electrically: probably yes.**
  - Every block in C is a stock, widely shipped circuit: the BQ2407x path (TI reference), RT9080 (Adafruit/SparkFun), and the TPS61023 + DRV8833 already simulated in `sim/`.
  - The one unusual item, 3V3 back-feed into the XIAO's SGM6029, is checked against Seeed's netlist, and the bench test above can prove it before spending anything.
- **Realistically: about a 75 % chance the first spin needs no bodge.**
  - The most likely bodges are ISET/thermal tuning and a test-point or footprint slip in the re-done power layout, not the architecture.
- **For comparison, v0.2 (A):**
  - Its electronics are fine.
  - Its biggest first-spin risk is mechanical: the pogo gap is assumed (8.5 mm socket + 2.5 mm spacer) and has not been measured, and the spring preload works against the socket friction.
  - Even when it works, it ships the 17 h charge and the two-VM-source behaviour.
