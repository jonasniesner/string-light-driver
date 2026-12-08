# Fresh design vs. v0.4: what changed and why

Image: `all_sheets.svg` / `all_sheets.png` (sheets A, B1, B2, C, D on one page).

**Goal:** a simpler board that someone can follow, with fewer manual settings. It also needs a real zero-current off state and safe 3 V string support.

| Area | v0.4 | Fresh design | Why |
|---|---|---|---|
| Battery input | Q1 reverse-polarity FET + Q2 2S cut-off + PTC | Q1 low-side reverse-polarity FET, Q3 + U4 2S cut-off (same detector as v0.4), PTC | The 2S cut-off is cheap (≈$0.20, 4 parts) and protects the XIAO and TPS2116 (6 V max) from a wrong pack. Q1's orientation is fixed: drain to cell−, source to GND. |
| Light supply | Load switch → shunt → TPS61089 boost. VM fixed at 4.7 / 6.3 V by DIP switch. | TPS2116 input switch (XIAO 3V3_OUT *or* cell) → TPS63070 buck-boost. VM 2.8–6.94 V, set in firmware. | A boost cannot go below its input, so 3 V strings were overdriven. Buck-boost goes above and below the input. No DIP switch. |
| Low power / gauge | Lights always ran from the cell, so the fuel gauge was blind to them | Low power runs from the XIAO 3V3_OUT behind the nPM1300 | The gauge then counts the lights (≈1.3 W cap). The cell path is used only for high power (≤1.5 A). |
| Off current | Several always-on paths | Mux off, so U1 and U2 are unpowered: ≈2–3 µA (incl. the 2S detector) | Weeks on the shelf without draining the cell. |
| Voltage setting | DIP switch (manual) | PWM trim on D7 + VSEL range on D1 | VSEL low is the default (≤3.5 V). A firmware or boot fault therefore cannot overdrive 3 V strings. |
| Current sensing | One shared shunt (ISNS) | 0.33 Ω sense per output + Schottky clamp + RC readback (IMON_A/B) | Each string is measured on its own, which allows constant current by lowering VM. The DRV8833 trip (485–727 mA) is the hardware backstop. |
| Load switches | Active-low enables wired the wrong way; S1 back-fed VM | Removed. The TPS2116 does the switching, and its PR1 is gated by two FETs (D8 AND D2). | Removes a class of wiring errors. The cell path needs two GPIOs set high on purpose. |
| Output protection | Diodes / TVS on every output | No output diodes; one TVS on VM | The DRV8833 body diodes already clamp outputs to VM, and the TVS absorbs that energy. |
| UI parts | PAIR + POWER buttons, LED, NTC | One SHPHLD button (wake + events), XIAO RGB LED, die temperatures | Fewer parts; same function. |
| Driver sleep | Separate nSLEEP GPIO | nSLEEP tied to PWR_EN (D2); D21 pad kept | One pin turns the whole light path on or off. |
| Manufacturing | Mixed sourcing, hand-soldered XIAO | Seeed Fusion PCBA reflows everything incl. the XIAO; BOM from the Seeed / ShenZhen OPL; 4-layer | Turnkey assembly, underside XIAO pads usable, solid ground under the buck-boost. |

The design has been through four review rounds (two Fable passes, a manufacturability audit and a final pass). Still open:
- the bench tests listed on index.html;
- questions to Seeed (XIAO revision, underside-pad reflow);
- a check of the footprint pads against Seeed's board file.
