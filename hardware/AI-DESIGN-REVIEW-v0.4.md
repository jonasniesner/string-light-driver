# String Light Driver v0.4: AI design review (unverified)

> **This review was produced by an AI model acting as a reviewer, not by a qualified engineer. It has not been checked
> by a human. Treat its findings as leads to verify, not conclusions.**
>
> It was written against an earlier state of v0.4 (square 58 x 36 mm layout, before the 4-layer strip). Several
> findings have since been applied (P1, P4, B1/B2, D1-D3, V1: see `DESIGN.md` "Decisions"); others were not. Where
> this file and `SPEC.md` disagree, `SPEC.md` describes the current board. Human review is what
> [`review/README.md`](review/README.md) asks for.

Prompted stance: the model was asked to act as an experienced hardware product engineer reviewing someone else's design. I didn't take earlier
decisions as given. I reviewed the schematic and the architecture, not the copper (the board is being re-laid out on a
~58 x 36 mm battery-footprint outline). The source of truth was `hardware/gen_sch.py` on branch `v0.4-4layer` (commit
cf9cf59 plus the uncommitted pin-map swap back to D2 = BOOST_EN, D21 = nSLEEP, BAV99S D7/D8 fitted, 4x M2), read
alongside `DESIGN.md`, `SPEC.md`, `sim/` and `firmware/zigbee-nrf/` (README, `lib/src/route.c`).
Datasheets checked: TI TPS61089 (SLVSD38C) and DRV8833 (SLVSAR1E), the JST PH catalogue, and the Seeed XIAO nRF54LM20A wiki.
I could not fetch the Torex XC61C datasheet, the Nordic nPM1300 PS or the Littelfuse 1206L datasheet. Every claim
that depends on one of those is marked **(verify)**.

Severity: **blocker** = don't order until fixed. **major** = fix before v0.4 is ordered, or the board will
misbehave or be unsafe in a plausible case. **minor** = fix when convenient. **nice** = optional.

## Overall verdict

The architecture is sound and well reasoned for the scope. Boosting from the protected cell node, fitting a load switch
so the idle current is ~0, putting the PMIC on the module, using the DRV8833 for polarity flipping, and choosing the
string voltage with a hardware DIP are all good calls, and the documentation is better than most first boards. I found
**no hard blocker in the schematic**: a first build should power up, charge, pair and light strings.

Five things should still change before money is spent on v0.4 boards. Each is cheap:

1. **Reverse polarity protection is defeated when USB is plugged in** (major, safety). A reversed cell gets reverse-charged.
2. **The boost load switch Q3 slams on**, so inrush can brown out the XIAO (major, likely, unverified).
3. **The DRV8833 current limit does nothing in 3-wire mode** (major). Also, in every mode it is a *fold-back*, not a
   current regulator (major, behaviour). Neither is covered by the docs or the sims.
4. **Firmware can still select 6.3 V** by driving D9 low, which breaks the stated "no OTA can do this" requirement
   (major relative to the spec).
5. **The PTC has no margin** at the documented worst case (1.4 A against a 1.5 A hold at 25 °C) (major in a warm case).

Verify-before-order items (not design errors): the XIAO footprint against a real module (1:1 print), the XC61C pinout
and its maximum VIN at 8.4 V, the SW3 footprint against the KingTek drawing, and the L1 saturation current against
the real ILIM.

---

## 1. Findings per block

### 1.1 Power entry: J3, Q1 reverse polarity, U6/Q2 OVP, F1 PTC

**Verdict: good idea, two real holes.**

