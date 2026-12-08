# Seeed XIAO nRF54LM20A V1.0: what's inside (from Seeed's own KiCad files)

Source: Seeed wiki downloads (schematic PDF and the `V1.0_SCH&PCB_260508` KiCad zip), fetched 2026-12-07.
Licence: CC BY-SA 4.0. For local reference only: don't commit this to the public repo unless the
licence terms (attribution, share-alike) are met. `seeed-netlist.txt` was exported from the KiCad schematic with kicad-cli.

## Power tree
```
USB-C VBUS (TYPEC_5V) ─ U6 TPS22916 load switch ─ VBUS (header pin 14) ─ nPM1300 VBUS
                                                                          │ charger + power path
Cell ── TP9 (BAT+ pad) ── nPM1300 VBAT ◄───────────────────────────────────┤
                                                                          ▼
                                     VSYS (NOT exposed) ─┬─ nPM1300 BUCK2 (VOUT2, "200 mA", set to 3.3 V) ─ VSYS_3V3 ─ nRF54, flash, RGB LED, SAMD11 (via U3 switch)
                                                         ├─ TPS628438 buck (EN tied to VSYS, always on) ─ 3V3_OUT (header pin 12)
                                                         └─ nPM1300 LDO1/LSW1 ─ IMU & mic 3V3 (Sense parts)
```

## nPM1300 (U2) pin usage
| Pin | Use on the XIAO | Reachable from a carrier? |
|---|---|---|
| VBAT | cell, TP9 underside pad | yes (pad 40) |
| VBUS | from the USB-C via TPS22916 | yes (header pin 14) |
| VSYS | buck input, TPS628438, LDO1 | **no** |
| BUCK1 (SW1/VOUT1) | **unused** (VSET1 = 0 R; block diagram says "do not use VOUT1") | no |
| BUCK2 (VOUT2) | 3.3 V SoC rail | no |
| LDO1/LSW1 | IMU/mic supply | no |
| LDO2/LSW2 | **unused** | no |
| NTC | **fixed 10 k to GND (R6)**: no real thermistor | no |
| SHPHLD | TP21 underside pad | yes (pad 43) |
| GPIO0 / GPIO1 | to nRF54 P1.25 / P1.26 | no (internal only) |
| GPIO2 / GPIO3 | unused | no |
| LED0 / LED2 | unused | no |
| LED1 | red charge LED D2 | no |
| TWI | nRF54 P1.17/P1.18, 4.7 k pull-ups | no |

## Other blocks
- **nRF54LM20A**: 32 MHz + 32.768 kHz crystals, 8 MB QSPI flash (PY25Q64), RGB user LED (P1.22-24),
  user button (P0.09), reset button, NFC pads. Its native USB D+/D- is **not connected**. R23 (VBUS sense) is DNP.
- **ATSAMD11** USB bridge: USB-C data goes to it (SWD programmer + UART bridge to the nRF54 through a level-shifting buffer).
  It's powered from VSYS_3V3 through its own TPS22916 (U3), enabled by USB VBUS.
- **RF**: matching network to the **IPEX4 connector only**; no chip antenna.
- **IMU (LSM6DS3TR-C) + PDM mic**: in the schematic, presumably only fitted on the Sense variant.
- SHPHLD has **no external pull-up** on the module.

## What this means for the carrier
- Reusable through pads: charger and power path (VBUS → cell), ship mode (SHPHLD), the 3V3_OUT buck, 5V/VBUS, and
  nPM1300 fuel gauging of the **battery current that passes through the nPM1300**.
- Not reusable: VSYS, BUCK1, LDO2, the nPM1300 GPIOs/LEDs, and its NTC input. The NTC is hard-wired to a fixed
  10 k, so temperature-qualified (JEITA) charging is effectively disabled unless firmware turns NTC off/handles it.
- Hence v0.4's carrier NTC, and the boost on the cell node with its own shunt.

## Caution: there is a V2.0 module (found 2026-12-07 in Darren's board files)
`firmware/zigbee-nrf/boards/seeed/xiao_nrf54lm20a/xiao_nrf54lm20a_nrf54lm20a_cpuapp_2_0_0.overlay` describes V2.0
hardware that differs from the V1.0 schematic above: the SAMD11 USB debugger is gone (native nRF54 USB instead),
128 Mbit flash, LSM6DSV16X IMU, **nPM1300 LDO2 is brought out on a back pad**, and a BTN back pad (P0.09).
The back-pad layout may therefore differ from Darren's V1.0-based footprint: get Seeed's V2.0 files before layout.

## nPM1300 button / PMIC interrupt (checked against Zephyr main + Nordic PS)
- Board DT sets no `host-int-gpios` / `pmic-int-pin`, so no PMIC events reach firmware today. Inside the module
  nPM1300 GPIO0 -> P1.25 and GPIO1 -> P1.26, so `host-int-gpios = <&gpio1 25 GPIO_ACTIVE_HIGH>; pmic-int-pin = <0>;`
  should enable NPM13XX_EVENT_SHIPHOLD_PRESS/RELEASE (driver has no polling fallback).
- `ship-to-active-time-ms`: 16/32/64/96/304/608/1008/3008, default 96 (register SHPHLDCONFIG).
- `long-press-reset`: "one-button" (default) / "disabled" / "two-button" (register LPRESETCONFIG).
- Long-press hold time tRESETBUT: no number found in the PS pages read; measure on hardware.

## V2.0 web check (2026-12-07)
- Source: Seeed-Studio/platform-seeedboards PR #89 (merged 2026-10-19), design note
  `.agents/notes/proposed/2026-09-11-xiao-nrf54lm20a-v2-board-revision.md`: V2.0 is an ECN on the SAME SKU
  (100023651) that reuses the XIAO nRF54LM20B PCB with the nRF54LM20A: SAMD11 removed (native USB CDC, VID:PID
  2886:8068), PY25Q128HA flash, MCUboot factory loader. Hardware tests "not performed until V2 prototypes are available".
- 2026-11-30 commits: V2 (and late V1 batches) use the LSM6DSV16X IMU ("mixed-stock late batch").
- No V2.0 / nRF54LM20B schematic or KiCad files found: Seeed wiki lists only the V1.0 files; guessed file-server URLs 403.
  Product page and product PDF (updated 2026-11-27) show no hardware revision.
- Consequence: what ships under the SKU may be V1.0 or V2.0; V2 back pads (EX_RX/EX_TX, LDO2, BTN instead of SAMD11
  pads) differ. Ask Seeed for the V2.0 schematic + footprint before layout, or design for one revision and buy accordingly.