| # | Sev | Finding | Why | Fix |
|---|---|---|---|---|
| P1 | **major** | **Reverse polarity protection fails while the board side is powered (USB plugged in).** Q1's gate is tied to GND, so its Vgs = −V(BAT_RP). With USB present the nPM1300 charger holds BAT_P at some positive voltage. Plug in a reversed cell: Q2's body diode lifts BAT_RP to BAT_P − 0.7 V, U6 (powered from BAT_RP, below 4.5 V) drives Q2 on, Q1 sees Vgs ≈ −BAT_RP and turns **on**, and the charger now pushes current into the reversed cell. It self-limits around Vth (BAT_P collapses to ~1-1.5 V), so expect tens of mA (trickle) for as long as it stays plugged. | Reversed JST-PH cells are the most common real-world LiPo mistake: Adafruit/SparkFun and many AliExpress cells use opposite pin-outs. Reverse-charging a Li-ion cell plates copper and can cause a later internal short. The sim only covers "reversed cell, board unpowered". | Make Q1's gate depend on the **cell's** polarity, not the board's: Q1 gate → 1 MΩ to BAT_RP, plus a small low-Vth N-FET (e.g. AO3400A, JLC basic) from Q1 gate to GND whose gate goes to BAT_IN through 10 kΩ, with 1 MΩ to GND. With a correct cell the N-FET is on, so Q1 is on. With a reversed or missing cell the N-FET is off, so Q1 is off, and its body diode is reverse-biased by the cell. Bonus: with no cell plugged in, J3 is no longer live from the charger. Add the "reversed cell + USB present" case to `sim/ovp.cir.in`. ~US$0.02. |
| P2 | minor | **The OVP cut-off on a rising voltage is the release voltage (~4.73 V, 4.63-4.96 V), not 4.5 V.** The XC61C output stays low (Q2 on) until VIN passes VDR, and goes low again only below VDF. | Not a bug: 1S passes and 2S is blocked, as intended. But anyone testing at 4.6 V will see it *pass* and think the circuit is broken. The cell-side headroom to the nPM1300's VBAT absolute maximum is only ~0.3-0.5 V **(verify the nPM1300 VBAT abs max)**. | Document the band. If the nPM1300 abs max allows, keep it. If not, use the XC61CC4402 (4.4 V, releases at ~4.62 V). Either way, test at 4.4 / 4.6 / 5.0 / 6.0 / 8.4 V (TEST-PLAN.md). |
| P3 | verify | U6 sees 8.4 V on a 2S hot plug. DESIGN quotes 0.7-10 V operation from a Farnell copy of the XC61C datasheet. The SOT-23 pin order (1 VOUT, 2 VSS, 3 VIN) also comes from a copy. | If the real limit is 6 V, the 2S protection kills U6 and may then pass 2S through. | Check Torex's current XC61C datasheet for the operating range, abs max and the "MR" pin-out before ordering (already risk #6). |
| P4 | **major** | **F1 1206L150: 1.5 A hold at 25 °C vs 1.37 A worst case** (6.3 V, both outputs at the trip level, 3.0 V cell) plus the XIAO. PTC hold current typically derates by ~20-30 % at 50-60 °C **(verify the Littelfuse table)**, and the PTC also self-heats. | In a closed case next to a working boost, the worst case will nuisance-trip. The firmware 1.2 A cap is only a partial fix. The cell PCM is the real short-circuit protection anyway. | Either fit a 2 A-hold part rated ≥ 6 V (1206 or 1210; check the Vmax), or set the firmware's total input budget to ≤ 1.0 A, enforced with ISNS. I'd do both. |
| P5 | minor | Series path at 1.4 A: Q1 + Q2 (~60 mΩ each at Vgs −3 V), F1 (~0.1 Ω), Q3, R20, L1 DCR ≈ 0.35 Ω ⇒ ~0.5 V drop and ~0.7 W of conduction loss. | The 3.3 V low-battery cut-off is measured by the nPM1300 at BAT_P, **under load**. At 1 A, 3.3 V at BAT_P means the cell is at ~3.6 V, so the lights quit with charge still left. | Firmware: compensate the cut-off with ISNS × ~0.35 Ω, or cut at a rested reading. Typical loads (0.1-0.3 A) are fine. |
| P6 | nice | J3 JST-PH: 2 A at AWG 24 (JST catalogue). Cell pigtails are usually 26-28 AWG. | 1.4 A on 28 AWG with a crimp is ~70 % of what the connector can take. Acceptable. | Docs: recommend cells ≥ 1000 mAh with 24-26 AWG leads. A 500 mAh cell at 1.4 A is ~3 C, and its PCM may trip. |
| P7 | nice | Silk/docs for J3 polarity. | See P1. | A large "+" and "−" next to J3, and a "check your cell's polarity" photo in the docs. |

### 1.2 nPM1300 use (on the XIAO): VBUS, charging, battery discharge, ship mode

**Verdict: correct use of the module. The boost bypasses the PMIC, and that has consequences that are already partly handled.**

- **Battery discharge limit:** the strings bypass the nPM1300's BAT FET, so its discharge current limit and its
  current measurement only see the XIAO (~mA). That was the right call: a string load through the PMIC would hit its
  limit. The consequences are (a) no PMIC over-discharge protection for the strings, and (b) a gauge that is blind to the
  strings. (b) is fixed by ISNS. For (a) there is a backstop the docs don't mention: when the nPM1300 drops the XIAO at
  its VBAT undervoltage, BOOST_EN falls through R10, Q3 opens and the lights stop. So the cell PCM is the *second*
  layer, not the only one. Write that down; it's a good property. **(verify the nPM1300 VBAT undervoltage threshold.)**
- **VBUS:** the input limit defaults to 100 mA until the firmware raises it. Fine for booting from a flat cell. Keep
  500 mA unless the nPM1300's CC detection reports a 1.5/3 A source (the firmware already exposes the setting).
  **Do not feed more than 5.5 V into the USB-C.** The DESIGN netlist says USB → TPS22916 → VBUS, and the TPS22916 is a
  5.5 V part, so the nPM1300's "tolerates 22 V" doesn't protect the module. Seeed's wiki says the nPM1300-CAA
  *replaces* the TPS22916 on this board. Those two statements conflict: check the netlist again (minor, docs).
- **Charger thermal (minor):** a linear charger at 500 mA from 5 V into a 3.5 V cell burns ~0.75 W in the nPM1300 on
  the module. Lights on at the same time add the boost loss next to it. The nPM1300 has die-temperature regulation
  **(verify)**, so it will slow down rather than fail, but the carrier NTC and the cell beside it will read warm. Default
  ICHG to 300-400 mA and expose it in HA: a user with a 500 mAh cell gets 1 C at the current 500 mA default.
- **Charging while lit (minor, already known as risk 4):** the string load on BAT_P stops termination, so the charger
  sits in CV at 4.2 V, or the safety timer expires and latches an error. The firmware must clear or handle the charger
  error state. Another option is to cut ICHG while lit.
- **Ship mode:** SW1 to SHPHLD is the right way to wake. Points to check on the bench: the default long-press reset time,
  whether SHPHLD needs a debounce setting before ship mode **(verify against the PS and the DevZone issue cited in
  DESIGN)**, and that ship mode can't be entered while VBUS is present (expected: "off" while charging means lights off
  with the MCU running, which is fine, but the docs should say so).
- **NTC (minor):** the module doesn't expose the nPM1300 NTC pin. Confirm the firmware sets the nPM1300 NTC type to
  "none", otherwise the charger may refuse to start. TH1 measures the board, not the cell. Nice: add a 2-pin footprint
  so a cell-mounted NTC can be used (many 3-wire LiPos have a 10 k NTC). Charging below 0 °C is firmware-only
  protection: if the firmware hangs with the charger enabled, nothing stops it.
- **Sleep current:** Seeed quotes 4.76 µA System OFF and 0.33 µA ship. The firmware polls every **1 s** while off, but
  SPEC section 8 assumes 7.5 s. A 1 s poll will probably cost 3-5x the SPEC's SED estimate. Measure it (PPK2) before
  quoting battery life.

### 1.3 Boost: Q3/Q4 load switch, TPS61089, L1, compensation

**Verdict: the right part, sized with plenty of margin. The switch-on sequence is the weak spot.**

TPS61089 (SLVSD38C): VIN 2.7-12 V, UVLO 2.5 V falling / 2.7 V rising, VOUT 4.5-12.6 V, VREF 1.188/1.212/1.236 V in PWM
and **1.224 V typ in PFM**, FB leakage ≤ 100 nA, tSS 2-6 ms, tON_min 90-180 ns, ILIM = 1 030 000 / RILIM
(characterised only at 100k and 127k), 7 A continuous switch, and in shutdown "the input voltage goes through the body
diode and appears at the VOUT pin".

| # | Sev | Finding | Why | Fix |
|---|---|---|---|---|
| B1 | **major** | **Q3 turns on in < 1 µs** (Q4 pulls its gate straight to GND), and BOOST_EN enables the TPS61089 at the same moment. First C1 (10 µF, at 0 V) charge-shares with C9 and the module's VBAT caps. Then the cell charges ~30 µF on VM through L1 and the high-side body diode. That body-diode path is outside the 4 ms soft start, and the only things limiting it are the ~0.3 Ω path resistance and L1 (√(L/C) ≈ 0.27 Ω). My rough estimate is a peak of several amps for ~10 µs, and VM overshooting above VBAT. | BAT_P is also the nPM1300's VBAT. A dip of 1-1.5 V for tens of µs can trip the PMIC's power-fail or brown out the nRF54, so the lights would "sometimes reset the device when switched on". Not simulated; the OVP sim stops at BAT_P. | Cheapest: 100 kΩ in series from Q4's drain to Q3's gate, plus 100 nF from Q3's gate to its source. Q3 then ramps in ~5-10 ms, and turn-off stays at R19·C ≈ 100 ms (fine, because EN goes low first). Better: put the TPS61089 EN on its own GPIO (D11-D18 are free) and sequence load switch on → 10 ms → EN → 8 ms → nSLEEP. Best (and it also enables USB-only lights, see 2.5): replace Q3/Q4 with an ideal-diode/power-mux IC with controlled slew (TI LM66200: 1.6-5.5 V, 2.5 A, 1.3 ms slew, one ON pin disables both channels; check JLC stock). |
| B2 | minor | The firmware waits **2 ms** after BOOST_EN before nSLEEP (SPEC section 9). tSS is 2-6 ms. | The strings would load VM during soft start, slowing start-up. Harmless, but it makes the inrush worse. | Firmware: wait ≥ 8 ms (after the B1 fix: Q3 ramp + 8 ms). |
| B3 | minor | **Minimum on-time at a full cell in 4.7 V mode.** 4.2 V → 4.69 V needs D ≈ 10 % = 100 ns at 1 MHz; a 4.35 V HV cell needs ~70 ns. tON_min is 90-180 ns. | Pulse skipping means more VM ripple and possibly sub-harmonic whine. VM may also creep up at light load (the PFM VREF is +1 %). | Lower fSW to ~600-700 kHz (R13 ≈ 220-240 k), which keeps 2.2 µH ripple acceptable at the worst case. Then measure VM ripple at 4.2 V in, OFF position, 20 mA load. |
| B4 | minor | **ILIM 3.1 A (R14 330k) is extrapolated far below the characterised range.** The worst-case inductor peak is ~1.8 A. L1's FNR4030S Isat isn't verified against the *real* limit (±20 % or worse at this setting). | If Isat is less than the actual ILIM, the inductor saturates during a fault or start-up and the peak current spikes. | Check the FNR4030S2R2 Isat in the Changjiang/Sunlord drawing. Consider R14 = 430k (≈ 2.4 A nominal): still 30 % above the worst case, and it also limits fault current from the cell. |
| B5 | minor | Compensation (8.2k/10 nF/22 pF, fc ≈ 15 kHz) is calculated, not measured (already risk 15). It is a reasonable first value. The LED PWM is a 4 kHz 0 ↔ 0.6 A load step, so the boost sees a load transient 4000 times a second. | ΔV ≈ ΔI / (2π·fc·C) ≈ 0.35 V on VM per step (~6 %): invisible on LEDs. Instability would show up as ringing or audible noise. | Load-step test on the first board (TEST-PLAN stage 9). The 18 µF effective at 6.3 V (3 x 10 µF/25 V 0805, after DC-bias derating) is fine. Add a 4th output-cap footprint (DNP) for tuning. |
| B6 | nice | The efficiency figures (93-95 %) come from a fitted behavioural model. | Real TPS61089 curves at 0.1-0.6 A out from 3-4 V in sit around 88-93 %. That's fine, but don't quote 95 %. | Measure (stage 9) and update SPEC. |
| B7 | nice | PFM at light load plus a 4 kHz PWM load = a possible audible noise source. TI's datasheet says the forced-PWM TPS610891 exists to "avoid the acoustic noise". | Bedroom product. | Listen test. If it's audible: move the LED PWM above 20 kHz (firmware), or use the TPS610891 (same footprint; check LCSC). |

### 1.4 Current sense for the fuel gauge (R20, U8 INA180A3, R21/C15)

**Verdict: good addition, adequate accuracy.** ±(3-4 % + 7.5 mA) is believable (offset 150 µV / 20 mΩ, gain 1 %, shunt
1 %, SAADC). Notes:
- minor: the 1 kΩ/100 nF filter (fc 1.6 kHz) attenuates the 4 kHz PWM ripple only ~2.5x. Sampled at 10 Hz, the ripple
  aliases into noise. It's unbiased if the sampling isn't synchronised with the PWM, but the INA180 output can't swing
  below ~0 V (offset clipping), which biases low currents upward or downward. Use 10 kΩ/1 µF (τ = 10 ms), or oversample
  (SAADC oversampling 8-16x) and sample at a non-integer ratio to the PWM.
- minor (firmware): once USB can feed the boost (2.5), don't count ISNS as battery drain while VBUS supplies it.
- nice: ISNS is also the only signal that sees the 3-wire over-current case (1.5 D2). Use it as a slow (100 ms)
  total-current limiter, not just for the gauge.

### 1.5 String driver: DRV8833, ISEN, outputs

DRV8833 (SLVSAR1E): VM 2.7-10.8 V (abs 11.8), HS + LS 360 mΩ at 25 °C (~600 mΩ at 85 °C), VTRIP 160/200/240 mV,
tBLANK 3.75 µs, internal chopping PWM 50 kHz, "Once the chopping current threshold is reached, the H-bridge switches
to slow decay mode … by enabling both of the low-side FETs in the bridge … until the beginning of the next … PWM cycle",
IOCP 2 A min / 3.3 A typ, 4 µs deglitch, 1.35 ms retry, 1.5 A RMS per bridge, RθJA 40.5 °C/W (PWP).

| # | Sev | Finding | Why | Fix |
|---|---|---|---|---|
| D1 | **major** (behaviour) | **With LED loads the chopper is a fold-back, not a 294 mA regulator.** A string has no inductance, so the current goes straight to its "natural" value. Then, 3.75 µs (blanking) plus a delay later, the bridge brakes until the next 20 µs cycle. Any string whose natural current is above the trip runs at roughly *natural × 15-25 %*. Your own sim shows this: a resistor-less string at 4.7 V runs at 1087 mA natural, 143 mA average, with 1 A peaks. | There's a brightness **cliff** at 233-357 mA (tolerance). A string drawing 250 mA lights fully on one board and drops to ~20 % on another. The README's "long sets run dimmer, capped" suggests ~294 mA, but it's really ~60-90 mA. LED peak current is not limited in the blanking window. | Treat the chopper as **fault protection**: put the trip well above the largest string you support, and do the "limit" in firmware (duty caps per string type plus an ISNS total limit). See D2 for the hardware change, which also fixes D3. |
| D2 | **major** | **In 3-wire mode the current limit does not work at all.** The COM wire is on bridge A (`route.c`: CA = A1 held high; CC = A1 held low) and the sets are on bridge B. The current flows from one bridge's high side to the *other* bridge's low side. CA: B's sense trips, B "brakes" (both low sides on), which keeps sinking current from A's high side, and it even turns the *other* set on. CC: A's sense trips, A brakes, A1 stays low, B's high side keeps sourcing. Either way the only limit is OCP at ≥ 2 A per FET. | A resistor-less or damaged 3-wire string can run at 0.5-1.9 A continuously (LEDs overdriven, boost near its limit, PTC territory). Neither the docs nor the sims cover the 3-wire case. | **Tie AISEN and BISEN into one sense node** (one net, two resistors in parallel). Both bridges then see the same voltage and chop together, so the sourcing high side is always switched off: 3-wire, 2x 2-wire and parallel mode are all protected. With 2 x 0.68 Ω the trip is 588 mA *combined* (466-714 mA). That moves the D1 cliff above any 2 x 150 mA use, and protection for resistor-less strings barely changes, because it comes from the blanking fold-back, not from the trip level. If you'd rather keep per-output limits in 2-wire mode, use a solder jumper (closed = shared), but a consumer will forget to close it. I'd tie them. Cost: 0. |
| D3 | **major** | **R17/R18 (0805, 250 mW) are over-stressed in fold-back at 6.3 V.** From the sim's own numbers (2085 mA natural, 272 mA average ⇒ ~13 % duty): I²R ≈ 2.085² × 0.13 × 0.68 ≈ **0.38 W**. At 4.7 V it's ~0.1 W. | A resistor-less or mismatched string on 6.3 V (the firmware cap helps only if the string type is set right) cooks the sense resistor. | 1206 0.5 W parts (or two 0805 in parallel per position with D2's shared node). ~US$0.01. |
| D4 | ok | Thermal at 2 x 300 mA: 2 x 0.3² x 0.36 Ω ≈ 65 mW (~120 mW hot) in the DRV8833, plus 2 x 61 mW in R17/R18. Well under a degree or two of rise on 40 °C/W. | No action needed. Not a concern even at 2 x 600 mA (~0.5 W in the DRV8833). | Keep the exposed pad vias in the new layout. |
| D5 | minor | **Short-circuit behaviour:** a dead short gives ~4-6 A for ≤ 4 µs, then OCP, nFAULT and a retry every 1.35 ms. That's fine for the DRV8833. The boost sees ~3 A pulses at ~700 Hz. The firmware back-off (1, 2, 4 .. 60 s) is right. | | Test it (TEST-PLAN stage 10), including a 1-minute hold. |
| D6 | minor | **Anti-parallel ("8-function") strings.** Within one bridge, chopping works in both directions (both low sides return through xISEN). Each half gets ≤ 50 %. If polarity alternates at ~100 Hz, each half flickers at 100 Hz: visible on phone cameras and as a "phantom array" when the eye moves. | | Firmware: alternate at ≥ 1 kHz, aligned to the PWM period. No hardware change needed: the DRV8833 has 450 ns internal dead time. |
| D7 | minor | **4 kHz PWM is audible** if anything vibrates (L1, the MLCCs on VM, the string wire). Inputs accept PWM up to 250 kHz. | Bedroom/living-room product. | Firmware: try 20-25 kHz (the nRF PWM at 16 MHz gives 640-800 steps; use dithering for the deep-dim end). Keep 4 kHz as a fallback setting. |
| D8 | nice | **ESD: BAV99S D7/D8** clamp to VM/GND, but the DRV8833's own body diodes already do the same thing with bigger junctions. The real energy sink is VM's 30 µF plus D4. | They do no harm (and the WIP branch had dropped them). They're 2 extended-part fees. | Keep them if the layout has room. Drop them to save ~US$6 per order. Either is defensible. |
| D9 | nice | No protection against **back-feeding the terminals** (someone connects the original battery box or a 12 V adapter to J4). The DRV's body diodes push it into VM, D4 clamps, and above ~8 V D4 heats up. | Plausible user error. | Silk: "LIGHTS ONLY: NO POWER IN". Out of scope to protect in hardware. |

### 1.6 String voltage DIP (SW3, R16, VSEL on D9)

**Verdict: the hardware switch is the right idea. The sense wiring weakens it.**

| # | Sev | Finding | Why | Fix |
|---|---|---|---|---|
| V1 | **major** (vs. spec) | **Firmware can select 6.3 V.** R16 goes from FB to VSEL, and VSEL is also D9. If D9 is ever driven **low as an output** (an overlay or pin-map mistake, or a bug), R16 is grounded, just as if SW3 were ON, and VM = 6.27 V on a 3xAA string. | DESIGN says "no HA setting or OTA can put 6.3 V on a 3xAA string". That's not true today. | **Use a 2-pole DIP**: pole 1 switches R16 to GND, pole 2 switches D9 to GND (GPIO pull-up). The sense is then galvanically separate from FB, and it can be read at any time, including while lit. |
| V2 | minor | **A high-impedance FB node (~111 kΩ Thevenin) is wired to a GPIO trace** that runs back to the XIAO. It picks up switching noise into the regulation loop, and GPIO leakage (±50 nA × 111 k ≈ 5 mV, or 0.5 %) shifts VM. | Possible jitter or instability, hard to debug. | V1's fix removes the trace from FB. Keep R11/R12/R16/SW3 tight around U2's FB pin. |
| V3 | minor | The DIP is only read while the lights are off, so **flipping it while lit takes effect immediately in hardware** (6.3 V on a 3xAA string at the 3xAA cap) until the next off/on. | | V1 fixes it (read pole 2 at 1 Hz). |
| V4 | minor | **Tolerance** (see 1.10): OFF 4.53-4.85 V, ON 6.08-6.46 V worst case, not the SPEC's 4.59-4.78 / 6.15-6.39 (which include VREF only). | ±10 % string current between boards. | Optional 0.5 % resistors for R11/R12/R16 (a few cents, but extended parts). Or accept it and document. |

### 1.7 Buttons, ship mode, status LED

**Verdict: fine.** The D1 trick (D7 sees SHPHLD through a diode) works: pressed, D7 ≈ 0.55-0.6 V against a VIL of
0.99 V. When the cell is below 3.3 V, D1 forward-biases a little from D7's pull-up into SHPHLD. That's harmless,
because SHPHLD stays high. minor: put a series resistor (1-10 kΩ) or TVS on SW1/SW2 only if the buttons are reachable
from outside the case (ESD straight into the PMIC's SHPHLD). nice: a hardware watchdog (nRF WDT) so a hung firmware with
BOOST_EN high doesn't leave the lights on until the cell is flat. The nPM1300 long-press reset is the manual way out.

### 1.8 Antenna / RF

**Verdict: OK, with one practical warning.** The XIAO nRF54LM20A has **no on-board antenna**, only the IPEX4 (MHF4)
connector (Seeed wiki: "This board uses an external Bluetooth antenna"). So the carrier keep-out matters far less than
**where the external antenna sits**. Keep it ≥ 10-15 mm from the LiPo pouch (metal), the carrier ground and the string
wires (which carry 50 kHz chop edges, though that's not a 2.4 GHz problem). Specify an antenna (a 2.4 GHz FPC with a
50-100 mm cable) in the BOM. MHF4 connectors are rated for very few mating cycles, so plug it once. If this product is
ever sold, radio approval only carries over from the module's certification for antenna types covered by it (out of
scope here, but don't pick an antenna at random). Test: LQI/RSSI in ZHA at 1 m, 5 m and two walls (TEST-PLAN stage 12).

### 1.9 Thermals (whole board, worst case)

6.3 V, both outputs at ~0.3 A, 3.0-3.3 V cell (1.3-1.4 A in): boost ~0.25-0.35 W, path I²R (Q1, Q2, F1, Q3, R20, L1)
~0.6-0.7 W, DRV8833 + R17/R18 ~0.2 W ⇒ **~1.1 W**. Charging adds ~0.75 W in the nPM1300. In a small sealed case that's
a 15-30 °C internal rise, and the cell sits right next to it. The firmware 45 °C charge cut is the backstop. Typical use
(one 3xAA string at 50 %) is ~0.05 W: no concern. Action: run the TEST-PLAN stage 15 thermal soak in the *real case*.

### 1.10 Tolerances

| Quantity | Nominal | Worst case | Notes |
|---|---|---|---|
| VM, SW3 OFF | 4.69 V | **4.53-4.85 V** (+1 % in PFM, ±0.04 V FB leakage) | VREF ±2 %, R 1 % |
| VM, SW3 ON | 6.27 V | **6.08-6.46 V** | D4 standoff 7.0 V: OK, ~0.5 V margin |
| ISEN trip per bridge | 294 mA | **233-357 mA** | VTRIP ±20 %, R 1 % |
| ISEN trip, shared node, 2 x 0.68 Ω | 588 mA | 466-714 mA | recommendation D2 |
| OVP block (rising) | ~4.73 V | ~4.63-4.96 V | hysteresis tolerance **(verify)** |
| OVP re-enable (falling) | 4.50 V | 4.41-4.59 V | |
| ISNS | 2 V/A | ±(3-4 % + 7.5 mA) | |
| 3xAA string current at VM | 106 mA | ~96-116 mA | from VM tolerance alone |

### 1.11 Component derating

| Part | Stress (worst) | Rating | OK? |
|---|---|---|---|
| Q1/Q2 AO3401A | Vds/Vgs 8.4 V (2S), 1.4 A | 30 V / ±12 V / 4 A | OK (Vgs at 70 %) |
| Q3 AO3401A | Vgs −4.35 V, 1.4 A | ±12 V / 4 A | OK |
| F1 1206L150 | 1.4 A + XIAO, warm | 1.5 A hold at 25 °C | **No** (P4) |
| J3 JST-PH | 1.4 A | 2 A (AWG 24) | Marginal-OK |
| R17/R18 0805 | 0.38 W pulsed (6.3 V fold-back) | 0.25 W | **No** (D3) |
| R20 0805 20 mΩ ½ W | 40 mW | 0.5 W | OK |
| L1 FNR4030S 2.2 µH | 1.8 A peak normal, ILIM 3.1 A ±? on faults | "3.2 A / 5.8 A sat" (unverified) | **Verify** (B4) |
| C7/C2/C8 10 µF 25 V 0805 | 6.46 V | 25 V; ~6 µF each after DC bias | OK |
| D4 SMF7.0A | 6.46 V continuous | 7.0 V standoff | OK, check leakage at 6.5 V |
| C5 VINT 2.2 µF 6.3 V 0402 | VINT | TI recommends 6.3 V | OK |
| U6 XC61CC | 8.4 V (2S) | 10 V per DESIGN | **Verify** (P3) |
| DRV8833 | VM 6.46 V, 0.3-0.6 A/bridge | 10.8 V, 1.5 A RMS | OK |
| TPS61089 | 1.8 A peak switch | 7 A | OK |
| INA180A3 | VS = cell (≤ 5.5 V with USB feed) | 2.7-5.5 V | OK |

### 1.12 JLC / supply-chain risks

- **XIAO nRF54LM20A**: not on reel at JLC (placeholder, 0 stock), so it has to be consigned or hand-placed, and it has
  **underside pads** (BAT+, SHPHLD, SWD, GND). For a first-time maker, a hotplate plus stencil is doable but risky (no
  visual inspection underneath). Order the 1:1 print check *first*. Also note that Seeed's **v2.0 module drops the
  SAMD11**; if its underside pads move, this footprint breaks. Pin the module revision in the BOM. (blocker-class risk
  until verified, already risks 1 and 2.)
- **SW3 KingTek DSHP01TSGER** on a Copal CHS-01B-class footprint: likely mismatch (risk 17). Will change anyway if V1
  goes to 2 poles. Pick a 2-pole part with a published drawing and JLC stock.
- **Extended-part fees**: 18 extended lines x ~US$3 ≈ US$54 per order (~US$11 per board at 5 boards). Cheap
  reductions: BAV99S (2 lines), R11/R13 to basic E24 values, SW1/SW2 to a basic tact switch, TH1 to a basic NTC if
  one fits.
- **XC61CC4502MR (C5448480)**: single source. Check stock or MOQ. **R20 HoYL 20 mΩ (C22450687)**: obscure brand; check stock.
- **TPS61089RNRR**: 0.5 mm pitch VQFN-HR. The custom footprint (via removed from the SW pad) is fine for JLC. Inspect
  for bridges.

### 1.13 Documentation drift (minor, but reviewers will trip on it)

The README "What's on it" still says TPS61023 at 4.71 V. SPEC section 3 and the DESIGN idle budget mention the
"TPS61023 shutdown". The DESIGN pin map says "BOOST_EN: TPS61023 EN". The firmware README says the DIP sense pin "is not
in DESIGN.md yet" (it's D9). The D2/D21 swap has flipped back and forth between `main`, cf9cf59 and the working
tree. Freeze one pin map and update the firmware overlay in the same commit.

---

## 2. Future-proofing within scope

### 2.1 Short single-colour 5 V LED strips on the terminals
- **Voltage**: 5 V strips (2835/5050, one LED + resistor per segment, Vf ~3.0 V) at **4.7 V** run at ~85-90 % of their
  rated current. That's fine, and it's the right setting. **Never on 6.3 V** (~165 % current). No need for a 5.0 V DIP
  position.
- **Current**: 5 V strips draw ~0.3-0.6 A per metre at 30 LED/m and ~1-1.2 A per metre at 60 LED/m. With today's
  294 mA per-bridge trip and its fold-back cliff (D1), only **≤ 20-25 cm of a 60/m strip (≤ 50 cm of a 30/m strip)**
  works per output. With the shared 588 mA node (D2), roughly double that on one output. A metre of 60/m strip
  doesn't fit the battery budget anyway (6 W, a 2000 mAh cell lasts ~1.2 h).
- **Cost now**: none beyond D2. Firmware: a "5 V strip" string type (4.7 V rail, 100 % cap, ISNS total limit).
  Also add a "USB 5 V fairy lights" row to the README table: they're electrically the same as 3xAA strings at 4.7 V.

### 2.2 12 V strips: no
12 V strips are 3 LEDs in series per segment (~9 V before anything lights). That needs VM ≥ 11-12 V, but the DRV8833
is limited to 10.8 V (11.8 V abs), D4 clamps at 7.8 V, and 12 V x 0.5 A from a 3.7 V cell is ~1.8 A of input current
(over the PTC, JST and FET budget). That's a different product: an 18650 or 2S pack, a different driver, and a
different protection scheme. **Out of scope.** Say so in the README.

### 2.3 More outputs
The DRV8833 has two bridges. Four outputs would mean a second DRV8833 (or two DRV8210/DRV8212 SOT-23 bridges) and a
~2 A input budget, which breaks the PTC/JST/cell assumptions. **Out of scope for v0.4.** Cheap now: route **4 spare
GPIOs + 3V3 + GND** (e.g. D11-D14, P3.00-P3.03, currently soldered to isolated pads) to a 1.27 mm DNP pad row, so a
daughterboard or a second driver can be added later.

### 2.4 Higher current per output
- **Parallel mode** needs no hardware change: tie A1+B1 and A2+B2 to one string, and the firmware drives both bridges
  identically (TI's datasheet supports this: "outputs can be in parallel"). With D2's shared sense node that gives a
  588 mA limit for one string. Add a firmware "one string, parallel" wiring mode.
- **Raising the trip** beyond that is limited by the input budget (P4/P5), not by the DRV8833. If wanted, make R17/R18
  two 1206 footprints each so 0.34/0.47 Ω can be fitted without a respin.

### 2.5 USB-powered (no battery) use
Today it doesn't work: the boost only takes power from BAT_P, and with no cell the nPM1300 charger's output isn't a
supply. **Worth adding in v0.4 or v0.5** because many people will leave it on a USB charger. The way to do it:
replace Q3/Q4 with a **dual ideal diode with an ON pin (LM66200-class)**, with IN1 = VBUS (module pad 14) and
IN2 = BAT_P, output to BST_SUP. That also fixes B1 (1.3 ms controlled slew). Don't use a plain Schottky from VBUS:
it would back-feed the cell through Q3's body diode (~4.25 V unregulated at 5.25 V in). Notes: with VIN (5 V) > VOUT
(4.69 V) the TPS61089 just passes VIN through its body diode (VM ≈ 4.3-4.6 V under load), which is fine for 3xAA
strings. The 6.3 V mode works normally. The firmware must budget against the USB source's CC-advertised current
(the nPM1300 detects it) and stop counting ISNS as battery drain on USB.

### 2.6 Cheap to add now vs. explicitly out of scope

| Add now (≤ a few cents or copper only) | Out of scope |
|---|---|
| Test points: ISNS, AISEN/BISEN (shared), BOOST_EN, nFAULT, BAT_IN, BAT_RP, BST_SUP, FB | 12 V strips, mains-adapter sets (24-31 V) |
| Spare GPIO pad row (4 GPIO + 3V3 + GND); maybe I²C | Addressable / RGB-IC / 4-wire RGB strings |
| DNP footprint: phototransistor (e.g. ALS-PT19) + resistor on an ADC pin, for dusk mode without a solar panel | More than 2 outputs on this board |
| DNP 4th VM cap; 2-pin pad for a cell NTC | > ~0.6 A total string current from one 1S cell |
| Solder-jumper/0 Ω option to split AISEN/BISEN (if per-output limits are ever wanted back) | Constant-current LED regulation (needs a different topology) |
| Bigger "+ / −" silk at J3; "LIGHTS ONLY, NO POWER IN" at J4 | |

---

## 3. Top 10 changes, ranked by value/cost

| Rank | Change | Fixes | Cost |
|---|---|---|---|
| 1 | Q1 gate driven from the cell (N-FET + 2 resistors) so reverse polarity holds with USB present | P1 (safety) | ~US$0.02, 3 tiny parts |
| 2 | Slow Q3's turn-on (100 k + 100 nF), split TPS61089 EN onto its own GPIO, sequence it in firmware | B1, B2 (resets on switch-on) | ~US$0.01 |
| 3 | Tie AISEN and BISEN into one sense node; 2 x 0.68 Ω in **1206 0.5 W** | D1 cliff, D2 3-wire limit, D3 resistor stress | ~US$0.01 |
| 4 | 2-pole DIP: one pole for R16, one pole for D9 sense | V1 (firmware can't pick 6.3 V), V2, V3 | ~US$0.1 + footprint check |
| 5 | Test points + spare-GPIO pad row + DNP light-sensor footprint | bring-up, future features | copper only |
| 6 | Firmware hardening: ≥ 8 ms boost settle, PWM ≥ 20 kHz trial, anti-parallel ≥ 1 kHz, IR-drop-compensated cut-off, ISNS total-current limiter, charger-error handling, ICHG 300-400 mA default | B2, D6, D7, P5, D2 (belt and braces) | US$0 |
| 7 | PTC → 2 A hold (≥ 6 V rated), **and** firmware input budget ≤ 1.0 A | P4 | ~US$0.02 |
| 8 | R14 → ~430 k (2.4 A), fSW → ~650 kHz, confirm L1 Isat | B3, B4 | US$0 |
| 9 | LM66200-class dual ideal diode instead of Q3/Q4 with VBUS as a second input | 2.5 USB-powered lights; supersedes #2 | ~US$0.4-0.6 |
| 10 | Trim extended parts (BAV99S, R11/R13 to basic values, basic tact switches) | ~US$30-40 per JLC order | saves money |

Before ordering, whatever else changes: 1:1 print of the XIAO footprint against a real module, the XC61C datasheet
(pin-out, VIN max), the SW3 drawing, L1's Isat, JLC stock on every extended line. Add the three missing sims:
reversed cell + USB present, Q3 turn-on inrush with the real caps, and 3-wire wiring into a low-resistance load.
